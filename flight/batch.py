import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from pyspark.sql import functions as F

from .common import DATA, atomic_json, now, spark_session

FIELDS = {
    "flight_date": (("FlightDate", "flight_date"), "date"),
    "carrier": (("Reporting_Airline", "OP_UNIQUE_CARRIER", "OP_CARRIER", "UniqueCarrier", "op_carrier", "carrier"), "code"),
    "origin": (("Origin",), "code"),
    "destination": (("Dest", "destination"), "code"),
    "flight_number": (("Flight_Number_Reporting_Airline", "OP_CARRIER_FL_NUM", "FlightNum", "flight_num", "flight_number"), "string"),
    "scheduled_dep": (("CRSDepTime", "crs_dep_time", "scheduled_dep"), "int"),
    "distance": (("Distance",), "double"),
    "dep_delay": (("DepDelay", "dep_delay"), "double"),
    "arr_delay": (("ArrDelay", "arr_delay"), "double"),
    "cancelled": (("Cancelled",), "flag"),
    "diverted": (("Diverted",), "flag"),
}
REQUIRED = {"flight_date", "carrier", "origin", "destination"}


def read_flights(spark, paths):
    batches = []
    for path in paths:
        frame = (spark.read.option("header", True).csv(path.as_posix()) if path.suffix.lower() == ".csv"
                 else spark.read.option("multiLine", path.suffix.lower() == ".json").json(path.as_posix()))
        columns = {column.lower(): column for column in frame.columns}
        values = []
        for field, (aliases, kind) in FIELDS.items():
            column = next((columns[name.lower()] for name in aliases if name.lower() in columns), None)
            if column is None and field in REQUIRED:
                raise ValueError(f"{path.name} : colonne obligatoire absente ({field}).")
            if column is None:
                value = F.lit(None).cast({"code": "string", "flag": "int"}.get(kind, kind))
            else:
                raw = F.trim(F.col(column).cast("string"))
                if kind == "code":
                    value = F.upper(raw)
                elif kind == "flag":
                    flag = raw.try_cast("double")
                    value = F.when(flag.isin(0, 1), flag.cast("int"))
                else:
                    value = F.when(raw != "", raw).try_cast(kind)
                    if kind == "double":
                        value = F.when(F.abs(value) < float("inf"), value)
            values.append(value.alias(field))
        batches.append(frame.select(*values))
    result = batches[0]
    for batch in batches[1:]:
        result = result.unionByName(batch)
    return result


def read_airports(spark):
    path = DATA / "raw/airports.csv"
    reference = spark.read.option("header", True).csv(path.as_posix())
    # BTS January 2025 uses PBI, which the current OurAirports row lists as a former code.
    alias = reference.where(
        (F.col("ident") == "KPBI") & (F.col("iata_code") == "DJT")
        & F.array_contains(F.split(F.coalesce(F.col("keywords"), F.lit("")), r"\s*,\s*"), "PBI")
    ).withColumn("iata_code", F.lit("PBI"))
    return (
        reference.unionByName(alias)
        .select(
            F.upper(F.trim("iata_code")).alias("code"), "ident", "name", "municipality",
            "iso_country", "type", F.col("latitude_deg").try_cast("double").alias("latitude"),
            F.col("longitude_deg").try_cast("double").alias("longitude"),
        )
        .where("code rlike '^[A-Z0-9]{3}$' AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180")
        .groupBy("code").agg(F.min(F.struct(
            F.when(F.col("type") == "large_airport", 0)
            .when(F.col("type") == "medium_airport", 1).otherwise(2).alias("rank"),
            "ident", "name", "municipality", "iso_country", "type", "latitude", "longitude"
        )).alias("airport")).select("code", "airport.*").drop("rank")
    )


def eligible_delays(frame):
    return frame.withColumn("arr_delay", F.when(
        (F.coalesce("cancelled", F.lit(0)) != 1) & (F.coalesce("diverted", F.lit(0)) != 1),
        F.col("arr_delay")
    ))


