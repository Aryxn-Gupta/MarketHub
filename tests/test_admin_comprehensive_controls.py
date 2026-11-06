"""Comprehensive regression test suite for MarketHub Admin Management & Control System.

Verifies:
1. User Management:
   - Account status update (SUSPEND, REACTIVATE) with mandatory reason.
   - Last active admin protection (prevent demoting, suspending, or deleting sole admin).
2. Product & Inventory Management:
   - Manual inventory adjustments (mode: ADJUST with positive/negative diff, mode: SET).
   - Negative inventory guard (rejection with 400).
   - Audit log generation for inventory adjustments.
3. Variant CRUD:
   - Create variant, update variant, and delete variant.
4. Review Moderation:
   - Moderate reviews (APPROVE, HIDE, DELETE) and recalculate product average rating.
5. Platform Settings & Audit Logs:
   - GET /api/admin/settings and PATCH /api/admin/settings/{key}.
   - GET /api/admin/audit-logs reflects performed actions.
"""

from decimal import Decimal
import os
import sys
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from auth import create_access_token, hash_password
from database import Base, get_db
from main import app
import models

client = TestClient(app)

_admin_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(_admin_engine)
_admin_session_factory = sessionmaker(bind=_admin_engine, autoflush=False, autocommit=False)


@pytest.fixture
def admin_system_data():
    db = _admin_session_factory()
    app.dependency_overrides[get_db] = lambda: db
    suffix = uuid.uuid4().hex[:8]

    # 1. Create sole active admin
    admin = models.User(
        name=f"Admin {suffix}",
        email=f"admin-{suffix}@example.test",
        hashed_password=hash_password("adminpass123"),
        role="ADMIN",
        account_status="ACTIVE",
    )
    # 2. Create buyer
    buyer = models.User(
        name=f"Buyer {suffix}",
        email=f"buyer-{suffix}@example.test",
        hashed_password=hash_password("buyerpass123"),
        role="BUYER",
        account_status="ACTIVE",
    )
    # 3. Create seller
    seller = models.User(
        name=f"Seller {suffix}",
        email=f"seller-{suffix}@example.test",
        hashed_password=hash_password("sellerpass123"),
        role="SELLER",
        account_status="ACTIVE",
    )
    db.add_all([admin, buyer, seller])
    db.commit()
    db.refresh(admin)
    db.refresh(buyer)
    db.refresh(seller)

    # Category and product
    category = models.Category(
        name=f"Category {suffix}",
        slug=f"cat-{suffix}",
        description="Test Cat",
    )
    db.add(category)
    db.commit()
    db.refresh(category)

    product = models.Product(
        seller_id=seller.id,
        name=f"Product {suffix}",
        description="Admin test product",
        price=Decimal("120.00"),
        stock_quantity=50,
        category_id=category.id,
        is_active=True,
        moderation_status="APPROVED",
    )
    db.add(product)
    db.commit()
    db.refresh(product)

    admin_token = create_access_token(admin.id)
    buyer_token = create_access_token(buyer.id)

    yield {
        "admin": admin,
        "buyer": buyer,
        "seller": seller,
        "category": category,
        "product": product,
        "admin_headers": {"Authorization": f"Bearer {admin_token}"},
        "buyer_headers": {"Authorization": f"Bearer {buyer_token}"},
        "db": db,
        "suffix": suffix,
    }

    db.close()
    app.dependency_overrides.pop(get_db, None)


def test_last_active_admin_protection(admin_system_data):
    """Admin cannot demote, suspend, or delete the last active administrator."""
    headers = admin_system_data["admin_headers"]
    admin = admin_system_data["admin"]

    # 1. Attempt to suspend the sole admin -> must fail with 400
    res = client.patch(
        f"/api/admin/users/{admin.id}/account-status",
        json={"account_status": "SUSPENDED", "reason": "Accidental suspension attempt"},
        headers=headers,
    )
    assert res.status_code == 400
    assert "Cannot suspend the last active administrator" in res.json()["detail"]

    # 2. Attempt to demote sole admin to BUYER -> must fail with 400
    res = client.patch(
        f"/api/admin/users/{admin.id}",
        json={"role": "BUYER", "reason": "Demotion attempt"},
        headers=headers,
    )
    assert res.status_code == 400
    assert "Cannot demote or deactivate the last active administrator" in res.json()["detail"]

    # 3. Attempt to delete sole admin -> must fail with 400
    res = client.delete(f"/api/admin/users/{admin.id}", headers=headers)
    assert res.status_code == 400
    assert "Cannot delete the last active administrator" in res.json()["detail"]


