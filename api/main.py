"""
AeroRisk FastAPI — serves quote, airport, and dashboard endpoints.
Pipeline loads once at startup via lifespan handler.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import pipeline
from api.routes import airports, quote, simulate, dashboard

@asynccontextmanager
async def lifespan(app: FastAPI):
    pipeline.load()
    yield

app = FastAPI(title="AeroRisk API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(airports.router, prefix="/api")
app.include_router(quote.router, prefix="/api")
app.include_router(simulate.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
