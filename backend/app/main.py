from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import router as auth_router
from app.api.routes.settings import router as settings_router
from app.api.routes.ws import router as ws_router
from app.db.session import engine, get_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("fastapi backend: starting up")
    yield
    # Cleanly close the connection pool on shutdown.
    await engine.dispose()
    print("fastapi backend: shutting down")


app = FastAPI(title="EasyEnglish Backend", lifespan=lifespan)

app.include_router(auth_router)
app.include_router(settings_router)
app.include_router(ws_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "fastapi-backend"}


@app.get("/health/db")
async def health_db(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "postgres"}
