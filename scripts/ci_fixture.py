"""Create a small deterministic, explicitly simulated data set for CI only."""
import csv
import os
import random
from datetime import date, timedelta
from pathlib import Path


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    root = Path(os.environ["FLIGHT_DATA"])
    if (root / "serving/current.json").exists():
        raise SystemExit("Use an empty isolated data directory.")
    airports = [
        ("JFK", "KJFK", "John F Kennedy", "New York", 40.64, -73.78),
        ("LAX", "KLAX", "Los Angeles", "Los Angeles", 33.94, -118.41),
        ("ATL", "KATL", "Hartsfield Jackson", "Atlanta", 33.64, -84.43),
    ]
    write_csv(root / "raw/airports.csv", (
        "iata_code", "ident", "name", "municipality", "latitude_deg", "longitude_deg",
        "iso_country", "type", "keywords",
    ), [row + ("US", "large_airport", "") for row in airports])
    randomizer = random.Random(42)
    rows = []
    for offset in range(40):
        day = date(2025, 1, 1) + timedelta(days=offset)
        for number in range(32):
            origin = airports[number % 3][0]
            destination = airports[(number + 1) % 3][0]
            carrier = ("AA", "DL")[number % 2]
            delay = randomizer.randrange(-10, 55) if number % 4 == 0 else randomizer.randrange(-10, 15)
            rows.append((day, carrier, origin, destination, number, 600 + (number % 12) * 100,
                         850 + number * 20, delay, delay, 0, 0))
    write_csv(root / "raw/bts/ci-fixture.csv", (
        "FlightDate", "Reporting_Airline", "Origin", "Dest", "Flight_Number_Reporting_Airline",
        "CRSDepTime", "Distance", "DepDelay", "ArrDelay", "Cancelled", "Diverted",
    ), rows)


if __name__ == "__main__":
    main()
