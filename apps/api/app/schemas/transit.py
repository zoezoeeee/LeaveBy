from pydantic import BaseModel, ConfigDict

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