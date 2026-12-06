"""Inspect the live NTA Vehicles feed.

Run from apps/api:  uv run python -m app.scripts.check_vehicles
Run it while buses are running (daytime).
"""
import asyncio
import time

from sqlalchemy import text

from app.core.db import SessionLocal, engine
from app.services.realtime import get_vehicles


async def main() -> None:
    snapshot, _ = await get_vehicles()
    vehicles = snapshot.items
    print(f"Vehicles with a position and trip_id: {len(vehicles):,}")
    if not vehicles:
        print("Nothing usable. Try again in daytime, or the feed may not carry trip_ids.")
        return

    now = time.time()
    ages = sorted(now - v.timestamp for v in vehicles.values() if v.timestamp)
    missing_ts = sum(1 for v in vehicles.values() if not v.timestamp)
    if ages:
        print(f"Report age (seconds): min {ages[0]:.0f}, median {ages[len(ages) // 2]:.0f}, max {ages[-1]:.0f}")
    print(f"Vehicles without a timestamp: {missing_ts:,}")
    in_ireland = sum(1 for v in vehicles.values() if 51 < v.latitude < 56 and -11 < v.longitude < -5)
    print(f"Positions inside Ireland's bounding box: {in_ireland:,}")

    async with SessionLocal() as s:
        found = (
            await s.execute(
                text("SELECT count(*) FROM gtfs_trips WHERE trip_id = ANY(:ids)"),
                {"ids": list(vehicles)},
            )
        ).scalar_one()
        print(f"trip_ids found in gtfs_trips: {found:,} ({found / len(vehicles):.0%})")

        l26 = (
            await s.execute(
                text(
                    """SELECT t.trip_id FROM gtfs_trips t
                       JOIN gtfs_routes r ON r.route_id = t.route_id
                       WHERE r.route_short_name = 'L26'"""
                )
            )
        ).scalars().all()
    live = [t for t in l26 if t in vehicles]
    print(f"\nL26 vehicles with a position: {len(live)}")
    for trip_id in live[:3]:
        v = vehicles[trip_id]
        age = f"{now - v.timestamp:.0f}s ago" if v.timestamp else "no timestamp"
        print(f"  {trip_id}: ({v.latitude:.5f}, {v.longitude:.5f}) bearing={v.bearing} reported {age}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())