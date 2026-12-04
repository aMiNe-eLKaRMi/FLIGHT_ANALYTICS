import argparse
import sqlite3
from contextlib import closing

from pyspark.sql import functions as F

from .common import LIVE_SERVING, STREAM_ROOT, atomic_json, now, spark_session
from .observations import SCHEMA, publish_archives

INBOX = STREAM_ROOT / "inbox"
SERVING = LIVE_SERVING


def simulate():
    import random

    randomizer = random.Random(2025)
    for minute in range(0, 20, 2):
        events = [{
            "source": "Simulation", "event_time": f"2025-01-01T12:{minute:02}:00+00:00",
            "icao24": f"{number:06x}", "zone": "Atlantique nord (simulation)",
            "latitude": 38 + randomizer.random() * 8 if number else 100,
            "longitude": -37 + randomizer.random() * 6,
        } for number in range(8 + minute)]
        path = INBOX / f"simulation-{minute:02}.json"
        if not path.exists():
            atomic_json(path, events)


def save_windows(batch, batch_id):
    SERVING.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(SERVING / "stream.sqlite")) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS windows(
                source TEXT, zone TEXT, start TEXT, end TEXT, events INTEGER, invalid INTEGER,
                aircraft INTEGER, latest TEXT, processed_at TEXT, PRIMARY KEY(source,zone,start))
        """)
        rows = batch.select(
            "source", "zone", F.date_format("window.start", "yyyy-MM-dd'T'HH:mm:ss'Z'"),
            F.date_format("window.end", "yyyy-MM-dd'T'HH:mm:ss'Z'"),
            "events", "invalid", F.size("ids"),
            F.date_format("latest", "yyyy-MM-dd'T'HH:mm:ss'Z'"), F.lit(now()),
        )
        db.executemany("INSERT OR REPLACE INTO windows VALUES (?,?,?,?,?,?,?,?,?)", rows.toLocalIterator())


def start_query(spark, continuous):
    INBOX.mkdir(parents=True, exist_ok=True)
    events = spark.readStream.schema(SCHEMA).option("multiLine", True).json(INBOX.as_posix())
    valid = F.coalesce(
        F.col("icao24").rlike("^[0-9a-fA-F]{6}$") & F.col("latitude").between(-90, 90)
        & F.col("longitude").between(-180, 180), F.lit(False)
    )
    summary = (
        events.withColumn("timestamp", F.try_to_timestamp("event_time"))
        .where("timestamp IS NOT NULL")
        .withWatermark("timestamp", "30 minutes")
        .groupBy(F.window("timestamp", "5 minutes"), "source", "zone")
        .agg(F.count("*").alias("events"), F.sum((~valid).cast("int")).alias("invalid"),
             F.collect_set(F.when(valid, F.lower("icao24"))).alias("ids"),
             F.max("timestamp").alias("latest"))
    )
    writer = (summary.writeStream.outputMode("update").foreachBatch(save_windows)
              .option("checkpointLocation", (STREAM_ROOT / "checkpoint").as_posix()))
    return (writer.trigger(processingTime="20 seconds") if continuous
            else writer.trigger(availableNow=True)).start()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--publish-only", action="store_true")
    args = parser.parse_args()
    publish_archives()
    if args.simulate:
        simulate()
    if args.publish_only:
        return
    spark = spark_session("Flight Analytics Streaming")
    try:
        start_query(spark, args.continuous).awaitTermination()
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
