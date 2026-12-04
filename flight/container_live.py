"""Independent Docker collector and Spark worker with observable heartbeats."""
import argparse
import logging
import math
import os
import signal
import threading
import time
from datetime import datetime, timezone

import requests

from .collect import OpenSky, OpenSkyRateLimit
from .common import LIVE_SERVING, atomic_json, now, spark_session
from .observations import publish_archives

LOG = logging.getLogger(__name__)


def update(component, state):
    atomic_json(LIVE_SERVING / f"{component}.json", {**state, "heartbeat_at": now()})


def collector(stop):
    bbox = tuple(float(value) for value in os.environ.get("OPENSKY_BBOX", "30 -10 36 -4").split())
    south, west, north, east = bbox
    interval = int(os.environ.get("OPENSKY_INTERVAL", "120"))
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        raise ValueError("Boîte OpenSky invalide.")
    area = (north - south) * (east - west)
    cost = 1 if area <= 25 else 2 if area <= 100 else 3 if area <= 400 else 4
    if interval < max(60, math.ceil(86400 * cost / 3500)):
        raise ValueError("Intervalle trop court pour la zone et le quota OpenSky.")
    state = {"collector": "initialisation", "interval": interval, "bbox": bbox}
    client = None
    attempt_at = 0
    try:
        while not stop.is_set():
            if time.monotonic() >= attempt_at:
                retry = interval
                try:
                    client = client or OpenSky()
                    archive = client.capture(bbox, max_wait=0)
                    publish_archives(only=archive, live=True)
                    state.update(collector="actif", error=None, last_capture_at=now())
                except OpenSkyRateLimit as error:
                    retry = max(interval, error.delay)
                    state.update(collector="quota", error=str(error))
                except (RuntimeError, requests.RequestException, ValueError, OSError, KeyError) as error:
                    state.update(collector="reprise prévue", error=type(error).__name__)
                    LOG.warning("Collecte OpenSky en attente : %s", type(error).__name__)
                attempt_at = time.monotonic() + retry
            update("collector", state)
            stop.wait(5)
    finally:
        update("collector", {**state, "collector": "arrêté"})


def streaming(stop):
    from .stream import start_query

    update("stream", {"stream": "initialisation"})
    spark = spark_session("Flight Analytics Docker Streaming")
    query = None
    try:
        query = start_query(spark, continuous=True)
        while not stop.is_set():
            if not query.isActive:
                query.awaitTermination()
                raise RuntimeError("Flux Spark arrêté.")
            progress = query.lastProgress or {}
            update("stream", {"stream": "actif", "batch_id": progress.get("batchId"),
                              "processed_rows": progress.get("numInputRows")})
            stop.wait(5)
    finally:
        if query and query.isActive:
            query.stop()
        spark.stop()
        update("stream", {"stream": "arrêté" if stop.is_set() else "erreur"})


def check(component):
    import json

    try:
        payload = json.loads((LIVE_SERVING / f"{component}.json").read_text(encoding="utf-8"))
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(payload["heartbeat_at"])).total_seconds()
        return age < 45 and payload.get(component) in {"actif", "quota"}
    except (ValueError, OSError, KeyError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("collect", "stream", "check-stream", "check-collector"))
    args = parser.parse_args()
    if args.action.startswith("check-"):
        raise SystemExit(0 if check(args.action[6:]) else 1)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = threading.Event()

    def terminate(signum, frame):
        stop.set()

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    (collector if args.action == "collect" else streaming)(stop)


if __name__ == "__main__":
    main()
