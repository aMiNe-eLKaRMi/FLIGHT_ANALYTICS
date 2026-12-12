import argparse
import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

import requests

from .common import DATA, ROOT, atomic_json, now

AIRPORTS = "https://ourairports.com/data/airports.csv"
BTS = "https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present"
TOKEN = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
STATES = "https://opensky-network.org/api/states/all"
LOG = logging.getLogger(__name__)


def download(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".download")
    try:
        with requests.get(url, timeout=(15, 120), stream=True) as response:
            response.raise_for_status()
            # requests does not decompress a streamed raw body unless enabled;
            # OurAirports can negotiate Content-Encoding: gzip on its CSV URL.
            response.raw.decode_content = True
            with temporary.open("wb") as target:
                shutil.copyfileobj(response.raw, target)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def history(year, month):
    path = DATA / "raw/bts" / f"{year}-{month:02}.csv"
    if not path.exists():
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "bts.zip"
            download(f"{BTS}_{year}_{month}.zip", archive)
            with ZipFile(archive) as compressed:
                filename = next(name for name in compressed.namelist() if name.lower().endswith(".csv"))
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix(".tmp")
                try:
                    with compressed.open(filename) as source, temporary.open("wb") as target:
                        shutil.copyfileobj(source, target)
                    temporary.replace(path)
                finally:
                    temporary.unlink(missing_ok=True)
    print(path)


class OpenSkyRateLimit(RuntimeError):
    def __init__(self, delay):
        super().__init__(f"Quota OpenSky atteint. Réessayer dans {delay} s.")
        self.delay = delay


class OpenSky:
    def __init__(self):
        path = Path(os.environ.get("OPENSKY_CREDENTIALS", ROOT / "credentials.json"))
        credentials = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        self.client_id = os.environ.get("OPENSKY_CLIENT_ID") or credentials.get("clientId")
        self.secret = os.environ.get("OPENSKY_CLIENT_SECRET") or credentials.get("clientSecret")
        if not self.client_id or not self.secret:
            raise RuntimeError("Identifiants OAuth2 OpenSky absents.")
        self.session = requests.Session()
        self.token = None
        self.expires = 0

    def headers(self):
        if time.monotonic() >= self.expires:
            response = self.session.post(TOKEN, data={
                "grant_type": "client_credentials", "client_id": self.client_id,
                "client_secret": self.secret,
            }, timeout=30, allow_redirects=False)
            if response.status_code != 200:
                raise RuntimeError(f"Authentification OpenSky HTTP {response.status_code}.")
            payload = response.json()
            self.token = payload["access_token"]
            lifetime = int(payload.get("expires_in", 1800))
            self.expires = time.monotonic() + max(0, lifetime - 30)
            LOG.info("Jeton OAuth2 OpenSky renouvelé; durée annoncée : %s s.", lifetime)
        return {"Authorization": f"Bearer {self.token}"}

    def capture(self, bbox, max_wait=120):
        for attempt in range(3):
            response = self.session.get(STATES, params=dict(zip(
                ("lamin", "lomin", "lamax", "lomax"), bbox
            )), headers=self.headers(), timeout=30, allow_redirects=False)
            if response.status_code == 401 and attempt == 0:
                LOG.warning("OpenSky HTTP 401, renouvellement OAuth2.")
                self.expires = 0
                continue
            if response.status_code == 429:
                try:
                    delay = max(1, int(response.headers.get(
                        "Retry-After", response.headers.get("X-Rate-Limit-Retry-After-Seconds", "60")
                    )))
                except ValueError:
                    delay = 60
                if attempt < 2 and delay <= max_wait:
                    LOG.warning("OpenSky HTTP 429, reprise dans %s s.", delay)
                    time.sleep(delay)
                    continue
                raise OpenSkyRateLimit(delay)
            if response.status_code != 200:
                raise RuntimeError(f"Collecte OpenSky HTTP {response.status_code}.")
            payload = response.json()
            snapshot = int(payload["time"])
            path = DATA / "raw/opensky" / ("_".join(map(str, bbox)) + f"_{snapshot}.json")
            if not path.exists():
                atomic_json(path, {"source": "OpenSky", "collected_at": now(), "bbox": bbox, "payload": payload})
            states = payload.get("states") or []
            print(f"OpenSky : {len(states)} états, crédits restants {response.headers.get('X-Rate-Limit-Remaining', 'inconnus')}.")
            return path
        raise RuntimeError("Collecte OpenSky interrompue.")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("airports")
    bts = commands.add_parser("bts")
    bts.add_argument("year", type=int)
    bts.add_argument("month", type=int, choices=range(1, 13))
    live = commands.add_parser("opensky")
    live.add_argument("--bbox", nargs=4, type=float, default=(30, -10, 36, -4))
    live.add_argument("--count", type=int, default=1)
    live.add_argument("--interval", type=float, default=60)
    args = parser.parse_args()
    try:
        if args.command == "airports":
            download(AIRPORTS, DATA / "raw/airports.csv")
        elif args.command == "bts":
            history(args.year, args.month)
        else:
            south, west, north, east = args.bbox
            if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
                parser.error("Boîte invalide : sud ouest nord est.")
            if args.count < 1 or args.interval < 30:
                parser.error("Nombre positif et intervalle de 30 secondes minimum requis.")
            client = OpenSky()
            for index in range(args.count):
                if index:
                    time.sleep(args.interval)
                client.capture(args.bbox)
    except (RuntimeError, requests.RequestException, ValueError, OSError, KeyError) as error:
        LOG.error("%s", error)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
