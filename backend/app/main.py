"""UZ Vision AI backend entrypoint."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .config import ROOT_DIR, settings
from .database import SessionLocal, init_db
from .director import recoverable_job_ids, schedule_job
from .providers import seed_registry
from .routers import auth, projects, system

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
)
logger = logging.getLogger("uzvision.app")

FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
MEDIA_DIR = Path(settings.media_dir)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_registry(db)
    finally:
        db.close()
    for job_id in recoverable_job_ids():
        schedule_job(job_id)
        logger.info("recovered job %s", job_id)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.7.0",
    description=(
        "Cloud-only autonomous AI filmmaking platform with a strict free-only "
        "financial policy. No local inference is required."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
_rate_lock = asyncio.Lock()


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    path = request.url.path
    limit = 15 if path.startswith("/api/auth") else 240
    window = 60.0
    now = time.monotonic()
    async with _rate_lock:
        bucket = _rate_buckets[ip]
        while bucket and now - bucket[0] > window:
            bucket.popleft()
        if len(bucket) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "So'rovlar soni chegaradan oshdi. Birozdan so'ng urinib ko'ring."},
            )
        bucket.append(now)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Serverda ichki xatolik yuz berdi. Maxfiy ma'lumotlar oshkor qilinmadi."},
    )


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(projects.router, prefix=settings.api_prefix)
app.include_router(system.router, prefix=settings.api_prefix)


@app.get(f"{settings.api_prefix}/health", tags=["health"])
def health() -> dict:
    db_ok = True
    try:
        db = SessionLocal()
        try:
            db.execute(select(1))
        finally:
            db.close()
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.app_name,
        "version": "0.7.0",
        "database": "ok" if db_ok else "error",
        "cloud_only": True,
        "local_inference": False,
        "policy": settings.policy_snapshot,
    }


app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
else:

    @app.get("/", include_in_schema=False)
    def build_hint() -> dict:
        return {
            "message": "Frontend hali build qilinmagan. `cd frontend && npm run build` bajaring.",
            "docs": "/docs",
            "health": f"{settings.api_prefix}/health",
        }