def write_delay_histogram(connection, frame):
    histogram = frame.where("arr_delay IS NOT NULL").groupBy(
        F.col("flight_date").cast("string").alias("day"), "carrier", "origin", "destination", "arr_delay"
    ).count()
    connection.execute("""
        CREATE TABLE delay_frequency(day TEXT, carrier TEXT, origin TEXT, destination TEXT,
                                     minutes REAL, frequency INTEGER)
    """)
    connection.executemany("INSERT INTO delay_frequency VALUES (?,?,?,?,?,?)", histogram.toLocalIterator())
    connection.execute("CREATE INDEX delay_frequency_day ON delay_frequency(day)")


def build(spark, paths, source):
    store = DATA / "warehouse"
    store.mkdir(parents=True, exist_ok=True)
    run = uuid4().hex
    raw = read_flights(spark, paths).persist()
    total = raw.count()
    valid = raw.where("""
        flight_date IS NOT NULL AND carrier rlike '^[A-Z0-9]{2,8}$'
        AND origin rlike '^[A-Z0-9]{3}$' AND destination rlike '^[A-Z0-9]{3}$'
    """)
    valid_count = valid.count()
    flights = valid.dropDuplicates().withColumn("source", F.lit(source)).persist()
    accepted = flights.count()
    if not accepted:
        raise ValueError("Aucun vol valide.")
    raw.unpersist()
    airports = read_airports(spark).persist()
    enriched = flights
    for side in ("origin", "destination"):
        reference = airports.select(F.col("code").alias(side), *(
            F.col(column).alias(f"{side}_{column}")
            for column in ("name", "iso_country", "latitude", "longitude")
        ))
        enriched = enriched.join(F.broadcast(reference), side, "left")
    # Some faithful BTS repacks omit the published Distance column. In that case,
    # derive great-circle miles from the joined airport coordinates and record
    # the number of derived values in the quality manifest.
    distance_missing = flights.where(F.col("distance").isNull()).count()
    lat1, lat2 = F.radians(F.col("origin_latitude")), F.radians(F.col("destination_latitude"))
    lon1, lon2 = F.radians(F.col("origin_longitude")), F.radians(F.col("destination_longitude"))
    haversine = (
        F.pow(F.sin((lat2 - lat1) / 2), 2)
        + F.cos(lat1) * F.cos(lat2) * F.pow(F.sin((lon2 - lon1) / 2), 2)
    )
    derived_distance = 2 * F.lit(3958.7613) * F.asin(F.sqrt(F.least(F.lit(1.0), F.greatest(F.lit(0.0), haversine))))
    enriched = enriched.withColumn("distance", F.coalesce("distance", derived_distance))
    enriched = enriched.withColumn("year", F.year("flight_date")).persist()
    enriched.write.partitionBy("year").parquet((store / run / "flights").as_posix())
    airports.write.parquet((store / run / "airports").as_posix())
    eligible = eligible_delays(enriched)
    eligible.createOrReplaceTempView("flights_history")
    daily = spark.sql(DATA_SQL)
    daily.write.parquet((store / run / "daily").as_posix())

    # Exemple RDD exigé par le cours : mapper le code et sommer les occurrences.
    rdd_top = dict(flights.select("carrier").rdd.map(lambda row: (row[0], 1))
                   .reduceByKey(lambda left, right: left + right)
                   .takeOrdered(5, key=lambda item: (-item[1], item[0])))
    stats = enriched.agg(
        F.min("flight_date").cast("string").alias("from"),
        F.max("flight_date").cast("string").alias("to"),
        *(F.count(F.when(F.col(name).isNull(), 1)).alias(name) for name in (
            "arr_delay", "dep_delay", "distance", "cancelled", "diverted",
            "scheduled_dep", "origin_name", "destination_name",
        ))
    ).first().asDict()
    quality = {
        "source": source, "computed_at": now(), "schema_version": 1, "run": run,
        "files": [path.name for path in paths], "from": stats.pop("from"), "to": stats.pop("to"),
        "raw": total, "accepted": accepted, "rejected": total - valid_count,
        "duplicates": valid_count - accepted, "missing": stats, "rdd_top": rdd_top,
        "distance_derived_from_airports": distance_missing,
    }
    provenance_path = DATA / "raw/bts/source_provenance.json"
    if provenance_path.is_file():
        quality["provenance"] = json.loads(provenance_path.read_text(encoding="utf-8"))
    edges = spark.sql("""
        SELECT origin AS src, destination AS dst, COUNT(*) AS weight
        FROM flights_history WHERE origin <> destination GROUP BY origin, destination
    """).persist()
    graph_input = store / run / "graphx-input"
    edges.write.mode("overwrite").parquet(graph_input.as_posix())
    vertices = edges.select(F.col("src").alias("code")).union(edges.select(F.col("dst").alias("code"))).distinct()

    serve = DATA / "serving"
    serve.mkdir(parents=True, exist_ok=True)
    database = serve / f"{run}.sqlite"
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.executescript("""
            CREATE TABLE daily(day TEXT, carrier TEXT, origin TEXT, destination TEXT, flights INTEGER,
                cancelled INTEGER, known_cancelled INTEGER, diverted INTEGER, known_delay INTEGER,
                delayed INTEGER, delay_sum REAL, early INTEGER, under15 INTEGER, under30 INTEGER,
                under60 INTEGER, over60 INTEGER);
            CREATE TABLE airports(code TEXT PRIMARY KEY, ident TEXT, name TEXT, municipality TEXT,
                iso_country TEXT, type TEXT, latitude REAL, longitude REAL);
            CREATE TABLE quality(payload TEXT);
            CREATE TABLE hubs(code TEXT PRIMARY KEY, incoming INTEGER, outgoing INTEGER);
        """)
        cached_daily = spark.read.parquet((store / run / "daily").as_posix())
        connection.executemany("INSERT INTO daily VALUES (" + ",".join("?" * 16) + ")", cached_daily.toLocalIterator())
        active = airports.join(vertices.withColumnRenamed("id", "code"), "code", "left_semi")
        connection.executemany("INSERT INTO airports VALUES (?,?,?,?,?,?,?,?)", active.toLocalIterator())
        connection.execute("INSERT INTO quality VALUES (?)", (json.dumps(quality),))
        write_delay_histogram(connection, eligible)
        connection.executescript("""
            CREATE INDEX daily_day ON daily(day);
            CREATE INDEX daily_carrier_day ON daily(carrier,day);
            CREATE INDEX daily_origin ON daily(origin);
            CREATE INDEX daily_destination ON daily(destination);
        """)
    quality["_graphx_input"] = graph_input.as_posix()
    quality["_database"] = database.as_posix()
    print(json.dumps(quality, ensure_ascii=False))
    return quality


