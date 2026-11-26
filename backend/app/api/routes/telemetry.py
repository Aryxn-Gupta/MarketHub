"""MarketHub Telemetry Ingestion API (Phase 3B).

Endpoints:
- POST /api/telemetry/events: Ingests market-level product demand events.
- POST /api/telemetry/search: Ingests market-level search demand events.

Strictly non-profiling, rate-limited, and validated against product visibility.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import rate_limit_auth
from app.db.session import get_db
from app.services.demand_telemetry_service import (
    ProductEventCreate,
    SearchEventCreate,
    demand_telemetry_service,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/api/telemetry/events",
    status_code=status.HTTP_200_OK,
    summary="Record market-level product demand event",
)
@rate_limit_auth("120/minute")
def record_product_demand_event(
    request: Request,
    payload: ProductEventCreate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Record an anonymous, market-level product interaction event.
    
    Validates product visibility, enforces idempotency, and filters bot signals.
    """
    return demand_telemetry_service.record_product_event(db, payload)


@router.post(
    "/api/telemetry/search",
    status_code=status.HTTP_200_OK,
    summary="Record market-level search demand event",
)
@rate_limit_auth("120/minute")
def record_search_demand_event(
    request: Request,
    payload: SearchEventCreate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Record an anonymous, market-level search query event.
    
    Sanitizes query input, redacts PII, and identifies zero-result demand.
    """
    return demand_telemetry_service.record_search_event(db, payload)
