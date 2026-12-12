"""Check the FastAPI contract against persisted native GraphX outputs."""
import asyncio
import sqlite3
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flight.api import SERVING, app, quality_data


async def check():
    metadata = quality_data()
    database = SERVING / f"{metadata['run']}.sqlite"
    with sqlite3.connect(database) as connection:
        expected_hub = connection.execute(
            "SELECT code, incoming, outgoing, degree, inbound_flights, outbound_flights "
            "FROM hubs ORDER BY degree DESC, code LIMIT 1"
        ).fetchone()
        expected_route = connection.execute(
            "SELECT origin, destination, weight FROM graph_routes ORDER BY weight DESC, origin, destination LIMIT 1"
        ).fetchone()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        network = await client.get("/api/v1/network?limit=1")
        routes = await client.get("/api/v1/routes?limit=1")
    network.raise_for_status()
    routes.raise_for_status()
    network_result, route_result = network.json(), routes.json()
    assert network_result["graph_engine"] == "Apache Spark GraphX"
    assert routes_result_engine(route_result) == "Apache Spark GraphX"
    hub = network_result["items"][0]
    route = route_result["items"][0]
    assert tuple(hub[key] for key in (
        "code", "incoming", "outgoing", "degree", "inbound_flights", "outbound_flights"
    )) == expected_hub
    assert (route["origin"], route["destination"], route["weight"]) == expected_route
    print({"network": hub, "route": route, "graph_engine": network_result["graph_engine"]})


def routes_result_engine(result):
    return result.get("graph_engine")


if __name__ == "__main__":
    asyncio.run(check())
