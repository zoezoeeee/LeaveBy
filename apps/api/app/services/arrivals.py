"""Combine the static timetable with the live feed to answer 'how far away is my bus?'"""
from dataclasses import dataclass
from datetime import datetime, time, timedelta, date
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.realtime import StopUpdate, TripRealtime, get_snapshot

DUBLIN = ZoneInfo("Europe/Dublin")

# Trips that visit the origin and later the destination (all dates; the live feed narrows it to today).
CANDIDATES_SQL = text("""
    SELECT a.trip_id,
           a.stop_sequence AS origin_seq,
           COALESCE(a.arrival_time, a.departure_time) AS sched_arrival,
           r.route_short_name AS line,
           t.trip_headsign AS headsign
    FROM gtfs_stop_times a
    JOIN gtfs_stop_times b ON a.trip_id = b.trip_id AND a.stop_sequence < b.stop_sequence
    JOIN gtfs_trips t ON t.trip_id = a.trip_id
    JOIN gtfs_routes r ON r.route_id = t.route_id
    WHERE a.stop_id = :origin AND b.stop_id = :dest
""")


@dataclass
class Arrival:
    trip_id: str
    line: str
    headsign: str | None
    stops_away: int          # 0 = your stop is the bus's very next stop
    minutes_away: int
    expected_time: datetime
    scheduled_time: datetime
    delay_seconds: int | None


@dataclass
class ArrivalsResult:
    arrivals: list[Arrival]
    updated_at: datetime
    stale: bool
    matched_live_trips: int  # candidate trips that currently appear in the live feed


def scheduled_datetime(service_date: date, hhmmss: str) -> datetime:
    """GTFS times can exceed 24:00:00 for trips running past midnight."""
    h, m, s = (int(x) for x in hhmmss.split(":"))
    midnight = datetime.combine(service_date, time(0, 0), tzinfo=DUBLIN)
    return midnight + timedelta(hours=h, minutes=m, seconds=s)


def _delay(u: StopUpdate) -> int | None:
    return u.arrival_delay if u.arrival_delay is not None else u.departure_delay


def compute_arrival(
    rt: TripRealtime,
    origin_seq: int,
    scheduled_arrival: str,
    line: str,
    headsign: str | None,
    now: datetime,
) -> Arrival | None:
    """Return the arrival at the origin stop, or None if the bus already passed / has no data."""
    updates = sorted(
        (u for u in rt.updates if u.stop_sequence is not None),
        key=lambda u: u.stop_sequence,
    )
    if not updates:
        return None

    # Live feeds list the stops the bus has yet to reach, so the first entry is its next stop.
    next_seq = updates[0].stop_sequence
    if next_seq > origin_seq:
        return None  # already past the origin stop

    service_date = (
        datetime.strptime(rt.start_date, "%Y%m%d").date() if rt.start_date else now.date()
    )
    scheduled = scheduled_datetime(service_date, scheduled_arrival)

    exact = next((u for u in updates if u.stop_sequence == origin_seq), None)
    if exact is not None and exact.skipped:
        return None

    expected = scheduled
    delay: int | None = None

    abs_ts = None
    if exact is not None:
        abs_ts = exact.arrival_time if exact.arrival_time is not None else exact.departure_time

    if abs_ts is not None:  # the feed gives an absolute predicted time
        expected = datetime.fromtimestamp(abs_ts, tz=DUBLIN)
        delay = int((expected - scheduled).total_seconds())
    else:  # delay in seconds: from this stop, else carried forward from the closest earlier stop
        source = exact if exact is not None and _delay(exact) is not None else None
        if source is None:
            earlier = [u for u in updates if u.stop_sequence < origin_seq and _delay(u) is not None]
            source = earlier[-1] if earlier else None
        if source is not None:
            delay = _delay(source)
            expected = scheduled + timedelta(seconds=delay)

    minutes_away = int((expected - now).total_seconds() // 60)
    if minutes_away < -1:
        return None  # departed more than a minute ago

    return Arrival(
        trip_id=rt.trip_id,
        line=line,
        headsign=headsign,
        stops_away=origin_seq - next_seq,
        minutes_away=max(minutes_away, 0),
        expected_time=expected,
        scheduled_time=scheduled,
        delay_seconds=delay,
    )


async def get_arrivals(
    session: AsyncSession, origin_stop_id: str, dest_stop_id: str, limit: int = 5
) -> ArrivalsResult:
    rows = (
        await session.execute(CANDIDATES_SQL, {"origin": origin_stop_id, "dest": dest_stop_id})
    ).mappings().all()

    candidates: dict[str, dict] = {}
    for r in rows:
        candidates.setdefault(r["trip_id"], dict(r))  # a looping route may repeat a trip

    snapshot, stale = await get_snapshot()
    now = datetime.now(DUBLIN)

    arrivals: list[Arrival] = []
    matched = 0
    for trip_id, c in candidates.items():
        rt = snapshot.trips.get(trip_id)
        if rt is None or rt.cancelled or c["sched_arrival"] is None:
            continue
        matched += 1
        arrival = compute_arrival(
            rt, c["origin_seq"], c["sched_arrival"], c["line"], c["headsign"], now
        )
        if arrival is not None:
            arrivals.append(arrival)

    arrivals.sort(key=lambda a: a.expected_time)
    return ArrivalsResult(
        arrivals=arrivals[:limit],
        updated_at=snapshot.fetched_at,
        stale=stale,
        matched_live_trips=matched,
    )