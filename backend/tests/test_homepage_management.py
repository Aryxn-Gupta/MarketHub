"""Pytest suite for MarketHub Admin-Controlled Homepage Management System."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import sys
sys.path.insert(0, 'backend')

from main import app, get_db
from database import SessionLocal
from models import User, Product, Category, HomepageSection, HomepageSectionItem, AdminAuditLog
from auth import create_access_token


@pytest.fixture(scope="module")
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module")
def client(db_session: Session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def admin_token(db_session: Session):
    admin = db_session.query(User).filter(User.role == "ADMIN").first()
    assert admin is not None, "Admin user must exist in PostgreSQL"
    return create_access_token(admin.id)


@pytest.fixture(scope="module")
def buyer_token(db_session: Session):
    buyer = db_session.query(User).filter(User.role == "BUYER").first()
    assert buyer is not None, "Buyer user must exist in PostgreSQL"
    return create_access_token(buyer.id)


def test_public_homepage_endpoint(client: TestClient):
    """Test live public endpoint returns published sections sorted by display_order."""
    res = client.get("/api/homepage")
    assert res.status_code == 200
    data = res.json()
    assert "sections" in data
    assert data["is_published"] is True
    assert data["has_unpublished_changes"] is False

    sections = data["sections"]
    assert len(sections) > 0
    # Verify sorted by display_order
    orders = [s["display_order"] for s in sections]
    assert orders == sorted(orders)

    # Verify only enabled sections are returned
    for sec in sections:
        assert sec["is_enabled"] is True


def test_admin_homepage_authorization(client: TestClient, buyer_token: str, admin_token: str):
    """Test RBAC permission enforcement on admin homepage endpoints."""
    # 1. Unauthenticated request -> 401
    res_unauth = client.get("/api/admin/homepage")
    assert res_unauth.status_code == 401

    # 2. Buyer request -> 403 Forbidden
    res_buyer = client.get(
        "/api/admin/homepage",
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    assert res_buyer.status_code == 403

    # 3. Admin request -> 200 OK
    res_admin = client.get(
        "/api/admin/homepage",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_admin.status_code == 200
    data = res_admin.json()
    assert "sections" in data
    assert data["is_published"] is False


def test_admin_catalog_search(client: TestClient, admin_token: str):
    """Test searching real PostgreSQL catalog products for admin picker."""
    res = client.get(
        "/api/admin/homepage/catalog/products?limit=10",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 0
    assert len(data["items"]) > 0
    first = data["items"][0]
    assert "id" in first
    assert "name" in first
    assert "price" in first


def test_admin_catalog_categories(client: TestClient, admin_token: str):
    """Test fetching real PostgreSQL catalog categories for admin picker."""
    res = client.get(
        "/api/admin/homepage/catalog/categories",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    cats = res.json()
    assert len(cats) > 0
    assert "id" in cats[0]
    assert "name" in cats[0]


def test_admin_draft_publish_and_discard_lifecycle(client: TestClient, admin_token: str, db_session: Session):
    """Comprehensive test of draft edits, atomic publishing, audit logging, and discarding."""
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Ensure clean baseline
    client.post("/api/admin/homepage/discard-draft", headers=headers)

    # 2. Update section title in draft
    test_title = "Flash Deals & Limited Steals"
    res_update = client.put(
        "/api/admin/homepage/sections/deals",
        headers=headers,
        json={"title": test_title, "subtitle": "Curated daily bargains"},
    )
    assert res_update.status_code == 200
    assert res_update.json()["title"] == test_title

    # 3. Verify draft indicates unpublished changes
    res_draft = client.get("/api/admin/homepage", headers=headers)
    assert res_draft.json()["has_unpublished_changes"] is True

    # 4. Verify live public endpoint still returns original title
    res_pub_before = client.get("/api/homepage")
    deals_sec_before = next(s for s in res_pub_before.json()["sections"] if s["section_key"] == "deals")
    assert deals_sec_before["title"] != test_title

    # 5. Publish draft
    res_publish = client.post("/api/admin/homepage/publish", headers=headers)
    assert res_publish.status_code == 200
    assert res_publish.json()["has_unpublished_changes"] is False

    # 6. Verify audit log entry was created
    latest_log = db_session.query(AdminAuditLog).order_by(AdminAuditLog.id.desc()).first()
    assert latest_log is not None
    assert latest_log.action == "PUBLISH_HOMEPAGE"

    # 7. Verify live public endpoint now reflects published title
    res_pub_after = client.get("/api/homepage")
    deals_sec_after = next(s for s in res_pub_after.json()["sections"] if s["section_key"] == "deals")
    assert deals_sec_after["title"] == test_title

    # 8. Test Discard Draft
    # Make another change
    client.put(
        "/api/admin/homepage/sections/deals",
        headers=headers,
        json={"title": "This Title Will Be Discarded"},
    )
    res_draft2 = client.get("/api/admin/homepage", headers=headers)
    assert res_draft2.json()["has_unpublished_changes"] is True

    # Call discard draft
    res_discard = client.post("/api/admin/homepage/discard-draft", headers=headers)
    assert res_discard.status_code == 200
    assert res_discard.json()["has_unpublished_changes"] is False
    deals_sec_discarded = next(s for s in res_discard.json()["sections"] if s["section_key"] == "deals")
    assert deals_sec_discarded["title"] == test_title

    # Restore default title and publish
    client.put(
        "/api/admin/homepage/sections/deals",
        headers=headers,
        json={"title": "Deals of the Day", "subtitle": "Unbeatable flash discounts and limited-time savings"},
    )
    client.post("/api/admin/homepage/publish", headers=headers)
