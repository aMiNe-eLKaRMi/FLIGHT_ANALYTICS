"""Deterministic native GraphX integration check on a tiny route graph."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flight.common import spark_session
from flight.graphx import run_job


class GraphXIntegrationTest(unittest.TestCase):
    def test_stable_vertices_weights_degrees_and_traffic(self):
        os.environ["FLIGHT_SPARK_MASTER"] = "local[2]"
        with tempfile.TemporaryDirectory(prefix="flight-graphx-test-") as folder:
            root = Path(folder)
            spark = spark_session("GraphX deterministic test")
            try:
                source = spark.createDataFrame(
                    [("JFK", "LAX", 7), ("JFK", "LAX", 3), ("JFK", "ORD", 5), ("LAX", "JFK", 2)],
                    "src string, dst string, weight long",
                )
                source.write.parquet((root / "input").as_posix())
            finally:
                spark.stop()

            output = run_job(root / "input", root / "result")
            repeated = run_job(root / "input", root / "repeat")
            spark = spark_session("GraphX deterministic assertions")
            try:
                vertices = {row.code: row.vertex_id for row in spark.read.parquet(
                    (output / "vertices").as_posix()).collect()}
                routes = {(row.origin, row.destination): row.weight for row in spark.read.parquet(
                    (output / "routes").as_posix()).collect()}
                hubs = {row.code: row.asDict() for row in spark.read.parquet(
                    (output / "hubs").as_posix()).collect()}
                metrics = spark.read.parquet((output / "metrics").as_posix()).first()
                self.assertEqual(vertices, {"JFK": 1, "LAX": 2, "ORD": 3})
                self.assertEqual(routes, {("JFK", "LAX"): 10, ("JFK", "ORD"): 5, ("LAX", "JFK"): 2})
                self.assertEqual((hubs["JFK"]["incoming"], hubs["JFK"]["outgoing"],
                                  hubs["JFK"]["degree"], hubs["JFK"]["inbound_flights"],
                                  hubs["JFK"]["outbound_flights"], hubs["JFK"]["total_flights"]),
                                 (1, 2, 3, 2, 15, 17))
                self.assertEqual((hubs["LAX"]["incoming"], hubs["LAX"]["outgoing"],
                                  hubs["LAX"]["degree"]), (1, 1, 2))
                self.assertEqual((metrics.vertices, metrics.edges, metrics.route_flights,
                                  metrics.degree_total), (3, 3, 17, 6))
                self.assertEqual(
                    {row.code: row.vertex_id for row in spark.read.parquet(
                        (repeated / "vertices").as_posix()).collect()}, vertices)
                self.assertEqual(
                    {(row.origin, row.destination): row.weight for row in spark.read.parquet(
                        (repeated / "routes").as_posix()).collect()}, routes)
                repeated_hubs = {row.code: row.asDict() for row in spark.read.parquet(
                    (repeated / "hubs").as_posix()).collect()}
                self.assertEqual(repeated_hubs, hubs)
            finally:
                spark.stop()


if __name__ == "__main__":
    unittest.main()
