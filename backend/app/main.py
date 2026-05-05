from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.database import Base, engine
from app.migrate import apply_print_log_migrations
from app.routes import admin, auth, logs


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    apply_print_log_migrations(engine)
    yield


settings = get_settings()

app = FastAPI(title="Print Tracking API", lifespan=lifespan)

_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if _origins == ["*"]:
    cors_origins = ["*"]
else:
    cors_origins = _origins

# JSON-only API (no cookie auth). Keeping credentials off avoids browser issues when
# CORS_ORIGINS is * (dev) or when origins are listed explicitly (production).
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(logs.router)
app.include_router(admin.router)


@app.get("/", include_in_schema=False)
def root():
    """Opening http://127.0.0.1:8000/ in a browser goes to interactive API docs."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    return {"status": "ok"}