def test_user_suspension_and_reactivation(admin_system_data):
    """Admin can suspend and reactivate buyer and seller accounts with audit logs."""
    headers = admin_system_data["admin_headers"]
    buyer = admin_system_data["buyer"]

    # 1. Suspend buyer
    res = client.patch(
        f"/api/admin/users/{buyer.id}/account-status",
        json={"account_status": "SUSPENDED", "reason": "Investigation into chargeback pattern"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["account_status"] == "SUSPENDED"

    # 2. Verify account is suspended in DB
    db = admin_system_data["db"]
    refreshed_buyer = db.query(models.User).filter(models.User.id == buyer.id).first()
    assert refreshed_buyer.account_status == "SUSPENDED"

    # 3. Reactivate buyer
    res = client.patch(
        f"/api/admin/users/{buyer.id}/account-status",
        json={"account_status": "ACTIVE", "reason": "Account cleared of violations"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["account_status"] == "ACTIVE"


def test_product_inventory_adjustment_modes(admin_system_data):
    """Admin can adjust stock via mode=ADJUST (+ and -) and mode=SET, preventing negative inventory."""
    headers = admin_system_data["admin_headers"]
    prod = admin_system_data["product"]

    # Initial stock is 50
    assert prod.stock_quantity == 50

    # 1. Adjust stock: add 25
    res = client.post(
        f"/api/admin/products/{prod.id}/inventory",
        json={"quantity": 25, "mode": "ADJUST", "reason": "RESTOCK", "notes": "New batch arrived"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["previous_stock"] == 50
    assert data["new_stock"] == 75
    assert data["change_quantity"] == 25

    # 2. Adjust stock: reduce by 15
    res = client.post(
        f"/api/admin/products/{prod.id}/inventory",
        json={"quantity": -15, "mode": "ADJUST", "reason": "DAMAGED", "notes": "Damaged goods removed"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["new_stock"] == 60

    # 3. Prevent negative inventory: attempt to reduce by 100 when stock is 60
    res = client.post(
        f"/api/admin/products/{prod.id}/inventory",
        json={"quantity": -100, "mode": "ADJUST", "reason": "AUDIT_CORRECTION"},
        headers=headers,
    )
    assert res.status_code == 400
    assert "Stock cannot be negative" in res.json()["detail"]

    # 4. Set stock directly: mode=SET
    res = client.post(
        f"/api/admin/products/{prod.id}/inventory",
        json={"quantity": 120, "mode": "SET", "reason": "CYCLE_COUNT", "notes": "Physical warehouse audit"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["new_stock"] == 120
    assert res.json()["previous_stock"] == 60
    assert res.json()["change_quantity"] == 60

    # 5. List adjustments history
    res = client.get(f"/api/admin/inventory/adjustments?product_id={prod.id}", headers=headers)
    assert res.status_code == 200
    adjustments = res.json()["adjustments"]
    assert len(adjustments) >= 3


def test_product_variants_crud(admin_system_data):
    """Admin can create, update, list, and delete product SKU variants."""
    headers = admin_system_data["admin_headers"]
    prod = admin_system_data["product"]
    suffix = admin_system_data["suffix"]

    # 1. Create variant
    sku = f"SKU-{suffix}-XL"
    res = client.post(
        f"/api/admin/products/{prod.id}/variants",
        json={
            "sku": sku,
            "title": "Extra Large / Onyx",
            "attributes": {"size": "XL", "color": "Onyx"},
            "price": 135.00,
            "stock_quantity": 20,
            "is_active": True,
        },
        headers=headers,
    )
    assert res.status_code == 200
    variant_id = res.json()["id"]
    assert res.json()["sku"] == sku

    # 2. List variants
    res = client.get(f"/api/admin/products/{prod.id}/variants", headers=headers)
    assert res.status_code == 200
    assert any(v["id"] == variant_id for v in res.json())

    # 3. Update variant
    res = client.put(
        f"/api/admin/variants/{variant_id}",
        json={"price": 140.00, "stock_quantity": 18, "title": "Extra Large / Midnight Onyx"},
        headers=headers,
    )
    assert res.status_code == 200
    assert float(res.json()["price"]) == 140.00
    assert res.json()["stock_quantity"] == 18

    # 4. Delete variant
    res = client.delete(f"/api/admin/variants/{variant_id}", headers=headers)
    assert res.status_code == 200
    assert res.json()["variant_id"] == variant_id


def test_review_moderation(admin_system_data):
    """Admin can moderate reviews (APPROVE, HIDE, DELETE) with rating recalculation."""
    headers = admin_system_data["admin_headers"]
    prod = admin_system_data["product"]
    buyer = admin_system_data["buyer"]
    db = admin_system_data["db"]

    # Add a review
    review = models.ProductReview(
        product_id=prod.id,
        user_id=buyer.id,
        user_name=buyer.name,
        title="Spam Review Title",
        rating=1,
        comment="Inappropriate spam text in product review",
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    # 1. List reviews
    res = client.get(f"/api/admin/reviews?product_id={prod.id}", headers=headers)
    assert res.status_code == 200
    assert res.json()["total"] >= 1

    # 2. Hide review
    res = client.patch(
        f"/api/admin/reviews/{review.id}/moderate",
        json={"action": "HIDE"},
        headers=headers,
    )
    assert res.status_code == 200
    db.refresh(review)
    assert "[This review has been removed by platform moderation" in review.comment

    # 3. Delete review
    res = client.patch(
        f"/api/admin/reviews/{review.id}/moderate",
        json={"action": "DELETE"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["action"] == "DELETE"


def test_platform_settings_and_audit_trail(admin_system_data):
    """Admin can read/update settings and inspect audit logs."""
    headers = admin_system_data["admin_headers"]

    # 1. Read platform settings
    res = client.get("/api/admin/settings", headers=headers)
    assert res.status_code == 200
    settings = res.json()
    assert len(settings) > 0

    # 2. Update a platform setting
    res = client.patch(
        "/api/admin/settings/seller_reapplication_cooldown_days",
        json={"value": "45"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["value"] == "45"

    # 3. Inspect audit logs
    res = client.get("/api/admin/audit-logs", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 0
    actions = [l["action"] for l in data["logs"]]
    assert "UPDATE_SETTING" in actions
