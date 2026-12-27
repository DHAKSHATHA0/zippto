"""FastAPI application entry point for Zippto 2.0 Multi-Tenant SaaS."""

from contextlib import asynccontextmanager
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api import (
    actions,
    auth,
    businesses,
    datasets,
    demand,
    health,
    inventory,
    memberships,
    onboarding,
    product_analytics,
    profit_radar,
    profitability,
    stores,
    subscriptions,
)
from backend.core.config import get_settings
from backend.core.exceptions import ZipptoSaaSError
from backend.core.logging_config import (
    configure_logging,
    request_id_var,
    runtime_metrics,
    tenant_id_var,
)
from backend.database.connection import get_db, init_db
from backend.services.subscription_service import SubscriptionService
from backend.services.tenant_service import ensure_demo_workspace

logger = configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()
    init_db()
    db_gen = get_db()
    db = next(db_gen)
    try:
        SubscriptionService.ensure_default_plans(db)
        ensure_demo_workspace(db)
    finally:
        db_gen.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description="Multi-tenant Retail Profit Intelligence SaaS API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def observability_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        tok_req = request_id_var.set(req_id)
        biz_id = request.path_params.get("business_id", "-") if hasattr(request, "path_params") else "-"
        tok_biz = tenant_id_var.set(biz_id or "-")
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            runtime_metrics.record(response.status_code, latency_ms)
            response.headers["X-Request-ID"] = req_id
            logger.info(
                f"{request.method} {request.url.path} -> {response.status_code} ({latency_ms:.1f}ms)",
            )
            return response
        except Exception:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            runtime_metrics.record(500, latency_ms)
            logger.exception(f"Unhandled error on {request.method} {request.url.path}")
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error.", "request_id": req_id},
                headers={"X-Request-ID": req_id},
            )
        finally:
            request_id_var.reset(tok_req)
            tenant_id_var.reset(tok_biz)

    @app.exception_handler(ZipptoSaaSError)
    async def saas_exception_handler(_: Request, exc: ZipptoSaaSError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    prefix = "/api/v1"
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(businesses.router, prefix=prefix)
    app.include_router(stores.router, prefix=prefix)
    app.include_router(memberships.router, prefix=prefix)
    app.include_router(subscriptions.router, prefix=prefix)
    app.include_router(onboarding.router, prefix=prefix)
    app.include_router(datasets.router, prefix=prefix)
    app.include_router(product_analytics.router, prefix=prefix)
    app.include_router(profit_radar.router, prefix=prefix)
    app.include_router(profitability.router, prefix=prefix)
    app.include_router(demand.router, prefix=prefix)
    app.include_router(inventory.router, prefix=prefix)
    app.include_router(actions.router, prefix=prefix)
    return app


app = create_app()
