"""Compile, run, validate, and publish the native Spark GraphX graph job."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

from .common import DATA, ROOT, atomic_json, now, spark_session

GRAPH_SOURCE = ROOT / "graphx/src/main/scala/flight/GraphXJob.scala"
DEFAULT_JAR = Path(os.environ.get("FLIGHT_GRAPHX_JAR", DATA / "jars/flight-graphx.jar"))


def compile_jar(destination=DEFAULT_JAR):
    """Compile with the Scala compiler bundled in PySpark; no Scala installation is needed."""
    import pyspark

    destination = Path(destination)
    if destination.exists() and destination.stat().st_mtime >= GRAPH_SOURCE.stat().st_mtime:
        return destination
    java = shutil.which("java")
    if not java:
        raise RuntimeError("Java est requis pour compiler le job GraphX.")
    jars = Path(pyspark.__file__).resolve().parent / "jars"
    if not GRAPH_SOURCE.is_file() or not (jars / "scala-compiler-2.13.18.jar").is_file():
        raise RuntimeError("Source GraphX ou compilateur Scala livré avec PySpark introuvable.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="flight-graphx-build-") as folder:
        classes = Path(folder) / "classes"
        classes.mkdir()
        classpath = str(jars / "*")
        subprocess.run([
            java, "-Dscala.usejavacp=true", "-cp", classpath, "scala.tools.nsc.Main",
            "-classpath", classpath, "-d", str(classes), str(GRAPH_SOURCE),
        ], check=True, cwd=ROOT)
        temporary = destination.with_suffix(".jar.tmp")
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(classes.rglob("*.class")):
                archive.write(file, file.relative_to(classes).as_posix())
        temporary.replace(destination)
    return destination


def spark_submit():
    """Find the Spark launcher shipped with PySpark on Windows or Linux."""
    import pyspark

    launcher_names = ("spark-submit.cmd", "spark-submit.bat", "spark-submit") if os.name == "nt" else ("spark-submit",)
    package_bin = Path(pyspark.__file__).resolve().parent / "bin"
    for name in launcher_names:
        candidate = package_bin / name
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("spark-submit")
    if found:
        return found
    raise RuntimeError("spark-submit est introuvable dans l'installation PySpark.")


def run_job(input_routes, output_dir, jar_path=None):
    jar = Path(jar_path) if jar_path else compile_jar()
    output_dir = Path(output_dir)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    command = [
        spark_submit(), "--class", "flight.GraphXJob", "--master",
        os.environ.get("FLIGHT_SPARK_MASTER", "local[4]"),
        "--conf", "spark.ui.enabled=false",
        "--conf", "spark.sql.shuffle.partitions=8",
        str(jar), str(input_routes), str(output_dir),
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    return output_dir


def collect_output(spark, output_dir):
    root = Path(output_dir)
    routes = spark.read.parquet((root / "routes").as_posix()).select("origin", "destination", "weight")
    hubs = spark.read.parquet((root / "hubs").as_posix()).select(
        "code", "vertex_id", "incoming", "outgoing", "degree", "inbound_flights", "outbound_flights", "total_flights")
    vertices = spark.read.parquet((root / "vertices").as_posix()).select("vertex_id", "code")
    metrics = spark.read.parquet((root / "metrics").as_posix()).first().asDict()
    return routes, hubs, vertices, metrics


def compare_route_weights(spark, sql_routes, graphx_routes):
    """Compare every directed route and weight, without a sampling shortcut."""
    reference = sql_routes.selectExpr("src AS origin", "dst AS destination", "weight").dropDuplicates()
    result = graphx_routes.select("origin", "destination", "weight").dropDuplicates()
    missing = reference.exceptAll(result).limit(1).count()
    extra = result.exceptAll(reference).limit(1).count()
    if missing or extra:
        raise RuntimeError(f"Écart exhaustif des routes GraphX/SQL (absentes={missing}, supplémentaires={extra}).")
    return reference.count()


def publish_outputs(spark, output_dir, database, quality, graph_input=None, previous_routes=None,
                    previous_hubs=None):
    from pyspark.sql import functions as F

    routes, hubs, vertices, metrics = collect_output(spark, output_dir)
    route_count = routes.count()
    vertex_count = vertices.count()
    if route_count != int(metrics["edges"]) or vertex_count != int(metrics["vertices"]):
        raise RuntimeError("Les comptes GraphX ne concordent pas avec les fichiers Parquet.")
    if graph_input:
        compare_route_weights(spark, spark.read.parquet(Path(graph_input).as_posix()), routes)
    comparisons = {}
    if previous_routes and Path(previous_routes).exists():
        old = spark.read.parquet(Path(previous_routes).as_posix()).selectExpr(
            "src AS origin", "dst AS destination", "weight").dropDuplicates()
        comparisons["previous_graphframes_routes_exact"] = (
            old.exceptAll(routes).limit(1).count() == 0 and routes.exceptAll(old).limit(1).count() == 0)
        if not comparisons["previous_graphframes_routes_exact"]:
            raise RuntimeError("Les routes GraphX diffèrent des routes GraphFrames historiques.")
    if previous_hubs and Path(previous_hubs).exists():
        old_hubs = spark.read.parquet(Path(previous_hubs).as_posix()).select(
            F.col("id").alias("code"), "inDegree", "outDegree")
        graph_hubs = hubs.select("code", F.col("incoming").alias("inDegree"),
                                 F.col("outgoing").alias("outDegree"))
        comparisons["previous_graphframes_degrees_exact"] = (
            old_hubs.exceptAll(graph_hubs).limit(1).count() == 0
            and graph_hubs.exceptAll(old_hubs).limit(1).count() == 0)
        if not comparisons["previous_graphframes_degrees_exact"]:
            raise RuntimeError("Les degrés GraphX diffèrent des degrés GraphFrames historiques.")
    metrics["run_at"] = now()
    metrics.update(comparisons)
    graph_quality = {key: value for key, value in metrics.items()}

    with closing(__import__("sqlite3").connect(database)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS graph_routes(origin TEXT, destination TEXT, weight INTEGER,
                PRIMARY KEY(origin,destination));
            CREATE TABLE IF NOT EXISTS graph_vertices(vertex_id INTEGER PRIMARY KEY, code TEXT UNIQUE);
            CREATE TABLE IF NOT EXISTS hubs(code TEXT PRIMARY KEY, incoming INTEGER, outgoing INTEGER,
                degree INTEGER, inbound_flights INTEGER, outbound_flights INTEGER, total_flights INTEGER,
                vertex_id INTEGER UNIQUE);
            CREATE TABLE IF NOT EXISTS graph_metrics(graph_engine TEXT, id_strategy TEXT, vertices INTEGER,
                edges INTEGER, route_flights INTEGER, degree_total INTEGER, run_at TEXT);
        """)
        hub_columns = {row[1] for row in db.execute("PRAGMA table_info(hubs)")}
        if "degree" not in hub_columns:
            if "hubs_graphframes" not in {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}:
                db.execute("ALTER TABLE hubs RENAME TO hubs_graphframes")
            else:
                db.execute("DROP TABLE hubs")
            db.execute("CREATE TABLE hubs(code TEXT PRIMARY KEY,incoming INTEGER,outgoing INTEGER,degree INTEGER,"
                       "inbound_flights INTEGER,outbound_flights INTEGER,total_flights INTEGER,vertex_id INTEGER UNIQUE)")
        db.execute("DELETE FROM graph_routes")
        db.execute("DELETE FROM graph_vertices")
        db.execute("DELETE FROM hubs")
        db.execute("DELETE FROM graph_metrics")
        db.executemany("INSERT INTO graph_routes VALUES (?,?,?)", routes.toLocalIterator())
        db.executemany("INSERT INTO graph_vertices VALUES (?,?)", vertices.toLocalIterator())
        db.executemany("INSERT INTO hubs VALUES (?,?,?,?,?,?,?,?)", hubs.select(
            "code", "incoming", "outgoing", "degree", "inbound_flights", "outbound_flights", "total_flights",
            "vertex_id").toLocalIterator())
        db.execute("INSERT INTO graph_metrics VALUES (?,?,?,?,?,?,?)", tuple(
            metrics[key] for key in ("graph_engine", "id_strategy", "vertices", "edges", "route_flights",
                                     "degree_total", "run_at")))
        quality["graph"] = graph_quality
        db.execute("UPDATE quality SET payload=?", (json.dumps(quality, ensure_ascii=False),))
    return graph_quality


