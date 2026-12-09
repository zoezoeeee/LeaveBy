from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.transit import LineOut


class RouteWrite(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    origin: str = Field(description="stop_code (e.g. 4771) or stop_id")
    dest: str = Field(description="stop_code (e.g. 3201) or stop_id")


class RouteOut(BaseModel):
    id: int
    name: str
    origin_stop_id: str
    origin_stop_code: str | None
    origin_name: str
    dest_stop_id: str
    dest_stop_code: str | None
    dest_name: str
    created_at: datetime
    lines: list[LineOut]
