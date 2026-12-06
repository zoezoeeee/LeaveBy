from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.line_matching import find_trips
from app.services.positions import BusPosition, attach_positions
from app.services.realtime import StopUpdate, TripRealtime, get_snapshot


DUBLIN = ZoneInfo("Europe/Dublin")
PASSED_TOLERANCE = timedelta(seconds=30)  # a stop counts as passed once its predicted time is this far back

# Every stop of the live candidate trips, with its scheduled time.
STOP_TIMES_SQL = text("""
    SELECT trip_id, stop_sequence, stop_id, COALESCE(arrival_time, departure_time) AS sched
    FROM gtfs_stop_times
    WHERE trip_id = ANY(:ids) AND COALESCE(arrival_time, departure_time) IS NOT NULL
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
    next_stop_id: str | None = None
    bus_position: BusPosition | None = None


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
    stop_times: dict[int, tuple[str, str]],  # stop_sequence -> (stop_id, scheduled "HH:MM:SS")
    line: str,
    headsign: str | None,
    now: datetime,
) -> Arrival | None:
    """Return the arrival at the origin stop, or None if the bus already passed / has no data.

    Works out a predicted time for EVERY stop of the trip (timetable + delay), so the bus's
    position is "the first stop whose predicted time hasn't happened yet". That doesn't depend on
    whether the feed keeps or drops the stops the bus has already passed.
    """
    if origin_seq not in stop_times:
        return None
    updates = {u.stop_sequence: u for u in rt.updates if u.stop_sequence is not None}
    if not updates:
        return None
    at_origin = updates.get(origin_seq)
    if at_origin is not None and at_origin.skipped:
        return None

    service_date = (
        datetime.strptime(rt.start_date, "%Y%m%d").date() if rt.start_date else now.date()
    )

    # Before the first update, assume the first delay the feed reports.
    carried = next((d for _, u in sorted(updates.items()) if (d := _delay(u)) is not None), None)
    delay_known = carried is not None

    predicted: dict[int, datetime] = {}
    for seq in sorted(stop_times):
        scheduled = scheduled_datetime(service_date, stop_times[seq][1])
        u = updates.get(seq)
        if u is not None and not u.skipped:
            ts = u.arrival_time if u.arrival_time is not None else u.departure_time
            if ts is not None:  # the feed gives an absolute predicted time
                predicted[seq] = datetime.fromtimestamp(ts, tz=DUBLIN)
                carried = int((predicted[seq] - scheduled).total_seconds())
                delay_known = True
                continue
            if _delay(u) is not None:  # delay in seconds, carried forward to stops without updates
                carried = _delay(u)
        predicted[seq] = scheduled + timedelta(seconds=carried if carried is not None else 0)

    expected = predicted[origin_seq]
    minutes_away = int((expected - now).total_seconds() // 60)
    if minutes_away < -1:
        return None  # departed more than a minute ago

    next_seq = next((s for s in sorted(predicted) if predicted[s] >= now - PASSED_TOLERANCE), None)
    if next_seq is None or next_seq > origin_seq:
        return None  # the bus is already past the origin

    scheduled_origin = scheduled_datetime(service_date, stop_times[origin_seq][1])
    return Arrival(
        trip_id=rt.trip_id,
        line=line,
        headsign=headsign,
        stops_away=origin_seq - next_seq,
        minutes_away=max(minutes_away, 0),
        expected_time=expected,
        scheduled_time=scheduled_origin,
        delay_seconds=int((expected - scheduled_origin).total_seconds()) if delay_known else None,
        next_stop_id=stop_times[next_seq][0],
    )


async def get_arrivals(
    session: AsyncSession, origin_stop_id: str, dest_stop_id: str, limit: int = 5
) -> ArrivalsResult:
    matches = await find_trips(session, origin_stop_id, dest_stop_id)

    snapshot, stale = await get_snapshot()
    now = datetime.now(DUBLIN)

    # Of all scheduled trips, keep the ones the live feed is currently reporting on.
    live = [
        m for m in matches
        if m.trip_id in snapshot.trips and not snapshot.trips[m.trip_id].cancelled
    ]

    stop_times: dict[str, dict[int, tuple[str, str]]] = {}
    if live:
        result = await session.execute(STOP_TIMES_SQL, {"ids": [m.trip_id for m in live]})
        for r in result:
            stop_times.setdefault(r.trip_id, {})[r.stop_sequence] = (r.stop_id, r.sched)

    arrivals: list[Arrival] = []
    for m in live:
        arrival = compute_arrival(
            snapshot.trips[m.trip_id], m.origin_seq, stop_times.get(m.trip_id, {}),
            m.line, m.headsign, now,
        )
        if arrival is not None:
            arrivals.append(arrival)

    arrivals.sort(key=lambda a: a.expected_time)
    top = arrivals[:limit]
    await attach_positions(session, top)  # only the buses we will actually show
    return ArrivalsResult(
        arrivals=top,
        updated_at=snapshot.fetched_at,
        stale=stale,
        matched_live_trips=len(live),
    )