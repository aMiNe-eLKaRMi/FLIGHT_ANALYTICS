"""Vérifie le serveur local après le batch, l'apprentissage et le streaming."""
import csv
import io
import sys

import requests

URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:18427"


def get(path, **params):
    response = requests.get(URL + "/api/v1/" + path, params=params, timeout=20)
    response.raise_for_status()
    return response.json()


def main():
    home = requests.get(URL + "/", timeout=20)
    assert home.ok and "Flight Analytics" in home.text and "/assets/" in home.text
    quality = get("quality")
    total = get("overview")
    assert quality["raw"] == quality["accepted"] + quality["rejected"] + quality["duplicates"]
    assert total["flights"] == quality["accepted"] > 0
    selected = get("overview", **{"from": quality["from"], "to": quality["from"]})
    assert 0 < selected["flights"] <= total["flights"]
    assert get("traffic", by="month")["items"]
    assert get("airports", limit=5)["items"]
    carriers = get("airlines/performance", limit=5)["items"]
    assert carriers and all(row["median_delay"] is not None for row in carriers)
    assert get("airlines/performance", limit=5, airline=carriers[0]["carrier"])["items"][0]["carrier"] == carriers[0]["carrier"]
    assert get("routes", limit=5)["items"]
    assert get("network", limit=5)["items"][0]["degree"] > 0
    delays = get("delays")
    assert sum(delays["distribution"].values()) == total["known_delay"]
    download = requests.get(URL + "/api/v1/export", timeout=20)
    download.raise_for_status()
    assert sum(int(row["flights"]) for row in csv.DictReader(io.StringIO(download.text))) == total["flights"]
    invalid = requests.get(URL + "/api/v1/overview", params={"from": "2030-01-01", "to": "2020-01-01"}, timeout=20)
    assert invalid.status_code == 422
    model = get("model")
    assert len(model["metrics"]) == 4 and model["train_to"] < model["test_from"]
    assert all(0 <= result["auc"] <= 1 for result in model["metrics"].values())
    fields = {name: levels[0] for name, levels in model["levels"].items()}
    fields["destination"] = next(code for code in model["levels"]["destination"] if code != fields["origin"])
    response = requests.post(URL + "/api/v1/predictions/delay", json={
        **fields, "flight_date": model["test_from"], "scheduled_dep": 1200,
        "distance": (model["distance_min"] + model["distance_max"]) / 2,
    }, timeout=20)
    response.raise_for_status()
    prediction = response.json()
    assert 0 <= prediction["probability"] <= 1 and prediction["model_version"] == model["version"]
    stream = get("stream/status")
    sources = {"Simulation", "OpenSky direct", "OpenSky archive"}
    assert stream["items"], "Aucune fenêtre de streaming publiée."
    assert all(row["source"] in sources for row in stream["items"])
    assert any(row["events"] > 0 for row in stream["items"])
    print("OK : tableau de bord, historique, filtres, export, graphe, MLlib et fenêtres streaming.")


if __name__ == "__main__":
    main()
