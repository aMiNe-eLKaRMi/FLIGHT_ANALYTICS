import csv
import io
import json
import os
import re
import shutil
import sqlite3
from contextlib import asynccontextmanager, closing
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .common import DATA, LIVE_SERVING, ROOT
from .features import inputs, legacy_score
from .features import probability as portable_probability


@asynccontextmanager
async def lifespan(app):
    if SNAPSHOT_CACHE:
        metadata = read_json(SERVING / "current.json")
        run = metadata.get("run", "") if metadata else ""
        if isinstance(run, str) and re.fullmatch(r"[0-9a-f]{32}", run):
            source = SERVING / f"{run}.sqlite"
            if source.is_file():
                await run_in_threadpool(local_snapshot, source)
    yield


app = FastAPI(title="Flight Analytics", version="1.0", lifespan=lifespan)
P = "/api/v1"
SERVING = DATA / "serving"
SNAPSHOT_CACHE = os.environ.get("FLIGHT_SQLITE_CACHE")
SNAPSHOT_LOCK = Lock()
TOTALS = """
    COALESCE(SUM(flights),0) AS flights, COALESCE(SUM(cancelled),0) AS cancelled,
    COALESCE(SUM(diverted),0) AS diverted, COALESCE(SUM(delayed),0) AS delayed,
    COALESCE(SUM(known_delay),0) AS known_delay,
    ROUND(100.0 * SUM(delayed) / NULLIF(SUM(known_delay),0),2) AS delay_rate,
    ROUND(SUM(delay_sum) / NULLIF(SUM(known_delay),0),2) AS mean_delay,
    ROUND(100.0 * SUM(cancelled) / NULLIF(SUM(known_cancelled),0),2) AS cancellation_rate
"""


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def quality_data():
    result = read_json(SERVING / "current.json")
    if result is None:
        raise HTTPException(503, "Historique indisponible. Exécutez le pipeline Spark batch.")
    run = result.get("run", "")
    if not isinstance(run, str) or not re.fullmatch(r"[0-9a-f]{32}", run) or not (SERVING / f"{run}.sqlite").is_file():
        raise HTTPException(503, "Snapshot historique incomplet. Republiez le pipeline Spark.")
    return result


def query(sql, args=(), filename=None):
    if filename is None:
        filename = SERVING / (quality_data()["run"] + ".sqlite")
    if re.fullmatch(r"[0-9a-f]{32}\.sqlite", filename.name):
        return snapshot_query(sql, tuple(args), filename)
    return execute_query(sql, args, filename)


@lru_cache(maxsize=256)
def snapshot_query(sql, args, filename):
    return execute_query(sql, args, local_snapshot(filename), immutable=True)


def local_snapshot(filename):
    if not SNAPSHOT_CACHE:
        return filename
    target = Path(SNAPSHOT_CACHE) / filename.name
    if target.is_file():
        return target
    with SNAPSHOT_LOCK:
        if target.is_file():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(f".{uuid4().hex}.tmp")
        try:
            shutil.copyfile(filename, temporary)
            temporary.replace(target)
        except OSError as error:
            raise HTTPException(503, "Instantané local temporairement indisponible.") from error
        finally:
            temporary.unlink(missing_ok=True)
    return target


def execute_query(sql, args, filename, immutable=False):
    try:
        uri = filename.as_uri() + "?mode=ro" + ("&immutable=1" if immutable else "")
        with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
            db.execute("PRAGMA temp_store=MEMORY")
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(sql, args)]
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorcode", None) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_CANTOPEN):
            raise HTTPException(503, "Stockage temporairement indisponible. Réessayez.") from error
        raise


AirportCode = Annotated[str | None, Query(pattern=r"^[A-Za-z0-9]{3}$")]
AirlineCode = Annotated[str | None, Query(pattern=r"^[A-Za-z0-9]{2,8}$")]
Country = Annotated[str | None, Query(pattern=r"^[A-Za-z]{2}$")]


def filters(
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
    airport: AirportCode = None,
    airline: AirlineCode = None,
    country: Country = None,
):
    if start and end and start > end:
        raise HTTPException(422, "La date de début doit précéder la date de fin.")
    conditions, args = [], []
    for value, condition in (
        (start, "day >= ?"), (end, "day <= ?"), (airline, "carrier = ?"),
        (airport, "(origin = ? OR destination = ?)"),
        (country, "origin IN (SELECT code FROM airports WHERE iso_country = ?)"),
    ):
        if value:
            conditions.append(condition)
            args.extend([str(value).upper()] * condition.count("?"))
    return (" WHERE " + " AND ".join(conditions) if conditions else "", args)


Filter = Annotated[tuple, Depends(filters)]


class Page:
    def __init__(self, page: int = Query(1, ge=1, le=10000), limit: int = Query(25, ge=1, le=200)):
        self.page = page
        self.limit = limit

    def fetch(self, sql, args=(), filename=None):
        rows = query(sql + " LIMIT ? OFFSET ?", (*args, self.limit + 1, (self.page - 1) * self.limit), filename)
        return {"items": rows[:self.limit], "page": self.page, "limit": self.limit, "has_more": len(rows) > self.limit}


