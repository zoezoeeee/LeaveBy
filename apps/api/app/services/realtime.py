"""Fetch and cache NTA GTFS-Realtime feeds (TripUpdates and Vehicles).

NTA's fair-use policy limits each API key to roughly one request per minute,
so each parsed feed is cached in memory for 60 seconds and shared by all requests.
"""
import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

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
    arrival_time: int | None
    arrival_delay: int | None
    departure_time: int | None
    departure_delay: int | None
    skipped: bool


@dataclass
class TripRealtime:
    trip_id: str
    route_id: str | None
    start_date: str | None
    cancelled: bool
    updates: list[StopUpdate] = field(default_factory=list)


@dataclass
class VehiclePosition:
    trip_id: str
    latitude: float
    longitude: float
    bearing: float | None
    timestamp: int | None  # epoch seconds when the position was measured


@dataclass
class Snapshot:
    items: dict[str, Any]
    fetched_at: datetime
    fetched_mono: float

    @property
    def trips(self) -> dict[str, TripRealtime]:  # kept for existing callers
        return self.items


def _opt(msg, name: str):
    """Value of an optional protobuf field, or None if it isn't set."""
    if msg is None or not msg.HasField(name):
        return None
    return getattr(msg, name)


def _parse_trips(feed: gtfs_realtime_pb2.FeedMessage) -> dict[str, TripRealtime]:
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


def _parse_vehicles(feed: gtfs_realtime_pb2.FeedMessage) -> dict[str, VehiclePosition]:
    vehicles: dict[str, VehiclePosition] = {}
    for entity in feed.entity:
        if not entity.HasField("vehicle"):
            continue
        v = entity.vehicle
        if not v.HasField("position") or not v.HasField("trip") or not v.trip.trip_id:
            continue
        vehicles[v.trip.trip_id] = VehiclePosition(
            trip_id=v.trip.trip_id,
            latitude=v.position.latitude,
            longitude=v.position.longitude,
            bearing=_opt(v.position, "bearing"),
            timestamp=_opt(v, "timestamp"),
        )
    return vehicles


async def fetch_feed(url: str) -> gtfs_realtime_pb2.FeedMessage:
    if not settings.nta_api_key:
        raise RealtimeUnavailable("NTA_API_KEY is not set in .env")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers={"x-api-key": settings.nta_api_key})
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


class FeedCache:
    """One cached, rate-limit-friendly view of a single realtime feed."""

    def __init__(
        self,
        url: Callable[[], str],
        parse: Callable[[gtfs_realtime_pb2.FeedMessage], dict[str, Any]],
    ) -> None:
        self._url = url
        self._parse = parse
        self._snapshot: Snapshot | None = None
        self._next_attempt = 0.0
        self._lock = asyncio.Lock()

    async def get(self) -> tuple[Snapshot, bool]:
        """Return (snapshot, stale). Serves the cache for 60s; falls back to old data on failure."""
        async with self._lock:  # only one request refreshes the feed, the rest wait and reuse it
            now = time.monotonic()

            if self._snapshot and now - self._snapshot.fetched_mono < CACHE_TTL_SECONDS:
                return self._snapshot, False

            if now < self._next_attempt:  # recently failed: don't hammer NTA
                if self._snapshot:
                    return self._snapshot, True
                raise RealtimeUnavailable("NTA realtime feed is temporarily unavailable, retry shortly")

            try:
                feed = await fetch_feed(self._url())
            except RealtimeUnavailable:
                self._next_attempt = now + RETRY_BACKOFF_SECONDS
                if self._snapshot:
                    return self._snapshot, True
                raise

            self._snapshot = Snapshot(
                items=self._parse(feed),
                fetched_at=datetime.now(timezone.utc),
                fetched_mono=time.monotonic(),
            )
            
            return self._snapshot, False


_trip_updates = FeedCache(lambda: settings.nta_trip_updates_url, _parse_trips)
_vehicles = FeedCache(lambda: settings.nta_vehicles_url, _parse_vehicles)


async def get_snapshot() -> tuple[Snapshot, bool]:
    return await _trip_updates.get()


async def get_vehicles() -> tuple[Snapshot, bool]:
    return await _vehicles.get()