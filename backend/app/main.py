from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_alerts import router as alerts_router
from app.api.routes_locations import router as locations_router
from app.api.routes_overview import router as overview_router
from app.config import settings
from app.db.session import async_session_maker, engine
from sqlalchemy import func, select

from app.models import Assessment, Base
from app.services.assessment import persist_assessments, seed_locations


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with async_session_maker() as session:
        await seed_locations(session)
        existing = await session.scalar(select(func.count()).select_from(Assessment))
        if not existing:
            await persist_assessments(session)
    yield
    await engine.dispose()


app = FastAPI(
    title="IGAD Early Warning API",
    description="Offline drought and flood early warning for the IGAD region, using vendored open climate data.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(overview_router)
app.include_router(locations_router)
app.include_router(alerts_router)


@app.get("/")
async def root():
    return {
        "name": "IGAD Early Warning API",
        "offline": True,
        "docs": "/docs",
    }
