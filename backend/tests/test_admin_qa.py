"""Automated QA Test Suite for MarketHub Admin Dashboard:
1. Admin RBAC & Access Control (get_current_admin strictly requires role == 'ADMIN')
2. Category Management CRUD & Deletion with Audit Logging
3. Review Moderation (Hide & Delete) with Audit Logging
4. User Account Suspension & Reactivation with Audit Logging
5. Inventory Stock Adjustment (ADJUST & SET) with Audit Logging
6. Platform Settings Persistence & Audit Logging
"""

import sys
import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import HTTPException

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import Base
from app.models.user import User, SellerApplication
from app.models.product import Category, Product, ProductReview, InventoryAdjustment
from app.models.admin import AdminAuditLog, PlatformSetting
from app.core.dependencies import get_current_admin
from app.api.routes.admin import (
    create_admin_category,
    update_admin_category,
    delete_admin_category,
    moderate_admin_review,
    update_admin_user_account_status,
    adjust_admin_product_inventory,
    update_admin_platform_setting,
)
from app.schemas.base import (
    AdminCategoryCreate,
    AdminCategoryUpdate,
    AdminReviewModerationPayload,
    AdminAccountStatusUpdate,
    AdminInventoryAdjustRequest,
    PlatformSettingUpdate,
)


@pytest.fixture(scope="module")
def db_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection)
    session = Session()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def test_users(db_session):
    admin = User(
        id=1,
        email="admin@markethub.com",
        name="MarketHub Administrator",
        role="ADMIN",
        account_status="ACTIVE",
    )
    seller = User(
        id=2,
        email="seller@example.com",
        name="Test Seller",
        role="SELLER",
        account_status="ACTIVE",
    )
    buyer = User(
        id=3,
        email="buyer@example.com",
        name="Test Buyer",
        role="BUYER",
        account_status="ACTIVE",
    )
    db_session.add_all([admin, seller, buyer])
    db_session.flush()

    return {"admin": admin, "seller": seller, "buyer": buyer}


class DummyRequest:
    headers = {"user-agent": "pytest-qa-suite"}
    client = type("Client", (), {"host": "127.0.0.1"})()


def test_admin_rbac_isolation(test_users):
    """Verify non-admin users cannot access admin endpoints."""
    buyer = test_users["buyer"]
    seller = test_users["seller"]
    admin = test_users["admin"]

    # BUYER should be rejected with 403
    with pytest.raises(HTTPException) as exc_buyer:
        get_current_admin(buyer)
    assert exc_buyer.value.status_code == 403

    # SELLER should be rejected with 403
    with pytest.raises(HTTPException) as exc_seller:
        get_current_admin(seller)
    assert exc_seller.value.status_code == 403

    # ADMIN should pass
    admin_user = get_current_admin(admin)
    assert admin_user.id == admin.id
    assert admin_user.role == "ADMIN"


