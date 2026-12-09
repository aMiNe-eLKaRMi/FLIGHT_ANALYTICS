"""Chronological MLlib experiment with independent historical priors and validation."""
import argparse
import json
import math
import time

from pyspark.ml.classification import (
    DecisionTreeClassifier,
    LogisticRegression,
    RandomForestClassifier,
)
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

from .common import DATA, atomic_json, now, spark_session
from .features import KEYS, VALUES, inputs, probability


def histories(reference):
    prior = reference.agg(F.avg("label")).first()[0]
    if prior is None:
        raise ValueError("Historique insuffisant.")
    result = {"prior": prior}
    for key in KEYS:
        rows = reference.groupBy(key).agg(F.count("*").alias("n"), F.sum("label").alias("positive"))
        result[key] = {row[key]: [row.n, (row.positive + 20 * prior) / (row.n + 20)] for row in rows.collect()}
    return result


def prepare(spark, frame, history):
    angles = (
        2 * math.pi * (F.month("flight_date") - 1) / 12,
        2 * math.pi * (F.dayofweek("flight_date") - 1) / 7,
        2 * math.pi * (F.floor(F.col("scheduled_dep") / 100) * 60 + F.col("scheduled_dep") % 100) / 1440,
    )
    columns = [fn(angle) for angle in angles for fn in (F.sin, F.cos)] + [F.col("distance") / 3000]
    frame = frame.select("*", *(column.alias(name) for column, name in zip(columns, VALUES)))
    names = list(VALUES)
    for key in KEYS:
        frequency, rate = key + "_frequency", key + "_rate"
        stats = spark.createDataFrame([(code, math.log1p(n), p) for code, (n, p) in history[key].items()],
                                      f"{key} string, {frequency} double, {rate} double")
        frame = frame.join(F.broadcast(stats), key, "left").fillna({frequency: 0., rate: history["prior"]})
        names.extend((frequency, rate))
    return VectorAssembler(inputCols=names, outputCol="features").transform(frame)


def predictions(model, frame):
    return model.transform(frame).select("label", vector_to_array("probability")[1].alias("score"))


def curve(frame):
    bins = frame.groupBy(F.floor(F.col("score") * 100).alias("bin")).agg(
        F.count("*").alias("n"), F.sum("label").alias("positive")
    ).collect()
    grouped = {row.bin: (row.n, int(row.positive)) for row in bins}
    positives = sum(value[1] for value in grouped.values())
    negatives = sum(value[0] - value[1] for value in grouped.values())
    if not positives or not negatives:
        raise ValueError("La période doit contenir les deux classes.")
    tp = fp = 0
    result = [{"threshold": 1.01, "recall": 0.0, "fpr": 0.0, "precision": 1.0}]
    for bin_index in range(100, -1, -1):
        total, delayed = grouped.get(bin_index, (0, 0))
        tp += delayed
        fp += total - delayed
        result.append({"threshold": bin_index / 100, "recall": tp / positives,
                       "fpr": fp / negatives, "precision": tp / (tp + fp) if tp + fp else 1.0})
    return result


def f1(precision, recall):
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def validation_rank(point):
    """Rank a threshold using validation only: F1 first, then recall and precision."""
    precision, recall = point["precision"], point["recall"]
    return f1(precision, recall), recall, precision, point["threshold"]


