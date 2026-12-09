"""Tests Spark isolés : entrées CSV/JSON et reprise d'une fenêtre avec watermark."""
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    with tempfile.TemporaryDirectory(prefix="flight-spark-tests-") as location:
        os.environ["FLIGHT_DATA"] = location
        os.environ.pop("FLIGHT_STREAM_ROOT", None)
        os.environ.pop("FLIGHT_LIVE_SERVING", None)
        os.environ["FLIGHT_SPARK_MASTER"] = "local[2]"
        from flight.batch import read_flights
        from flight.common import DATA, STREAM_ROOT, atomic_json, spark_session
        from flight.stream import CHECKPOINT, INBOX, start_query

        spark = spark_session("Flight Analytics tests")
        try:
            invalid = DATA / "missing.csv"
            invalid.write_text("FlightDate,Origin\n2025-01-01,JFK\n", encoding="utf-8")
            try:
                read_flights(spark, [invalid])
            except ValueError as error:
                assert "colonne obligatoire" in str(error)
            else:
                raise AssertionError("Colonnes invalides acceptées")
            print("OK CSV : colonne obligatoire absente", flush=True)

            sample = DATA / "flights.json"
            valid = {"FlightDate": "2025-01-01", "Reporting_Airline": "aa", "Origin": "jfk", "Dest": "lax", "ArrDelay": "malformé"}
            atomic_json(sample, [valid, valid, dict(valid, ArrDelay="15")])
            frame = read_flights(spark, [sample])
            assert frame.count() == 3 and frame.dropDuplicates().count() == 2
            assert frame.where("arr_delay IS NULL AND carrier = 'AA' AND origin = 'JFK'").count() == 2
            assert frame.where("arr_delay = 15").count() == 1
            print("OK JSON : typage, normalisation, valeurs invalides et doublons", flush=True)

            INBOX.mkdir(parents=True, exist_ok=True)
            legacy_checkpoint = STREAM_ROOT / "checkpoint"
            legacy_checkpoint.mkdir(parents=True, exist_ok=True)
            (legacy_checkpoint / "migration-sentinel").write_text("preserved", encoding="utf-8")
            def event(minute, code, latitude=38):
                return {"event_time": f"2025-01-01T12:{minute:02}:00+00:00", "source": "test",
                    "zone": "test", "icao24": code, "callsign": "TEST", "latitude": latitude,
                    "longitude": -8, "altitude": 1000, "velocity": 180, "heading": 90,
                    "on_ground": False, "origin_country": "Morocco"}
            atomic_json(INBOX / "first.json", [event(1, "123abc"), event(2, "123abc"), event(2, "123dde", 91),
                                                     event(45, "ffaa01")])
            stream_db = DATA / "serving/stream.sqlite"
            stream_db.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(stream_db)) as db, db:
                db.execute("""CREATE TABLE windows(
                    source TEXT, zone TEXT, start TEXT, end TEXT, events INTEGER, invalid INTEGER,
                    aircraft INTEGER, latest TEXT, processed_at TEXT, PRIMARY KEY(source,zone,start))""")
                db.execute("INSERT INTO windows VALUES (?,?,?,?,?,?,?,?,?)",
                           ("legacy", "old", "2024-01-01T00:00:00Z", "2024-01-01T00:05:00Z",
                            7, 0, 1, "2024-01-01T00:01:00Z", "2024-01-01T00:01:00Z"))
            start_query(spark, continuous=False).awaitTermination()
            assert (CHECKPOINT / "metadata").is_file()
            assert (legacy_checkpoint / "migration-sentinel").read_text(encoding="utf-8") == "preserved"
            atomic_json(INBOX / "second.json", [event(3, "123ffe"), event(46, "ffaa02")])
            start_query(spark, continuous=False).awaitTermination()
            with closing(sqlite3.connect(DATA / "serving/stream.sqlite")) as db:
                results = db.execute("SELECT events,invalid,aircraft,aircraft_ids,airborne,ground,"
                                     "mean_altitude,mean_speed,countries,positions FROM windows "
                                     "WHERE zone='test' ORDER BY start").fetchall()
                legacy = db.execute("SELECT events,aircraft,positions FROM windows WHERE zone='old'").fetchone()
            assert [row[:3] for row in results] == [(3, 1, 1), (2, 0, 2)], results
            assert legacy == (7, 1, None), legacy
            first, second = results
            assert set(json.loads(first[3])) == {"123abc"}
            assert first[4:8] == (2, 0, 1000.0, 180.0)
            assert json.loads(first[8]) == ["Morocco"]
            assert len(json.loads(first[9])) == 2
            assert set(json.loads(second[3])) == {"ffaa01", "ffaa02"}
            print("OK streaming : checkpoint, watermark, événements distincts et invalides", flush=True)
        finally:
            spark.stop()


if __name__ == "__main__":
    main()
