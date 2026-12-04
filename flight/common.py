import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("FLIGHT_DATA", ROOT / "data")).resolve()
STREAM_ROOT = Path(os.environ.get("FLIGHT_STREAM_ROOT", DATA / "stream")).resolve()
LIVE_SERVING = Path(os.environ.get("FLIGHT_LIVE_SERVING", DATA / "serving")).resolve()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    try:
        for attempt in range(5):
            try:
                temporary.replace(path)
                return
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.05 * (attempt + 1))
    finally:
        temporary.unlink(missing_ok=True)


def spark_session(name, graph=False):
    import pyspark
    from pyspark.sql import SparkSession

    configured_home = os.environ.get("SPARK_HOME")
    launcher = "spark-submit.cmd" if os.name == "nt" else "spark-submit"
    if configured_home and not (Path(configured_home) / "bin" / launcher).is_file():
        os.environ["SPARK_HOME"] = str(Path(pyspark.__file__).parent)
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    builder = (
        SparkSession.builder.master(os.environ.get("FLIGHT_SPARK_MASTER", "local[4]"))
        .appName(name)
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.driver.memory", os.environ.get("FLIGHT_SPARK_MEMORY", "3g"))
    )
    if graph:
        jars = sorted(Path(os.environ.get("FLIGHT_JARS", DATA / "jars")).glob("graphframes-*-0.11.0.jar"))
        if len(jars) == 2:
            builder = builder.config("spark.jars", ",".join(jar.as_uri() for jar in jars))
        else:
            builder = (
                builder.config("spark.jars.packages", "io.graphframes:graphframes-spark4_2.13:0.11.0")
                .config("spark.jars.repositories", "https://repo.maven.apache.org/maven2")
            )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
