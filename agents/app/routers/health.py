from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "mode": "demo" if settings.is_demo_mode else "gemini",
        "gemini_model": settings.gemini_model,
        "embedding_model": settings.gemini_embedding_model,
    }
