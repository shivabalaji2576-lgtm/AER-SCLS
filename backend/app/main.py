"""FastAPI application entrypoint for NextGen RescueSwarm AI."""

from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
import time
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from sqlalchemy import inspect as sa_inspect, text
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


def _apply_safe_sqlite_column_migrations() -> None:
    """Safely add newly introduced columns on pre-existing SQLite files without data loss."""
    if not settings.DATABASE_URL.startswith("sqlite"):
        return
    migrations = [
        ("inventory_items", "expiry_date", "VARCHAR(32)"),
        ("vehicles", "fuel_pct", "INTEGER NOT NULL DEFAULT 92"),
        ("supply_requests", "requesting_org", "VARCHAR(120) NOT NULL DEFAULT 'District Relief Desk'"),
        ("supply_requests", "required_by", "VARCHAR(64)"),
    ]
    inspector = sa_inspect(engine)
    with engine.begin() as conn:
        for table, col, col_def in migrations:
            if inspector.has_table(table):
                existing = {c["name"] for c in inspector.get_columns(table)}
                if col not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _apply_safe_sqlite_column_migrations()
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
    allow_origin_regex=r"https://(.*\.onrender\.com|.*\.github\.io|.*\.vercel\.app)",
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
    warehouses.inventory_router,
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


_DIST_CANDIDATES = [
    Path(__file__).resolve().parent.parent.parent / "frontend" / "dist",
    Path(__file__).resolve().parent.parent / "static_dist",
]
_FRONTEND_DIST = next((p for p in _DIST_CANDIDATES if p.is_dir() and (p / "index.html").is_file()), None)
if _FRONTEND_DIST is not None:
    if (_FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="frontend_assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "uploads/", "ws/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = _FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
else:

    @app.get("/")
    def api_root_status():
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "full_name": settings.APP_FULL_NAME,
            "docs": "/docs",
            "health": "/api/health",
        }
