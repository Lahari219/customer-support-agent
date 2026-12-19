"""FastAPI entrypoint for the Autonomous Customer Support Agent backend."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db.database import init_db_and_seed
from app.routers.api import router as api_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db_and_seed()
    yield


app = FastAPI(
    title=settings.app_name,
    description=(
        "Autonomous AI Customer Support Agent backend built with FastAPI, LangGraph, "
        "Groq LLM, SerpAPI, ElevenLabs (Labs API), and Vectorize Hindsight memory."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
def root():
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/api/health",
    }
