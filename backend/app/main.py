from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routes import (
    ai_insights,
    analytics,
    auth,
    dashboard,
    datasets,
    demand,
    inventory,
    models_perf,
    notifications,
    replenishment,
    reports,
    settings as settings_route,
    shipments,
)
from app.services.seed_service import ensure_seeded_and_trained
from app.utils.logging_config import setup_logging

app_settings = get_settings()
logger = setup_logging(app_settings.DEBUG)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing SupplyChain IQ database schema & ML models...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seeded_and_trained(db, force_retrain=False)
    finally:
        db.close()
    logger.info("SupplyChain IQ API ready.")
    yield


app = FastAPI(
    title="SupplyChain IQ API",
    description="AI-Powered Supply Chain Optimization, Forecasting, Risk & Explainability Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(demand.router)
app.include_router(inventory.router)
app.include_router(replenishment.router)
app.include_router(shipments.router)
app.include_router(analytics.router)
app.include_router(ai_insights.router)
app.include_router(datasets.router)
app.include_router(models_perf.router)
app.include_router(reports.router)
app.include_router(notifications.router)
app.include_router(settings_route.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "SupplyChain IQ API",
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "SupplyChain IQ"}
