from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.routers.common import arrivals_response, resolve_stop_or_http
from app.schemas.transit import ArrivalsOut

router = APIRouter(prefix="/arrivals", tags=["arrivals"])


@router.get("", response_model=ArrivalsOut)
async def arrivals(
    origin: str = Query(description="origin stop: stop_code or stop_id"),
    dest: str = Query(description="destination stop: stop_code or stop_id"),
    limit: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
):
    origin_stop = await resolve_stop_or_http(session, origin)
    dest_stop = await resolve_stop_or_http(session, dest)
    return await arrivals_response(session, origin_stop, dest_stop, limit)