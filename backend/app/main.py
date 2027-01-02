from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.classification import router as classification_router
from app.api.projects import router as projects_router
from app.api.auth import router as auth_router
from app.auth.database import init_db
from app.config import settings

app = FastAPI(
    title="SeedForge API",
    description="AI Database Seeding Agent",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects_router)
app.include_router(classification_router)
app.include_router(auth_router)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health():
    return {"status": "ok", "service": "seedforge"}
