"""SQLAlchemy database models for MarketHub."""

from sqlalchemy import Column, Integer, String, Text, Numeric, Boolean, DateTime, ForeignKey, Index, UniqueConstraint, func, JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    """Platform user account model.

    Roles supported:
    - BUYER: Standard consumer (default).
    - SELLER: Boutique merchant (access governed by seller_applications.status: DRAFT, PENDING, REJECTED, APPROVED).
    - ADMIN: Marketplace administrator with portal access (/admin).
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="BUYER")
    account_status = Column(String(20), nullable=False, default="ACTIVE", server_default="ACTIVE")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    addresses = relationship("UserAddress", back_populates="user", cascade="all, delete-orphan")
    cart = relationship("Cart", back_populates="user", uselist=False, cascade="all, delete-orphan")
    wishlist = relationship("Wishlist", back_populates="user", uselist=False, cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="buyer", cascade="all, delete-orphan")


class SellerApplication(Base):
    """Merchant boutique application submitted by a registered user.

    Statuses:
    - DRAFT: Incomplete application saved by applicant to resume later.
    - PENDING: Awaiting review by platform administrator.
    - APPROVED: Approved; user role is promoted to SELLER.
    - REJECTED: Declined by administrator.
    """
    __tablename__ = "seller_applications"

    id = Column(Integer, primary_key=True, index=True)
    # user_id is indexed; historical applications are preserved for auditing and reapplication
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    shop_name = Column(String(100), nullable=True)
    status = Column(String(20), default="PENDING", nullable=False)
    current_step = Column(Integer, default=1, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    approval_acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    reapplication_eligible_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Applicant contact & business details
    phone = Column(String(20), nullable=True)
    business_type = Column(String(50), nullable=True)  # Individual, Proprietorship, Partnership, Company
    gstin = Column(String(20), nullable=True)  # Optional where not legally required
    pan_number = Column(String(20), nullable=True)  # Permanent Account Number
    business_email = Column(String(255), nullable=True)
    business_phone = Column(String(20), nullable=True)

    # Business and warehouse/pickup addresses
    business_address = Column(String(500), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    pincode = Column(String(20), nullable=True)
    country = Column(String(100), default="India", nullable=False)
    pickup_address = Column(String(500), nullable=True)

    # Profile & catalog preferences
    categories = Column(Text, nullable=True)  # Comma-separated or serialized list of intended product categories
    business_description = Column(Text, nullable=True)
    logo_url = Column(String(500), nullable=True)
    banner_url = Column(String(500), nullable=True)

    # Applicant notification tracking
    notification_status = Column(String(20), default="PENDING", nullable=False)  # PENDING, SENT, FAILED
    notification_sent_at = Column(DateTime(timezone=True), nullable=True)
    notification_error = Column(Text, nullable=True)
    notification_type = Column(String(20), nullable=True)  # APPROVAL, REJECTION


class Category(Base):
    """Centrally managed marketplace product categories."""
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    image_url = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    """Products created and sold by an approved boutique merchant."""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2), nullable=False)
    sku = Column(String(100), nullable=True, index=True)
    image_url = Column(String(500), nullable=True)
    images = Column(JSONB().with_variant(JSON, "sqlite"), nullable=True, default=list)
    stock_quantity = Column(Integer, nullable=False, default=0)
    specifications = Column(JSONB().with_variant(JSON, "sqlite"), nullable=True, default=dict)
    is_cod_eligible = Column(Boolean, nullable=False, default=True)
    is_returnable = Column(Boolean, nullable=False, default=True)
    return_window_days = Column(Integer, nullable=False, default=7)
    warranty_duration = Column(String(100), nullable=True)
    warranty_details = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    moderation_status = Column(String(20), nullable=False, default="APPROVED")
    moderation_reason = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    embedding = relationship(
        "ProductEmbedding",
        back_populates="product",
        uselist=False,
        cascade="all, delete-orphan",
    )
    category = relationship("Category")
    reviews = relationship(
        "ProductReview",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductReview.created_at.desc()",
    )
    variants = relationship(
        "ProductVariant",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductVariant.id.asc()",
    )


class InventoryAdjustment(Base):
    """Audit log tracking all inventory changes for stock integrity and transparency."""
    __tablename__ = "inventory_adjustments"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    variant_id = Column(Integer, ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    change_quantity = Column(Integer, nullable=False)  # e.g., +15 or -3
    previous_stock = Column(Integer, nullable=False)
    new_stock = Column(Integer, nullable=False)
    reason = Column(String(100), nullable=False)  # RESTOCK, DAMAGE, AUDIT_CORRECTION, RETURN_RESTOCK, INITIAL
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    product = relationship("Product")
    variant = relationship("ProductVariant")
    seller = relationship("User")


class Order(Base):
    """Parent customer order containing shipping info and overall status."""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, index=True, nullable=True)
    buyer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    customer_name = Column(String(100), nullable=False)
    customer_email = Column(String(255), nullable=False)
    shipping_address = Column(String(500), nullable=False)
    total_amount = Column(Numeric(10, 2), nullable=False)
    subtotal = Column(Numeric(10, 2), nullable=True)
    shipping_fee = Column(Numeric(10, 2), nullable=False, default=0.00)
    discount_amount = Column(Numeric(10, 2), nullable=False, default=0.00)
    payment_status = Column(String(20), nullable=False, default="PENDING")  # PENDING, PAID, FAILED, REFUNDED
    payment_method = Column(String(30), nullable=False, default="COD")  # COD, PREPAID_PENDING
    status = Column(String(30), nullable=False, default="CONFIRMED")  # PENDING, CONFIRMED, PROCESSING, SHIPPED, DELIVERED, CANCELLED
    shipping_phone = Column(String(20), nullable=True)
    shipping_city = Column(String(100), nullable=True)
    shipping_state = Column(String(100), nullable=True)
    shipping_pincode = Column(String(10), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    buyer = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.id.asc()")


class OrderItem(Base):
    """Multi-vendor line item for an order. Belongs to a specific seller."""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    variant_id = Column(Integer, ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=1)
    price_at_purchase = Column(Numeric(10, 2), nullable=False)
    subtotal = Column(Numeric(10, 2), nullable=True)
    product_name_snapshot = Column(String(200), nullable=True)
    variant_title_snapshot = Column(String(150), nullable=True)
    sku_snapshot = Column(String(100), nullable=True)
    fulfillment_status = Column(String(20), nullable=False, default="PROCESSING")  # PENDING, PROCESSING, READY_TO_SHIP, SHIPPED, DELIVERED, CANCELLED
    carrier_name = Column(String(100), nullable=True)
    tracking_number = Column(String(100), nullable=True)
    shipped_at = Column(DateTime(timezone=True), nullable=True)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    cancellation_reason = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    order = relationship("Order", back_populates="items")
    product = relationship("Product")
    variant = relationship("ProductVariant")
    seller = relationship("User")
    return_requests = relationship("ReturnRequest", back_populates="order_item", cascade="all, delete-orphan")
    refund_requests = relationship("RefundRequest", back_populates="order_item", cascade="all, delete-orphan")



class ReturnRequest(Base):
    """Buyer return, exchange, or replacement request."""
    __tablename__ = "return_requests"

    id = Column(Integer, primary_key=True, index=True)
    order_item_id = Column(Integer, ForeignKey("order_items.id"), nullable=False, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    buyer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    quantity = Column(Integer, nullable=False, default=1)
    reason = Column(String(255), nullable=False)

    # RETURN, EXCHANGE, REPLACEMENT
    request_type = Column(String(20), nullable=False, default="RETURN")

    # Exchange is restricted to a variant of the SAME product.
    requested_variant_id = Column(
        Integer,
        ForeignKey("product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # PENDING, ACCEPTED, REJECTED, PICKUP_IN_PROGRESS,
    # RECEIVED, INSPECTION, APPROVED, COMPLETED, CANCELLED
    status = Column(String(30), nullable=False, default="PENDING")

    seller_notes = Column(Text, nullable=True)

    # Exchange price difference
    price_difference_amount = Column(Numeric(10, 2), nullable=True)
    price_difference_status = Column(String(20), nullable=True)
    evidence_urls = Column(Text, nullable=True)
    inventory_reserved = Column(Boolean, nullable=False, default=False)
    inspection_passed = Column(Boolean, nullable=True)
    inspection_notes = Column(Text, nullable=True)
    replacement_carrier_name = Column(String(100), nullable=True)
    replacement_tracking_number = Column(String(100), nullable=True)
    replacement_tracking_url = Column(String(500), nullable=True)
    replacement_dispatched_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    order_item = relationship("OrderItem", back_populates="return_requests")
    seller = relationship("User", foreign_keys=[seller_id])
    buyer = relationship("User", foreign_keys=[buyer_id])
    requested_variant = relationship("ProductVariant", foreign_keys=[requested_variant_id])

    pickup = relationship(
        "ReturnPickup",
        back_populates="return_request",
        uselist=False,
        cascade="all, delete-orphan",
    )
    tracking_events = relationship(
        "ReturnTrackingEvent",
        back_populates="return_request",
        cascade="all, delete-orphan",
        order_by="ReturnTrackingEvent.created_at.asc()",
    )


class ReturnPickup(Base):
    """Pickup and reverse-shipment details for a return request."""
    __tablename__ = "return_pickups"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(
        Integer,
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # MANUAL or SHIPROCKET
    pickup_mode = Column(String(20), nullable=False, default="MANUAL")

    # NOT_SCHEDULED, SCHEDULED, ASSIGNED, PICKED_UP,
    # IN_TRANSIT, DELIVERED_TO_SELLER, FAILED, CANCELLED
    status = Column(String(30), nullable=False, default="NOT_SCHEDULED")

    pickup_name = Column(String(100), nullable=True)
    pickup_phone = Column(String(20), nullable=True)
    pickup_address = Column(String(500), nullable=True)
    pickup_city = Column(String(100), nullable=True)
    pickup_state = Column(String(100), nullable=True)
    pickup_pincode = Column(String(20), nullable=True)

    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    picked_up_at = Column(DateTime(timezone=True), nullable=True)
    received_at = Column(DateTime(timezone=True), nullable=True)

    courier_name = Column(String(100), nullable=True)
    tracking_number = Column(String(100), nullable=True)
    tracking_url = Column(String(500), nullable=True)

    # Shiprocket identifiers, populated only after API integration.
    provider_order_id = Column(String(100), nullable=True)
    provider_shipment_id = Column(String(100), nullable=True)
    provider_awb = Column(String(100), nullable=True)

    failure_reason = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    return_request = relationship("ReturnRequest", back_populates="pickup")


class ReturnTrackingEvent(Base):
    """Timeline of pickup, transit, inspection and return updates."""
    __tablename__ = "return_tracking_events"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(
        Integer,
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status = Column(String(40), nullable=False)
    description = Column(Text, nullable=False)
    location = Column(String(255), nullable=True)

    # MANUAL, SHIPROCKET, SYSTEM
    source = Column(String(20), nullable=False, default="MANUAL")

    created_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    return_request = relationship("ReturnRequest", back_populates="tracking_events")
    created_by = relationship("User", foreign_keys=[created_by_user_id])



class RefundRequest(Base):
    """Refund request linked to an order item."""
    __tablename__ = "refund_requests"

    id = Column(Integer, primary_key=True, index=True)
    order_item_id = Column(Integer, ForeignKey("order_items.id"), nullable=False, index=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    buyer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    reason = Column(String(255), nullable=False)
    return_request_id = Column(
        Integer,
        ForeignKey("return_requests.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )
    status = Column(String(20), nullable=False, default="REQUESTED")  # REQUESTED, APPROVED, PROCESSED, REJECTED
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    order_item = relationship("OrderItem", back_populates="refund_requests")
    return_request = relationship("ReturnRequest")
    seller = relationship("User", foreign_keys=[seller_id])
    buyer = relationship("User", foreign_keys=[buyer_id])


class SupportQuery(Base):
    """Platform customer support tickets and user inquiries submitted via Contact Support."""
    __tablename__ = "support_queries"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    is_public = Column(Boolean, default=False, nullable=False)
    name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="OPEN", server_default="OPEN")  # OPEN, IN_PROGRESS, RESOLVED, CLOSED
    admin_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Conversation history of admin / seller replies sent to the customer
    replies = relationship(
        "SupportQueryReply",
        back_populates="query",
        cascade="all, delete-orphan",
        order_by="SupportQueryReply.created_at.asc()",
    )
    product = relationship("Product")
    seller = relationship("User", foreign_keys=[seller_id])


class SupportQueryReply(Base):
    """Customer-facing replies sent by administrators or sellers for a support ticket or inquiry."""
    __tablename__ = "support_query_replies"

    id = Column(Integer, primary_key=True, index=True)
    query_id = Column(Integer, ForeignKey("support_queries.id", ondelete="CASCADE"), nullable=False, index=True)
    admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    sender_role = Column(String(20), default="ADMIN", nullable=False)  # "ADMIN" or "SELLER"
    message = Column(Text, nullable=False)
    email_sent = Column(Boolean, default=False, nullable=False)
    delivery_status = Column(String(50), default="SAVED_TO_HISTORY", nullable=False)  # "SENT", "FAILED", "SAVED_TO_HISTORY"
    delivery_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    query = relationship("SupportQuery", back_populates="replies")
    admin = relationship("User", foreign_keys=[admin_id])
    sender = relationship("User", foreign_keys=[sender_id])


class RevokedToken(Base):
    """Persistent blocklist for revoked JWT access tokens.

    Stores token identifiers (jti) and SHA-256 token hashes rather than raw tokens
    to prevent token leak risks while persisting revocations across server restarts
    and multi-worker deployments.
    """
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, index=True)
    jti = Column(String(64), unique=True, index=True, nullable=True)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AdminAuditLog(Base):
    """Append-only record of privileged administrative actions."""
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    admin_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    admin_name = Column(String(100), nullable=False)
    action = Column(String(80), nullable=False, index=True)
    entity_type = Column(String(80), nullable=False, index=True)
    entity_id = Column(String(100), nullable=True, index=True)
    previous_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    reason = Column(Text, nullable=True)
    request_ip = Column(String(64), nullable=True)
    user_agent = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


class SearchSyncOutbox(Base):
    """Persistent transactional outbox buffer for Meilisearch product synchronization.

    Guarantees:
    - Atomicity: Outbox events are written in the SAME database transaction as product/seller mutations.
    - Crash-Safety: Events persist across backend restarts, worker crashes, and container redeployments.
    - Concurrent Worker Safety: Supports SELECT ... FOR UPDATE SKIP LOCKED for multi-worker scaling.
    - Idempotency & Zero Stale Data: Workers always rebuild fresh product state from PostgreSQL on execution.
    - Privacy: Never stores passwords, personal seller details, or Meilisearch credentials.
    """
    __tablename__ = "search_sync_outbox"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(64), unique=True, index=True, nullable=False)
    action = Column(String(50), nullable=False, index=True)  # SYNC_PRODUCT, REMOVE_PRODUCT, SYNC_SELLER, RECONCILE_PRODUCTS
    entity_id = Column(Integer, nullable=True, index=True)  # product_id or seller_id
    status = Column(String(20), default="PENDING", nullable=False, index=True)  # PENDING, PROCESSING, SUCCEEDED, DEAD_LETTER
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=5, nullable=False)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    next_retry_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    locked_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_search_sync_outbox_poll", "status", "next_retry_at"),
    )


class ProductEmbedding(Base):
    """Persistent product vector embeddings for semantic vector search.

    Architecture:
    - Stores vector embeddings as JSONB arrays of 32-bit floats.
    - Foreign key product_id references products.id with CASCADE deletion.
    - Enables semantic vector search over approved marketplace products without
      requiring external pgvector extension dependencies.
    - Tracks dimensionality and model_name for multi-model version compatibility.
    """
    __tablename__ = "product_embeddings"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    embedding = Column(JSONB().with_variant(JSON, "sqlite"), nullable=False)
    dimensions = Column(Integer, nullable=False)
    model_name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product", back_populates="embedding")


class ProductVariant(Base):
    """Database-backed product variants with individual SKU, price, stock, and attributes."""
    __tablename__ = "product_variants"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sku = Column(String(100), unique=True, index=True, nullable=False)
    title = Column(String(150), nullable=False)
    attributes = Column(JSONB().with_variant(JSON, "sqlite"), nullable=False, default=dict)
    price = Column(Numeric(10, 2), nullable=False)
    stock_quantity = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product", back_populates="variants")


class ProductReview(Base):
    """Customer ratings and reviews for marketplace products."""
    __tablename__ = "product_reviews"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_name = Column(String(100), nullable=False)
    rating = Column(Integer, nullable=False)
    title = Column(String(200), nullable=False)
    comment = Column(Text, nullable=False)
    verified_purchase = Column(Boolean, nullable=False, default=False)
    helpful_count = Column(Integer, nullable=False, default=0)
    seller_response = Column(Text, nullable=True)
    seller_response_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    __table_args__ = (
        UniqueConstraint("product_id", "user_id", name="uq_product_user_review"),
    )

    product = relationship("Product", back_populates="reviews")
    user = relationship("User")
    votes = relationship("ProductReviewVote", back_populates="review", cascade="all, delete-orphan")


class ProductReviewVote(Base):
    """Helpful votes cast by authenticated users on customer product reviews."""
    __tablename__ = "product_review_votes"

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(
        Integer,
        ForeignKey("product_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("review_id", "user_id", name="uq_review_user_vote"),
    )

    review = relationship("ProductReview", back_populates="votes")
    user = relationship("User")


class UserAddress(Base):
    """Saved delivery and billing addresses for customer accounts."""
    __tablename__ = "user_addresses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False)
    street_address = Column(String(255), nullable=False)
    apartment = Column(String(100), nullable=True)
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    pincode = Column(String(10), nullable=False)
    country = Column(String(100), nullable=False, default="India")
    is_default = Column(Boolean, nullable=False, default=False)
    address_type = Column(String(20), nullable=False, default="HOME")  # HOME, WORK, OTHER
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User", back_populates="addresses")


class Cart(Base):
    """Persistent customer shopping bag for authenticated users."""
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User", back_populates="cart")
    items = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan", order_by="CartItem.id.asc()")


class CartItem(Base):
    """Line item in a user's persistent cart, optionally referencing a product variant."""
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)
    cart_id = Column(Integer, ForeignKey("carts.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_id = Column(Integer, ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True)
    quantity = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    cart = relationship("Cart", back_populates="items")
    product = relationship("Product")
    variant = relationship("ProductVariant")


class Wishlist(Base):
    """Persistent user wishlist."""
    __tablename__ = "wishlists"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="wishlist")
    items = relationship("WishlistItem", back_populates="wishlist", cascade="all, delete-orphan", order_by="WishlistItem.id.desc()")


class WishlistItem(Base):
    """Single item saved in a user's wishlist."""
    __tablename__ = "wishlist_items"

    id = Column(Integer, primary_key=True, index=True)
    wishlist_id = Column(Integer, ForeignKey("wishlists.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("wishlist_id", "product_id", name="uq_wishlist_product"),
    )

    wishlist = relationship("Wishlist", back_populates="items")
    product = relationship("Product")


class PlatformSetting(Base):
    """Key-value store for administrator-configurable platform settings.

    Only predefined keys with real backend effects are stored here.
    """
    __tablename__ = "platform_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    updated_by_admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class HomepageSection(Base):
    """Admin-configurable homepage section for draft and published storefront states."""
    __tablename__ = "homepage_sections"

    id = Column(Integer, primary_key=True, index=True)
    section_key = Column(String(50), nullable=False, index=True)  # trending, deals, categories, new_arrivals, featured
    title = Column(String(100), nullable=False)
    subtitle = Column(String(255), nullable=True)
    is_enabled = Column(Boolean, nullable=False, default=True)
    display_order = Column(Integer, nullable=False, default=0)
    mode = Column(String(20), nullable=False, default="MANUAL")  # MANUAL, AUTOMATIC
    max_items = Column(Integer, nullable=False, default=10)
    is_published = Column(Boolean, nullable=False, default=False)  # False = Draft, True = Published
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    updated_by_admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    items = relationship(
        "HomepageSectionItem",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="HomepageSectionItem.display_order.asc()",
    )
    updated_by_admin = relationship("User")

    __table_args__ = (
        UniqueConstraint("section_key", "is_published", name="uq_homepage_section_key_published"),
    )


class HomepageSectionItem(Base):
    """Curated product or category item belonging to a homepage section."""
    __tablename__ = "homepage_section_items"

    id = Column(Integer, primary_key=True, index=True)
    section_id = Column(Integer, ForeignKey("homepage_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=True, index=True)
    display_order = Column(Integer, nullable=False, default=0)
    badge_text = Column(String(50), nullable=True)
    original_price = Column(Numeric(10, 2), nullable=True)
    deal_price = Column(Numeric(10, 2), nullable=True)
    discount_percentage = Column(Integer, nullable=True)
    start_date = Column(DateTime(timezone=True), nullable=True)
    end_date = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    section = relationship("HomepageSection", back_populates="items")
    product = relationship("Product")
    category = relationship("Category")





