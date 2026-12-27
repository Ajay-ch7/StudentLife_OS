import asyncio
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import academic, agent, approvals, briefing, calendar, dsa, inbox, opportunities, orchestrator, profile, resources, tasks, telegram, tools
from app.core.config import FRONTEND_DIST, ensure_data_directories, get_settings
from app.core.exceptions import unhandled_exception_handler
from app.core.logging import configure_logging
from app.core.rate_limit import limit_ai_usage
from app.db.database import init_db
from app.integrations.gemini_client import GeminiClient
from app.services.leetcode_watcher_service import leetcode_watcher_service
from app.services.realtime_sync_service import realtime_sync_service
from app.services.telegram_bot_listener import telegram_bot_listener

configure_logging()
ensure_data_directories()
init_db()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    polling_task = None
    sync_task = None
    leetcode_task = None
    if telegram_bot_listener.is_configured and settings.public_url.startswith("https://"):
        await telegram_bot_listener.register_webhook()
    elif telegram_bot_listener.is_configured and settings.telegram_polling_enabled:
        polling_task = asyncio.create_task(telegram_bot_listener.start_polling())
    
    # The public demo has no personal accounts to poll.
    if not settings.demo_mode:
        sync_task = asyncio.create_task(realtime_sync_service.start_periodic_sync())
        leetcode_task = asyncio.create_task(leetcode_watcher_service.start_periodic_sync())

    yield

    if polling_task:
        telegram_bot_listener.stop()
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            pass

    if sync_task:
        realtime_sync_service.stop()
        sync_task.cancel()
        try:
            await sync_task
        except asyncio.CancelledError:
            pass

    if leetcode_task:
        leetcode_watcher_service.stop()
        leetcode_task.cancel()
        try:
            await leetcode_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="Student Life OS API", version="0.1.0", lifespan=lifespan)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",") if origin.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(profile.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(calendar.router, prefix="/api/v1")
app.include_router(inbox.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])
app.include_router(briefing.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])
app.include_router(tools.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])
app.include_router(agent.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])
app.include_router(approvals.router, prefix="/api/v1")
app.include_router(academic.router, prefix="/api/v1")
app.include_router(opportunities.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])
app.include_router(dsa.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])
app.include_router(resources.router, prefix="/api/v1")
app.include_router(telegram.router, prefix="/api/v1")
app.include_router(orchestrator.router, prefix="/api/v1", dependencies=[Depends(limit_ai_usage)])


@app.get("/api/v1/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "student-life-os-backend"}


@app.get("/api/v1/ready")
def ready_check() -> dict[str, str]:
    return {"status": "ready"}


@app.get("/api/v1/config")
def public_config() -> dict[str, bool]:
    """Runtime mode, so the UI can say when it is a demo or running without a real model."""
    settings = get_settings()
    return {"demo_mode": settings.demo_mode, "ai_enabled": settings.gemini_configured, "ai_unavailable": GeminiClient.recently_failed()}


# In production the API serves the built website, so both share one origin.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="website")
