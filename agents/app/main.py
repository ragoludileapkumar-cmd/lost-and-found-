from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routers import (
    admin,
    analytics,
    claims,
    found,
    handovers,
    health,
    identity,
    matching,
    messages,
    ownership,
    receipts,
)

settings = get_settings()

app = FastAPI(
    title="The Lost & Found Detective — Agent API",
    version="1.0.0",
    description="11-agent AI orchestration backend with Gemini + deterministic Demo Mode.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(identity.router)
app.include_router(claims.router)
app.include_router(found.router)
app.include_router(matching.router)
app.include_router(ownership.router)
app.include_router(messages.router)
app.include_router(handovers.router)
app.include_router(receipts.router)
app.include_router(analytics.router)
app.include_router(admin.router)

WEB_DIST_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
if (WEB_DIST_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST_DIR / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")
    index_file = WEB_DIST_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    raise HTTPException(status_code=404, detail="Frontend build not found")
