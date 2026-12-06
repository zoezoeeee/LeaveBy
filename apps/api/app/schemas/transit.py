from typing import Literal
from pydantic import BaseModel, ConfigDict
from datetime import datetime

class StopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stop_id: str
    stop_code: str | None
    stop_name: str
    stop_lat: float
    stop_lon: float


class LineOut(BaseModel):
    line: str
    direction_id: int | None
    headsign: str | None
    trips: int

class BusPositionOut(BaseModel):
    latitude: float
    longitude: float
    source: Literal["gps", "next_stop"]
    bearing: float | None
    reported_at: datetime | None

class ArrivalOut(BaseModel):
    trip_id: str
    line: str
    headsign: str | None
    stops_away: int            # 0 = your stop is the bus's next stop
    minutes_away: int
    expected_time: datetime
    scheduled_time: datetime
    delay_seconds: int | None  # positive = late
    bus_position: BusPositionOut | None


class ArrivalsOut(BaseModel):
    origin: StopOut
    dest: StopOut
    updated_at: datetime       # when the live feed was fetched
    stale: bool                # true if the live feed couldn't be refreshed and old data is shown
    matched_live_trips: int    # diagnostic: how many candidate trips are in the live feed right now
    arrivals: list[ArrivalOut]              