def evaluate(frame, threshold):
    scored = frame.withColumn("class", (F.col("score") >= threshold).cast("int"))
    counts = {(int(row.label), row["class"]): row["count"]
              for row in scored.groupBy("label", "class").count().collect()}
    tn, fp, fn, tp = (counts.get(key, 0) for key in ((0, 0), (0, 1), (1, 0), (1, 1)))
    precision, recall = tp / (tp + fp) if tp + fp else 0, tp / (tp + fn)
    evaluator = BinaryClassificationEvaluator(rawPredictionCol="score")
    reliability = frame.groupBy(F.least(F.floor(F.col("score") * 10), F.lit(9)).alias("bin")).agg(
        F.count("*").alias("n"), F.avg("label").alias("observed"), F.avg("score").alias("predicted"),
    ).orderBy("bin").collect()
    return {"accuracy": (tn + tp) / (tn + fp + fn + tp),
            "balanced_accuracy": (tn / (tn + fp) + recall) / 2, "precision": precision, "recall": recall,
            "f1": f1(precision, recall), "auc": evaluator.evaluate(frame),
            "pr_auc": evaluator.setMetricName("areaUnderPR").evaluate(frame),
            "brier": frame.select(F.avg(F.pow(F.col("score") - F.col("label"), 2))).first()[0],
            "calibration": [row.asDict() for row in reliability],
            "confusion": dict(zip(("tn", "fp", "fn", "tp"), (tn, fp, fn, tp)))}


def serialize(model, name):
    if name == "Régression logistique":
        return {"kind": "logistic", "weights": model.coefficients.tolist(), "intercept": model.intercept}

    def walk(node):
        if node.numDescendants() == 0:
            stats = node.impurityStats().stats()
            return stats[1] / sum(stats) if sum(stats) else 0.
        split = node.split()
        return [split.featureIndex(), split.threshold(), walk(node.leftChild()), walk(node.rightChild())]

    trees = model.trees if name == "Forêt aléatoire" else [model]
    return {"kind": "trees", "trees": [walk(tree._java_obj.rootNode()) for tree in trees]}


