"""Mesure la latence locale de quatre lectures FastAPI, à froid puis en répétition."""
import argparse
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import requests


def benchmark(url):
    def measure(endpoint):
        started = time.perf_counter()
        response = requests.get(url.rstrip("/") + "/api/v1/" + endpoint, timeout=30)
        response.raise_for_status()
        return (time.perf_counter() - started) * 1000

    results = {}
    for endpoint in ("overview", "routes?limit=30", "airlines/performance", "stream/status"):
        first = measure(endpoint)
        with ThreadPoolExecutor(max_workers=4) as pool:
            values = sorted(pool.map(measure, [endpoint] * 12))
        results[endpoint] = {"first_ms": round(first, 2), "n": len(values),
                             "median_ms": round(statistics.median(values), 2), "p95_ms": round(values[-1], 2)}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:18427")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.url), indent=2))
