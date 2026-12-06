"""Attach a map position to each upcoming bus: live GPS if usable, else its next stop."""
import time
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.realtime import RealtimeUnavailable, get_vehicles

MAX_GPS_AGE_SECONDS = 300  # older GPS fixes are ignored


@dataclass
class BusPosition:
    latitude: float
    longitude: float
    source: Literal["gps", "next_stop"]
    bearing: float | None = None
    reported_at: datetime | None = None


async def attach_positions(session: AsyncSession, arrivals: list) -> None:
    """Sets `bus_position` on each arrival (objects with trip_id, next_stop_id, bus_position)."""
    if not arrivals:
        return

    try:
        snapshot, _ = await get_vehicles()
        vehicles = snapshot.items
    except RealtimeUnavailable:
        vehicles = {}  # fall back to next-stop positions below

    now = time.time()
    needs_fallback = []
    for a in arrivals:
        v = vehicles.get(a.trip_id)
        if v is not None and (v.timestamp is None or now - v.timestamp <= MAX_GPS_AGE_SECONDS):
            a.bus_position = BusPosition(
                latitude=v.latitude,
                longitude=v.longitude,
                source="gps",
                bearing=v.bearing,
                reported_at=datetime.fromtimestamp(v.timestamp, tz=timezone.utc) if v.timestamp else None,
            )
        elif a.next_stop_id:
            needs_fallback.append(a)

    if needs_fallback:
        rows = (
            await session.execute(
                text("SELECT stop_id, stop_lat, stop_lon FROM gtfs_stops WHERE stop_id = ANY(:ids)"),
                {"ids": list({a.next_stop_id for a in needs_fallback})},
            )
        ).all()
        coords = {r.stop_id: (r.stop_lat, r.stop_lon) for r in rows}
        for a in needs_fallback:
            c = coords.get(a.next_stop_id)
            if c:
                a.bus_position = BusPosition(latitude=c[0], longitude=c[1], source="next_stop")