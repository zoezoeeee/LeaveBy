from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    origin_stop_id: Mapped[str] = mapped_column(String(50))
    origin_stop_code: Mapped[str | None] = mapped_column(String(20))
    origin_name: Mapped[str] = mapped_column(String(200))
    dest_stop_id: Mapped[str] = mapped_column(String(50))
    dest_stop_code: Mapped[str | None] = mapped_column(String(20))
    dest_name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )