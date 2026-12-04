import json
import logging
from datetime import datetime, timezone

from .common import DATA, LIVE_SERVING, STREAM_ROOT, atomic_json

LOG = logging.getLogger(__name__)
INBOX = STREAM_ROOT / "inbox"
SERVING = LIVE_SERVING
SCHEMA = "event_time string, source string, zone string, icao24 string, callsign string, latitude double, longitude double, altitude double, velocity double, heading double, on_ground boolean"


def publish_archives(only=None, live=False):
    archives = DATA / "raw/opensky"
    paths = [only] if only else sorted(archives.glob("*.json"))
    for path in paths:
        target = INBOX / path.name
        if target.exists():
            continue
        try:
            archive = json.loads(path.read_text(encoding="utf-8-sig"))
            payload = archive["payload"]
            stamp = datetime.fromtimestamp(payload["time"], timezone.utc).isoformat()
            zone = ", ".join(f"{number:g}" for number in archive["bbox"])
        except (ValueError, TypeError, KeyError, OSError) as error:
            if only:
                raise
            LOG.warning("Archive ignorÃ©e %s (%s)", path.name, type(error).__name__)
            continue
        source = "OpenSky direct" if live else "OpenSky archive"
        events = []
        for row in payload.get("states") or []:
            state = row if isinstance(row, list) else []
            if len(state) < 11:
                state = [None] * 11
            events.append(dict(zip(
                ("event_time", "source", "zone", "icao24", "callsign", "longitude", "latitude",
                 "altitude", "on_ground", "velocity", "heading"),
                (stamp, source, zone, *state[:2], *state[5:11])
            )))
        zone_key = "_".join(str(number) for number in archive["bbox"])
        position_file = SERVING / "positions" / f"{zone_key}.json"
        current = json.loads(position_file.read_text(encoding="utf-8")) if position_file.exists() else {}
        if stamp >= current.get("observed_at", ""):
            positions = [event for event in events if valid_position(event)]
            snapshot = {"source": source, "zone": zone, "observed_at": stamp, "positions": positions[:1000]}
            atomic_json(position_file, snapshot)
            latest_path = SERVING / "positions.json"
            latest = json.loads(latest_path.read_text(encoding="utf-8")) if latest_path.is_file() else {}
            if stamp >= latest.get("observed_at", ""):
                atomic_json(latest_path, snapshot)
        atomic_json(target, events)


def valid_position(event):
    coordinates = event["latitude"], event["longitude"]
    return (bool(event["icao24"]) and all(isinstance(value, (float, int)) for value in coordinates)
            and -90 <= coordinates[0] <= 90 and -180 <= coordinates[1] <= 180)
