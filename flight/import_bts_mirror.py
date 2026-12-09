"""Validate and normalize the public 2025 BTS-derived Parquet mirror."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from flight.common import DATA, now

SOURCE_URL = "https://data.mathvsvibes.com/bts/bts_2025.parquet"
EXPECTED_ANNUAL_ROWS = 7_001_619
EXPECTED_JANUARY_ROWS = 539_747


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def import_data(source):
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    spark = SparkSession.builder.master("local[4]").appName("Flight Analytics BTS mirror import").getOrCreate()
    try:
        frame = spark.read.parquet(source.as_posix())
        required = {"year", "month", "day_of_month", "op_carrier", "origin", "dest", "flight_num",
                    "crs_dep_time", "dep_delay", "arr_delay", "cancelled", "diverted"}
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"Colonnes attendues absentes : {sorted(missing)}")
        annual = frame.where(F.col("year") == 2025).persist()
        annual_count = annual.count()
        if annual_count != EXPECTED_ANNUAL_ROWS:
            raise ValueError(f"Couverture annuelle inattendue : {annual_count} au lieu de {EXPECTED_ANNUAL_ROWS}.")
        q1 = annual.where(F.col("month").between(1, 3)).withColumn(
            "FlightDate", F.to_date(F.concat_ws("-", F.col("year"), F.lpad("month", 2, "0"),
                                                F.lpad("day_of_month", 2, "0")))
        )
        if q1.where(F.col("FlightDate").isNull()).limit(1).count():
            raise ValueError("Au moins une date BTS ne peut pas être construite.")
        counts = {row.month: row["count"] for row in q1.groupBy("month").count().collect()}
        if set(counts) != {1, 2, 3} or counts[1] != EXPECTED_JANUARY_ROWS:
            raise ValueError(f"Comptes mensuels BTS inattendus : {counts}.")

        output = DATA / "raw/bts"
        output.mkdir(parents=True, exist_ok=True)
        aliases = q1.select(
            "month",
            "FlightDate", F.col("op_carrier").alias("Reporting_Airline"), "origin", "dest",
            F.col("flight_num").alias("Flight_Number_Reporting_Airline"),
            F.col("crs_dep_time").alias("CRSDepTime"), F.lit(None).cast("double").alias("Distance"),
            F.col("dep_delay").alias("DepDelay"), F.col("arr_delay").alias("ArrDelay"),
            F.col("cancelled").alias("Cancelled"), F.col("diverted").alias("Diverted"),
        ).selectExpr("cast(FlightDate as string) FlightDate", "Reporting_Airline", "origin Origin", "dest Dest",
                     "Flight_Number_Reporting_Airline", "CRSDepTime", "Distance", "DepDelay", "ArrDelay",
                     "Cancelled", "Diverted", "month")
        for month in (1, 2, 3):
            target = output / f"2025-{month:02}.csv"
            temporary = output / f".import-2025-{month:02}"
            shutil.rmtree(temporary, ignore_errors=True)
            aliases.where(F.col("month") == month).drop("month").coalesce(1).write.mode("overwrite").option(
                "header", True
            ).csv(temporary.as_posix())
            part = next(temporary.glob("part-*.csv"), None)
            if part is None:
                raise RuntimeError(f"Spark n'a pas produit le CSV de {month:02}.")
            replacement = target.with_suffix(".csv.tmp")
            shutil.copyfile(part, replacement)
            replacement.replace(target)
            shutil.rmtree(temporary, ignore_errors=True)

        provenance = {
            "kind": "BTS-derived public repack; not the original monthly BTS ZIPs",
            "source_url": SOURCE_URL,
            "source_file": source.name,
            "source_sha256": sha256(source),
            "retrieved_at": now(),
            "annual_rows_2025": annual_count,
            "selected_period": "2025-01-01 through 2025-03-31",
            "monthly_rows": {f"2025-{month:02}": counts[month] for month in (1, 2, 3)},
            "jan_rows_cross_checked": EXPECTED_JANUARY_ROWS,
            "normalization": "year/month/day_of_month to FlightDate; selected BTS delay fields renamed to batch schema",
            "omitted_source_field": "Distance is absent in this repack and is derived by Spark from OurAirports coordinates",
        }
        (output / "source_provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
        print(json.dumps(provenance, ensure_ascii=False))
    finally:
        spark.stop()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", nargs="?", type=Path, default=DATA / "raw/bts/bts_2025_mirror.parquet")
    import_data(parser.parse_args().source)


if __name__ == "__main__":
    main()
