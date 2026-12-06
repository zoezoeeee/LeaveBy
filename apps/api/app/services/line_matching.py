from collections import Counter
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


FIND_TRIPS_SQL = text("""
    SELECT DISTINCT ON (a.trip_id)
           a.trip_id,
           a.stop_sequence AS origin_seq,
           r.route_short_name AS line,
           t.direction_id,
           t.trip_headsign AS headsign
    FROM gtfs_stop_times a
    JOIN gtfs_stop_times b ON a.trip_id = b.trip_id AND a.stop_sequence < b.stop_sequence
    JOIN gtfs_trips t ON t.trip_id = a.trip_id
    JOIN gtfs_routes r ON r.route_id = t.route_id
    WHERE a.stop_id = :origin AND b.stop_id = :dest
    ORDER BY a.trip_id, a.stop_sequence
""")


@dataclass(frozen=True)
class TripMatch:
    trip_id: str
    origin_seq: int
    line: str
    direction_id: int | None
    headsign: str | None


async def find_trips(
    session: AsyncSession, origin_stop_id: str, dest_stop_id: str
) -> list[TripMatch]:
    """Every scheduled trip (across all dates) that goes from the origin to the destination."""
    result = await session.execute(
        FIND_TRIPS_SQL, {"origin": origin_stop_id, "dest": dest_stop_id}
    )
    return [TripMatch(**row._mapping) for row in result]


async def find_lines(
    session: AsyncSession, origin_stop_id: str, dest_stop_id: str
) -> list[dict]:
    """The lines serving that pair of stops, with how many scheduled trips each has."""
    trips = await find_trips(session, origin_stop_id, dest_stop_id)
    counts = Counter((t.line, t.direction_id, t.headsign) for t in trips)
    return [
        {"line": line, "direction_id": direction_id, "headsign": headsign, "trips": n}
        for (line, direction_id, headsign), n in counts.most_common()
    ]