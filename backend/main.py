"""
LLM Observability Application - Main Entry Point
FastAPI application with Datadog APM instrumentation.
"""

import logging
import os
import sys
from contextlib import asynccontextmanager

# Add parent directory to path to allow running from backend/
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from ddtrace import patch_all, tracer

from backend.config import config, Config, init_datadog
from backend.api import router

# Patch all supported libraries for automatic instrumentation
patch_all()

# Configure tracer using environment variables (works in Docker/K8s)
tracer.configure(
    hostname=Config.DD_AGENT_HOST,
    port=Config.DD_TRACE_AGENT_PORT,
)

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info(f"Starting {config.DD_SERVICE} v{config.DD_VERSION}")
    logger.info(f"Environment: {config.DD_ENV}")
    
    # Validate configuration
    Config.validate(strict=False)
    
    # Initialize Datadog
    init_datadog()
    
    logger.info("Application startup complete")
    yield
    # Shutdown
    logger.info("Shutting down application")


# Create FastAPI app
app = FastAPI(
    title="LLM Observability Application",
    description="Full-stack LLM app with Datadog observability",
    version=config.DD_VERSION,
    lifespan=lifespan
)

# CORS middleware - environment-aware
cors_origins = Config.get_cors_origins()
logger.info(f"CORS origins: {cors_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api", tags=["API"])

# Mount static files for frontend
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.APP_HOST,
        port=config.APP_PORT,
        reload=False
    )
