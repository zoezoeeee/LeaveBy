from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models.gtfs import GtfsStop
from app.models.route import Route
from app.routers.common import arrivals_response, resolve_stop_or_http
from app.schemas.route import RouteCreate, RouteOut
from app.schemas.transit import ArrivalsOut
from app.services.line_matching import find_lines

router = APIRouter(prefix="/routes", tags=["routes"])


def _to_out(route: Route, lines: list[dict]) -> RouteOut:
    return RouteOut(
        id=route.id,
        name=route.name,
        origin_stop_id=route.origin_stop_id,
        origin_stop_code=route.origin_stop_code,
        origin_name=route.origin_name,
        dest_stop_id=route.dest_stop_id,
        dest_stop_code=route.dest_stop_code,
        dest_name=route.dest_name,
        created_at=route.created_at,
        lines=lines,
    )


@router.post("", response_model=RouteOut, status_code=201)
async def create_route(body: RouteCreate, session: AsyncSession = Depends(get_session)):
    origin = await resolve_stop_or_http(session, body.origin)
    dest = await resolve_stop_or_http(session, body.dest)
    if origin.stop_id == dest.stop_id:
        raise HTTPException(status_code=422, detail="Origin and destination must be different stops")

    lines = await find_lines(session, origin.stop_id, dest.stop_id)
    if not lines:
        raise HTTPException(
            status_code=422,
            detail=(
                f"No direct bus from {origin.stop_name} ({origin.stop_code}) "
                f"to {dest.stop_name} ({dest.stop_code}). "
                "Check the direction: each side of the road is a different stop."
            ),
        )

    route = Route(
        name=body.name.strip(),
        origin_stop_id=origin.stop_id,
        origin_stop_code=origin.stop_code,
        origin_name=origin.stop_name,
        dest_stop_id=dest.stop_id,
        dest_stop_code=dest.stop_code,
        dest_name=dest.stop_name,
    )
    session.add(route)
    await session.commit()
    await session.refresh(route)  # loads the server-generated created_at
    return _to_out(route, lines)


@router.get("", response_model=list[RouteOut])
async def list_routes(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Route).order_by(Route.id))
    routes = result.scalars().all()
    # Lines are computed on demand, never stored, so a timetable update can't leave stale data.
    # One cheap indexed query per saved route is fine at personal scale.
    return [
        _to_out(r, await find_lines(session, r.origin_stop_id, r.dest_stop_id))
        for r in routes
    ]


@router.delete("/{route_id}", status_code=204)
async def delete_route(route_id: int, session: AsyncSession = Depends(get_session)):
    route = await session.get(Route, route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="Route not found")
    await session.delete(route)
    await session.commit()


@router.get("/{route_id}/arrivals", response_model=ArrivalsOut)
async def route_arrivals(
    route_id: int,
    limit: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
):
    route = await session.get(Route, route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="Route not found")
    origin = await session.get(GtfsStop, route.origin_stop_id)
    dest = await session.get(GtfsStop, route.dest_stop_id)
    if origin is None or dest is None:
        raise HTTPException(
            status_code=409,
            detail="A saved stop no longer exists in the current timetable. Delete and re-create this route.",
        )
    return await arrivals_response(session, origin, dest, limit)