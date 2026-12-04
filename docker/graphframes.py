"""Install the exact GraphFrames JARs used by the local Spark 4 build."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

JARS = {
    "graphframes-graphx-spark4_2.13": "f0b789b9b4758eafd373cf0a7cfa0240c1cee123ab1e7a18fb526f1903023b85",
    "graphframes-spark4_2.13": "1d77f22156e83e6060c9bc66a5e97c15552014b784ee678e15bb4491a797fbaa",
}

target = Path("/opt/flight/jars")
target.mkdir(parents=True, exist_ok=True)
for artifact, digest in JARS.items():
    name = f"{artifact}-0.11.0.jar"
    url = f"https://repo.maven.apache.org/maven2/io/graphframes/{artifact}/0.11.0/{name}"
    with urlopen(url, timeout=60) as response:
        contents = response.read()
    if sha256(contents).hexdigest() != digest:
        raise RuntimeError(f"Invalid SHA-256: {name}")
    (target / name).write_bytes(contents)
