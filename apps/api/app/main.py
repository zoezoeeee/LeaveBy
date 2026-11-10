from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.routers import arrivals, lines, routes, stops

app = FastAPI(title="LeaveBy API")

app.include_router(stops.router)
app.include_router(lines.router)
app.include_router(routes.router)
app.include_router(arrivals.router)


@app.get("/health")
async def health(session: AsyncSession = Depends(get_session)):
    await session.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}