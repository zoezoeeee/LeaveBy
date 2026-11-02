from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models.gtfs import GtfsStop
from app.schemas.transit import StopOut

router = APIRouter(prefix="/stops", tags=["stops"])


@router.get("/search", response_model=list[StopOut])
async def search_stops(
    q: str = Query(min_length=1),
    limit: int = Query(20, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
):
    q = q.strip()
    rank = case(
        (GtfsStop.stop_code == q, 0),                              # pole number match first
        (GtfsStop.stop_name.istartswith(q, autoescape=True), 1),   # then names starting with q
        else_=2,                                                   # then names containing q
    )

    stmt = (
        select(GtfsStop)
        .where(
            or_(
                GtfsStop.stop_code == q,
                GtfsStop.stop_name.icontains(q, autoescape=True),
            )
        )
        .order_by(rank, GtfsStop.stop_name, GtfsStop.stop_code)
        .limit(limit)
    )
    
    result = await session.execute(stmt)
    return result.scalars().all()