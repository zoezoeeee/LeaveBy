from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gtfs import GtfsStop


class StopNotFound(Exception):
    def __init__(self, ref: str):
        self.ref = ref


class AmbiguousStop(Exception):
    def __init__(self, ref: str):
        self.ref = ref


async def resolve_stop(session: AsyncSession, ref: str) -> GtfsStop:
    """Accept either a stop_id or a stop_code and return the stop."""
    ref = ref.strip()

    # Look up the stop by its primary key (stop_id)
    stop = await session.get(GtfsStop, ref)
    if stop is not None:
        return stop

    # Fall back to searching by stop_code
    result = await session.execute(select(GtfsStop).where(GtfsStop.stop_code == ref))
    matches = result.scalars().all()
    if not matches:
        raise StopNotFound(ref)
    if len(matches) > 1:
        raise AmbiguousStop(ref)
    return matches[0]