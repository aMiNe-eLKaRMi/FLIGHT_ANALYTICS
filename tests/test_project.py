import json
import sqlite3
import tempfile
import unittest
from datetime import date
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
