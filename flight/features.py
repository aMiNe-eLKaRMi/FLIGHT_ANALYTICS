"""Feature order and portable scoring shared by the trainer and API."""
import math

KEYS = ("carrier", "origin", "destination", "route")
VALUES = ("month_sin", "month_cos", "weekday_sin", "weekday_cos", "hour_sin", "hour_cos", "distance_scaled")


def inputs(day, departure, distance, carrier, origin, destination, histories):
    minute = departure // 100 * 60 + departure % 100
    angles = (2 * math.pi * (day.month - 1) / 12,
              2 * math.pi * (day.isoweekday() % 7) / 7,
              2 * math.pi * minute / 1440)
    values = [value for angle in angles for value in (math.sin(angle), math.cos(angle))]
    values.append(distance / 3000)
    for key, code in zip(KEYS, (carrier, origin, destination, origin + "-" + destination)):
        count, rate = histories[key].get(code, (0, histories["prior"]))
        values.extend((math.log1p(count), rate))
    return values


def probability(payload, values):
    if payload["kind"] == "logistic":
        linear = payload["intercept"] + sum(weight * value for weight, value in zip(payload["weights"], values))
        return 1 / (1 + math.exp(-max(-700, min(700, linear))))
    probabilities = []
    for tree in payload["trees"]:
        while isinstance(tree, list):
            feature, threshold, left, right = tree
            tree = left if values[feature] <= threshold else right
        probabilities.append(tree)
    return sum(probabilities) / len(probabilities)


def legacy_score(model, day, departure, distance, carrier, origin, destination):
    features = [day.month / 12, (day.isoweekday() % 7 + 1) / 7, departure / 2400, distance / 3000]
    for field, value in zip(KEYS[:3], (carrier, origin, destination)):
        features.extend(float(value == level) for level in model["levels"][field])
    linear = model["intercept"] + sum(weight * value for weight, value in zip(model["coefficients"], features))
    return 1 / (1 + math.exp(-max(-700, min(700, linear))))
