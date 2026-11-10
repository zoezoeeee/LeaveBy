from dataclasses import asdict

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gtfs import GtfsStop
from app.schemas.transit import ArrivalOut, ArrivalsOut, StopOut
from app.services.arrivals import get_arrivals
from app.services.realtime import RealtimeUnavailable
from app.services.stops import AmbiguousStop, StopNotFound, resolve_stop


async def resolve_stop_or_http(session: AsyncSession, ref: str) -> GtfsStop:
    try:
        return await resolve_stop(session, ref)
    except StopNotFound as e:
        raise HTTPException(status_code=404, detail=f"Stop not found: {e.ref}")
    except AmbiguousStop as e:
        raise HTTPException(
            status_code=409,
            detail=f"Stop code {e.ref} matches several stops, use the stop_id instead",
        )


async def arrivals_response(
    session: AsyncSession, origin: GtfsStop, dest: GtfsStop, limit: int
) -> ArrivalsOut:
    try:
        result = await get_arrivals(session, origin.stop_id, dest.stop_id, limit)
    except RealtimeUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
    return ArrivalsOut(
        origin=StopOut.model_validate(origin),
        dest=StopOut.model_validate(dest),
        updated_at=result.updated_at,
        stale=result.stale,
        matched_live_trips=result.matched_live_trips,
        arrivals=[ArrivalOut(**asdict(a)) for a in result.arrivals],
    )