import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from fastapi.testclient import TestClient

from flight import api, collect
from flight.features import inputs, probability
from flight.optimize import validation_rank


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        patcher = patch.object(api, "SERVING", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        live = patch.object(api, "LIVE_SERVING", self.root)
        live.start()
        self.addCleanup(live.stop)
        self.client = TestClient(api.app)

    def test_snapshot_missing(self):
        self.assertEqual(self.client.get("/api/v1/overview").status_code, 503)

    def test_snapshot_incomplete(self):
        (self.root / "current.json").write_text(json.dumps({"run": "a" * 32}))
        self.assertEqual(self.client.get("/api/v1/overview").status_code, 503)

    def test_model_missing(self):
        run = "a" * 32
        sqlite3.connect(self.root / (run + ".sqlite")).close()
        (self.root / "current.json").write_text(json.dumps({"run": run}))
        self.assertEqual(self.client.get("/api/v1/model").status_code, 503)

    def test_filters_invalid(self):
        for params in ({"from": "2025-03-01", "to": "2025-02-01"}, {"airport": "A"}, {"country": "USA"}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get("/api/v1/overview", params=params).status_code, 422)

    def test_pagination_invalid(self):
        self.assertEqual(self.client.get("/api/v1/airports?limit=201").status_code, 422)

    def test_stream_missing(self):
        payload = self.client.get("/api/v1/stream/status").json()
        self.assertEqual(payload["items"], [])
        self.assertIsNone(payload["snapshot"])

    def test_stream_analytics_only_counts_real_direct_observations(self):
        db = sqlite3.connect(self.root / "stream.sqlite")
        db.execute("""CREATE TABLE windows(
            source TEXT, zone TEXT, start TEXT, end TEXT, events INTEGER, invalid INTEGER,
            aircraft INTEGER, latest TEXT, processed_at TEXT, aircraft_ids TEXT, airborne INTEGER,
            ground INTEGER, mean_altitude REAL, mean_speed REAL, countries TEXT, positions TEXT,
            PRIMARY KEY(source,zone,start))""")
        current = datetime.now(timezone.utc).replace(microsecond=0)
        stamp = current.isoformat().replace("+00:00", "Z")
        point = {"icao24":"abc123","callsign":"TEST1","latitude":34.0,"longitude":-7.0,
            "altitude":1200.0,"velocity":220.0,"heading":90.0,"on_ground":False,
            "origin_country":"Morocco","event_time":current.isoformat()}
        prior = dict(point, latitude=34.1,
                     event_time=(current - timedelta(minutes=1)).isoformat())
        end = (current + timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
        prior_stamp = (current - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
        prior_end = (current + timedelta(minutes=4)).isoformat().replace("+00:00", "Z")
        records = (("OpenSky direct", "abc123", stamp, end, point),
                   ("OpenSky direct", "abc123", prior_stamp, prior_end, prior),
                   ("Simulation", "def456", stamp, end, point))
        for source, ident, start, end, position in records:
            db.execute("INSERT INTO windows VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(
                source,"zone-a",start,end,1,0,1,start,start,
                json.dumps([ident]),1,0,1200,220,json.dumps(["Morocco"]),json.dumps([position])))
        db.commit(); db.close()
        (self.root / "positions.json").write_text(json.dumps({"source":"OpenSky direct","zone":"zone-a",
            "observed_at":stamp,"positions":[point]}))
        response = self.client.get("/api/v1/stream/analytics?period=now&zone=zone-a")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["metrics"]["current_aircraft"], 1)
        self.assertEqual(payload["metrics"]["distinct_aircraft"], 1)
        self.assertEqual(payload["metrics"]["observations"], 1)
        self.assertEqual(payload["metrics"]["events"], 1)
        self.assertEqual(payload["country_distribution"][0]["country"], "Morocco")
        self.assertEqual(payload["positions"][0]["icao24"], "abc123")
        selected = self.client.get("/api/v1/stream/analytics?period=5m&zone=zone-a").json()
        self.assertEqual(selected["metrics"]["distinct_aircraft"], 1)
        self.assertEqual(selected["metrics"]["observations"], 2)
        self.assertEqual(selected["metrics"]["events"], 2)

    def test_stream_analytics_rejects_unknown_period(self):
        self.assertEqual(self.client.get("/api/v1/stream/analytics?period=7d").status_code, 422)

    def test_stream_analytics_handles_initialized_but_empty_database(self):
        sqlite3.connect(self.root / "stream.sqlite").close()
        response = self.client.get("/api/v1/stream/analytics")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "no_data")

    def test_stream_analytics_reports_quota_and_reconnect_states_without_data(self):
        stamp = datetime.now(timezone.utc).isoformat()
        (self.root / "collector.json").write_text(json.dumps({"collector":"quota","interval":120,
            "error":"HTTP 429","heartbeat_at":stamp}))
        (self.root / "stream.json").write_text(json.dumps({"stream":"actif","heartbeat_at":stamp}))
        with patch.object(api, "SERVING", self.root / "historical"):
            self.assertEqual(self.client.get("/api/v1/stream/analytics").json()["status"], "quota")
        (self.root / "collector.json").write_text(json.dumps({"collector":"reprise prévue","interval":120,
            "error":"ConnectionError","heartbeat_at":stamp}))
        with patch.object(api, "SERVING", self.root / "historical"):
            self.assertEqual(self.client.get("/api/v1/stream/analytics").json()["status"], "reconnecting")


class OpenSkyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch.object(collect, "DATA", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        path = self.root / "local.json"
        path.write_text(json.dumps({"clientId": "test", "clientSecret": "test"}))
        env = patch.dict("os.environ", {"OPENSKY_CREDENTIALS": str(path), "OPENSKY_CLIENT_ID": "", "OPENSKY_CLIENT_SECRET": ""})
        env.start()
        self.addCleanup(env.stop)
        self.client = collect.OpenSky()
        self.client.session = Mock()
        self.client.session.post.return_value = Mock(status_code=200, json=lambda: {"access_token": "mock", "expires_in": 1000})
        self.box = (30, -10, 36, -4)

    def test_token_cached_and_renewed_after_401(self):
        success = Mock(status_code=200, headers={}, json=lambda: {"time": 1800, "states": []})
        self.client.session.get.side_effect = [Mock(status_code=401), success, success]
        self.assertTrue(self.client.capture(self.box).is_file())
        self.client.capture(self.box)
        self.assertEqual(self.client.session.post.call_count, 2)
        self.assertEqual(len(list((self.root / "raw/opensky").glob("*.json"))), 1)

    def test_rate_limit_delay_for_scheduler(self):
        self.client.session.get.return_value = Mock(status_code=429, headers={"Retry-After": "340"})
        with self.assertRaises(collect.OpenSkyRateLimit) as context:
            self.client.capture(self.box, max_wait=0)
        self.assertEqual(context.exception.delay, 340)

    def test_network_failure_preserves_archive(self):
        self.client.session.get.side_effect = requests.ConnectionError()
        with self.assertRaises(requests.ConnectionError):
            self.client.capture(self.box)
        self.assertFalse((self.root / "raw").exists())

    def test_corrupted_json_preserves_archive(self):
        self.client.session.get.return_value = Mock(status_code=200, json=Mock(side_effect=ValueError()))
        with self.assertRaises(ValueError):
            self.client.capture(self.box)
        self.assertFalse((self.root / "raw").exists())


class PortableScoringTests(unittest.TestCase):
    def test_unknown_route_uses_training_prior(self):
        history = {"prior": .2, "route": {}, "carrier": {}, "origin": {}, "destination": {}}
        values = inputs(date(2025, 1, 1), 815, 900, "AA", "JFK", "LAX", history)
        self.assertEqual(values[-2:], [0., .2])
        self.assertNotEqual(values, inputs(date(2025, 1, 1), 1600, 900, "AA", "JFK", "LAX", history))

    def test_portable_models(self):
        self.assertEqual(probability({"kind": "logistic", "weights": [2], "intercept": -2}, [1]), .5)
        self.assertAlmostEqual(probability({"kind": "trees", "trees": [[0, 2, .1, .8], .4]}, [3]), .6)


class ModelSelectionTests(unittest.TestCase):
    def test_validation_ranks_f1_then_recall_without_test_metrics(self):
        points = [
            {"precision": .75, "recall": .8, "threshold": .4},
            {"precision": .8, "recall": .75, "threshold": .6},
            {"precision": .9, "recall": .6, "threshold": .7},
        ]
        self.assertEqual(max(points, key=validation_rank), points[0])
