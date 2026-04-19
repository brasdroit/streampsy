from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import asyncio
import logging
import os

from .database import init_db
from .routers import accounts, sessions, profiles
from .monitor import MonitorDaemon

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("streampsy")

monitor_daemon = MonitorDaemon()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("Base de données initialisée")
    asyncio.create_task(monitor_daemon.run())
    logger.info("Daemon de surveillance démarré")
    yield
    monitor_daemon.stop()
    logger.info("Daemon arrêté")


app = FastAPI(title="Streampsy", version="1.0.0", lifespan=lifespan)

app.include_router(accounts.router)
app.include_router(sessions.router)
app.include_router(profiles.router)

# Servir le frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(os.path.join(frontend_path, "static")):
    app.mount("/static", StaticFiles(directory=os.path.join(frontend_path, "static")), name="static")


@app.get("/", include_in_schema=False)
async def root():
    return FileResponse(os.path.join(frontend_path, "index.html"))


@app.get("/profile/{account_id}", include_in_schema=False)
async def profile_page(account_id: str):
    return FileResponse(os.path.join(frontend_path, "profile.html"))


@app.get("/accounts/{rest:path}", include_in_schema=False)
@app.get("/session/{rest:path}", include_in_schema=False)
async def spa_fallback(rest: str = ""):
    return FileResponse(os.path.join(frontend_path, "index.html"))


@app.get("/api/health")
async def health():
    return {"status": "ok", "monitoring": monitor_daemon.is_running}