def test_category_management_crud_and_audit(db_session, test_users):
    """Verify category creation, update, deletion and audit log generation."""
    admin = test_users["admin"]
    req = DummyRequest()

    # 1. Create category
    create_payload = AdminCategoryCreate(
        name="Laptops & Computers",
        slug="laptops-computers",
        description="Laptops and high performance PCs",
    )
    cat_res = create_admin_category(payload=create_payload, request=req, current_admin=admin, db=db_session)
    assert cat_res["name"] == "Laptops & Computers"
    cat_id = cat_res["id"]

    # Verify audit log for creation
    audit_create = (
        db_session.query(AdminAuditLog)
        .filter(
            AdminAuditLog.entity_type == "CATEGORY",
            AdminAuditLog.entity_id == str(cat_id),
            AdminAuditLog.action == "CREATE_CATEGORY",
        )
        .first()
    )
    assert audit_create is not None
    assert audit_create.admin_user_id == admin.id

    # 2. Update category
    update_payload = AdminCategoryUpdate(
        name="Laptops & Workstations",
        description="Premium laptops and enterprise workstations",
    )
    updated_cat = update_admin_category(
        category_id=cat_id,
        payload=update_payload,
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert updated_cat["name"] == "Laptops & Workstations"

    # 3. Delete category
    del_res = delete_admin_category(
        category_id=cat_id,
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert "deleted successfully" in del_res["message"]

    # Verify category is deleted
    assert db_session.query(Category).filter(Category.id == cat_id).first() is None

    # Verify audit log for deletion
    audit_del = (
        db_session.query(AdminAuditLog)
        .filter(
            AdminAuditLog.entity_type == "category",
            AdminAuditLog.entity_id == str(cat_id),
            AdminAuditLog.action == "category.deleted",
        )
        .first()
    )
    assert audit_del is not None


def test_review_moderation_and_audit(db_session, test_users):
    """Verify review moderation (hide/approve/delete) and audit logging."""
    admin = test_users["admin"]
    seller = test_users["seller"]
    buyer = test_users["buyer"]
    req = DummyRequest()

    cat = Category(name="Electronics", slug="electronics")
    db_session.add(cat)
    db_session.flush()

    prod = Product(
        name="Gaming Laptop",
        seller_id=seller.id,
        category_id=cat.id,
        price=99999,
        stock_quantity=10,
    )
    db_session.add(prod)
    db_session.flush()

    review = ProductReview(
        product_id=prod.id,
        user_id=buyer.id,
        user_name=buyer.name,
        title="Spam Review Title",
        rating=1,
        comment="Inappropriate spam review",
    )
    db_session.add(review)
    db_session.flush()

    # 1. Hide review
    res_hide = moderate_admin_review(
        review_id=review.id,
        payload=AdminReviewModerationPayload(
            action="HIDE",
            reason="Content violated marketplace review policies",
        ),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_hide["action"] == "HIDE"
    db_session.refresh(review)
    assert "[This review has been removed" in review.comment

    # 2. Delete review
    res_del = moderate_admin_review(
        review_id=review.id,
        payload=AdminReviewModerationPayload(action="DELETE"),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_del["action"] == "DELETE"
    assert db_session.query(ProductReview).filter(ProductReview.id == review.id).first() is None

    # Audit log check
    audit = (
        db_session.query(AdminAuditLog)
        .filter(
            AdminAuditLog.entity_type == "PRODUCT_REVIEW",
            AdminAuditLog.entity_id == str(review.id),
            AdminAuditLog.action == "DELETE_REVIEW",
        )
        .first()
    )
    assert audit is not None


def test_user_suspension_reactivation_and_audit(db_session, test_users):
    """Verify user account suspension and reactivation with audit logging."""
    admin = test_users["admin"]
    seller = test_users["seller"]
    req = DummyRequest()

    # Suspend user
    res_suspend = update_admin_user_account_status(
        user_id=seller.id,
        payload=AdminAccountStatusUpdate(
            account_status="SUSPENDED",
            reason="Violation of marketplace policies: repeated counterfeit claims",
        ),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_suspend["account_status"] == "SUSPENDED"

    db_session.refresh(seller)
    assert seller.account_status == "SUSPENDED"

    # Reactivate user
    res_reactivate = update_admin_user_account_status(
        user_id=seller.id,
        payload=AdminAccountStatusUpdate(
            account_status="ACTIVE",
            reason="Merchant verified and dispute resolved successfully",
        ),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_reactivate["account_status"] == "ACTIVE"

    db_session.refresh(seller)
    assert seller.account_status == "ACTIVE"

    # Audit log check
    audit = (
        db_session.query(AdminAuditLog)
        .filter(
            AdminAuditLog.entity_type == "USER",
            AdminAuditLog.entity_id == str(seller.id),
        )
        .all()
    )
    assert len(audit) >= 2


def test_admin_inventory_adjustment_and_audit(db_session, test_users):
    """Verify admin relative/absolute inventory adjustments and audit logging."""
    admin = test_users["admin"]
    seller = test_users["seller"]
    req = DummyRequest()

    cat = Category(name="Hardware", slug="hardware")
    db_session.add(cat)
    db_session.flush()

    prod = Product(
        name="Wireless Router",
        seller_id=seller.id,
        category_id=cat.id,
        price=3499,
        stock_quantity=15,
        is_active=True,
    )
    db_session.add(prod)
    db_session.flush()

    # Relative adjustment: +5 units
    res_adj = adjust_admin_product_inventory(
        product_id=prod.id,
        payload=AdminInventoryAdjustRequest(
            mode="ADJUST",
            quantity=5,
            reason="RESTOCK",
            notes="Restock shipment arriving at main warehouse",
        ),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_adj["previous_stock"] == 15
    assert res_adj["new_stock"] == 20

    # Absolute adjustment: SET to 50
    res_set = adjust_admin_product_inventory(
        product_id=prod.id,
        payload=AdminInventoryAdjustRequest(
            mode="SET",
            quantity=50,
            reason="AUDIT_DISCREPANCY",
            notes="Quarterly inventory count verification",
        ),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_set["previous_stock"] == 20
    assert res_set["new_stock"] == 50

    # Verify inventory adjustment records in database
    records = db_session.query(InventoryAdjustment).filter(InventoryAdjustment.product_id == prod.id).all()
    assert len(records) == 2


def test_platform_settings_and_audit(db_session, test_users):
    """Verify platform settings updates and audit logging."""
    admin = test_users["admin"]
    req = DummyRequest()

    # Seed platform setting
    setting = PlatformSetting(
        key="seller_reapplication_cooldown_days",
        value="30",
        description="Cooldown period in days before a rejected seller may reapply",
    )
    db_session.add(setting)
    db_session.flush()

    # Update setting to 45 days
    res_update = update_admin_platform_setting(
        key="seller_reapplication_cooldown_days",
        payload=PlatformSettingUpdate(value="45"),
        request=req,
        current_admin=admin,
        db=db_session,
    )
    assert res_update.value == "45"

    # Verify database persistence
    db_session.refresh(setting)
    assert setting.value == "45"

    # Verify audit log
    audit = (
        db_session.query(AdminAuditLog)
        .filter(
            AdminAuditLog.entity_type == "PLATFORM_SETTING",
            AdminAuditLog.action == "UPDATE_SETTING",
        )
        .first()
    )
    assert audit is not None
