"""Public homepage layout router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db
from app.models.homepage import HomepageSection
from app.schemas.homepage import HomepageConfigResponse
from app.services.homepage_service import (
    init_homepage_sections,
    serialize_homepage_section,
    _homepage_serialization_batch,
)

router = APIRouter(tags=["Homepage"])


@router.get("/api/homepage", response_model=HomepageConfigResponse)
def get_public_homepage(db: Session = Depends(get_db)):
    """Public endpoint to get live published homepage layout and curated items."""
    init_homepage_sections(db)
    pub_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == True, HomepageSection.is_enabled == True)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    batch = _homepage_serialization_batch(db, pub_sections, is_public=True)
    serialized_sections = [serialize_homepage_section(db, s, is_public=True, **batch[s.id]) for s in pub_sections]

    latest_pub = (
        db.query(func.max(HomepageSection.updated_at))
        .filter(HomepageSection.is_published == True)
        .scalar()
    )
    return HomepageConfigResponse(
        sections=serialized_sections,
        is_published=True,
        has_unpublished_changes=False,
        published_at=latest_pub,
    )

