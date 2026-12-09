"""FastAPI application entrypoint for NextGen RescueSwarm AI."""

from collections import defaultdict
from contextlib import asynccontextmanager
import time
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    agents_models,
    auth,
    dashboard,
    deliveries,
    emergency,
    incidents,
    notifications,
    partners,
    requests,
    routes,
    simulation,
    vehicles,
    warehouses,
)
from app.seed import seed_demo_data
from app.services.notification_service import ws_hub


# Simple in-memory sliding window rate limiter
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db, force_reset=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Autonomous Emergency Response & Supply Chain Logistics Swarm",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = [ts for ts in _rate_buckets[ip] if now - ts < 60.0]
        if len(bucket) >= settings.RATE_LIMIT_PER_MINUTE:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please wait briefly before retrying."},
            )
        bucket.append(now)
        _rate_buckets[ip] = bucket
    return await call_next(request)


app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

for r in [
    auth.router,
    dashboard.router,
    incidents.router,
    warehouses.router,
    vehicles.router,
    requests.router,
    deliveries.router,
    routes.router,
    emergency.router,
    agents_models.router,
    simulation.router,
    notifications.router,
    partners.router,
]:
    app.include_router(r)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "demo_mode": settings.DEMO_MODE,
    }


@app.websocket("/ws/live")
async def live_updates_ws(websocket: WebSocket):
    await ws_hub.connect(websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_hub.disconnect(websocket)