DATA_SQL = Path(__file__).with_name("analytics.sql").read_text(encoding="utf-8-sig")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--source", choices=["BTS", "Simulation"], default="BTS")
    args = parser.parse_args()
    paths = sorted({path.resolve() for path in (args.files or list((DATA / "raw/bts").glob("*.csv")))})
    if not paths:
        parser.error("Aucun fichier de vols. Utiliser flight.collect bts ou fournir un échantillon.")
    if any(path.suffix.lower() not in {".csv", ".json", ".jsonl"} or not path.is_file() for path in paths):
        parser.error("Entrées attendues : fichiers existants CSV, JSON ou JSONL.")
    spark = spark_session("Flight Analytics Batch")
    try:
        quality = build(spark, paths, args.source)
    finally:
        spark.stop()
    from .graphx import publish_outputs, run_job
    graph_input = Path(quality.pop("_graphx_input"))
    database = Path(quality.pop("_database"))
    run = quality["run"]
    graph_output = DATA / "warehouse" / run / "graphx"
    run_job(graph_input, graph_output)
    spark = spark_session("Flight Analytics GraphX publication")
    try:
        graph_quality = publish_outputs(spark, graph_output, database, quality, graph_input)
    finally:
        spark.stop()
    quality.update(graph=graph_quality, graph_engine="Apache Spark GraphX")
    atomic_json(DATA / "serving" / "current.json", quality)
    print(json.dumps({"run": run, "graph": graph_quality}, ensure_ascii=False))


if __name__ == "__main__":
    main()
