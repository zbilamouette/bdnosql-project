from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI

from app.api.routes import router
from app.core.database import close_db, init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("swiftlink")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("Connecté à PostgreSQL et Redis.")
    yield
    await close_db()


app = FastAPI(
    title="SwiftLink",
    description=(
        "Raccourcisseur de liens. Les liens sont stockés dans PostgreSQL ; "
        "Redis garde une copie des adresses et compte les visites."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.include_router(router)