def backfill_current():
    """Rebuild only the graph for the current run; historical tables and model stay intact."""
    metadata_path = DATA / "serving/current.json"
    quality = json.loads(metadata_path.read_text(encoding="utf-8"))
    run = quality["run"]
    run_root = DATA / "warehouse" / run
    daily_path = run_root / "daily"
    sql_input = run_root / "graphx-input"
    output_dir = run_root / "graphx"
    previous_routes = run_root / "routes"
    previous_hubs = run_root / "hubs"

    spark = spark_session("Flight Analytics GraphX input")
    try:
        daily = spark.read.parquet(daily_path.as_posix())
        (daily.where("origin <> destination").groupBy("origin", "destination")
         .agg(__import__("pyspark.sql.functions", fromlist=["sum"]).sum("flights").alias("weight"))
         .selectExpr("origin AS src", "destination AS dst", "weight")
         .write.mode("overwrite").parquet(sql_input.as_posix()))
    finally:
        spark.stop()

    run_job(sql_input, output_dir)
    spark = spark_session("Flight Analytics GraphX publication")
    try:
        with closing(__import__("sqlite3").connect(DATA / "serving" / f"{run}.sqlite")) as db:
            previous_hubs_sqlite = ({row[0]: (row[1], row[2]) for row in db.execute(
                "SELECT code,incoming,outgoing FROM hubs")}
                if "hubs" in {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                else {})
        graph_quality = publish_outputs(spark, output_dir, DATA / "serving" / f"{run}.sqlite", quality,
                                        sql_input, previous_routes, previous_hubs)
        if previous_hubs_sqlite:
            actual = {row[0]: (row[1], row[2]) for row in __import__("sqlite3").connect(
                DATA / "serving" / f"{run}.sqlite").execute("SELECT code,incoming,outgoing FROM hubs")}
            if actual != previous_hubs_sqlite:
                raise RuntimeError("Le graphe GraphX diffère des degrés conservés en SQLite.")
    finally:
        spark.stop()
    quality.update(graph=graph_quality, graph_engine="Apache Spark GraphX")
    atomic_json(metadata_path, quality)
    print(json.dumps(graph_quality, ensure_ascii=False))
    return graph_quality


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("compile", "backfill-current"))
    parser.add_argument("--output", type=Path, default=DEFAULT_JAR)
    args = parser.parse_args()
    if args.command == "compile":
        print(compile_jar(args.output))
    else:
        backfill_current()


if __name__ == "__main__":
    main()
