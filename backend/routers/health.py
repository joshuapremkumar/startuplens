"""
StartupLens — Health check router.
"""

from fastapi import APIRouter
from config import get_settings

router = APIRouter()
settings = get_settings()


@router.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": "ok",
        "version": settings.app_version,
        "service": settings.app_name,
    }
