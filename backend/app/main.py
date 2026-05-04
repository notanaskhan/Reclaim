from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging, get_logger

settings = get_settings()
configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("ReClaim API starting", version=settings.app_version, env=settings.app_env)
    yield
    logger.info("ReClaim API shutting down")


app = FastAPI(
    title="ReClaim API",
    description="AI-native prior authorisation intelligence for UAE health insurance.",
    version=settings.app_version,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

_dev_origins = ["http://localhost:3000", "http://localhost:3004"]
_extra_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_dev_origins + _extra_origins if settings.is_development else _extra_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
from backend.app.api import auth, prior_auth, authorisations, analytics, admin  # noqa: E402

app.include_router(auth.router, prefix="/api/v1")
app.include_router(prior_auth.router, prefix="/api/v1")
app.include_router(authorisations.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["system"])
async def health():
    from backend.app.services.health import get_health_status
    return await get_health_status()
