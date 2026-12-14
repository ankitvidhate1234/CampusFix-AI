"""FastAPI application entrypoint for CampusFix AI."""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.config import BASE_DIR, get_settings
from app.database import Base, SessionLocal, engine
from app.routers import ai, analytics, auth, colleges, complaints, notifications
from app.services.seed_service import seed_demo_data

settings = get_settings()
FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="Universal AI-Powered Multi-Tenant Smart Campus Management Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(colleges.router)
app.include_router(complaints.router)
app.include_router(ai.router)
app.include_router(analytics.router)
app.include_router(notifications.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "ai_mode": "gemini" if bool(settings.GEMINI_API_KEY) else "fallback",
        "demo_mode": settings.DEMO_MODE,
        "database_engine": "sqlite" if settings.DATABASE_URL.startswith("sqlite") else "postgresql",
    }


@app.get("/api/demo/info")
def demo_info():
    """Expose sample college codes and non-privileged demo guidance only when DEMO_MODE is active."""
    if not settings.DEMO_MODE:
        return {"demo_mode": False}
    return {
        "demo_mode": True,
        "note": "Demo mode is active with two isolated colleges. See README.md for full evaluation instructions.",
        "colleges": [
            {"code": "HIT01", "name": "Horizon Institute of Technology"},
            {"code": "SCE02", "name": "Sahyadri College of Engineering"},
        ],
    }


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/manifest.json")
def pwa_manifest():
    return FileResponse(FRONTEND_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
def pwa_service_worker():
    return FileResponse(FRONTEND_DIR / "sw.js", media_type="application/javascript")


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "CampusFix AI API is running. Visit /docs for OpenAPI documentation."}
