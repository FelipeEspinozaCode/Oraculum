import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware

# Configuración de Rutas
root_path = Path(__file__).resolve().parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from ai.llm.observability.metrics import MetricsCollector
from api.auth.security import get_token_subject
from api.request_limits import RequestBodyLimitMiddleware
from infrastructure.config import settings
from infrastructure.db.database import Base, engine
from infrastructure.db.models.billing_model import (  # noqa: F401
    CreditLedgerEntryModel,
    CreditReservationModel,
    CreditWalletModel,
    PaymentOrderModel,
    WebhookEventModel,
)
from infrastructure.db.models.metrics_model import MetricsModel  # noqa: F401
from infrastructure.db.models.reading_model import ReadingModel  # noqa: F401
from infrastructure.db.models.user_model import UserModel  # noqa: F401 (registra tabla)
from infrastructure.logging import get_logger, install_access_log_redaction
from oraculum import SYSTEM_NAME, SYSTEM_VERSION, UnsupportedOracleDomainError
from services.observability.metrics_scheduler import MetricsScheduler
from services.security.rate_limiter import RateLimiter

install_access_log_redaction()

logger = get_logger("MainApp")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Iniciando {SYSTEM_NAME} v{SYSTEM_VERSION}...")
    Base.metadata.create_all(bind=engine)

    try:
        from services.engines.discovery import discover_engines

        discover_engines()
    except Exception:
        logger.exception(
            "El descubrimiento de motores falló; los motores core siguen disponibles."
        )

    scheduler = MetricsScheduler(interval_seconds=300)
    scheduler.start()
    yield
    scheduler.stop()
    logger.info("Apagando sistema...")


class RateLimitMiddleware(BaseHTTPMiddleware):
    EXEMPT_PATHS = {
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/favicon.ico",
    }
    EXEMPT_PREFIXES = ("/assets/", "/static/")

    def __init__(self, app):
        super().__init__(app)
        self.limiter = RateLimiter.instance()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (
            request.method in {"OPTIONS", "HEAD"}
            or path in self.EXEMPT_PATHS
            or path.startswith(self.EXEMPT_PREFIXES)
        ):
            return await call_next(request)

        subject = get_token_subject(request.headers.get("authorization"))
        client_ip = request.client.host if request.client else "unknown"
        rate_key = f"user:{subject}" if subject else f"ip:{client_ip}"
        if not self.limiter.check(rate_key):
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Límite de peticiones excedido. Intenta de nuevo en unos segundos."
                },
                headers={"Retry-After": str(self.limiter.window_seconds)},
            )
        return await call_next(request)


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        collector = MetricsCollector.instance()
        collector.increment_request()
        try:
            response = await call_next(request)
            if response.status_code >= 500:
                collector.record_error()
            return response
        except Exception:
            collector.record_error()
            raise
        finally:
            collector.decrement_request()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault(
            "X-Request-ID",
            request.headers.get("X-Request-ID") or str(uuid.uuid4()),
        )
        if request.url.scheme == "https":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


app = FastAPI(
    title=SYSTEM_NAME,
    version=SYSTEM_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.ENABLE_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_DOCS else None,
    openapi_url="/openapi.json" if settings.ENABLE_DOCS else None,
)

# --- MIDDLEWARE (el último añadido es el más externo) ---
app.add_middleware(
    RequestBodyLimitMiddleware, max_bytes=settings.MAX_REQUEST_BODY_BYTES
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestMetricsMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=False,  # usamos Bearer, no cookies
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Retry-After"],
)

# Registro de Rutas
from api.auth.routes import router as auth_router
from api.billing.routes import router as billing_router
from api.history.routes import router as history_router
from api.internal.metrics_router import router as metrics_router
from api.v1.endpoints.astrology import router as astrology_router
from api.v1.endpoints.numerology import router as numerology_router
from api.v1.endpoints.tarot import router as tarot_router

app.include_router(auth_router, prefix="/api/auth", tags=["Seguridad"])
app.include_router(billing_router, prefix="/api/v1", tags=["Créditos y pagos"])
app.include_router(tarot_router, prefix="/api/v1/tarot", tags=["Tarot"])
app.include_router(astrology_router, prefix="/api/v1/astrology", tags=["Astrología"])
app.include_router(numerology_router, prefix="/api/v1/numerology", tags=["Numerología"])
app.include_router(history_router, prefix="/api/v1/history", tags=["Historial"])
app.include_router(metrics_router, prefix="/api", tags=["Interno"])


@app.exception_handler(UnsupportedOracleDomainError)
async def unsupported_domain_handler(request: Request, exc: UnsupportedOracleDomainError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/", tags=["Sistema"])
async def root():
    return {"status": "online", "version": SYSTEM_VERSION}


@app.get("/health", tags=["Sistema"])
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        logger.exception("Health check: la base de datos no responde")
        database = "error"

    payload = {
        "status": "ok" if database == "ok" else "degraded",
        "version": SYSTEM_VERSION,
        "database": database,
    }
    return JSONResponse(status_code=200 if database == "ok" else 503, content=payload)
