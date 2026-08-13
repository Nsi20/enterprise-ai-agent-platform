"""FastAPI Application Gateway Entrypoint for Nexora Platform v1.1.

Middleware stack (outer → inner):
    TenantMiddleware   — JWT verification, RequestContext injection
    CORSMiddleware     — Origin control
    Route Handlers
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.logging import logger
from app.api.v1.router_api import router as v1_router
from app.tenancy.middleware import TenantMiddleware

app = FastAPI(
    title=settings.APP_NAME,
    description="Control Plane API Gateway — Nexora Enterprise AI Agent Platform",
    version=settings.APP_VERSION,
)

# ── Middleware Stack ───────────────────────────────────────────────────────────
# Registration order matters: last registered = outermost (runs first).
# TenantMiddleware must run before route handlers — register it last.

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.add_middleware(TenantMiddleware)

# ── API Routers ────────────────────────────────────────────────────────────────
app.include_router(v1_router)

# ── Static Files ───────────────────────────────────────────────────────────────
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def serve_control_plane():
    """Serve the interactive Nexora Control Plane Dashboard."""
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Nexora Enterprise AI Platform API Gateway", "version": settings.APP_VERSION}


@app.get("/health")
async def health_check():
    """Health check endpoint — public, no auth required."""
    logger.info("Health check queried.")
    return {
        "status":      "online",
        "platform":    settings.APP_NAME,
        "version":     settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.API_HOST, port=settings.API_PORT, reload=True)
