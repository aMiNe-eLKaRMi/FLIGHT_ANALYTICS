"""Train and publish the best chronological MLlib model for the current snapshot."""
import argparse

from .common import spark_session
from .optimize import optimize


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
