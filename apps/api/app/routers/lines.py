from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.schemas.transit import LineOut
from app.services.line_matching import find_lines
from app.services.stops import AmbiguousStop, StopNotFound, resolve_stop

router = APIRouter(prefix="/lines", tags=["lines"])


@router.get("", response_model=list[LineOut])
async def lines_between(
    origin: str = Query(description="origin stop: stop_code (e.g. 4771) or stop_id"),
    dest: str = Query(description="destination stop: stop_code (e.g. 3201) or stop_id"),
    session: AsyncSession = Depends(get_session),
):
    try:
        origin_stop = await resolve_stop(session, origin)
        dest_stop = await resolve_stop(session, dest)
    except StopNotFound as e:
        raise HTTPException(status_code=404, detail=f"Stop not found: {e.ref}")
    except AmbiguousStop as e:
        raise HTTPException(
            status_code=409,
            detail=f"Stop code {e.ref} matches several stops, use the stop_id instead",
        )
    return await find_lines(session, origin_stop.stop_id, dest_stop.stop_id)