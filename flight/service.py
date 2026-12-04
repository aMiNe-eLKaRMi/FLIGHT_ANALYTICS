"""Services de démonstration, avec arrêt coopératif depuis PowerShell."""
import argparse
import logging
import math
import threading
import time
from pathlib import Path

from .common import DATA, atomic_json, now, spark_session

LOG = logging.getLogger(__name__)
LIVE_STATE = DATA / "serving/live.json"


def serve(flag, port):
    import uvicorn

    server = uvicorn.Server(uvicorn.Config("flight.api:app", host="127.0.0.1", port=port))
    def watch():
        while not flag.exists():
            time.sleep(0.5)
        server.should_exit = True
    threading.Thread(target=watch, daemon=True).start()
    server.run()


def monitor(flag, interval, bbox):
    import requests

    from .collect import OpenSky, OpenSkyRateLimit
    from .stream import publish_archives, start_query

    state = {"collector": "initialisation", "stream": "initialisation", "interval": interval, "bbox": bbox}
    def update(**changes):
        if not flag.exists() or changes.get("stream") == "arrêté":
            state.update(changes, heartbeat_at=now())
            atomic_json(LIVE_STATE, state)

    update()
    spark = spark_session("Flight Analytics Live")
    query = None
    try:
        publish_archives()
        query = start_query(spark, continuous=True)
        client = None
        attempt_at = 0
        while not flag.exists():
            if not query.isActive:
                query.awaitTermination()
                raise RuntimeError("Le flux Spark s’est arrêté.")
            if time.monotonic() >= attempt_at:
                retry = interval
                try:
                    client = client or OpenSky()
                    archive = client.capture(bbox, max_wait=0)
                    publish_archives(only=archive, live=True)
                    update(collector="actif", error=None, last_capture_at=now())
                except OpenSkyRateLimit as error:
                    retry = max(interval, error.delay)
                    update(collector="quota", error=str(error))
                except (RuntimeError, requests.RequestException, ValueError, OSError, KeyError) as error:
                    LOG.warning("Collecte en attente de reprise : %s", type(error).__name__)
                    update(collector="reprise prévue", error=type(error).__name__)
                attempt_at = time.monotonic() + retry
            current = query.lastProgress or {}
            update(stream="actif", batch_id=current.get("batchId"), processed_rows=current.get("numInputRows"))
            time.sleep(5)
    except Exception:
        if query and query.isActive:
            query.stop()
        update(collector="arrêté", stream="erreur")
        raise
    finally:
        if query and query.isActive:
            query.stop()
        spark.stop()
        if flag.exists():
            update(collector="arrêté", stream="arrêté")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("api", "live"))
    parser.add_argument("--stop-file", required=True, type=Path)
    parser.add_argument("--port", type=int, default=18427)
    parser.add_argument("--interval", type=int, default=120)
    parser.add_argument("--bbox", type=float, nargs=4, default=(30, -10, 36, -4))
    args = parser.parse_args()
    south, west, north, east = args.bbox
    if args.interval < 60 or not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        parser.error("Intervalle minimum de 60 s et boîte sud ouest nord est valides requis.")
    area = (north - south) * (east - west)
    cost = 1 if area <= 25 else 2 if area <= 100 else 3 if area <= 400 else 4
    if args.mode == "live" and args.interval < math.ceil(86400 * cost / 3500):
        parser.error("Intervalle trop court pour cette zone et le budget de crédits quotidien.")
    if args.mode == "api":
        serve(args.stop_file, args.port)
    else:
        monitor(args.stop_file, args.interval, args.bbox)


if __name__ == "__main__":
    main()