def optimize(spark, maximum):
    meta = json.loads((DATA / "serving/current.json").read_text(encoding="utf-8"))
    raw = spark.read.parquet((DATA / "warehouse" / meta["run"] / "flights").as_posix())
    raw = raw.where("""arr_delay IS NOT NULL AND COALESCE(cancelled,0)=0 AND COALESCE(diverted,0)=0
        AND scheduled_dep BETWEEN 0 AND 2359 AND scheduled_dep % 100 < 60
        AND distance > 0 AND distance <= 20000""").select(
        "flight_date", "carrier", "origin", "destination", "scheduled_dep", "distance",
        (F.col("arr_delay") >= 15).cast("double").alias("label"),
    ).withColumn("route", F.concat_ws("-", "origin", "destination")).persist()
    days = [row.flight_date for row in raw.select("flight_date").distinct().orderBy("flight_date").collect()]
    if len(days) < 28:
        raise ValueError("Au moins 28 dates historiques sont nécessaires.")
    indexes = [int(len(days) * share) for share in (.23, .70, .85)]
    start_train, start_val, start_test = [days[index] for index in indexes]
    history = histories(raw.where(F.col("flight_date") < start_train))
    raw_train = raw.where((F.col("flight_date") >= start_train) & (F.col("flight_date") < start_val))
    if maximum:
        raw_train = raw_train.orderBy(F.xxhash64(*raw_train.columns)).limit(maximum)
    train = prepare(spark, raw_train, history).persist()
    validation = prepare(spark, raw.where((F.col("flight_date") >= start_val) & (F.col("flight_date") < start_test)), history).persist()
    test = prepare(spark, raw.where(F.col("flight_date") >= start_test), history).persist()
    train_count, val_count, test_count = train.count(), validation.count(), test.count()
    prevalence = train.agg(F.avg("label")).first()[0]
    if not 0 < prevalence < 1:
        raise ValueError("Apprentissage sans les deux classes.")
    train = train.withColumn("weight", F.when(F.col("label") == 1, 0.5 / prevalence).otherwise(0.5 / (1 - prevalence)))
    candidates = {
        "Régression logistique": [LogisticRegression(maxIter=25, regParam=reg, weightCol="weight")
                                   for reg in (.002, .02)],
        "Arbre de décision": [DecisionTreeClassifier(maxDepth=depth, minInstancesPerNode=50, weightCol="weight", seed=42)
                             for depth in (5, 8)],
        "Forêt aléatoire": [RandomForestClassifier(numTrees=24, maxDepth=depth, minInstancesPerNode=30,
                            weightCol="weight", seed=42) for depth in (6, 9)],
    }
    majority = float(prevalence >= .5)
    baseline = test.select("label", F.lit(majority).alias("score"))
    metrics = {"Baseline majoritaire": {**evaluate(baseline, .5), "threshold": .5, "curve": curve(baseline),
                                         "train_s": 0., "inference_s": 0., "bytes": 0}}
    selected = None
    save_dir = DATA / "models" / ("optimized-" + meta["run"])
    for name, options in candidates.items():
        champion = None
        for estimator in options:
            started = time.perf_counter()
            model = estimator.fit(train)
            seconds = time.perf_counter() - started
            points = curve(predictions(model, validation))
            optimum = max(points, key=validation_rank)
            validation_key = validation_rank(optimum)[:3]
            if champion is None or validation_key > champion[0]:
                champion = (validation_key, optimum["threshold"], model, seconds)
        validation_key, threshold, model, train_seconds = champion
        validation_f1 = validation_key[0]
        payload = serialize(model, name)
        started = time.perf_counter()
        scored = predictions(model, test).persist()
        scored.agg(F.sum("score")).first()
        inference = time.perf_counter() - started
        sample = model.transform(test).select("flight_date", "scheduled_dep", "distance", "carrier", "origin",
                                               "destination", vector_to_array("probability")[1].alias("score")).take(50)
        delta = max(abs(row.score - probability(payload, inputs(*row[:6], history))) for row in sample)
        if delta > 1e-9:
            raise RuntimeError(f"Écart Spark/scoring sur {name} : {delta}")
        metrics[name] = {**evaluate(scored, threshold), "threshold": threshold, "validation_f1": validation_key[0],
                         "validation_recall": validation_key[1], "validation_precision": validation_key[2],
                         "curve": curve(scored), "train_s": train_seconds, "inference_s": inference,
                         "bytes": len(json.dumps(payload).encode()), "spark_parity_error": delta}
        scored.unpersist()
        print(name, "F1 test", metrics[name]["f1"], "F1 validation", validation_f1, flush=True)
        if selected is None or validation_key > selected[0]:
            selected = (validation_key, threshold, name, payload, model)
    _, threshold, name, algorithm, model = selected
    model.write().overwrite().save(save_dir.as_posix())
    levels = {key: [row[key] for row in train.groupBy(key).count().orderBy(F.desc("count"), key).limit(40).collect()]
              for key in KEYS[:3]}
    distance = train.agg(F.min("distance"), F.max("distance")).first()
    atomic_json(DATA / "serving" / f"model-{meta['run']}.json", {
        "format": 2, "version": "chronological-" + meta["run"][:8], "run": meta["run"], "source": meta["source"],
        "algorithm": name, "engine": algorithm, "histories": history, "threshold": threshold,
        "metrics": metrics, "trained_at": now(), "train_rows": train_count, "validation_rows": val_count,
        "test_rows": test_count, "train_prevalence": prevalence, "history_from": str(days[0]),
        "history_to": str(days[indexes[0] - 1]), "train_from": str(start_train),
        "train_to": str(days[indexes[1] - 1]), "validation_from": str(start_val),
        "validation_to": str(days[indexes[2] - 1]), "test_from": str(start_test), "test_to": str(days[-1]),
        "levels": levels, "distance_min": distance[0], "distance_max": distance[1],
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-train", type=int, default=180000)
    args = parser.parse_args()
    if args.max_train < 0:
        parser.error("Le plafond doit être positif, ou zéro pour utiliser tous les vols.")
    spark = spark_session("Flight Analytics chronological ML")
    try:
        optimize(spark, args.max_train)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
