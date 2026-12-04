import argparse
import json
from collections import Counter

from pyspark.ml.classification import (
    DecisionTreeClassifier,
    LogisticRegression,
    RandomForestClassifier,
)
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import VectorAssembler
from pyspark.sql import functions as F

from .common import DATA, atomic_json, now, spark_session

CATEGORIES = ("carrier", "origin", "destination")


def feature_frame(frame, levels):
    columns = [
        (F.month("flight_date") / 12).alias("month"),
        (F.dayofweek("flight_date") / 7).alias("weekday"),
        (F.col("scheduled_dep") / 2400).alias("departure"),
        (F.col("distance") / 3000).alias("distance_scaled"),
    ]
    for field in CATEGORIES:
        for index, value in enumerate(levels[field]):
            columns.append((F.col(field) == value).cast("double").alias(f"{field}_{index}"))
    prepared = frame.select("label", *columns)
    return VectorAssembler(inputCols=prepared.columns[1:], outputCol="features").transform(prepared)


def metrics(frame):
    counts = Counter({(int(row.label), int(row.prediction)): row["count"]
                      for row in frame.groupBy("label", "prediction").count().collect()})
    tn, fp, fn, tp = (counts[key] for key in ((0, 0), (0, 1), (1, 0), (1, 1)))
    auc = BinaryClassificationEvaluator(rawPredictionCol="rawPrediction").evaluate(frame)
    return {
        "precision": tp / (tp + fp) if tp + fp else 0,
        "recall": tp / (tp + fn) if tp + fn else 0,
        "f1": 2 * tp / (2 * tp + fn + fp) if 2 * tp + fn + fp else 0,
        "auc": auc, "confusion": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }


def train(spark, max_rows):
    quality = json.loads((DATA / "serving/current.json").read_text(encoding="utf-8"))
    path = DATA / "warehouse" / quality["run"] / "flights"
    clean = spark.read.parquet(path.as_posix()).where("""
        arr_delay IS NOT NULL AND coalesce(cancelled,0) = 0 AND coalesce(diverted,0) = 0
        AND scheduled_dep BETWEEN 0 AND 2359 AND scheduled_dep % 100 < 60
        AND distance > 0 AND distance <= 20000
    """).withColumn("label", (F.col("arr_delay") >= 15).cast("double")).persist()
    days = [row.flight_date for row in clean.select("flight_date").distinct().orderBy("flight_date").collect()]
    if len(days) < 3:
        raise ValueError("Au moins trois dates Ã©tiquetÃ©es sont nÃ©cessaires.")
    split = days[max(1, int(len(days) * .8))]
    train_raw = clean.where(F.col("flight_date") < split)
    test_raw = clean.where(F.col("flight_date") >= split)
    if max_rows:
        train_raw = train_raw.orderBy(F.xxhash64(*clean.columns)).limit(max_rows)
    train_raw = train_raw.persist()
    levels = {
        field: [row[field] for row in train_raw.groupBy(field).count().orderBy(F.desc("count"), field).limit(24).collect()]
        for field in CATEGORIES
    }
    ranges = train_raw.agg(F.min("distance"), F.max("distance")).first()
    train_set, test_set = (feature_frame(frame, levels).persist() for frame in (train_raw, test_raw))
    train_counts = {row.label: row["count"] for row in train_set.groupBy("label").count().collect()}
    test_counts = {row.label: row["count"] for row in test_set.groupBy("label").count().collect()}
    if len(train_counts) != 2 or len(test_counts) != 2:
        raise ValueError("Les deux classes doivent Ãªtre prÃ©sentes dans chaque pÃ©riode.")
    majority = float(max(train_counts, key=train_counts.get))
    baseline = test_set.withColumn("prediction", F.lit(majority)).withColumn("rawPrediction", F.lit(majority))
    scores = {"Baseline majoritaire": metrics(baseline)}
    classifiers = {
        "RÃ©gression logistique": LogisticRegression(maxIter=35, regParam=.01),
        "Arbre de dÃ©cision": DecisionTreeClassifier(maxDepth=6, seed=2025),
        "ForÃªt alÃ©atoire": RandomForestClassifier(numTrees=24, maxDepth=7, seed=2025),
    }
    models = {}
    for name, classifier in classifiers.items():
        fitted = classifier.fit(train_set)
        prediction = fitted.transform(test_set).select("label", "prediction", "rawPrediction").persist()
        scores[name] = metrics(prediction)
        prediction.unpersist()
        models[name] = fitted
        print(name, scores[name], flush=True)
    name = "RÃ©gression logistique"
    model = models[name]
    version = f"lr-{quality['run'][:8]}-{now()}"
    model.write().save((DATA / "models" / version.replace(":", "").replace("+", "_")).as_posix())
    payload = {
        "version": version, "run": quality["run"], "source": quality["source"], "algorithm": name,
        "metrics": scores, "trained_at": now(), "test_from": str(split), "test_to": str(days[-1]),
        "train_from": str(days[0]), "train_to": str(days[days.index(split) - 1]),
        "train_rows": sum(train_counts.values()), "test_rows": sum(test_counts.values()),
        "levels": levels, "distance_min": ranges[0], "distance_max": ranges[1],
        "coefficients": list(model.coefficients), "intercept": float(model.intercept),
    }
    atomic_json(DATA / "serving" / f"model-{quality['run']}.json", payload)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-train", type=int, default=80000)
    args = parser.parse_args()
    if args.max_train < 0:
        parser.error("--max-train doit Ãªtre positif ou zÃ©ro (sans limite).")
    spark = spark_session("Flight Analytics MLlib")
    try:
        train(spark, args.max_train)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
