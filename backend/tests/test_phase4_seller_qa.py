"""Comprehensive Automated Functional QA Test Suite for MarketHub Phase 4 Seller Dashboard Features:
1. Seller Notification Center (in-app alerts, unread counts, filtering, mark read, seller isolation)
2. Inventory Forecasting (sales velocity, daily sales, days remaining, reorder qty, status classification)
3. Product Profitability Analysis (cost price, unit profit, margin %, missing cost tracking)
4. Product Demand Insights (wishlists, carts, inquiries, reviews, composite scoring, flags)
5. Shipping Performance Analytics (dispatch latency, transit duration, success rate, carrier metrics)
6. Customer Insights (repeat rates, customer cohorts, seller-isolated spend)
7. Discount Management & Checkout Integration (coupons CRUD, multi-vendor isolation, discount caps)
8. Sales Reports & Streaming CSV Exports (orders, inventory, sales CSVs)
9. Seller Audit History (activity logging, category filtering, immutable records)
"""

import sys
import os
from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import HTTPException

# Ensure backend directory is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import Base
from app.models.user import User, SellerApplication
from app.models.product import Category, Product, ProductReview
from app.models.order import Order, OrderItem
from app.models.wishlist import Wishlist, WishlistItem
from app.models.cart import Cart, CartItem
from app.models.support import SupportQuery
from app.models.seller import SellerNotification, SellerCoupon, SellerAuditLog
from app.schemas.base import DirectBuyItem
from app.schemas.seller import (
    SellerCouponCreate,
    SellerCouponUpdate,
    ApplyCouponRequest,
)
from app.api.routes.seller import (
    SellerContext,
    get_seller_notifications,
    mark_seller_notification_read,
    mark_all_seller_notifications_read,
    get_inventory_forecast,
    get_product_profitability,
    get_product_demand_insights,
    get_shipping_performance_analytics,
    get_seller_customer_insights,
    create_seller_coupon,
    list_seller_coupons,
    toggle_seller_coupon_active,
    export_seller_orders_csv,
    export_seller_inventory_csv,
    export_seller_sales_csv,
    get_seller_audit_logs,
)
from app.api.routes.checkout import validate_and_apply_coupon
from app.services.seller_service import create_seller_notification, log_seller_activity


