"""Inspect the live NTA feed and compare it with the static GTFS tables.

Run from apps/api:  uv run python -m app.scripts.check_realtime
Run it while buses are running (daytime): at night the feed is nearly empty.
"""
import asyncio

from sqlalchemy import text

from app.core.db import SessionLocal, engine
from app.services.realtime import get_snapshot


async def main() -> None:
    snapshot, _ = await get_snapshot()
    trips = snapshot.trips
    print(f"Live trips in feed: {len(trips):,}")
    if not trips:
        print("Feed is empty. Try again when buses are running.")
        return

    async with SessionLocal() as s:
        found = (
            await s.execute(
                text("SELECT count(*) FROM gtfs_trips WHERE trip_id = ANY(:ids)"),
                {"ids": list(trips)},
            )
        ).scalar_one()
        print(f"  found in gtfs_trips: {found:,} ({found / len(trips):.0%})")

        no_seq = sum(1 for t in trips.values() if any(u.stop_sequence is None for u in t.updates))
        no_updates = sum(1 for t in trips.values() if not t.updates)
        print(f"  trips with a missing stop_sequence: {no_seq:,}; trips with no stop updates: {no_updates:,}")

        l26 = (
            await s.execute(
                text(
                    """SELECT t.trip_id FROM gtfs_trips t
                       JOIN gtfs_routes r ON r.route_id = t.route_id
                       WHERE r.route_short_name = 'L26'"""
                )
            )
        ).scalars().all()
        live_l26 = [t for t in l26 if t in trips]
        print(f"\nLive L26 trips: {len(live_l26)}")

        for trip_id in live_l26[:2]:
            rt = trips[trip_id]
            n_static = (
                await s.execute(
                    text("SELECT count(*) FROM gtfs_stop_times WHERE trip_id = :t"), {"t": trip_id}
                )
            ).scalar_one()
            print(f"\n  trip {trip_id}: route_id={rt.route_id} start_date={rt.start_date} "
                  f"cancelled={rt.cancelled}")
            print(f"  stop updates in feed: {len(rt.updates)}  |  stops in timetable: {n_static}")
            for u in rt.updates[:4]:
                print("   ", u)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())