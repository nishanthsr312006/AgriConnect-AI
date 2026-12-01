import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import socketio

from app.config import BACKEND_DIR, get_settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    admin,
    agent,
    auth,
    bidding,
    equipment,
    listings,
    market,
    notifications,
    rewards,
    wallet,
)
from app.services.market_intel import ensure_models_trained
from app.services.simulator import start_simulator, stop_simulator
from app.socketio_mgr import sio

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("agriconnect")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    uploads_dir = BACKEND_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        ensure_models_trained(db)
    except Exception as exc:
        logger.warning("ML model warmup skipped: %s", exc)
    finally:
        db.close()

    if settings.DEMO_MODE:
        start_simulator()
    logger.info("AgriConnect AI backend started (DEMO_MODE=%s)", settings.DEMO_MODE)
    yield
    stop_simulator()
    logger.info("AgriConnect AI backend shutting down")


fastapi_app = FastAPI(
    title="AgriConnect AI API",
    version="1.0.0",
    description="AI-powered farmer-to-buyer direct trading and live bidding platform",
    lifespan=lifespan,
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

uploads_path = BACKEND_DIR / "uploads"
uploads_path.mkdir(parents=True, exist_ok=True)
fastapi_app.mount("/uploads", StaticFiles(directory=str(uploads_path)), name="uploads")

fastapi_app.include_router(auth.router)
fastapi_app.include_router(listings.router)
fastapi_app.include_router(bidding.router)
fastapi_app.include_router(wallet.router)
fastapi_app.include_router(rewards.router)
fastapi_app.include_router(equipment.router)
fastapi_app.include_router(notifications.router)
fastapi_app.include_router(market.router)
fastapi_app.include_router(admin.router)
fastapi_app.include_router(agent.router)


@fastapi_app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "demo_mode": settings.DEMO_MODE,
        "llm_configured": bool(settings.GEMINI_API_KEY or settings.OPENAI_API_KEY),
    }


app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)