@pytest.fixture(scope="session")
def db_engine():
    """Create in-memory SQLite database engine shared across session."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="session")
def db(db_engine):
    """Session for in-memory SQLite database."""
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="session")
def setup_test_data(db):
    """Seed test merchants, buyers, products, and initial activity data."""
    # 1. Main Seller User (Alpha)
    seller_user = User(
        email="merchant_alpha@markethub.com",
        name="Alpha Merchant",
        role="SELLER",
        account_status="ACTIVE",
    )
    db.add(seller_user)
    db.flush()

    seller_app = SellerApplication(
        user_id=seller_user.id,
        shop_name="Alpha Tech & Home",
        status="APPROVED",
        current_step=4,
    )
    db.add(seller_app)

    # 2. Competing Seller User (Beta)
    seller_beta = User(
        email="merchant_beta@markethub.com",
        name="Beta Merchant",
        role="SELLER",
        account_status="ACTIVE",
    )
    db.add(seller_beta)
    db.flush()

    seller_beta_app = SellerApplication(
        user_id=seller_beta.id,
        shop_name="Beta Outfitters",
        status="APPROVED",
        current_step=4,
    )
    db.add(seller_beta_app)

    # 3. Buyer Users
    buyer_1 = User(
        email="buyer_john@gmail.com",
        name="John Doe",
        role="BUYER",
        account_status="ACTIVE",
    )
    buyer_2 = User(
        email="buyer_sarah@gmail.com",
        name="Sarah Connor",
        role="BUYER",
        account_status="ACTIVE",
    )
    db.add_all([buyer_1, buyer_2])
    db.flush()

    # 4. Category
    cat = Category(name="Electronics", slug="electronics")
    db.add(cat)
    db.flush()

    # 5. Products for Seller Alpha
    prod_a = Product(
        seller_id=seller_user.id,
        category_id=cat.id,
        name="Wireless Noise-Cancelling Headphones",
        price=5000.0,
        cost_price=3000.0,
        stock_quantity=15,
        sku="WNC-HEADPHONES-01",
        is_active=True,
    )
    prod_b = Product(
        seller_id=seller_user.id,
        category_id=cat.id,
        name="Smart Desk Lamp LED",
        price=1500.0,
        cost_price=None,
        stock_quantity=100,
        sku="DESK-LAMP-02",
        is_active=True,
    )
    # Product C for Seller Beta
    prod_c = Product(
        seller_id=seller_beta.id,
        category_id=cat.id,
        name="Leather Weekend Travel Bag",
        price=4000.0,
        cost_price=2200.0,
        stock_quantity=30,
        sku="BAG-BETA-01",
        is_active=True,
    )
    db.add_all([prod_a, prod_b, prod_c])
    db.flush()

    # 6. Orders and Order Items
    now = datetime.utcnow()
    # Order 1: Buyer 1 bought Product A 5 days ago (DELIVERED)
    ord1 = Order(
        order_number="ORD-1001",
        buyer_id=buyer_1.id,
        customer_name=buyer_1.name,
        customer_email=buyer_1.email,
        shipping_address="123 Tech Park, Indiranagar",
        total_amount=5000.0,
        status="DELIVERED",
        created_at=now - timedelta(days=5),
        shipping_city="Bangalore",
        shipping_state="Karnataka",
    )
    db.add(ord1)
    db.flush()

    oi1 = OrderItem(
        order_id=ord1.id,
        product_id=prod_a.id,
        seller_id=seller_user.id,
        quantity=1,
        price_at_purchase=5000.0,
        subtotal=5000.0,
        fulfillment_status="DELIVERED",
        carrier_name="BlueDart",
        tracking_number="BD123456",
        shipped_at=now - timedelta(days=4),
        delivered_at=now - timedelta(days=2),
    )
    db.add(oi1)

    # Order 2: Buyer 1 bought Product A again 2 days ago (REPEAT BUYER)
    ord2 = Order(
        order_number="ORD-1002",
        buyer_id=buyer_1.id,
        customer_name=buyer_1.name,
        customer_email=buyer_1.email,
        shipping_address="123 Tech Park, Indiranagar",
        total_amount=10000.0,
        status="DELIVERED",
        created_at=now - timedelta(days=2),
        shipping_city="Bangalore",
        shipping_state="Karnataka",
    )
    db.add(ord2)
    db.flush()

    oi2 = OrderItem(
        order_id=ord2.id,
        product_id=prod_a.id,
        seller_id=seller_user.id,
        quantity=2,
        price_at_purchase=5000.0,
        subtotal=10000.0,
        fulfillment_status="DELIVERED",
        carrier_name="Delhivery",
        tracking_number="DEL987654",
        shipped_at=now - timedelta(days=1),
        delivered_at=now - timedelta(hours=10),
    )
    db.add(oi2)

    # Order 3: Buyer 2 bought Product C from Seller Beta
    ord3 = Order(
        order_number="ORD-1003",
        buyer_id=buyer_2.id,
        customer_name=buyer_2.name,
        customer_email=buyer_2.email,
        shipping_address="456 Marine Drive",
        total_amount=4000.0,
        status="DELIVERED",
        created_at=now - timedelta(days=3),
        shipping_city="Mumbai",
        shipping_state="Maharashtra",
    )
    db.add(ord3)
    db.flush()

    oi3 = OrderItem(
        order_id=ord3.id,
        product_id=prod_c.id,
        seller_id=seller_beta.id,
        quantity=1,
        price_at_purchase=4000.0,
        subtotal=4000.0,
        fulfillment_status="DELIVERED",
        carrier_name="BlueDart",
        tracking_number="BD777777",
    )
    db.add(oi3)

    # 7. Customer Demand Signals (Wishlist, Cart, Support Queries, Reviews)
    wish = Wishlist(user_id=buyer_1.id)
    db.add(wish)
    db.flush()
    wi = WishlistItem(wishlist_id=wish.id, product_id=prod_a.id)
    db.add(wi)

    cart = Cart(user_id=buyer_2.id)
    db.add(cart)
    db.flush()
    ci = CartItem(cart_id=cart.id, product_id=prod_a.id, quantity=1)
    db.add(ci)

    sq = SupportQuery(
        product_id=prod_a.id,
        user_id=buyer_1.id,
        seller_id=seller_user.id,
        name="John Doe",
        email="buyer_john@gmail.com",
        subject="Product Inquiry",
        message="Does it support aptX Low Latency?",
        is_public=True,
    )
    rev = ProductReview(
        product_id=prod_a.id,
        user_id=buyer_1.id,
        user_name="John Doe",
        rating=5,
        title="Superb sound quality",
        comment="Battery lasts more than 30 hours.",
    )
    db.add_all([sq, rev])
    db.commit()

    return {
        "seller_alpha": seller_user,
        "seller_beta": seller_beta,
        "ctx_alpha": SellerContext(user=seller_user, application=seller_app),
        "ctx_beta": SellerContext(user=seller_beta, application=seller_beta_app),
        "buyer_1": buyer_1,
        "buyer_2": buyer_2,
        "prod_a": prod_a,
        "prod_b": prod_b,
        "prod_c": prod_c,
    }


# ==========================================
# 1. SELLER NOTIFICATION CENTER TESTS
# ==========================================

def test_seller_notification_flow(db, setup_test_data):
    """Test persistent notification creation, unread counts, filtering, and mark read."""
    ctx_alpha = setup_test_data["ctx_alpha"]
    ctx_beta = setup_test_data["ctx_beta"]

    # 1. Create notifications for Alpha
    notif1 = create_seller_notification(
        db=db,
        seller_id=ctx_alpha.seller_id,
        category="ORDER",
        title="New Order Received",
        message="Order #1001 containing 1 item has been placed.",
        link="/seller?tab=orders",
    )
    notif2 = create_seller_notification(
        db=db,
        seller_id=ctx_alpha.seller_id,
        category="STOCK",
        title="Low Stock Alert",
        message="Product Headphones has only 2 units remaining.",
        link="/seller?tab=inventory",
    )
    db.commit()

    # 2. List notifications
    res = get_seller_notifications(
        category=None,
        unread_only=False,
        page=1,
        limit=20,
        seller=ctx_alpha,
        db=db,
    )
    assert res.unread_count >= 2
    assert len(res.items) >= 2

    # 3. Filter by category ORDER
    res_order = get_seller_notifications(
        category="ORDER",
        unread_only=False,
        page=1,
        limit=20,
        seller=ctx_alpha,
        db=db,
    )
    assert len(res_order.items) >= 1
    assert all(item.category == "ORDER" for item in res_order.items)

    # 4. Mark single notification as read
    res_mark = mark_seller_notification_read(
        notification_id=notif1.id,
        seller=ctx_alpha,
        db=db,
    )
    assert res_mark["is_read"] is True
    db.commit()

    # 5. Mark all as read
    res_all = mark_all_seller_notifications_read(
        seller=ctx_alpha,
        db=db,
    )
    assert "success" in res_all
    db.commit()

    # Verify unread count is 0
    res_after = get_seller_notifications(
        category=None,
        unread_only=False,
        page=1,
        limit=20,
        seller=ctx_alpha,
        db=db,
    )
    assert res_after.unread_count == 0

    # 6. Strict Seller Isolation: Seller Beta should see zero of Alpha's notifications
    res_beta = get_seller_notifications(
        category=None,
        unread_only=False,
        page=1,
        limit=20,
        seller=ctx_beta,
        db=db,
    )
    assert len(res_beta.items) == 0
    assert res_beta.unread_count == 0


# ==========================================
# 2. INVENTORY FORECASTING TESTS
# ==========================================

def test_inventory_forecasting(db, setup_test_data):
    """Test 7/30/90-day sales velocity, estimated days remaining, and status tags."""
    ctx_alpha = setup_test_data["ctx_alpha"]

    data = get_inventory_forecast(status_filter=None, search=None, seller=ctx_alpha, db=db)
    items = data["items"]
    assert len(items) >= 2

    # Prod A had 3 units sold in the last 5 days
    prod_a_fc = next((i for i in items if i["sku"] == "WNC-HEADPHONES-01"), None)
    assert prod_a_fc is not None
    assert prod_a_fc["current_stock"] == 15
    assert prod_a_fc["units_sold_7d"] == 3
    assert prod_a_fc["daily_velocity"] > 0
    assert prod_a_fc["days_remaining"] is not None
    assert prod_a_fc["classification"] in ("CRITICAL", "WARNING", "HEALTHY", "SLOW_MOVING")

    # Prod B had 0 sales -> handles zero sales gracefully without division error
    prod_b_fc = next((i for i in items if i["sku"] == "DESK-LAMP-02"), None)
    assert prod_b_fc is not None
    assert prod_b_fc["units_sold_30d"] == 0
    assert prod_b_fc["daily_velocity"] == 0.0
    assert prod_b_fc["days_remaining"] is None
    assert prod_b_fc["classification"] == "SLOW_MOVING"


# ==========================================
# 3. PRODUCT PROFITABILITY TESTS
# ==========================================

def test_product_profitability_analysis(db, setup_test_data):
    """Test cost price, unit profit, gross margin %, and unconfigured cost counts."""
    ctx_alpha = setup_test_data["ctx_alpha"]

    data = get_product_profitability(period="30d", seller=ctx_alpha, db=db)
    assert "total_revenue" in data
    assert "total_cogs" in data
    assert "total_gross_profit" in data
    assert "average_margin_percent" in data
    assert data["unconfigured_count"] >= 1  # Prod B has no cost_price

    items = data["products"]
    # Check Prod A: price 5000, cost 3000 -> unit profit 2000, margin 40%
    prod_a = next((i for i in items if i["sku"] == "WNC-HEADPHONES-01"), None)
    assert prod_a is not None
    assert prod_a["selling_price"] == 5000.0
    assert prod_a["cost_price"] == 3000.0
    assert prod_a["unit_profit"] == 2000.0
    assert prod_a["gross_margin_percent"] == 40.0

    # Check Prod B: cost_price is None -> margin and unit_profit are None
    prod_b = next((i for i in items if i["sku"] == "DESK-LAMP-02"), None)
    assert prod_b is not None
    assert prod_b["cost_price"] is None
    assert prod_b["unit_profit"] is None
    assert prod_b["gross_margin_percent"] is None


# ==========================================
# 4. PRODUCT DEMAND INSIGHTS TESTS
# ==========================================

def test_product_demand_insights(db, setup_test_data):
    """Test aggregation of wishlists, carts, inquiries, reviews, and demand flags."""
    ctx_alpha = setup_test_data["ctx_alpha"]

    data = get_product_demand_insights(seller=ctx_alpha, db=db)
    items = data["items"]

    prod_a = next((i for i in items if i["sku"] == "WNC-HEADPHONES-01"), None)
    assert prod_a is not None
    assert prod_a["wishlist_count"] >= 1
    assert prod_a["cart_quantity"] >= 1
    assert prod_a["inquiries_count"] >= 1
    assert prod_a["reviews_count"] >= 1
    assert prod_a["sales_30d"] == 3
    assert prod_a["demand_score"] > 0


# ==========================================
# 5. SHIPPING PERFORMANCE ANALYTICS TESTS
# ==========================================

def test_shipping_performance_analytics(db, setup_test_data):
    """Test dispatch latency, delivery success rate, cancellation rate, regional stats."""
    ctx_alpha = setup_test_data["ctx_alpha"]

    data = get_shipping_performance_analytics(period="30d", seller=ctx_alpha, db=db)
    assert data["total_packages"] >= 2
    assert data["status_breakdown"]["DELIVERED"] >= 2
    assert data["delivery_success_rate"] == 100.0
    assert data["average_dispatch_latency_hours"] >= 0.0
    assert len(data["top_regions"]) >= 1


# ==========================================
# 6. CUSTOMER INSIGHTS TESTS
# ==========================================

def test_customer_insights(db, setup_test_data):
    """Test repeat customer rate, top customers, and seller spend isolation."""
    ctx_alpha = setup_test_data["ctx_alpha"]
    ctx_beta = setup_test_data["ctx_beta"]

    data_alpha = get_seller_customer_insights(seller=ctx_alpha, db=db)
    assert data_alpha["total_unique_customers"] >= 1
    assert len(data_alpha["top_customers"]) >= 1
    top_customer = data_alpha["top_customers"][0]
    assert top_customer["customer_email"] == "buyer_john@gmail.com"
    assert top_customer["orders_count"] == 2
    assert top_customer["total_spend"] == 15000.0  # 5000 + 10000

    # Strict isolation: Beta's customer insights only include Beta's sales
    data_beta = get_seller_customer_insights(seller=ctx_beta, db=db)
    assert data_beta["total_unique_customers"] == 1
    assert data_beta["top_customers"][0]["customer_email"] == "buyer_sarah@gmail.com"
    assert data_beta["top_customers"][0]["total_spend"] == 4000.0


# ==========================================
# 7. DISCOUNT COUPON MANAGEMENT & CHECKOUT TESTS
# ==========================================

def test_seller_coupon_crud_and_checkout_isolation(db, setup_test_data):
    """Test coupon creation, listing, toggle, and isolated checkout application."""
    ctx_alpha = setup_test_data["ctx_alpha"]
    buyer_1 = setup_test_data["buyer_1"]
    prod_a = setup_test_data["prod_a"]
    prod_c = setup_test_data["prod_c"]

    # 1. Create a 20% discount coupon for Seller Alpha (min order 1000, cap 500)
    coupon_payload = SellerCouponCreate(
        code="ALPHA20",
        description="20% off all Alpha Electronics",
        discount_type="PERCENTAGE",
        discount_value=20.0,
        min_order_value=1000.0,
        max_discount_amount=500.0,
        usage_limit=50,
        valid_until=datetime.utcnow() + timedelta(days=30),
        is_active=True,
    )
    coupon = create_seller_coupon(payload=coupon_payload, seller=ctx_alpha, db=db)
    assert coupon.code == "ALPHA20"

    # 2. List coupons for Seller Alpha
    coupons = list_seller_coupons(seller=ctx_alpha, db=db)
    assert len(coupons) >= 1

    # 3. Toggle Coupon Active State
    toggled = toggle_seller_coupon_active(coupon_id=coupon.id, seller=ctx_alpha, db=db)
    assert toggled["is_active"] is False

    # Toggle back to active
    toggled2 = toggle_seller_coupon_active(coupon_id=coupon.id, seller=ctx_alpha, db=db)
    assert toggled2["is_active"] is True

    # 4. Checkout Apply Coupon Validation:
    # Scenario A: Cart with Alpha's Product (price 5000). 20% of 5000 is 1000, but capped at 500!
    apply_payload_valid = ApplyCouponRequest(
        code="ALPHA20",
        direct_buy_item=DirectBuyItem(product_id=prod_a.id, quantity=1),
    )
    apply_res = validate_and_apply_coupon(payload=apply_payload_valid, current_user=buyer_1, db=db)
    assert apply_res.valid is True
    assert apply_res.discount_amount == 500.0  # Cap enforced!
    assert apply_res.seller_id == ctx_alpha.seller_id

    # Scenario B: Multi-vendor Isolation: Cart with Beta's Product only (prod_c).
    # Coupon ALPHA20 must NOT apply to Beta's store!
    apply_payload_other_seller = ApplyCouponRequest(
        code="ALPHA20",
        direct_buy_item=DirectBuyItem(product_id=prod_c.id, quantity=1),
    )
    with pytest.raises(HTTPException) as exc_info:
        validate_and_apply_coupon(payload=apply_payload_other_seller, current_user=buyer_1, db=db)
    assert exc_info.value.status_code == 400
    assert "not applicable" in exc_info.value.detail.lower()


# ==========================================
# 8. CSV REPORTS & STREAMING EXPORTS TESTS
# ==========================================

def _read_streaming_response(res) -> str:
    """Safely consume Starlette StreamingResponse stream in test environment."""
    if hasattr(res, "body_iterator"):
        bi = res.body_iterator
        if hasattr(bi, "ag_frame") and "iterator" in bi.ag_frame.f_locals:
            chunks = list(bi.ag_frame.f_locals["iterator"])
            return "".join([c if isinstance(c, str) else c.decode("utf-8") for c in chunks])
        try:
            return "".join([chunk if isinstance(chunk, str) else chunk.decode("utf-8") for chunk in bi])
        except TypeError:
            pass
    return ""


def test_seller_csv_reports_export(db, setup_test_data):
    """Test CSV generation and streaming for orders, inventory, and sales."""
    ctx_alpha = setup_test_data["ctx_alpha"]

    # 1. Orders CSV Export
    res_orders = export_seller_orders_csv(start_date=None, end_date=None, status_filter=None, seller=ctx_alpha, db=db)
    orders_csv = _read_streaming_response(res_orders)
    assert "Order Number,Order Date,Customer Name" in orders_csv
    assert "Indiranagar" in orders_csv or "Bangalore" in orders_csv
    assert "WNC-HEADPHONES-01" in orders_csv

    # 2. Inventory CSV Export
    res_inv = export_seller_inventory_csv(seller=ctx_alpha, db=db)
    inv_csv = _read_streaming_response(res_inv)
    assert "Product ID,SKU,Product Name,Category,Current Stock,Selling Price (INR),Cost Price (INR)" in inv_csv
    assert "WNC-HEADPHONES-01" in inv_csv
    assert "3000.0" in inv_csv  # cost price present
    assert "DESK-LAMP-02" in inv_csv

    # 3. Sales CSV Export
    res_sales = export_seller_sales_csv(start_date=None, end_date=None, seller=ctx_alpha, db=db)
    sales_csv = _read_streaming_response(res_sales)
    assert "Date,Orders Count,Units Sold,Gross Sales (INR)" in sales_csv


# ==========================================
# 9. SELLER AUDIT HISTORY TESTS
# ==========================================

def test_seller_audit_logs(db, setup_test_data):
    """Test activity logging, category filtering, and log retrieval."""
    ctx_alpha = setup_test_data["ctx_alpha"]
    prod_a = setup_test_data["prod_a"]

    log_seller_activity(
        db=db,
        seller_id=ctx_alpha.seller_id,
        actor_id=ctx_alpha.user.id,
        category="PRODUCT",
        action="UPDATE_PRODUCT",
        entity_type="PRODUCT",
        entity_id=prod_a.id,
        entity_name="Wireless Noise-Cancelling Headphones",
        new_values={"cost_price": 3000.0},
    )
    log_seller_activity(
        db=db,
        seller_id=ctx_alpha.seller_id,
        actor_id=ctx_alpha.user.id,
        category="DISCOUNT",
        action="CREATE_COUPON",
        entity_type="COUPON",
        entity_id=1,
        entity_name="ALPHA20",
        new_values={"code": "ALPHA20", "discount_value": 20.0},
    )
    db.commit()

    data = get_seller_audit_logs(
        category=None,
        action=None,
        search=None,
        page=1,
        limit=20,
        seller=ctx_alpha,
        db=db,
    )
    assert data.total >= 2
    assert len(data.items) >= 2

    # Filter by category PRODUCT
    data_prod = get_seller_audit_logs(
        category="PRODUCT",
        action=None,
        search=None,
        page=1,
        limit=20,
        seller=ctx_alpha,
        db=db,
    )
    assert len(data_prod.items) >= 1
    assert all(item.category == "PRODUCT" for item in data_prod.items)

