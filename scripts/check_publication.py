"""Reject private build/runtime files across every commit reachable from a proposed ref."""
import argparse
import os
import re
import subprocess
from pathlib import Path

BLOCKED = re.compile(
    r"(^|/)(credentials\.json|\.env(?:\.(?!example$)[^/]+)?|data|node_modules|__pycache__|"
    r"\.venv|venv|checkpoints?)(/|$)|\.(?:sqlite(?:3)?|parquet|pem|pfx|key|log|pyc)$", re.IGNORECASE
)


SECRET_MARKERS = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"\b(?:gh[pousr]_[a-zA-Z0-9]{30,}|github_pat_[a-zA-Z0-9_]{30,}|AKIA[A-Z0-9]{16})\b"
)


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("ref", default="HEAD", nargs="?")
    parser.add_argument("--credentials", type=Path, default=Path("credentials.json"))
    parser.add_argument("--exclude-course-pdf", action="store_true")
    args = parser.parse_args()
    values = [os.environ.get(key, "") for key in ("OPENSKY_CLIENT_ID", "OPENSKY_CLIENT_SECRET")]
    if args.credentials.is_file():
        credentials = json.loads(args.credentials.read_text(encoding="utf-8-sig"))
        values.extend(credentials.get(key, "") for key in ("clientId", "clientSecret"))
    tokens = [value.encode() for value in values if value]
    messages = git("log", "--format=%B", args.ref)
    if SECRET_MARKERS.search(messages) or any(token in messages for token in tokens):
        raise SystemExit("Publication bloquée : secret potentiel dans les messages Git.")
    paths = git("log", "--format=", "--name-only", "-z", args.ref).decode().split("\0")
    for entry in paths:
        path = entry.strip()
        if BLOCKED.search(path) or (args.exclude_course_pdf and path == "Cahier_des_charges_Flight_Analytics.pdf"):
            raise SystemExit(f"Publication bloquée : fichier exclu dans l’historique ({path}).")
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as reader:
        try:
            for entry in git("rev-list", "--objects", args.ref).splitlines():
                object_id, separator, name = entry.partition(b" ")
                if not separator:
                    continue
                reader.stdin.write(object_id + b"\n")
                reader.stdin.flush()
                _, kind, length = reader.stdout.readline().split()
                size = int(length)
                if kind == b"blob" and size > 10 * 1024 * 1024:
                    raise SystemExit(f"Publication bloquée : fichier > 10 Mio ({os.fsdecode(name)}).")
                data = reader.stdout.read(size)
                if len(data) != size or reader.stdout.read(1) != b"\n":
                    raise RuntimeError("Objet Git tronqué pendant l’audit.")
                if kind == b"blob" and (SECRET_MARKERS.search(data) or any(token in data for token in tokens)):
                    raise SystemExit("Publication bloquée : secret potentiel trouvé dans un objet Git.")
        finally:
            reader.stdin.close()
    print("Historique de publication contrôlé : chemins exclus, taille et valeurs OpenSky disponibles.")


if __name__ == "__main__":
    main()
