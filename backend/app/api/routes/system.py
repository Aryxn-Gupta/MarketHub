"""Platform health and system status router."""

from fastapi import APIRouter

router = APIRouter(tags=["System"])


@router.get("/")
def home():
    """Health check endpoint to verify backend server status."""
    return {"message": "MarketHub API is running"}