Paging = Annotated[Page, Depends()]


@app.get(P + "/quality")
def quality():
    return quality_data()


@app.get(P + "/overview")
def overview(selected: Filter):
    where, args = selected
    metadata = quality_data()
    db = SERVING / (metadata["run"] + ".sqlite")
    totals = query(f"""
        SELECT {TOTALS}, COUNT(DISTINCT carrier) AS carriers, MIN(day) AS first_day,
        MAX(day) AS last_day,
        (SELECT COUNT(*) FROM (SELECT origin FROM daily{where} UNION SELECT destination FROM daily{where})) AS airports
        FROM daily{where}
    """, (*args, *args, *args), db)[0]
    return {**totals, "source": metadata["source"], "computed_at": metadata["computed_at"]}


@app.get(P + "/airports")
def airports(paging: Paging, search: str = Query("", max_length=80)):
    term = f"%{search.strip()}%"
    return paging.fetch("""
        SELECT * FROM airports WHERE code LIKE ? OR ident LIKE ? OR name LIKE ? OR municipality LIKE ?
        ORDER BY code
    """, (term,) * 4)


@app.get(P + "/airports/{ident}/traffic")
def airport_traffic(ident: str, selected: Filter, paging: Paging):
    where, args = selected
    code = ident.upper()
    db = SERVING / (quality_data()["run"] + ".sqlite")
    matches = query("SELECT code FROM airports WHERE code = ? OR ident = ? ORDER BY code = ? DESC LIMIT 1",
                    (code, code, code), db)
    if matches:
        code = matches[0]["code"]
    elif len(code) != 3 or not code.isascii() or not code.isalnum():
        raise HTTPException(404, "Aéroport inconnu.")
    condition = (" AND " if where else " WHERE ") + "(origin = ? OR destination = ?)"
    return paging.fetch(f"""
        SELECT day, SUM(CASE WHEN origin = ? THEN flights ELSE 0 END) AS departures,
                    SUM(CASE WHEN destination = ? THEN flights ELSE 0 END) AS arrivals
        FROM daily{where}{condition} GROUP BY day ORDER BY day DESC
    """, (code, code, *args, code, code), db)


@app.get(P + "/traffic")
def traffic(selected: Filter, paging: Paging, by: str = Query("day", pattern="^(day|month|origin|destination|country|carrier)$")):
    where, args = selected
    grouping = {
        "month": "substr(day,1,7)",
        "country": "COALESCE((SELECT iso_country FROM airports WHERE code = daily.origin),'Inconnu')",
    }.get(by, by)
    order = "period DESC" if by in {"day", "month"} else "flights DESC, period"
    return paging.fetch(f"SELECT {grouping} AS period, {TOTALS} FROM daily{where} GROUP BY period ORDER BY {order}", args)


@app.get(P + "/airlines/performance")
def airlines(selected: Filter, paging: Paging, include_median: bool = True):
    where, args = selected
    if not include_median:
        return paging.fetch(f"SELECT carrier, {TOTALS} FROM daily{where} GROUP BY carrier ORDER BY flights DESC, carrier", args)
    return paging.fetch(f"""
        WITH frequency AS (
            SELECT carrier, minutes, SUM(frequency) AS count
            FROM delay_frequency{where} GROUP BY carrier, minutes
        ), ranked AS (
            SELECT carrier, minutes, count,
                SUM(count) OVER (PARTITION BY carrier ORDER BY minutes ROWS UNBOUNDED PRECEDING) AS cumulative,
                SUM(count) OVER (PARTITION BY carrier) AS total
            FROM frequency
        ), medians AS (
            SELECT carrier, (
                MIN(CASE WHEN cumulative >= (total + 1) / 2 THEN minutes END) +
                MIN(CASE WHEN cumulative >= (total + 2) / 2 THEN minutes END)
            ) / 2.0 AS median_delay
            FROM ranked GROUP BY carrier
        ), totals AS (
            SELECT carrier, {TOTALS} FROM daily{where} GROUP BY carrier
        )
        SELECT totals.*, medians.median_delay FROM totals LEFT JOIN medians USING(carrier)
        ORDER BY flights DESC, carrier
    """, (*args, *args))


@app.get(P + "/delays")
def delays(selected: Filter, paging: Paging):
    where, args = selected
    trend = paging.fetch(f"SELECT day, {TOTALS} FROM daily{where} GROUP BY day ORDER BY day DESC", args)
    trend["distribution"] = query(f"""
        SELECT COALESCE(SUM(early),0) AS early, COALESCE(SUM(under15),0) AS under15,
               COALESCE(SUM(under30),0) AS under30, COALESCE(SUM(under60),0) AS under60,
               COALESCE(SUM(over60),0) AS over60 FROM daily{where}
    """, args)[0]
    return trend


