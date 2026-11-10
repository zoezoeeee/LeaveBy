"""Fetch and cache the NTA GTFS-Realtime TripUpdates feed.

NTA's fair-use policy limits each API key to roughly one request per minute,
so the parsed feed is cached in memory for 60 seconds and shared by all requests.
"""
import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx
from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2

from app.core.config import settings

CACHE_TTL_SECONDS = 60
RETRY_BACKOFF_SECONDS = 30  # after a failure, don't hit NTA again for this long

_TRIP_CANCELED = gtfs_realtime_pb2.TripDescriptor.CANCELED
_STOP_SKIPPED = gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.SKIPPED


class RealtimeUnavailable(Exception):
    """The live feed can't be used right now (message is safe to show to the user)."""


@dataclass
class StopUpdate:
    stop_sequence: int | None
    stop_id: str | None
    arrival_time: int | None      # absolute epoch seconds, if the feed gives one
    arrival_delay: int | None     # seconds relative to the timetable
    departure_time: int | None
    departure_delay: int | None
    skipped: bool


@dataclass
class TripRealtime:
    trip_id: str
    route_id: str | None
    start_date: str | None        # "YYYYMMDD" service date
    cancelled: bool
    updates: list[StopUpdate] = field(default_factory=list)


@dataclass
class Snapshot:
    trips: dict[str, TripRealtime]
    fetched_at: datetime
    fetched_mono: float


_snapshot: Snapshot | None = None
_next_attempt_mono = 0.0
_lock = asyncio.Lock()


def _opt(msg, name: str):
    """Value of an optional protobuf field, or None if it isn't set."""
    if msg is None or not msg.HasField(name):
        return None
    return getattr(msg, name)


def _parse(feed: gtfs_realtime_pb2.FeedMessage) -> dict[str, TripRealtime]:
    trips: dict[str, TripRealtime] = {}
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        tu = entity.trip_update
        td = tu.trip
        if not td.trip_id:
            continue
        updates = []
        for stu in tu.stop_time_update:
            arr = stu.arrival if stu.HasField("arrival") else None
            dep = stu.departure if stu.HasField("departure") else None
            updates.append(
                StopUpdate(
                    stop_sequence=_opt(stu, "stop_sequence"),
                    stop_id=_opt(stu, "stop_id"),
                    arrival_time=_opt(arr, "time"),
                    arrival_delay=_opt(arr, "delay"),
                    departure_time=_opt(dep, "time"),
                    departure_delay=_opt(dep, "delay"),
                    skipped=stu.schedule_relationship == _STOP_SKIPPED,
                )
            )
        trips[td.trip_id] = TripRealtime(
            trip_id=td.trip_id,
            route_id=_opt(td, "route_id"),
            start_date=_opt(td, "start_date"),
            cancelled=td.schedule_relationship == _TRIP_CANCELED,
            updates=updates,
        )
    return trips


async def _fetch_feed() -> gtfs_realtime_pb2.FeedMessage:
    if not settings.nta_api_key:
        raise RealtimeUnavailable("NTA_API_KEY is not set in .env")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                settings.nta_trip_updates_url,
                headers={"x-api-key": settings.nta_api_key},
            )
    except httpx.HTTPError as e:
        raise RealtimeUnavailable(
            f"Could not reach the NTA realtime API ({e.__class__.__name__})"
        ) from e

    if resp.status_code in (401, 403):
        raise RealtimeUnavailable(
            "NTA rejected the API key. Check NTA_API_KEY and that you are subscribed to the GTFS-R API."
        )
    if resp.status_code == 429:
        raise RealtimeUnavailable("NTA rate limit reached, try again shortly")
    if resp.status_code != 200:
        raise RealtimeUnavailable(f"NTA realtime API returned HTTP {resp.status_code}")

    feed = gtfs_realtime_pb2.FeedMessage()
    try:
        feed.ParseFromString(resp.content)
    except DecodeError as e:
        raise RealtimeUnavailable("NTA returned data that is not a valid GTFS-R feed") from e
    return feed


async def get_snapshot() -> tuple[Snapshot, bool]:
    """Return (snapshot, stale). Serves the cache for 60s; falls back to old data on failure."""
    global _snapshot, _next_attempt_mono
    async with _lock:  # only one request refreshes the feed, the rest wait and reuse it
        now = time.monotonic()
        if _snapshot and now - _snapshot.fetched_mono < CACHE_TTL_SECONDS:
            return _snapshot, False

        if now < _next_attempt_mono:  # recently failed: don't hammer NTA
            if _snapshot:
                return _snapshot, True
            raise RealtimeUnavailable("NTA realtime feed is temporarily unavailable, retry shortly")

        try:
            feed = await _fetch_feed()
        except RealtimeUnavailable:
            _next_attempt_mono = now + RETRY_BACKOFF_SECONDS
            if _snapshot:
                return _snapshot, True
            raise

        _snapshot = Snapshot(
            trips=_parse(feed),
            fetched_at=datetime.now(timezone.utc),
            fetched_mono=time.monotonic(),
        )
        return _snapshot, False