from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from .database.connection import init_db
from .api import feeders, supply, optimization, history

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("rural_power")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB schema if not already present
    try:
        init_db()
        logger.info("Database connection and schema verified.")
    except Exception as e:
        logger.error(f"Error during database initialization: {e}")
    yield


app = FastAPI(
    title="Smart Rural Load Shedding Optimization System",
    description="AI-driven fair power allocation and intelligent load shedding decision-support API.",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for local Vite frontend and general access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(feeders.router)
app.include_router(supply.router)
app.include_router(optimization.router)
app.include_router(history.router)


@app.get("/")
def root():
    return {
        "system": "Smart Rural Load Shedding Optimization System",
        "status": "OPERATIONAL",
        "version": "1.0.0",
        "docs_url": "/docs",
    }


@app.get("/api/health")
def health_check():
    return {"status": "ok", "timestamp": "healthy"}
