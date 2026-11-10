from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.routers.common import resolve_stop_or_http
from app.schemas.transit import LineOut
from app.services.line_matching import find_lines

router = APIRouter(prefix="/lines", tags=["lines"])


@router.get("", response_model=list[LineOut])
async def lines_between(
    origin: str = Query(description="origin stop: stop_code (e.g. 4771) or stop_id"),
    dest: str = Query(description="destination stop: stop_code (e.g. 3201) or stop_id"),
    session: AsyncSession = Depends(get_session),
):
    origin_stop = await resolve_stop_or_http(session, origin)
    dest_stop = await resolve_stop_or_http(session, dest)
    return await find_lines(session, origin_stop.stop_id, dest_stop.stop_id)