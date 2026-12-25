

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# ── Core database objects ─────────────────────────────────────────────────────
from app.database import engine, AsyncSessionLocal, Base

# ── Model side-effect imports — MUST happen before create_all ─────────────────
# SQLAlchemy only creates a table if its model class has been imported first.
# These imports have no other purpose — the noqa silences the linter.
import app.userauth.models      # noqa: F401
import app.projects.models      # noqa: F401
import app.documents.models     # noqa: F401
import app.patterns.models      # noqa: F401

# ── Routers ───────────────────────────────────────────────────────────────────
from app.userauth.router import router as auth_router
from app.projects.router import router as projects_router
from app.documents.router import router as documents_router
from app.patterns.router import router as patterns_router
from app.runs.router import router as runs_router
from app.runs.models import Run, RunEvent  
# ── Pattern KB seeder ─────────────────────────────────────────────────────────
from app.patterns.seeds import seed_patterns

# ── Embedding model warm-up ───────────────────────────────────────────────────
# Load the sentence-transformer at startup so the first API call is not slow.
from app.patterns.embeddings import get_embedding_model

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Lifespan
# ─────────────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):

    # ── STARTUP ───────────────────────────────────────────────────────────────

    logger.info("=== AI Agent Factory starting up ===")

    # 1. Create all database tables (idempotent — skips existing tables)
    logger.info("Running database migrations (create_all)...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ready.")

    # 2. Warm up the sentence-transformer model so it is loaded before
    #    the first request arrives. This prevents a 3-second delay on
    #    the first /patterns/search call.
    logger.info("Loading sentence-transformer embedding model...")
    get_embedding_model()   # blocks until model is loaded into memory
    logger.info("Embedding model ready.")

    # 3. Seed the Pattern Knowledge Base (idempotent — skips existing names)
    logger.info("Seeding Pattern Knowledge Base...")
    async with AsyncSessionLocal() as db:
        await seed_patterns(db)
    logger.info("Pattern KB ready.")

    logger.info("=== Startup complete — application is ready ===")

    yield   # application is running

    # ── SHUTDOWN ──────────────────────────────────────────────────────────────

    logger.info("=== AI Agent Factory shutting down ===")
    await engine.dispose()
    logger.info("Database engine disposed.")


# ─────────────────────────────────────────────────────────────────────────────
# Application
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AI Agent Factory",
    version="0.2.0",
    description=(
        "Backend-only AI agent factory that turns BRD/PRD/TRD documents "
        "into working code through three sequential agentic workflows."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Router registration
# ─────────────────────────────────────────────────────────────────────────────

app.include_router(auth_router,      prefix="/auth",     tags=["Auth"])
app.include_router(projects_router,  prefix="/projects", tags=["Projects"])
app.include_router(documents_router, prefix="/projects", tags=["Documents"])
app.include_router(patterns_router)  # /patterns prefix defined inside the router
app.include_router(runs_router)


# ─────────────────────────────────────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/healthz", tags=["Health"], summary="Health check")
async def health():
    from app.patterns.chroma import chroma_health_check
    chroma_status = chroma_health_check()
    return {
        "status": "ok",
        "version": "0.2.0",
        "chroma": chroma_status,
    }
