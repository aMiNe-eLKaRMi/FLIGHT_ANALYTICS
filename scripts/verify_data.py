"""Recalcul indépendant avec Python standard + SQLite, à partir des CSV BTS."""
import csv
import json
import os
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

DATA = Path(os.environ.get("FLIGHT_DATA", Path(__file__).resolve().parents[1] / "data"))


def verify():
    start = perf_counter()
    with (DATA / "serving/current.json").open(encoding="utf-8") as manifest:
        metadata = json.load(manifest)
    totals, edges, unmatched = Counter(), Counter(), Counter()
    files = [DATA / "raw/bts" / name for name in metadata["files"]]
    with sqlite3.connect(DATA / "serving" / f"{metadata['run']}.sqlite") as db:
        geocoded = {row[0] for row in db.execute("SELECT code FROM airports")}
        for path in files:
            with path.open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    origin, destination = row["Origin"], row["Dest"]
                    edges[origin, destination] += 1
                    totals["flights"] += 1
                    totals["cancelled"] += row["Cancelled"] in ("1", "1.00")
                    totals["diverted"] += row["Diverted"] in ("1", "1.00")
                    unmatched["origin"] += origin not in geocoded
                    unmatched["destination"] += destination not in geocoded
                    if row["ArrDelay"] and float(row["Cancelled"] or 0) == 0 and float(row["Diverted"] or 0) == 0:
                        totals["known_delay"] += 1
                        totals["delayed"] += float(row["ArrDelay"]) >= 15
                        totals["delay_sum"] += float(row["ArrDelay"])
        order = ("flights", "cancelled", "diverted", "known_delay", "delayed", "delay_sum")
        assert db.execute("SELECT " + ",".join(f"SUM({column})" for column in order) + " FROM daily").fetchone() == tuple(totals[column] for column in order)
        stored_edges = db.execute("SELECT origin, destination, SUM(flights) FROM daily GROUP BY origin,destination")
        assert {(origin, destination): weight for origin, destination, weight in stored_edges} == edges
        expected_hubs = {}
        for origin, destination in edges:
            if origin != destination:
                expected_hubs.setdefault(origin, [0, 0])[1] += 1
                expected_hubs.setdefault(destination, [0, 0])[0] += 1
        assert {code: [incoming, outgoing] for code, incoming, outgoing in db.execute(
            "SELECT code,incoming,outgoing FROM hubs")} == expected_hubs
        assert db.execute("SELECT SUM(frequency) FROM delay_frequency").fetchone()[0] == totals["known_delay"]
    assert metadata["missing"]["origin_name"] == unmatched["origin"]
    assert metadata["missing"]["destination_name"] == unmatched["destination"]
    result = {"totals": totals, "unmatched": unmatched, "directed_routes": len(edges), "hubs": len(expected_hubs),
              "seconds": round(perf_counter() - start, 3)}
    print(json.dumps(result))
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    verify()
