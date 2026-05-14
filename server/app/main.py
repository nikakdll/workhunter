import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.favorites import router as favorites_router
from app.api.resume import router as resume_router
from app.db.models import Base
from app.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="WorkHunter API", lifespan=lifespan)

_cors_default = (
    "http://127.0.0.1:5173,http://localhost:5173,"
    "http://localhost,http://127.0.0.1,"
    "http://localhost:80,http://127.0.0.1:80"
)
_cors_origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", _cors_default).split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(favorites_router)
app.include_router(resume_router)


@app.get("/")
def root():
    return {"message": "WorkHunter API is running"}


@app.get("/health")
def health():
    return {"status": "ok"}