"""Tests Spark isolés : entrées CSV/JSON et reprise d'une fenêtre avec watermark."""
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
        from flight.common import DATA, atomic_json, spark_session
        from flight.stream import INBOX, start_query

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
            def event(minute, code, latitude=38):
                return {"event_time": f"2025-01-01T12:{minute:02}:00+00:00", "source": "test",
                        "zone": "test", "icao24": code, "latitude": latitude, "longitude": -8}
            atomic_json(INBOX / "first.json", [event(1, "123abc"), event(2, "123abc"), event(2, "123dde", 91),
                                                     event(45, "ffaa01")])
            start_query(spark, continuous=False).awaitTermination()
            atomic_json(INBOX / "second.json", [event(3, "123ffe"), event(46, "ffaa02")])
            start_query(spark, continuous=False).awaitTermination()
            with closing(sqlite3.connect(DATA / "serving/stream.sqlite")) as db:
                results = db.execute("SELECT events,invalid,aircraft FROM windows ORDER BY start").fetchall()
            assert results == [(3, 1, 1), (2, 0, 2)], results
            print("OK streaming : checkpoint, watermark, événements distincts et invalides", flush=True)
        finally:
            spark.stop()


if __name__ == "__main__":
    main()
