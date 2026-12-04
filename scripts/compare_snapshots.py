"""Contrôle reproductible de deux sorties batch exécutées dans des répertoires distincts."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

TABLES = ("daily", "airports", "hubs", "delay_frequency")


def resolve(folder):
    serving = folder / "serving"
    manifest = json.loads((serving / "current.json").read_text(encoding="utf-8"))
    run = manifest.pop("run")
    manifest.pop("computed_at")
    return serving / f"{run}.sqlite", manifest


def compare(first, second):
    first_path, first_meta = resolve(first)
    second_path, second_meta = resolve(second)
    if first_meta != second_meta:
        raise AssertionError("Le rapport de qualité est différent.")
    with closing(sqlite3.connect(first_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("ATTACH DATABASE ? AS clone", (second_path.resolve().as_uri() + "?mode=ro",))
        for table in TABLES:
            for left, right in (("main", "clone"), ("clone", "main")):
                sql = f"SELECT * FROM {left}.{table} EXCEPT SELECT * FROM {right}.{table} LIMIT 1"
                if db.execute(sql).fetchone():
                    raise AssertionError(f"Contenu différent dans {table} ({left} vers {right}).")
            for schema in ("main", "clone"):
                count = db.execute(f"SELECT count(*) FROM {schema}.{table}").fetchone()[0]
                if schema == "main":
                    first_count = count
                elif count != first_count:
                    raise AssertionError(f"Cardinalités différentes dans {table}.")
            print(f"OK {table} : {count} lignes identiques")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parameters = parser.parse_args()
    compare(parameters.first, parameters.second)