@app.get(P + "/routes")
def routes(selected: Filter, paging: Paging):
    where, args = selected
    return paging.fetch(f"""
        WITH routes AS (SELECT origin, destination, SUM(flights) AS weight FROM daily{where}
                        GROUP BY origin,destination)
        SELECT origin, destination, weight, a.latitude AS origin_lat, a.longitude AS origin_lon,
               b.latitude AS destination_lat, b.longitude AS destination_lon
        FROM routes LEFT JOIN airports a ON a.code = origin LEFT JOIN airports b ON b.code = destination
        ORDER BY weight DESC, origin, destination
    """, args)


@app.get(P + "/network")
def network(paging: Paging):
    return paging.fetch("""
        SELECT h.code, name, incoming, outgoing, incoming + outgoing AS degree
        FROM hubs h LEFT JOIN airports a ON h.code = a.code ORDER BY degree DESC, h.code
    """)


def model_data():
    quality = quality_data()
    data = read_json(SERVING / f"model-{quality['run']}.json")
    if data is None:
        raise HTTPException(503, "Modèle indisponible pour cet import. Exécutez flight.model.")
    return data


@app.get(P + "/model")
def model():
    return {key: value for key, value in model_data().items() if key not in {"coefficients", "intercept", "run", "histories", "engine"}}


class Prediction(BaseModel):
    flight_date: date
    carrier: str = Field(pattern=r"^[A-Z0-9]{2,8}$")
    origin: str = Field(pattern=r"^[A-Z0-9]{3}$")
    destination: str = Field(pattern=r"^[A-Z0-9]{3}$")
    scheduled_dep: int = Field(ge=0, le=2359)
    distance: float = Field(gt=0, le=20000, allow_inf_nan=False)


@app.post(P + "/predictions/delay")
def predict(item: Prediction):
    data = model_data()
    if item.scheduled_dep % 100 >= 60 or item.origin == item.destination:
        raise HTTPException(422, "Vérifiez l’heure locale prévue et les deux aéroports.")
    if not data["distance_min"] <= item.distance <= data["distance_max"]:
        raise HTTPException(422, "Distance hors du domaine d’apprentissage.")
    if any(getattr(item, name) not in values for name, values in data["levels"].items()):
        raise HTTPException(422, "Choisissez les codes proposés par le modèle.")
    values = (item.flight_date, item.scheduled_dep, item.distance, item.carrier, item.origin, item.destination)
    probability = (portable_probability(data["engine"], inputs(*values, data["histories"]))
                   if data.get("format") == 2 else legacy_score(data, *values))
    threshold = data.get("threshold", .5)
    return {"probability": probability, "predicted_class": int(probability >= threshold), "threshold": threshold,
            "model_version": data["version"], "source": data["source"],
            "warning": "Estimation expérimentale, limitée au périmètre des données d’apprentissage."}


def live_store():
    return SERVING if LIVE_SERVING == DATA / "serving" else LIVE_SERVING


def live_services(store):
    state = {}
    for component in ("collector", "stream"):
        payload = read_json(store / f"{component}.json")
        if payload:
            state.update({key: value for key, value in payload.items() if key != "heartbeat_at"})
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(payload["heartbeat_at"])).total_seconds()
            if age > 45 and payload.get(component) != "arrêté":
                state[component] = "état périmé"
    return state or None


@app.get(P + "/health", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get(P + "/stream/status")
def stream_status(paging: Paging, zone: str | None = Query(None, max_length=100)):
    store = live_store()
    path = store / "stream.sqlite"
    db_ready = path.is_file()
    where = " WHERE zone = ?" if zone else ""
    result = (paging.fetch(
        "SELECT * FROM windows" + where + " ORDER BY latest DESC, source, zone",
        (zone,) if zone else (), path,
    ) if db_ready else {"items": [], "has_more": False, "page": paging.page, "limit": paging.limit})
    newest = read_json(store / "positions.json")
    snapshots = {entry["zone"]: entry for file in (store / "positions").glob("*.json")
                 if (entry := read_json(file))}
    if newest:
        snapshots.setdefault(newest["zone"], newest)
    zones = {row["zone"] for row in query("SELECT DISTINCT zone FROM windows", filename=path)} if db_ready else set()
    live = read_json(store / "live.json") if store == SERVING else live_services(store)
    if live and live.get("heartbeat_at") and live["stream"] == "actif":
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(live["heartbeat_at"])).total_seconds()
        if age > max(90, 2 * live["interval"]):
            live = {**live, "collector": "état périmé", "stream": "état périmé"}
    return {**result, "snapshot": snapshots.get(zone) if zone else newest,
            "zones": sorted(zones | snapshots.keys()), "service": live}


@app.get(P + "/export")
def export(selected: Filter):
    where, args = selected
    rows = query(f"SELECT day, {TOTALS} FROM daily{where} GROUP BY day ORDER BY day", args)
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ["day", "flights"])
    writer.writeheader()
    writer.writerows(rows)
    return Response(stream.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="flight-analytics.csv"'})


WEB = ROOT / "web/dist"
if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="frontend-assets")


@app.get("/", include_in_schema=False)
def dashboard():
    index = WEB / "index.html"
    if index.exists():
        return FileResponse(index)
    return Response("Frontend à compiler. API interactive disponible à /docs.", media_type="text/plain")
