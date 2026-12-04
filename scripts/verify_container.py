"""Verify existing Parquet and the Windows-trained model inside Linux Spark."""
import argparse
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    import requests
    from pyspark.ml.classification import (
        DecisionTreeClassificationModel,
        LogisticRegressionModel,
        RandomForestClassificationModel,
    )
    from pyspark.ml.functions import vector_to_array
    from pyspark.sql import functions as F

    from flight.common import DATA, spark_session
    from flight.features import inputs, probability
    from flight.optimize import prepare

    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://web:8080")
    args = parser.parse_args()
    serving = DATA / "serving"
    metadata = json.loads((serving / "current.json").read_text())
    run = metadata["run"]
    model = json.loads((serving / f"model-{run}.json").read_text())
    loader = {"Forêt aléatoire": RandomForestClassificationModel,
              "Arbre de décision": DecisionTreeClassificationModel,
              "Régression logistique": LogisticRegressionModel}[model["algorithm"]]
    temporary = TemporaryDirectory(prefix="flight-portability-")
    staged = Path(temporary.name)
    parquet = staged / "flights"
    model_path = staged / "model"
    shutil.copytree(DATA / "warehouse" / run / "flights", parquet)
    shutil.copytree(DATA / "models" / f"optimized-{run}", model_path)
    session = spark_session("Flight Analytics Linux portability")
    try:
        flights = session.read.parquet(parquet.as_posix())
        require = flights.count()
        assert require == metadata["accepted"]
        spark_model = loader.load(model_path.as_posix())
        fields = ("flight_date", "scheduled_dep", "distance", "carrier", "origin", "destination")
        candidates = flights.where(
            "scheduled_dep between 0 and 2359 AND scheduled_dep % 100 < 60 AND distance > 0"
        ).where(F.col("origin") != F.col("destination"))
        candidates = candidates.where(F.col("distance").between(model["distance_min"], model["distance_max"]))
        for field, values in model["levels"].items():
            candidates = candidates.where(F.col(field).isin(values))
        candidates = candidates.select(*fields).limit(30).withColumn("route", F.concat_ws("-", "origin", "destination"))
        frame = prepare(session, candidates, model["histories"])
        comparisons = spark_model.transform(frame).select(
            *fields, vector_to_array("probability")[1].alias("spark_probability")
        ).collect()
        assert len(comparisons) == 30
        difference = 0
        for row in comparisons:
            values = list(row[:6])
            portable = probability(model["engine"], inputs(*values, model["histories"]))
            difference = max(difference, abs(portable - row.spark_probability))
            request = dict(zip(fields, [str(values[0]), *values[1:]]))
            response = requests.post(args.url + "/api/v1/predictions/delay", json=request, timeout=15)
            response.raise_for_status()
            difference = max(difference, abs(response.json()["probability"] - row.spark_probability))
        assert difference < 1e-9, difference
        print(json.dumps({"flights": require, "model": model["version"], "spark": session.version,
                          "tested_predictions": len(comparisons), "max_absolute_delta": difference}))
    finally:
        session.stop()
        temporary.cleanup()


if __name__ == "__main__":
    main()
