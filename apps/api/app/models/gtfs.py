from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Double, Float, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class GtfsStop(Base):
    __tablename__ = "gtfs_stops"

    stop_id: Mapped[str] = mapped_column(String, primary_key=True)
    stop_code: Mapped[str | None] = mapped_column(String, index=True)
    stop_name: Mapped[str] = mapped_column(String)
    stop_lat: Mapped[float] = mapped_column(Float)
    stop_lon: Mapped[float] = mapped_column(Float)


class GtfsRoute(Base):
    __tablename__ = "gtfs_routes"

    route_id: Mapped[str] = mapped_column(String, primary_key=True)
    agency_id: Mapped[str | None] = mapped_column(String)
    route_short_name: Mapped[str] = mapped_column(String, index=True)
    route_long_name: Mapped[str | None] = mapped_column(String)


class GtfsTrip(Base):
    __tablename__ = "gtfs_trips"

    trip_id: Mapped[str] = mapped_column(String, primary_key=True)
    route_id: Mapped[str] = mapped_column(String, index=True)
    service_id: Mapped[str] = mapped_column(String)
    direction_id: Mapped[int | None] = mapped_column(Integer)
    trip_headsign: Mapped[str | None] = mapped_column(String)


class GtfsStopTime(Base):
    __tablename__ = "gtfs_stop_times"

    trip_id: Mapped[str] = mapped_column(String, primary_key=True)
    stop_sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    stop_id: Mapped[str] = mapped_column(String)
    arrival_time: Mapped[str | None] = mapped_column(String)
    departure_time: Mapped[str | None] = mapped_column(String)

    __table_args__ = (
        Index("ix_gtfs_stop_times_stop_trip", "stop_id", "trip_id", "stop_sequence"),
    )

class GtfsImport(Base):
    __tablename__ = "gtfs_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_url: Mapped[str] = mapped_column(String)
    sha256: Mapped[str] = mapped_column(String)
    etag: Mapped[str | None] = mapped_column(String)
    stop_times_rows: Mapped[int | None] = mapped_column(BigInteger)
    stop_times_copy_seconds: Mapped[float | None] = mapped_column(Double)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
