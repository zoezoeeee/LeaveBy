from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

FIND_LINES_SQL = text("""
    SELECT r.route_short_name AS line,
           t.direction_id,
           t.trip_headsign AS headsign,
           count(DISTINCT a.trip_id) AS trips
    FROM gtfs_stop_times a
    JOIN gtfs_stop_times b
      ON a.trip_id = b.trip_id AND a.stop_sequence < b.stop_sequence
    JOIN gtfs_trips t ON t.trip_id = a.trip_id
    JOIN gtfs_routes r ON r.route_id = t.route_id
    WHERE a.stop_id = :origin AND b.stop_id = :dest
    GROUP BY r.route_short_name, t.direction_id, t.trip_headsign
    ORDER BY trips DESC
""")


async def find_lines(
    session: AsyncSession, origin_stop_id: str, dest_stop_id: str
) -> list[dict]:
    result = await session.execute(
        FIND_LINES_SQL, {"origin": origin_stop_id, "dest": dest_stop_id}
    )
    return [dict(row._mapping) for row in result]