"""FastAPI REST API application for MarketHub."""

import os
import uuid
import time
import json
import hmac
import ipaddress
import re
import logging
import threading
from typing import Literal
from decimal import Decimal
from datetime import datetime, timezone, timedelta, date, time as dt_time
from fastapi import FastAPI, Depends, HTTPException, status, Query, Header, UploadFile, File
from starlette.requests import Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import Response, FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session, aliased, joinedload, selectinload
from sqlalchemy import func, cast, Date, or_, desc, and_, case
import jwt
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

logger = logging.getLogger(__name__)

# Configurable seller reapplication waiting period in days (default: 30 days)
SELLER_REAPPLICATION_COOLDOWN_DAYS = int(os.getenv("SELLER_REAPPLICATION_COOLDOWN_DAYS", "30"))

# Configurable rate limiting thresholds
RATE_LIMIT_LOGIN = os.getenv("RATE_LIMIT_LOGIN", "10/minute")
RATE_LIMIT_SIGNUP = os.getenv("RATE_LIMIT_SIGNUP", "5/minute")
RATE_LIMIT_DEFAULT = os.getenv("RATE_LIMIT_DEFAULT", "100/minute")
TRUSTED_PROXY_CIDRS = tuple(
ipaddress.ip_network(value.strip(), strict=False)
for value in os.getenv("TRUSTED_PROXY_CIDRS", "").split(",")
if value.strip()
)


def get_client_ip(request: Request) -> str:
    """Use forwarded addresses only when the immediate peer is a trusted proxy."""
    peer = request.client.host if request.client else get_remote_address(request)
    try:
        peer_ip = ipaddress.ip_address(peer)
    except ValueError:
        return peer

    if not any(peer_ip in network for network in TRUSTED_PROXY_CIDRS):
        return str(peer_ip)

    forwarded = request.headers.get("X-Forwarded-For")
    if not forwarded:
        return str(peer_ip)
    try:
        chain = [ipaddress.ip_address(value.strip()) for value in forwarded.split(",")]
    except ValueError:
        return str(peer_ip)

    chain.append(peer_ip)
    while len(chain) > 1 and any(chain[-1] in network for network in TRUSTED_PROXY_CIDRS):
        chain.pop()
    return str(chain[-1])


limiter = Limiter(
    key_func=get_client_ip,
    default_limits=[RATE_LIMIT_DEFAULT],
    enabled=os.environ.get("RATELIMIT_ENABLED", "true").lower() not in ("false", "0"),
)


from functools import wraps

def rate_limit_auth(limit_str: str):
    """Rate limit decorator supporting both FastAPI HTTP requests and direct unit-test function calls."""
    def decorator(func):
        slowapi_wrapper = limiter.limit(limit_str)(func)

        @wraps(func)
        def wrapper(*args, **kwargs):
            has_req = any(isinstance(a, Request) for a in args) or any(isinstance(v, Request) for v in kwargs.values())
            if not has_req:
                return func(*args, **kwargs)
            return slowapi_wrapper(*args, **kwargs)

        return wrapper

    return decorator


from database import get_db
from notifications import send_seller_notification, send_support_reply_notification
import search_sync
import search_service
from models import (
    User,
    SellerApplication,
    Category,
    Product,
    ProductVariant,
    InventoryAdjustment,
    Order,
    OrderItem,
    ReturnRequest,
    ReturnPickup,
    ReturnTrackingEvent,
    RefundRequest,
    SupportQuery,
    SupportQueryReply,
    ProductReview,
    ProductReviewVote,
    UserAddress,
    Cart,
    CartItem,
    Wishlist,
    WishlistItem,
    AdminAuditLog,
    PlatformSetting,
    HomepageSection,
    HomepageSectionItem,
)
from schemas import (
    UserCreate,
    UserLogin,
    UserResponse,
    AuthResponse,
    LoginResponse,
    MessageResponse,
    SellerApplicationCreate,
    SellerRegisterRequest,
    SellerRegisterResponse,
    SellerDraftSave,
    SellerDraftResponse,
    SellerApplicationReview,
    AdminStatsResponse,
    AdminUsersListResponse,
    AdminApplicationsListResponse,
    CategoryResponse,
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    PublicProductItem,
    PublicProductsListResponse,
    SearchProductsResponse,
    ImageUploadResponse,
    AdminProductItem,
    AdminProductsListResponse,
    AdminProductModerationPayload,
    InventoryAdjustmentCreate,
    InventoryAdjustmentResponse,
    OrderItemFulfillmentUpdate,
    SellerOrderItemResponse,
    ReturnStatusUpdate,
    SellerReturnResponse,
    RefundStatusUpdate,
    SellerRefundResponse,
    SellerOverviewStatsResponse,
    SupportQueryCreate,
    SupportQueryStatusUpdate,
    SupportQueryResponse,
    SupportQueryListResponse,
    SupportQuerySubmitResponse,
    SupportQueryReplyCreate,
    SupportQueryReplyResponse,
    ProductReviewCreate,
    ProductReviewUpdate,
    ProductReviewItem,
    SellerReviewReplyRequest,
    ProductReviewsSummaryResponse,
    ReviewHelpfulVoteResponse,
    ProductVariantItem,
    ProductVariantCreate,
    ProductVariantUpdate,
    SellerPublicInfo,
    ProductDeliveryCheckRequest,
    ProductDeliveryCheckResponse,
    ProductInquiryItem,
    ProductInquiryReplyItem,
    ProductInquiriesResponse,
    SellerInquiryReplyCreate,
    SellerInquiryItem,
    SellerInquiriesListResponse,
    AddressCreate,
    AddressUpdate,
    AddressResponse,
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartSyncRequest,
    CartItemDetail,
    CartResponse,
    WishlistAddRequest,
    WishlistItemDetail,
    WishlistResponse,
    DirectBuyItem,
    CheckoutSummaryRequest,
    CheckoutSummaryResponse,
    CheckoutSellerGroup,
    CheckoutLineItem,
    OrderCreateRequest,
    OrderResponse,
    OrderListResponse,
    OrderItemPublic,
    OrderSellerFulfillmentGroup,
    OrderCancelRequest,
    ReturnRequestCreate,
    ReturnVariantOption,
    PickupScheduleUpdate,
    PickupStatusUpdate,
    ReturnInspectionUpdate,
    ReplacementDispatchUpdate,
    ShiprocketTrackingWebhook,
    SellerFulfillmentUpdateRequest,
    PublicStoreProfileResponse,
    AdminCategoryCreate,
    AdminCategoryUpdate,
    AdminAccountStatusUpdate,
    AdminUserUpdatePayload,
    AdminProductCreatePayload,
    AdminProductUpdatePayload,
    AdminInventoryAdjustRequest,
    AdminOrderStatusUpdatePayload,
    AdminPaymentItem,
    AdminPaymentsListResponse,
    AdminReviewItem,
    AdminReviewsListResponse,
    AdminReviewModerationPayload,
    PlatformSettingResponse,
    PlatformSettingUpdate,
    HomepageItemResponse,
    HomepageSectionResponse,
    HomepageConfigResponse,
    HomepageSectionUpdatePayload,
    HomepageItemCreatePayload,
    HomepageItemUpdatePayload,
    HomepageReorderSectionsPayload,
    HomepageReorderItemsPayload,
)
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    revoke_token,
)

def get_seller_reapplication_cooldown_days(db: Session) -> int:
    """Fetch seller reapplication cooldown in days from PlatformSetting with validation and fallback."""
    try:
        setting = db.query(PlatformSetting).filter(PlatformSetting.key == "seller_reapplication_cooldown_days").first()
        if setting and setting.value:
            val = int(setting.value)
            if 1 <= val <= 90:
                return val
    except Exception:
        pass
    return SELLER_REAPPLICATION_COOLDOWN_DAYS


# --- 1. Application Setup, Middleware & Startup Validation ---

app = FastAPI(
    title="MarketHub API",
    description="Multi-vendor e-commerce marketplace REST API built with FastAPI and PostgreSQL.",
    version="1.0.0",
)

# Connect SlowAPI limiter and error handling
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

@app.on_event("startup")
def startup_environment_validation():
    """Validate critical environment variables at application startup without exposing secret values."""
    missing = []
    if not os.getenv("DATABASE_URL"):
        missing.append("DATABASE_URL")
    if not (os.getenv("JWT_SECRET_KEY") or os.getenv("SECRET_KEY")):
        missing.append("JWT_SECRET_KEY (or SECRET_KEY)")
    if missing:
        raise RuntimeError(
            f"MarketHub startup failed: Missing required environment variables: {', '.join(missing)}. "
            "Please check backend/.env against backend/.env.example."
        )


_worker_instance = None
_worker_thread = None


@app.on_event("startup")
def startup_search_sync_worker():
    """Start embedded search sync outbox worker if enabled (default: true).

    In production, can be disabled with ENABLE_EMBEDDED_SEARCH_WORKER=false to allow
    dedicated standalone worker processes (search_sync_worker.py) to manage the outbox.
    """
    global _worker_instance, _worker_thread
    if os.getenv("ENABLE_EMBEDDED_SEARCH_WORKER", "true").lower() in ("true", "1", "yes"):
        try:
            from search_sync_worker import SearchSyncWorker
            _worker_instance = SearchSyncWorker(poll_interval=1.0, batch_size=20)
            _worker_thread = threading.Thread(
                target=_worker_instance.run_forever,
                daemon=True,
                name="EmbeddedSearchSyncWorkerThread",
            )
            _worker_thread.start()
            logger.info("Embedded SearchSyncWorker thread started (poll_interval=1.0s, batch_size=20).")
        except Exception as exc:
            logger.error("Failed to start embedded SearchSyncWorker: %s", exc)


@app.on_event("startup")
def startup_meilisearch_initialization():
    """Ensure Meilisearch products index and settings are auto-initialized at startup.

    Runs in a background daemon thread to prevent blocking FastAPI server availability
    or halting the application if Meilisearch container is starting up or temporarily offline.
    """
    if os.getenv("ENABLE_MEILISEARCH_AUTO_INIT", "true").lower() in ("true", "1", "yes"):
        def _auto_init():
            try:
                from meilisearch_client import ensure_products_index_initialized
                res = ensure_products_index_initialized(wait=True, timeout_ms=15000)
                logger.info(
                    "Meilisearch products index auto-initialization finished: status=%s",
                    res.get("status"),
                )
            except Exception as exc:
                logger.warning(
                    "Meilisearch products index auto-initialization deferred or failed: %s",
                    exc,
                )

        init_thread = threading.Thread(
            target=_auto_init,
            daemon=True,
            name="MeilisearchAutoInitThread",
        )
        init_thread.start()
        logger.info("Background thread launched for Meilisearch index auto-initialization.")


@app.on_event("shutdown")
def shutdown_search_sync_worker():
    """Signal embedded worker to stop gracefully on application shutdown."""
    global _worker_instance
    if _worker_instance:
        try:
            _worker_instance.stop()
            logger.info("Embedded SearchSyncWorker signaled to stop.")
        except Exception as exc:
            logger.error("Failed to cleanly stop embedded SearchSyncWorker: %s", exc)

# Configure Cross-Origin Resource Sharing (CORS) so Vite frontend can communicate
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure persistent local upload directory for merchant product media
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_ROOT = os.path.join(BASE_DIR, "uploads")
PRODUCT_UPLOAD_DIR = os.path.join(UPLOAD_ROOT, "products")
RETURN_UPLOAD_DIR = os.path.join(BASE_DIR, "private_uploads", "returns")
LEGACY_RETURN_UPLOAD_DIR = os.path.join(UPLOAD_ROOT, "returns")
os.makedirs(PRODUCT_UPLOAD_DIR, exist_ok=True)
os.makedirs(RETURN_UPLOAD_DIR, exist_ok=True)

class PublicUploadFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        if path == "returns" or path.startswith("returns/"):
            return Response(status_code=404)
        return await super().get_response(path, scope)


app.mount("/uploads", PublicUploadFiles(directory=UPLOAD_ROOT), name="uploads")

# HTTPBearer extracts the "Authorization: Bearer <token>" header automatically
security = HTTPBearer(auto_error=False)


# --- 2. Authentication & Authorization Dependencies ---

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """Dependency: Validates JWT token and returns the authenticated User record.

    Raises:
    - 401 Unauthorized if token is missing, expired, revoked, or invalid.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = decode_access_token(token, db=db)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e) or "Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_raw = payload.get("sub")
    try:
        user_id = int(user_id_raw)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> User | None:
    """Optional user dependency: returns User if valid Bearer token provided, None otherwise."""
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials, db=db)
        user_id_raw = payload.get("sub")
        if user_id_raw:
            return db.query(User).filter(User.id == int(user_id_raw)).first()
    except Exception:
        return None
    return None


def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Dependency: Restricts endpoint access strictly to users with the ADMIN role.

    Raises:
    - 403 Forbidden if the authenticated user is a BUYER or SELLER.
    """
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    return current_user


def record_admin_audit(
    db: Session,
    admin_user: User | None,
    action: str,
    entity_type: str,
    entity_id: str | int | None = None,
    previous_value: dict | None = None,
    new_value: dict | None = None,
    reason: str | None = None,
    request: Request | None = None,
) -> AdminAuditLog:
    """Helper to record immutable administrative audit log entries."""
    request_ip = None
    user_agent = None
    if request:
        try:
            request_ip = get_client_ip(request)
            user_agent = request.headers.get("User-Agent")
        except Exception:
            pass

    log_entry = AdminAuditLog(
        admin_user_id=admin_user.id if admin_user else None,
        admin_name=admin_user.name if admin_user else "System",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        previous_value=previous_value,
        new_value=new_value,
        reason=reason,
        request_ip=request_ip,
        user_agent=user_agent,
    )
    db.add(log_entry)
    db.flush()
    return log_entry



class SellerContext:
    """Encapsulates the authenticated merchant and their verified boutique storefront."""
    def __init__(self, user: User, application: SellerApplication):
        self.user = user
        self.application = application
        self.seller_id = user.id
        self.shop_name = application.shop_name


def get_current_approved_seller(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SellerContext:
    """Dependency: Restricts access strictly to merchants with an APPROVED seller application.

    Raises:
    - 403 Forbidden if the user is a BUYER or if their seller application is pending/rejected.
    """
    if current_user.role not in ("SELLER", "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved seller privileges required to access this resource",
        )

    application = (
        db.query(SellerApplication)
        .filter(
            SellerApplication.user_id == current_user.id,
            SellerApplication.status == "APPROVED",
        )
        .order_by(SellerApplication.id.desc())
        .first()
    )

    if not application:
        if current_user.role == "ADMIN":
            # Allow admins to test seller functionality with an automatically provisioned shop
            application = (
                db.query(SellerApplication)
                .filter(SellerApplication.user_id == current_user.id)
                .first()
            )
            if not application:
                application = SellerApplication(
                    user_id=current_user.id,
                    shop_name=f"{current_user.name}'s Boutique",
                    status="APPROVED",
                )
                db.add(application)
                db.commit()
                db.refresh(application)
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="An approved seller account is required to access the seller dashboard",
            )

    return SellerContext(user=current_user, application=application)


def _sellable_products_query(db: Session):
    approved_application = (
        db.query(SellerApplication.id)
        .filter(
            SellerApplication.user_id == Product.seller_id,
            SellerApplication.status == "APPROVED",
        )
        .exists()
    )
    return (
        db.query(Product)
        .join(User, User.id == Product.seller_id)
        .filter(
            User.role.in_(("SELLER", "ADMIN")),
            approved_application,
            Product.is_active.is_(True),
            Product.moderation_status == "APPROVED",
            Product.price > 0,
            Product.name.isnot(None),
            func.length(func.trim(Product.name)) > 0,
        )
    )


def _get_sellable_product(db: Session, product_id: int, *, for_update: bool = False) -> Product | None:
    query = _sellable_products_query(db).filter(Product.id == product_id)
    if for_update:
        query = query.with_for_update()
    return query.first()


def _has_product_variants(db: Session, product_id: int, active_only: bool = True) -> bool:
    query = db.query(ProductVariant.id).filter(ProductVariant.product_id == product_id)
    if active_only:
        query = query.filter(ProductVariant.is_active.is_(True))
    return query.first() is not None


def _get_default_variant(db: Session, product_id: int) -> ProductVariant | None:
    """Return the first active in-stock variant, or the first active variant if none in stock."""
    # 1. Prefer active variant that is in stock
    var = (
        db.query(ProductVariant)
        .filter(
            ProductVariant.product_id == product_id,
            ProductVariant.is_active.is_(True),
            ProductVariant.stock_quantity > 0,
        )
        .order_by(ProductVariant.id.asc())
        .first()
    )
    if var:
        return var
    # 2. Otherwise return first active variant
    return (
        db.query(ProductVariant)
        .filter(
            ProductVariant.product_id == product_id,
            ProductVariant.is_active.is_(True),
        )
        .order_by(ProductVariant.id.asc())
        .first()
    )


def _sync_parent_stock_from_variants(db: Session, product: Product) -> int | None:
    """Keep the parent stock as the sum of active variants when variants exist."""
    db.flush()
    variant_count = (
        db.query(func.count(ProductVariant.id))
        .filter(ProductVariant.product_id == product.id)
        .scalar()
    )
    if not variant_count:
        return None
    active_stock = (
        db.query(func.coalesce(func.sum(ProductVariant.stock_quantity), 0))
        .filter(
            ProductVariant.product_id == product.id,
            ProductVariant.is_active.is_(True),
        )
        .scalar()
    )
    product.stock_quantity = int(active_stock or 0)
    return product.stock_quantity


def _restore_order_item_inventory(
    db: Session,
    item: OrderItem,
    order: Order,
    reason: str,
) -> int:
    product = (
        db.query(Product)
        .filter(Product.id == item.product_id)
        .with_for_update()
        .first()
    )
    if not product:
        raise HTTPException(status_code=409, detail="Purchased product no longer exists; inventory needs review")

    variant = None
    if item.variant_id is not None:
        variant = (
            db.query(ProductVariant)
            .filter(
                ProductVariant.id == item.variant_id,
                ProductVariant.product_id == product.id,
            )
            .with_for_update()
            .first()
        )
        if not variant:
            raise HTTPException(status_code=409, detail="Purchased variant no longer exists; inventory needs review")
    elif item.variant_title_snapshot and _has_product_variants(db, product.id):
        raise HTTPException(status_code=409, detail="Purchased variant identity is unavailable; inventory needs review")

    if variant:
        previous_stock = variant.stock_quantity
        variant.stock_quantity += item.quantity
        new_stock = variant.stock_quantity
        _sync_parent_stock_from_variants(db, product)
    else:
        previous_stock = product.stock_quantity
        product.stock_quantity += item.quantity
        new_stock = product.stock_quantity

    db.add(
        InventoryAdjustment(
            product_id=product.id,
            variant_id=variant.id if variant else None,
            seller_id=item.seller_id,
            change_quantity=item.quantity,
            previous_stock=previous_stock,
            new_stock=new_stock,
            reason=reason,
            notes=f"Order #{order.order_number} cancelled",
        )
    )
    return product.id


def _refresh_order_status(order: Order, items: list[OrderItem]) -> None:
    if not items:
        return
    statuses = {item.fulfillment_status for item in items}
    if statuses == {"CANCELLED"}:
        order.status = "CANCELLED"
    elif statuses == {"DELIVERED"}:
        order.status = "DELIVERED"
    elif statuses.intersection({"SHIPPED", "DELIVERED"}):
        order.status = "SHIPPED"
    else:
        order.status = "PROCESSING"



# --- 3. Public & Authentication Endpoints ---

@app.get("/")
def home():
    """Health check endpoint to verify backend server status."""
    return {"message": "MarketHub API is running"}


@app.get("/api/products", response_model=PublicProductsListResponse)
def list_public_products(
    category_id: int | None = Query(None, description="Filter by category ID"),
    search: str | None = Query(None, description="Search products by title or description"),
    in_stock_only: bool | None = Query(None, description="Filter only in-stock products"),
    page: int | None = Query(None, ge=1, description="1-based page number"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Retrieve active marketplace products published by approved merchants for storefront display.

    Guarantees:
    - Products must belong to approved sellers (User.role in ['SELLER', 'ADMIN'] and approved SellerApplication).
    - Products must be active (is_active == True).
    - Products must not be suspended by administrators (moderation_status == 'APPROVED').
    - Product data must be valid (price > 0, non-empty name).
    - Stock quantity and availability status are calculated and exposed without leaking private seller credentials.
    """
    if page is not None:
        offset = (page - 1) * limit
    approved_seller_ids_query = (
        db.query(SellerApplication.user_id)
        .join(User, User.id == SellerApplication.user_id)
        .filter(
            User.role.in_(["SELLER", "ADMIN"]),
            SellerApplication.status == "APPROVED",
        )
        .distinct()
    )

    query = (
        db.query(
            Product,
            Category.name.label("category_name"),
            SellerApplication.shop_name.label("store_name"),
        )
        .join(Category, Product.category_id == Category.id)
        .outerjoin(
            SellerApplication,
            (SellerApplication.user_id == Product.seller_id) & (SellerApplication.status == "APPROVED"),
        )
        .filter(
            Product.seller_id.in_(approved_seller_ids_query),
            Product.is_active == True,
            Product.moderation_status == "APPROVED",
            Product.price > 0,
            Product.name.isnot(None),
            func.length(func.trim(Product.name)) > 0,
            ~Category.name.ilike("%test%"),
            ~Category.slug.ilike("%test%"),
        )
    )

    if category_id is not None:
        query = query.filter(Product.category_id == category_id)

    if in_stock_only:
        query = query.filter(Product.stock_quantity > 0)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(Product.name.ilike(term), Product.description.ilike(term)))

    total = query.count()
    if category_id is None and (not search or not search.strip()):
        # Balanced category distribution for public catalog:
        # Partitions by category_id and sorts by rn to interleave all active categories
        subq = (
            db.query(
                Product.id.label("p_id"),
                func.row_number()
                .over(
                    partition_by=Product.category_id,
                    order_by=desc(Product.id),
                )
                .label("rn"),
            )
            .join(Category, Product.category_id == Category.id)
            .filter(
                Product.seller_id.in_(approved_seller_ids_query),
                Product.is_active == True,
                Product.moderation_status == "APPROVED",
                Product.price > 0,
                Product.name.isnot(None),
                func.length(func.trim(Product.name)) > 0,
                ~Category.name.ilike("%test%"),
                ~Category.slug.ilike("%test%"),
            )
        )
        if in_stock_only:
            subq = subq.filter(Product.stock_quantity > 0)
        subq_alias = subq.subquery()

        rows = (
            query.join(subq_alias, Product.id == subq_alias.c.p_id)
            .order_by(subq_alias.c.rn.asc(), Product.category_id.asc())
            .offset(offset)
            .limit(limit)
            .all()
        )
    else:
        rows = query.order_by(desc(Product.id)).offset(offset).limit(limit).all()

    items = []
    product_ids = [p.id for p, _, _ in rows]
    variants_by_product: dict[int, list[ProductVariantItem]] = {}
    if product_ids:
        db_variants = (
            db.query(ProductVariant)
            .filter(ProductVariant.product_id.in_(product_ids), ProductVariant.is_active == True)
            .order_by(ProductVariant.id.asc())
            .all()
        )
        for v in db_variants:
            variants_by_product.setdefault(v.product_id, []).append(
                ProductVariantItem(
                    id=v.id,
                    product_id=v.product_id,
                    sku=v.sku,
                    title=v.title,
                    attributes=v.attributes or {},
                    price=v.price,
                    stock_quantity=v.stock_quantity,
                    is_active=v.is_active,
                    is_in_stock=v.stock_quantity > 0,
                )
            )

    for p, cat_name, s_name in rows:
        is_in_stock = p.stock_quantity > 0
        if p.stock_quantity <= 0:
            avail_status = "OUT_OF_STOCK"
        elif p.stock_quantity <= 5:
            avail_status = "LOW_STOCK"
        else:
            avail_status = "IN_STOCK"

        items.append(
            PublicProductItem(
                id=p.id,
                name=p.name,
                description=p.description,
                price=p.price,
                category_id=p.category_id,
                category_name=cat_name,
                category=cat_name,
                image_url=p.image_url,
                images=p.images or ([] if not p.image_url else [p.image_url]),
                stock_quantity=p.stock_quantity,
                is_in_stock=is_in_stock,
                availability_status=avail_status,
                store_name=s_name,
                store_slug=re.sub(r'[^a-zA-Z0-9]+', '-', s_name.lower()).strip('-') if s_name else (str(p.seller_id) if p.seller_id else None),
                seller_id=p.seller_id,
                specifications=p.specifications or {},
                is_cod_eligible=p.is_cod_eligible,
                is_returnable=p.is_returnable,
                return_window_days=p.return_window_days,
                warranty_duration=p.warranty_duration,
                warranty_details=p.warranty_details,
                variants=variants_by_product.get(p.id, []),
            )
        )

    current_page = (offset // limit) + 1 if limit > 0 else 1
    total_pages = max(1, (total + limit - 1) // limit) if limit > 0 else 1

    return PublicProductsListResponse(
        total=total,
        total_count=total,
        current_page=current_page,
        page_size=limit,
        total_pages=total_pages,
        products=items,
    )


@app.get("/api/search/products", response_model=SearchProductsResponse)
def search_marketplace_products(
    q: str | None = Query(None, description="Search query string"),
    category_id: int | None = Query(None, description="Filter by category ID"),
    min_price: float | None = Query(None, ge=0, description="Minimum price filter"),
    max_price: float | None = Query(None, ge=0, description="Maximum price filter"),
    in_stock: bool | None = Query(None, description="Filter only in-stock products"),
    seller_id: int | None = Query(None, description="Filter by seller ID"),
    sort: str = Query("relevance", description="Sort option: relevance, price_asc, price_desc, newest"),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    limit: int = Query(20, ge=1, le=100, description="Results per page (max 100)"),
    db: Session = Depends(get_db),
):
    """Dedicated marketplace product search endpoint with Meilisearch and PostgreSQL fallback.

    Supports:
    - Fast typo-tolerant keyword search across title, description, category, merchant, and SKU.
    - Category, price range, stock availability, and merchant filtering.
    - Sorting by relevance, price (asc/desc), and newest arrivals.
    - Automatic, seamless fallback to PostgreSQL if Meilisearch is unavailable.
    """
    return search_service.search_products(
        db=db,
        q=q,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        seller_id=seller_id,
        sort=sort,
        page=page,
        limit=limit,
    )


@app.get("/api/products/{product_id}", response_model=PublicProductItem)
def get_public_product(
    product_id: int,
    db: Session = Depends(get_db),
):
    """Retrieve public product details for a single approved, active product by ID.

    Guarantees:
    - Product must belong to an approved seller (User.role in ['SELLER', 'ADMIN'] and approved SellerApplication).
    - Product must be active (is_active == True) and approved by moderation (moderation_status == 'APPROVED').
    - Product must have a valid name and price > 0.
    - If unavailable or nonexistent, raises 404 NOT FOUND.
    - Safe for storefront visitors (no private seller emails, hashes, or contact data exposed).
    """
    approved_seller_ids_query = (
        db.query(SellerApplication.user_id)
        .join(User, User.id == SellerApplication.user_id)
        .filter(
            User.role.in_(["SELLER", "ADMIN"]),
            SellerApplication.status == "APPROVED",
        )
        .distinct()
    )

    row = (
        db.query(
            Product,
            Category.name.label("category_name"),
            SellerApplication.shop_name.label("store_name"),
        )
        .join(Category, Product.category_id == Category.id)
        .outerjoin(
            SellerApplication,
            (SellerApplication.user_id == Product.seller_id) & (SellerApplication.status == "APPROVED"),
        )
        .filter(
            Product.id == product_id,
            Product.seller_id.in_(approved_seller_ids_query),
            Product.is_active == True,
            Product.moderation_status == "APPROVED",
            Product.price > 0,
            Product.name.isnot(None),
            func.length(func.trim(Product.name)) > 0,
        )
        .first()
    )

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product #{product_id} not found or is currently unavailable",
        )

    p, cat_name, s_name = row
    is_in_stock = p.stock_quantity > 0
    if p.stock_quantity <= 0:
        avail_status = "OUT_OF_STOCK"
    elif p.stock_quantity <= 5:
        avail_status = "LOW_STOCK"
    else:
        avail_status = "IN_STOCK"

    # Database-backed Product Variants
    db_variants = (
        db.query(ProductVariant)
        .filter(ProductVariant.product_id == p.id, ProductVariant.is_active == True)
        .order_by(ProductVariant.id.asc())
        .all()
    )
    variants_list = [
        ProductVariantItem(
            id=v.id,
            product_id=v.product_id,
            sku=v.sku,
            title=v.title,
            attributes=v.attributes or {},
            price=v.price,
            stock_quantity=v.stock_quantity,
            is_active=v.is_active,
            is_in_stock=(v.stock_quantity > 0),
        )
        for v in db_variants
    ]

    # Genuine Seller Rating Calculation across all products by this seller
    seller_ratings = (
        db.query(ProductReview.rating)
        .join(Product, Product.id == ProductReview.product_id)
        .filter(Product.seller_id == p.seller_id, Product.is_active == True)
        .all()
    )
    total_seller_revs = len(seller_ratings)
    if total_seller_revs >= 3:
        avg_seller_rating = round(sum(r[0] for r in seller_ratings) / total_seller_revs, 1)
        has_sufficient = True
    else:
        avg_seller_rating = None
        has_sufficient = False

    # Other products from the same merchant
    other_prods_query = (
        db.query(
            Product,
            Category.name.label("category_name"),
            SellerApplication.shop_name.label("store_name"),
        )
        .join(Category, Product.category_id == Category.id)
        .outerjoin(
            SellerApplication,
            (SellerApplication.user_id == Product.seller_id) & (SellerApplication.status == "APPROVED"),
        )
        .filter(
            Product.seller_id == p.seller_id,
            Product.id != p.id,
            Product.is_active == True,
            Product.moderation_status == "APPROVED",
            Product.price > 0,
        )
        .limit(4)
        .all()
    )
    other_prods_list = []
    for op, op_cat, op_store in other_prods_query:
        op_in_stock = op.stock_quantity > 0
        op_status = "OUT_OF_STOCK" if op.stock_quantity <= 0 else ("LOW_STOCK" if op.stock_quantity <= 5 else "IN_STOCK")
        other_prods_list.append(
            PublicProductItem(
                id=op.id,
                name=op.name,
                description=op.description,
                price=op.price,
                category_id=op.category_id,
                category_name=op_cat,
                category=op_cat,
                image_url=op.image_url,
                stock_quantity=op.stock_quantity,
                is_in_stock=op_in_stock,
                availability_status=op_status,
                store_name=op_store,
                seller_id=op.seller_id,
            )
        )

    # Seller Public Details
    seller_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == p.seller_id, SellerApplication.status == "APPROVED")
        .first()
    )
    effective_shop_name = s_name or (seller_app.shop_name if seller_app else "MarketHub Boutique")
    seller_slug = re.sub(r'[^a-zA-Z0-9]+', '-', effective_shop_name.lower()).strip('-') if effective_shop_name else str(p.seller_id)
    seller_info = SellerPublicInfo(
        seller_id=p.seller_id,
        shop_name=effective_shop_name,
        slug=seller_slug,
        business_description=seller_app.business_description if seller_app else None,
        city=seller_app.city if seller_app else None,
        state=seller_app.state if seller_app else None,
        is_verified=True,
        member_since=seller_app.created_at.strftime("%B %Y") if seller_app and seller_app.created_at else None,
        average_rating=avg_seller_rating,
        total_reviews=total_seller_revs,
        has_sufficient_ratings=has_sufficient,
        other_products=other_prods_list,
    )

    # Multi-image list resolution
    product_images = []
    if p.images and isinstance(p.images, list) and len(p.images) > 0:
        product_images = [img for img in p.images if img and str(img).strip()]
    if not product_images and p.image_url:
        product_images = [p.image_url]

    return PublicProductItem(
        id=p.id,
        name=p.name,
        description=p.description,
        price=p.price,
        category_id=p.category_id,
        category_name=cat_name,
        category=cat_name,
        image_url=p.image_url,
        images=product_images,
        stock_quantity=p.stock_quantity,
        is_in_stock=is_in_stock,
        availability_status=avail_status,
        store_name=s_name,
        store_slug=seller_slug,
        seller_id=p.seller_id,
        specifications=p.specifications or {},
        is_cod_eligible=p.is_cod_eligible if p.is_cod_eligible is not None else True,
        is_returnable=p.is_returnable if p.is_returnable is not None else True,
        return_window_days=p.return_window_days or 7,
        warranty_duration=p.warranty_duration,
        warranty_details=p.warranty_details,
        variants=variants_list,
        seller_info=seller_info,
    )


# --- Product Ratings & Reviews Endpoints ---

@app.get("/api/products/{product_id}/reviews", response_model=ProductReviewsSummaryResponse)
def get_product_reviews(
    product_id: int,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    """Retrieve customer ratings breakdown and verified reviews for a product."""
    prod = db.query(Product).filter(Product.id == product_id, Product.is_active == True).first()
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or is currently unavailable",
        )

    # Optional current authenticated user
    user = get_optional_current_user(credentials, db)

    reviews = (
        db.query(ProductReview)
        .filter(ProductReview.product_id == product_id)
        .order_by(ProductReview.created_at.desc())
        .all()
    )

    # Track helpful votes cast by the current user
    user_voted_ids = set()
    if user:
        votes = (
            db.query(ProductReviewVote.review_id)
            .filter(ProductReviewVote.user_id == user.id)
            .all()
        )
        user_voted_ids = {v[0] for v in votes}

    total_reviews = len(reviews)
    distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    sum_ratings = 0
    user_review_item = None

    review_items = []
    for r in reviews:
        star = max(1, min(5, r.rating))
        distribution[star] += 1
        sum_ratings += star
        has_voted = r.id in user_voted_ids

        item = ProductReviewItem(
            id=r.id,
            product_id=r.product_id,
            user_id=r.user_id,
            user_name=r.user_name,
            rating=r.rating,
            title=r.title,
            comment=r.comment,
            verified_purchase=r.verified_purchase,
            helpful_count=r.helpful_count,
            has_voted_helpful=has_voted,
            seller_response=r.seller_response,
            seller_response_at=r.seller_response_at.isoformat() if r.seller_response_at else None,
            created_at=r.created_at.isoformat() if r.created_at else None,
            updated_at=r.updated_at.isoformat() if r.updated_at else None,
        )
        review_items.append(item)
        if user and r.user_id == user.id:
            user_review_item = item

    avg_rating = round(sum_ratings / total_reviews, 1) if total_reviews > 0 else 0.0

    # Verified purchase check for the authenticated user
    is_verified_purchaser = False
    if user:
        is_verified_purchaser = (
            db.query(OrderItem.id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(
                Order.buyer_id == user.id,
                OrderItem.product_id == product_id,
                OrderItem.fulfillment_status.in_(["DELIVERED", "COMPLETED"]),
            )
            .first()
            is not None
        )

    can_review = bool(user and user_review_item is None)

    return ProductReviewsSummaryResponse(
        product_id=product_id,
        average_rating=avg_rating,
        total_reviews=total_reviews,
        rating_distribution=distribution,
        user_review=user_review_item,
        can_review=can_review,
        is_verified_purchaser=is_verified_purchaser,
        reviews=review_items,
    )


@app.post("/api/products/{product_id}/reviews", response_model=ProductReviewItem, status_code=status.HTTP_201_CREATED)
def submit_product_review(
    product_id: int,
    review_data: ProductReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit a verified customer review and rating for a product (Auth required, 1 review per buyer)."""
    prod = db.query(Product).filter(Product.id == product_id, Product.is_active == True).first()
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or is currently unavailable",
        )

    # 1 review per buyer per product check
    existing_review = (
        db.query(ProductReview)
        .filter(ProductReview.product_id == product_id, ProductReview.user_id == current_user.id)
        .first()
    )
    if existing_review:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already submitted a review for this product. You can update your existing review.",
        )

    # Validate rating
    if review_data.rating < 1 or review_data.rating > 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Rating must be between 1 and 5 stars.",
        )

    # Check verified purchase against actual completed/delivered orders
    is_verified = (
        db.query(OrderItem.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(
            Order.buyer_id == current_user.id,
            OrderItem.product_id == product_id,
            OrderItem.fulfillment_status.in_(["DELIVERED", "COMPLETED"]),
        )
        .first()
        is not None
    )

    new_review = ProductReview(
        product_id=product_id,
        user_id=current_user.id,
        user_name=current_user.name or "MarketHub Customer",
        rating=review_data.rating,
        title=review_data.title.strip(),
        comment=review_data.comment.strip(),
        verified_purchase=is_verified,
        helpful_count=0,
    )
    db.add(new_review)
    db.commit()
    db.refresh(new_review)

    return ProductReviewItem(
        id=new_review.id,
        product_id=new_review.product_id,
        user_id=new_review.user_id,
        user_name=new_review.user_name,
        rating=new_review.rating,
        title=new_review.title,
        comment=new_review.comment,
        verified_purchase=new_review.verified_purchase,
        helpful_count=0,
        has_voted_helpful=False,
        created_at=new_review.created_at.isoformat() if new_review.created_at else None,
        updated_at=None,
    )


@app.put("/api/products/{product_id}/reviews/{review_id}", response_model=ProductReviewItem)
def update_product_review(
    product_id: int,
    review_id: int,
    review_data: ProductReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update an existing customer review (Author or Admin only)."""
    rev = (
        db.query(ProductReview)
        .filter(ProductReview.id == review_id, ProductReview.product_id == product_id)
        .first()
    )
    if not rev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")

    if rev.user_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to edit this review",
        )

    if review_data.rating is not None:
        if review_data.rating < 1 or review_data.rating > 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Rating must be between 1 and 5 stars.",
            )
        rev.rating = review_data.rating

    if review_data.title is not None and review_data.title.strip():
        rev.title = review_data.title.strip()

    if review_data.comment is not None and review_data.comment.strip():
        rev.comment = review_data.comment.strip()

    rev.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rev)

    # Check if current user voted
    has_voted = (
        db.query(ProductReviewVote.id)
        .filter(ProductReviewVote.review_id == rev.id, ProductReviewVote.user_id == current_user.id)
        .first()
        is not None
    )

    return ProductReviewItem(
        id=rev.id,
        product_id=rev.product_id,
        user_id=rev.user_id,
        user_name=rev.user_name,
        rating=rev.rating,
        title=rev.title,
        comment=rev.comment,
        verified_purchase=rev.verified_purchase,
        helpful_count=rev.helpful_count,
        has_voted_helpful=has_voted,
        created_at=rev.created_at.isoformat() if rev.created_at else None,
        updated_at=rev.updated_at.isoformat() if rev.updated_at else None,
    )


@app.delete("/api/products/{product_id}/reviews/{review_id}")
def delete_product_review(
    product_id: int,
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a customer review (Author or Admin only)."""
    rev = (
        db.query(ProductReview)
        .filter(ProductReview.id == review_id, ProductReview.product_id == product_id)
        .first()
    )
    if not rev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")

    if rev.user_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete this review",
        )

    db.delete(rev)
    db.commit()
    return {"message": "Review deleted successfully"}


@app.post("/api/products/{product_id}/reviews/{review_id}/helpful", response_model=ReviewHelpfulVoteResponse)
def vote_review_helpful(
    product_id: int,
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Toggle a helpful vote on a customer review (Auth required, 1 vote per user)."""
    rev = db.query(ProductReview).filter(ProductReview.id == review_id, ProductReview.product_id == product_id).first()
    if not rev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")

    existing_vote = (
        db.query(ProductReviewVote)
        .filter(ProductReviewVote.review_id == review_id, ProductReviewVote.user_id == current_user.id)
        .first()
    )

    if existing_vote:
        # Toggle off / remove vote
        db.delete(existing_vote)
        rev.helpful_count = max(0, rev.helpful_count - 1)
        db.commit()
        return ReviewHelpfulVoteResponse(
            message="Helpful vote removed",
            helpful_count=rev.helpful_count,
            voted=False,
            has_voted=False,
        )
    else:
        # Register vote
        new_vote = ProductReviewVote(review_id=review_id, user_id=current_user.id)
        db.add(new_vote)
        rev.helpful_count += 1
        db.commit()
        return ReviewHelpfulVoteResponse(
            message="Helpful vote recorded",
            helpful_count=rev.helpful_count,
            voted=True,
            has_voted=True,
        )


# --- Product Delivery Pincode & COD Serviceability Checker ---

@app.post("/api/products/{product_id}/check-delivery", response_model=ProductDeliveryCheckResponse)
def check_product_delivery_serviceability(
    product_id: int,
    payload: ProductDeliveryCheckRequest,
    db: Session = Depends(get_db),
):
    """Verify Indian postal pincode serviceability, estimated delivery timeframe, and COD eligibility."""
    prod = db.query(Product).filter(Product.id == product_id, Product.is_active == True).first()
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or is currently unavailable",
        )

    code = payload.pincode.strip()
    if code in ("999999", "000000"):
        return ProductDeliveryCheckResponse(
            pincode=code,
            is_serviceable=False,
            estimated_delivery_days=0,
            estimated_delivery_date="",
            shipping_fee=0.0,
            cod_available=False,
            message=f"Delivery is currently unserviceable to PIN code {code}.",
        )

    prefix2 = code[:2]
    # Metro Zones: Delhi NCR (11), Mumbai (40), Bengaluru (56), Chennai (60), Kolkata (70), Hyderabad (50), Ahmedabad (38), Pune (41)
    metro_prefixes = {"11", "40", "56", "60", "70", "50", "38", "41"}
    remote_prefixes = {"19", "79"}

    now = datetime.now(timezone.utc)
    if prefix2 in metro_prefixes:
        days = 2
        zone_label = "Metro Express Zone"
    elif prefix2 in remote_prefixes:
        days = 6
        zone_label = "Special Transit Zone"
    else:
        days = 4
        zone_label = "Standard Postal Zone"

    delivery_date = now + timedelta(days=days)
    date_str = delivery_date.strftime("%A, %b %d")

    cod_available = bool(prod.is_cod_eligible)

    msg = f"Delivery available by {date_str} ({zone_label}). Free Shipping."
    if cod_available:
        msg += " Cash on Delivery (COD) available."
    else:
        msg += " Prepaid orders only (COD not available for this item)."

    return ProductDeliveryCheckResponse(
        pincode=code,
        is_serviceable=True,
        estimated_delivery_days=days,
        estimated_delivery_date=date_str,
        shipping_fee=0.0,
        cod_available=cod_available,
        message=msg,
    )


# --- Product Q&A and Inquiry Endpoints ---

@app.get("/api/products/{product_id}/inquiries", response_model=ProductInquiriesResponse)
def get_product_inquiries(
    product_id: int,
    db: Session = Depends(get_db),
):
    """Retrieve public customer questions and merchant responses for a product."""
    prod = db.query(Product).filter(Product.id == product_id, Product.is_active == True).first()
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    queries = (
        db.query(SupportQuery)
        .filter(SupportQuery.product_id == product_id, SupportQuery.is_public == True)
        .order_by(SupportQuery.created_at.desc())
        .all()
    )

    inquiry_items = []
    for q in queries:
        reply_items = []
        for rep in q.replies:
            sender_name = "MarketHub Support"
            if rep.sender_role == "SELLER":
                sender_name = "Merchant Partner"
                if rep.sender:
                    s_app = db.query(SellerApplication).filter(SellerApplication.user_id == rep.sender_id).first()
                    if s_app and s_app.shop_name:
                        sender_name = f"{s_app.shop_name} (Seller)"
            elif rep.admin:
                sender_name = f"{rep.admin.name} (MarketHub Support)"

            reply_items.append(
                ProductInquiryReplyItem(
                    id=rep.id,
                    query_id=rep.query_id,
                    sender_id=rep.sender_id or rep.admin_id,
                    sender_role=rep.sender_role,
                    sender_name=sender_name,
                    message=rep.message,
                    created_at=rep.created_at.isoformat() if rep.created_at else None,
                )
            )

        inquiry_items.append(
            ProductInquiryItem(
                id=q.id,
                product_id=q.product_id,
                seller_id=q.seller_id,
                user_id=q.user_id,
                name=q.name,
                question=q.message,
                subject=q.subject,
                status=q.status,
                created_at=q.created_at.isoformat() if q.created_at else None,
                replies=reply_items,
            )
        )

    return ProductInquiriesResponse(
        product_id=product_id,
        total=len(inquiry_items),
        inquiries=inquiry_items,
    )



@app.post(
    "/api/auth/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
@rate_limit_auth(RATE_LIMIT_SIGNUP)
def signup(
    request: Request = None,
    user_data: UserCreate = None,
    db: Session = Depends(get_db),
):
    """Register a new user account with hashed password and return access token."""
    existing_user = db.query(User).filter(User.email == user_data.email).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        role="BUYER",
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(new_user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "message": "User created successfully",
        "user": new_user,
    }


@app.post("/api/auth/login", response_model=AuthResponse)
@rate_limit_auth(RATE_LIMIT_LOGIN)
def login(
    request: Request = None,
    user_data: UserLogin = None,
    context: str | None = Query(None, description="Authentication entry point: 'home' or 'seller'"),
    db: Session = Depends(get_db),
):
    """Authenticate an account according to the selected entry point's role policy."""
    clean_email = (user_data.email or "").strip().lower()
    user = db.query(User).filter(func.lower(User.email) == clean_email).first()

    if not user or not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    user_role = (user.role or "BUYER").upper()

    latest_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .first()
    )

    query_context = context if isinstance(context, str) else None
    requested_context = query_context if query_context is not None else user_data.context
    login_context = "home" if requested_context is None else requested_context.strip().lower()
    if login_context == "become-a-seller":
        login_context = "seller"
    if login_context not in ("home", "seller"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid login entry point.",
        )

    # Sync legacy BUYER accounts with applications/drafts to SELLER
    if user_role == "BUYER" and latest_app:
        user.role = "SELLER"
        user_role = "SELLER"
        db.commit()

    application_status = (latest_app.status or "").upper() if latest_app else ""
    is_allowed_login = (
        user_role == "ADMIN"
        or (
            login_context == "home"
            and (
                user_role == "BUYER"
                or (user_role == "SELLER" and application_status == "APPROVED")
            )
        )
        or (
            login_context == "seller"
            and user_role == "SELLER"
            and application_status in ("APPROVED", "DRAFT", "PENDING", "REJECTED")
        )
    )
    if not is_allowed_login:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not allowed to log in here.",
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "message": "Login successful",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role or "BUYER",
            "seller_approval_pending_ack": False,
            "has_seller_application": latest_app is not None,
            "seller_application_status": latest_app.status if latest_app else None,
            "seller_application_step": latest_app.current_step if latest_app else None,
        },
    }


@app.get("/api/auth/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the profile details of the currently authenticated user."""
    latest_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == current_user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .first()
    )
    if current_user.role == "BUYER" and latest_app:
        current_user.role = "SELLER"
        db.commit()

    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role or "BUYER",
        "seller_approval_pending_ack": False,
        "has_seller_application": latest_app is not None,
        "seller_application_status": latest_app.status if latest_app else None,
        "seller_application_step": latest_app.current_step if latest_app else None,
    }


@app.post("/api/auth/logout", response_model=MessageResponse)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    """Revoke the current JWT access token so it cannot be reused."""
    if credentials and credentials.credentials:
        revoke_token(credentials.credentials, db=db)
    return {"message": "Successfully logged out"}


# --- 4. Seller Storefront Endpoints ---

@app.post(
    "/api/seller/draft",
    response_model=SellerDraftResponse,
    status_code=status.HTTP_200_OK,
)
def save_seller_draft(
    data: SellerDraftSave,
    db: Session = Depends(get_db),
    auth_header: str | None = Header(None, alias="Authorization"),
):
    """Save incomplete seller application progress as draft to resume later."""
    user: User | None = None
    token: str | None = None

    # 1. Resolve user from Authorization header if present
    if auth_header and auth_header.startswith("Bearer "):
        token_str = auth_header.split(" ", 1)[1].strip()
        try:
            payload = decode_access_token(token_str)
            user_id = payload.get("sub")
            if user_id:
                user = db.query(User).filter(User.id == int(user_id)).first()
        except Exception:
            user = None

    # 2. If not authenticated, authenticate or create new user via provided email/password
    if not user:
        if not data.email or not data.password:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Valid email and password (min 8 characters) are required to create an account and save your draft.",
            )

        clean_email = str(data.email).strip().lower()
        existing_user = db.query(User).filter(User.email == clean_email).first()

        if existing_user:
            if not verify_password(data.password, existing_user.hashed_password):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="An account with this email already exists. Please enter your correct password to link your draft.",
                )
            existing_app = (
                db.query(SellerApplication)
                .filter(SellerApplication.user_id == existing_user.id)
                .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
                .first()
            )
            if existing_app and existing_app.status == "APPROVED":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This account is already an approved seller.",
                )
            if existing_user.role == "BUYER":
                existing_user.role = "SELLER"
                db.commit()
            user = existing_user
        else:
            clean_name = (data.name or "").strip() or clean_email.split("@")[0]
            if len(clean_name) < 2:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Full name must be at least 2 characters.",
                )
            if len(data.password) < 8:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Password must be at least 8 characters long.",
                )
            new_user = User(
                name=clean_name,
                email=clean_email,
                hashed_password=hash_password(data.password),
                role="SELLER",
            )
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            user = new_user

        token = create_access_token(user.id)
    else:
        if user.role == "BUYER":
            user.role = "SELLER"
            db.commit()

    # 3. Check existing applications
    latest_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .first()
    )

    if latest_app and latest_app.status == "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your seller application has already been approved.",
        )
    if latest_app and latest_app.status == "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your seller application is already submitted and under review.",
        )
    if latest_app and latest_app.status == "REJECTED":
        eligible_at = latest_app.reapplication_eligible_at
        if not eligible_at:
            review_time = latest_app.reviewed_at or latest_app.created_at
            if review_time:
                if review_time.tzinfo is None:
                    review_time = review_time.replace(tzinfo=timezone.utc)
                eligible_at = review_time + timedelta(days=SELLER_REAPPLICATION_COOLDOWN_DAYS)
        else:
            if eligible_at.tzinfo is None:
                eligible_at = eligible_at.replace(tzinfo=timezone.utc)

        if eligible_at:
            now = datetime.now(timezone.utc)
            if now < eligible_at:
                date_str = eligible_at.strftime("%B %d, %Y")
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"You cannot reapply yet. Reapplication will be available on {date_str}.",
                )

    # Categories serialization
    categories_list = None
    if isinstance(data.categories, list):
        categories_list = data.categories
    elif isinstance(data.categories, str):
        categories_list = [c.strip() for c in data.categories.split(",") if c.strip()]

    clean_shop_name = data.shop_name.strip() if data.shop_name else None

    if latest_app and latest_app.status == "DRAFT":
        target_app = latest_app
        if clean_shop_name:
            target_app.shop_name = clean_shop_name
        target_app.current_step = data.current_step
        if data.phone:
            target_app.phone = data.phone
        if data.business_type:
            target_app.business_type = data.business_type
        if data.gstin is not None:
            target_app.gstin = data.gstin
        if data.pan_number is not None:
            target_app.pan_number = data.pan_number
        if data.business_email is not None:
            target_app.business_email = str(data.business_email)
        if data.business_phone is not None:
            target_app.business_phone = data.business_phone
        if data.business_address is not None:
            target_app.business_address = data.business_address
        if data.city is not None:
            target_app.city = data.city
        if data.state is not None:
            target_app.state = data.state
        if data.pincode is not None:
            target_app.pincode = data.pincode
        if data.country is not None:
            target_app.country = data.country
        if data.pickup_address is not None:
            target_app.pickup_address = data.pickup_address
        if categories_list is not None:
            target_app.categories = ",".join(categories_list) if isinstance(categories_list, list) else categories_list
        if data.business_description is not None:
            target_app.business_description = data.business_description
    else:
        target_app = SellerApplication(
            user_id=user.id,
            shop_name=clean_shop_name or "Draft Shop",
            status="DRAFT",
            current_step=data.current_step,
            phone=data.phone,
            business_type=data.business_type or "Individual",
            gstin=data.gstin,
            pan_number=data.pan_number,
            business_email=str(data.business_email) if data.business_email else None,
            business_phone=data.business_phone,
            business_address=data.business_address,
            city=data.city,
            state=data.state,
            pincode=data.pincode,
            country=data.country or "India",
            pickup_address=data.pickup_address,
            categories=",".join(categories_list) if isinstance(categories_list, list) else categories_list,
            business_description=data.business_description,
        )
        db.add(target_app)

    db.commit()
    db.refresh(target_app)

    # Categories list back
    stored_categories = []
    if isinstance(target_app.categories, list):
        stored_categories = target_app.categories
    elif isinstance(target_app.categories, str):
        cleaned = target_app.categories.strip("{}")
        stored_categories = [c.strip().strip('"').strip("'") for c in cleaned.split(",") if c.strip()]

    return {
        "has_draft": True,
        "current_step": target_app.current_step or 1,
        "application_id": target_app.id,
        "status": target_app.status,
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role or "BUYER",
            "seller_approval_pending_ack": False,
            "has_seller_application": True,
            "seller_application_status": target_app.status,
            "seller_application_step": target_app.current_step or 1,
        },
        "data": {
            "name": user.name,
            "email": user.email,
            "phone": target_app.phone,
            "shop_name": target_app.shop_name if target_app.shop_name != "Draft Shop" else "",
            "business_type": target_app.business_type,
            "gstin": target_app.gstin,
            "pan_number": target_app.pan_number,
            "business_email": target_app.business_email,
            "business_phone": target_app.business_phone,
            "business_address": target_app.business_address,
            "city": target_app.city,
            "state": target_app.state,
            "pincode": target_app.pincode,
            "country": target_app.country or "India",
            "pickup_address": target_app.pickup_address,
            "categories": stored_categories,
            "business_description": target_app.business_description,
        },
        "message": "Application draft saved successfully. You can resume at any time.",
    }


@app.get(
    "/api/seller/draft",
    response_model=SellerDraftResponse,
    status_code=status.HTTP_200_OK,
)
def get_seller_draft(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve existing seller application draft for the authenticated user."""
    latest_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == current_user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .first()
    )

    if not latest_app or latest_app.status not in ("DRAFT", "REJECTED"):
        return {
            "has_draft": False,
            "current_step": 1,
            "application_id": latest_app.id if latest_app else None,
            "status": latest_app.status if latest_app else None,
            "message": "No active draft found.",
        }

    stored_categories = []
    if latest_app.categories:
        if isinstance(latest_app.categories, list):
            stored_categories = latest_app.categories
        elif isinstance(latest_app.categories, str):
            cleaned = latest_app.categories.strip("{}")
            stored_categories = [c.strip().strip('"').strip("'") for c in cleaned.split(",") if c.strip()]

    is_draft = latest_app.status == "DRAFT"
    return {
        "has_draft": is_draft,
        "current_step": latest_app.current_step if is_draft else 1,
        "application_id": latest_app.id,
        "status": latest_app.status,
        "user": {
            "id": current_user.id,
            "name": current_user.name,
            "email": current_user.email,
            "role": current_user.role or "BUYER",
            "seller_approval_pending_ack": False,
            "has_seller_application": True,
            "seller_application_status": latest_app.status,
            "seller_application_step": latest_app.current_step or 1,
        },
        "data": {
            "name": current_user.name,
            "email": current_user.email,
            "phone": latest_app.phone,
            "shop_name": latest_app.shop_name if latest_app.shop_name != "Draft Shop" else "",
            "business_type": latest_app.business_type,
            "gstin": latest_app.gstin,
            "pan_number": latest_app.pan_number,
            "business_email": latest_app.business_email,
            "business_phone": latest_app.business_phone,
            "business_address": latest_app.business_address,
            "city": latest_app.city,
            "state": latest_app.state,
            "pincode": latest_app.pincode,
            "country": latest_app.country or "India",
            "pickup_address": latest_app.pickup_address,
            "categories": stored_categories,
            "business_description": latest_app.business_description,
        },
        "message": "Draft retrieved successfully." if is_draft else "Previous application details restored for reapplication.",
    }


@app.post(
    "/api/seller/register",
    response_model=SellerRegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_seller(
    data: SellerRegisterRequest,
    db: Session = Depends(get_db),
    auth_header: str | None = Header(None, alias="Authorization"),
):
    """Register a new user account (or verify existing account) and submit seller application in one step."""
    clean_name = data.name.strip()
    clean_email = data.email.strip().lower()
    clean_shop_name = data.shop_name.strip()

    if len(clean_name) < 2 or len(clean_name) > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Name must be between 2 and 100 characters.",
        )

    if len(clean_shop_name) < 2 or len(clean_shop_name) > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Shop name must be between 2 and 100 characters.",
        )

    # 1. Resolve user from Authorization header if present
    auth_user: User | None = None
    if auth_header and auth_header.startswith("Bearer "):
        token_str = auth_header.split(" ", 1)[1].strip()
        try:
            payload = decode_access_token(token_str)
            user_id = payload.get("sub")
            if user_id:
                auth_user = db.query(User).filter(User.id == int(user_id)).first()
        except Exception:
            auth_user = None

    # Prepare categories list
    categories_list = None
    if isinstance(data.categories, list):
        categories_list = data.categories
    elif isinstance(data.categories, str):
        categories_list = [c.strip() for c in data.categories.split(",") if c.strip()]
    cats_str = ",".join(categories_list) if isinstance(categories_list, list) else categories_list

    user: User | None = None
    is_new_user = False

    if auth_user:
        user = auth_user
    else:
        existing_user = db.query(User).filter(User.email == clean_email).first()
        if existing_user:
            if not data.password or not verify_password(data.password, existing_user.hashed_password):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="An account with this email already exists. Please enter your existing account password to link your account, or log in first.",
                )
            user = existing_user
        else:
            if not data.password or len(data.password) < 8:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Password must be at least 8 characters long.",
                )
            new_user = User(
                name=clean_name,
                email=clean_email,
                hashed_password=hash_password(data.password),
                role="SELLER",
            )
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            user = new_user
            is_new_user = True

    # Check existing applications for this user
    latest_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .first()
    )

    if latest_app:
        if latest_app.status == "APPROVED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This account is already an approved seller. Please log in to access your Seller Dashboard.",
            )
        if latest_app.status == "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This account already has a seller application under review. Please wait for an administrator to review it.",
            )
        if latest_app.status == "REJECTED":
            eligible_at = latest_app.reapplication_eligible_at
            if not eligible_at:
                review_time = latest_app.reviewed_at or latest_app.created_at
                if review_time:
                    if review_time.tzinfo is None:
                        review_time = review_time.replace(tzinfo=timezone.utc)
                    eligible_at = review_time + timedelta(days=SELLER_REAPPLICATION_COOLDOWN_DAYS)
            else:
                if eligible_at.tzinfo is None:
                    eligible_at = eligible_at.replace(tzinfo=timezone.utc)

            if eligible_at:
                now = datetime.now(timezone.utc)
                if now < eligible_at:
                    date_str = eligible_at.strftime("%B %d, %Y")
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"You cannot reapply yet. Reapplication will be available on {date_str}.",
                    )

    if user.role == "BUYER":
        user.role = "SELLER"

    if latest_app and latest_app.status == "DRAFT":
        new_app = latest_app
        new_app.shop_name = clean_shop_name
        new_app.status = "PENDING"
        new_app.current_step = 4
        new_app.phone = data.phone
        new_app.business_type = data.business_type
        new_app.gstin = data.gstin
        new_app.pan_number = data.pan_number
        new_app.business_email = data.business_email
        new_app.business_phone = data.business_phone
        new_app.business_address = data.business_address
        new_app.city = data.city
        new_app.state = data.state
        new_app.pincode = data.pincode
        new_app.country = data.country or "India"
        new_app.pickup_address = data.pickup_address
        new_app.categories = cats_str
        new_app.business_description = data.business_description
        message = "Application submitted successfully! Your application is now under review."
    else:
        new_app = SellerApplication(
            user_id=user.id,
            shop_name=clean_shop_name,
            status="PENDING",
            current_step=4,
            phone=data.phone,
            business_type=data.business_type,
            gstin=data.gstin,
            pan_number=data.pan_number,
            business_email=data.business_email,
            business_phone=data.business_phone,
            business_address=data.business_address,
            city=data.city,
            state=data.state,
            pincode=data.pincode,
            country=data.country or "India",
            pickup_address=data.pickup_address,
            categories=cats_str,
            business_description=data.business_description,
        )
        db.add(new_app)
        if is_new_user:
            message = "Seller account created and application submitted! Your application is now under review."
        else:
            message = "Existing account verified! Your seller application has been submitted and is under review."

    db.commit()
    db.refresh(new_app)

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "message": message,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role or "BUYER",
            "seller_approval_pending_ack": False,
            "has_seller_application": True,
            "seller_application_status": new_app.status,
            "seller_application_step": new_app.current_step or 4,
        },
        "application": {
            "id": new_app.id,
            "shop_name": new_app.shop_name,
            "status": new_app.status,
            "current_step": new_app.current_step or 4,
            "created_at": new_app.created_at.isoformat() if new_app.created_at else None,
            "notification_status": new_app.notification_status,
        },
    }


@app.post("/api/seller/apply", status_code=status.HTTP_201_CREATED)
def apply_as_seller(
    application_data: SellerApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit a boutique merchant storefront application for administrative review."""
    # Check recent application history
    existing_applications = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == current_user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .all()
    )

    target_draft = None
    if existing_applications:
        latest_app = existing_applications[0]

        # Prevent duplicate active applications
        if latest_app.status == "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have a seller application under review. Please wait for an administrator to review it.",
            )

        if latest_app.status == "APPROVED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Your previous application was approved. You already have seller privileges.",
            )

        # Check rejection waiting period
        if latest_app.status == "REJECTED":
            eligible_at = latest_app.reapplication_eligible_at
            if not eligible_at:
                review_time = latest_app.reviewed_at or latest_app.created_at
                if review_time:
                    if review_time.tzinfo is None:
                        review_time = review_time.replace(tzinfo=timezone.utc)
                    eligible_at = review_time + timedelta(days=SELLER_REAPPLICATION_COOLDOWN_DAYS)
            else:
                if eligible_at.tzinfo is None:
                    eligible_at = eligible_at.replace(tzinfo=timezone.utc)

            if eligible_at:
                now = datetime.now(timezone.utc)
                if now < eligible_at:
                    date_str = eligible_at.strftime("%B %d, %Y")
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"You cannot reapply yet. Reapplication will be available on {date_str}.",
                    )

        if latest_app.status == "DRAFT":
            target_draft = latest_app

    # Sanitize shop name
    clean_shop_name = application_data.shop_name.strip()
    if len(clean_shop_name) < 2 or len(clean_shop_name) > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Shop name must be between 2 and 100 characters.",
        )

    # Prepare categories list
    categories_list = None
    if isinstance(application_data.categories, list):
        categories_list = application_data.categories
    elif isinstance(application_data.categories, str):
        categories_list = [c.strip() for c in application_data.categories.split(",") if c.strip()]

    cats_str = ",".join(categories_list) if isinstance(categories_list, list) else categories_list

    if target_draft:
        new_application = target_draft
        new_application.shop_name = clean_shop_name
        new_application.status = "PENDING"
        new_application.current_step = 4
        new_application.phone = application_data.phone
        new_application.business_type = application_data.business_type
        new_application.gstin = application_data.gstin
        new_application.pan_number = application_data.pan_number
        new_application.business_email = application_data.business_email
        new_application.business_phone = application_data.business_phone
        new_application.business_address = application_data.business_address
        new_application.city = application_data.city
        new_application.state = application_data.state
        new_application.pincode = application_data.pincode
        new_application.country = application_data.country or "India"
        new_application.pickup_address = application_data.pickup_address
        new_application.categories = cats_str
        new_application.business_description = application_data.business_description
    else:
        new_application = SellerApplication(
            user_id=current_user.id,
            shop_name=clean_shop_name,
            status="PENDING",
            current_step=4,
            phone=application_data.phone,
            business_type=application_data.business_type,
            gstin=application_data.gstin,
            pan_number=application_data.pan_number,
            business_email=application_data.business_email,
            business_phone=application_data.business_phone,
            business_address=application_data.business_address,
            city=application_data.city,
            state=application_data.state,
            pincode=application_data.pincode,
            country=application_data.country or "India",
            pickup_address=application_data.pickup_address,
            categories=cats_str,
            business_description=application_data.business_description,
        )
        db.add(new_application)

    if current_user.role == "BUYER":
        current_user.role = "SELLER"
    db.commit()
    db.refresh(new_application)

    return {
        "message": "Seller application submitted successfully! Your application is now under review.",
        "application": {
            "id": new_application.id,
            "shop_name": new_application.shop_name,
            "status": new_application.status,
            "created_at": new_application.created_at.isoformat() if new_application.created_at else None,
            "notification_status": new_application.notification_status,
        },
    }


@app.get("/api/seller/application-status")
def get_seller_application_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Check the status of the current user's seller application (if any)."""
    # Fetch the user's latest application
    application = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == current_user.id)
        .order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc())
        .first()
    )

    if not application:
        return {
            "has_applied": False,
            "status": None,
            "can_reapply": True,
            "message": "You have not submitted a seller application yet.",
        }

    # Evaluate reapplication eligibility if rejected
    can_reapply = False
    reapply_available_at = None
    days_remaining = 0

    if application.status == "REJECTED":
        eligible_at = application.reapplication_eligible_at
        if not eligible_at:
            review_time = application.reviewed_at or application.created_at
            if review_time:
                if review_time.tzinfo is None:
                    review_time = review_time.replace(tzinfo=timezone.utc)
                eligible_at = review_time + timedelta(days=SELLER_REAPPLICATION_COOLDOWN_DAYS)
        else:
            if eligible_at.tzinfo is None:
                eligible_at = eligible_at.replace(tzinfo=timezone.utc)

        if eligible_at:
            reapply_available_at = eligible_at.isoformat()
            now = datetime.now(timezone.utc)
            if now >= eligible_at:
                can_reapply = True
                days_remaining = 0
            else:
                can_reapply = False
                secs = (eligible_at - now).total_seconds()
                days_remaining = max(1, int(secs // 86400) + 1)
        else:
            can_reapply = True

    return {
        "has_applied": True,
        "application_id": application.id,
        "shop_name": application.shop_name,
        "status": application.status,
        "current_step": application.current_step or 1,
        "created_at": application.created_at.isoformat() if application.created_at else None,
        "reviewed_at": application.reviewed_at.isoformat() if application.reviewed_at else None,
        "approval_acknowledged_at": application.approval_acknowledged_at.isoformat() if application.approval_acknowledged_at else None,
        "is_approval_acknowledged": True,
        "needs_approval_ack": False,
        "rejection_reason": application.rejection_reason,
        "can_reapply": can_reapply,
        "reapply_available_at": reapply_available_at,
        "days_remaining": days_remaining,
        "cooldown_days": SELLER_REAPPLICATION_COOLDOWN_DAYS,
        "message": f"Your seller application is {application.status.lower()}",
    }


@app.get("/api/seller/dashboard")
def seller_dashboard(
    seller: SellerContext = Depends(get_current_approved_seller),
):
    """Protected seller dashboard base endpoint."""
    return {
        "message": "Welcome to the seller dashboard!",
        "seller_id": seller.seller_id,
        "seller_name": seller.user.name,
        "shop_name": seller.shop_name,
    }


# -----------------------------------------------------------------------------
# 4.1 Overview & Categories
# -----------------------------------------------------------------------------

@app.get("/api/seller/overview-stats", response_model=SellerOverviewStatsResponse)
def get_seller_overview_stats(
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Fetch live database metrics, recent orders, low-stock items, and inventory for the seller."""
    s_id = seller.seller_id

    # 1. Product & Catalog totals
    prod_stats = db.query(
        func.count(Product.id).label("total"),
        func.count(case((Product.is_active == True, Product.id))).label("active"),
        func.count(case((Product.is_active == False, Product.id))).label("inactive"),
        func.coalesce(func.sum(Product.stock_quantity), 0).label("total_inv"),
        func.count(case((and_(Product.stock_quantity <= 5, Product.stock_quantity > 0), Product.id))).label("low_stock"),
        func.count(case((Product.stock_quantity == 0, Product.id))).label("out_of_stock"),
    ).filter(Product.seller_id == s_id).first()

    total_products = prod_stats.total if prod_stats else 0
    active_products = prod_stats.active if prod_stats else 0
    inactive_products = prod_stats.inactive if prod_stats else 0
    total_inventory = int(prod_stats.total_inv if prod_stats else 0)
    low_stock_products = prod_stats.low_stock if prod_stats else 0
    out_of_stock_products = prod_stats.out_of_stock if prod_stats else 0

    # 2. Orders & Line Items
    items_query = (
        db.query(OrderItem, Order)
        .join(Order, OrderItem.order_id == Order.id)
        .filter(OrderItem.seller_id == s_id)
    )
    all_seller_items = items_query.all()

    distinct_orders = {ord.id for it, ord in all_seller_items}
    total_orders = len(distinct_orders)

    new_orders = sum(1 for it, ord in all_seller_items if (it.fulfillment_status or "").upper() == "PENDING")
    processing_orders = sum(1 for it, ord in all_seller_items if (it.fulfillment_status or "").upper() == "PROCESSING")
    ready_to_ship_orders = sum(1 for it, ord in all_seller_items if (it.fulfillment_status or "").upper() == "READY_TO_SHIP")
    awaiting_shipment = processing_orders + ready_to_ship_orders
    shipped_orders = sum(1 for it, ord in all_seller_items if (it.fulfillment_status or "").upper() == "SHIPPED")
    completed_orders = sum(1 for it, ord in all_seller_items if (it.fulfillment_status or "").upper() == "DELIVERED")
    cancelled_orders = sum(1 for it, ord in all_seller_items if (it.fulfillment_status or "").upper() == "CANCELLED")

    # 3. Revenue & Sales
    valid_items = [
        it for it, ord in all_seller_items
        if (it.fulfillment_status or "").upper() != "CANCELLED" and (ord.status or "").upper() != "CANCELLED"
    ]
    gross_sales = sum(
        Decimal(str(it.subtotal if it.subtotal is not None else (it.quantity * it.price_at_purchase)))
        for it in valid_items
    ) or Decimal("0.00")

    paid_items = [
        it for it, ord in all_seller_items
        if (it.fulfillment_status or "").upper() != "CANCELLED" and (ord.status or "").upper() != "CANCELLED" and ord.payment_status == "PAID"
    ]
    paid_revenue = sum(
        Decimal(str(it.subtotal if it.subtotal is not None else (it.quantity * it.price_at_purchase)))
        for it in paid_items
    ) or Decimal("0.00")

    # 4. Returns & Refunds
    pending_returns = db.query(func.count(ReturnRequest.id)).filter(ReturnRequest.seller_id == s_id, ReturnRequest.status == "PENDING").scalar() or 0
    pending_refunds = db.query(func.count(RefundRequest.id)).filter(RefundRequest.seller_id == s_id, RefundRequest.status == "REQUESTED").scalar() or 0
    refunds_amount = db.query(func.coalesce(func.sum(RefundRequest.amount), Decimal("0.00"))).filter(
        RefundRequest.seller_id == s_id,
        RefundRequest.status.in_(["APPROVED", "PROCESSED"])
    ).scalar() or Decimal("0.00")

    net_earnings = max(Decimal("0.00"), paid_revenue - refunds_amount)

    # 5. Recent orders (top 5)
    recent_order_items = (
        db.query(OrderItem, Order, Product)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
        .filter(OrderItem.seller_id == s_id)
        .order_by(desc(OrderItem.id))
        .limit(5)
        .all()
    )
    recent_orders_list = [
        SellerOrderItemResponse(
            id=item.id,
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            product_image=product.image_url,
            quantity=item.quantity,
            price_at_purchase=item.price_at_purchase,
            total_item_price=Decimal(str(item.quantity)) * Decimal(str(item.price_at_purchase)),
            fulfillment_status=item.fulfillment_status,
            tracking_number=item.tracking_number,
            order_date=order.created_at.isoformat() if order.created_at else None,
            customer_name=order.customer_name,
            customer_email=order.customer_email,
            shipping_address=order.shipping_address,
            payment_status=order.payment_status,
            updated_at=item.updated_at.isoformat() if item.updated_at else None,
        )
        for item, order, product in recent_order_items
    ]

    # 6. Low stock items (top 5)
    low_stock_rows = (
        db.query(Product, Category.name.label("category_name"))
        .join(Category, Product.category_id == Category.id)
        .filter(Product.seller_id == s_id, Product.stock_quantity <= 5)
        .order_by(Product.stock_quantity.asc())
        .limit(5)
        .all()
    )
    low_stock_list = [
        ProductResponse(
            id=p.id,
            seller_id=p.seller_id,
            category_id=p.category_id,
            category_name=cat_name,
            name=p.name,
            description=p.description,
            price=p.price,
            sku=p.sku,
            image_url=p.image_url,
            stock_quantity=p.stock_quantity,
            is_active=p.is_active,
            created_at=p.created_at.isoformat() if p.created_at else None,
            updated_at=p.updated_at.isoformat() if p.updated_at else None,
        )
        for p, cat_name in low_stock_rows
    ]

    return SellerOverviewStatsResponse(
        shop_name=seller.shop_name,
        total_products=total_products,
        active_products=active_products,
        inactive_products=inactive_products,
        total_inventory=total_inventory,
        low_stock_products=low_stock_products,
        out_of_stock_products=out_of_stock_products,
        new_orders=new_orders,
        processing_orders=processing_orders,
        ready_to_ship_orders=ready_to_ship_orders,
        awaiting_shipment=awaiting_shipment,
        shipped_orders=shipped_orders,
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        total_orders=total_orders,
        pending_returns=pending_returns,
        pending_refunds=pending_refunds,
        total_sales=gross_sales,
        gross_sales=gross_sales,
        paid_revenue=paid_revenue,
        refunds_amount=refunds_amount,
        net_earnings=net_earnings,
        recent_orders=recent_orders_list,
        low_stock_items=low_stock_list,
    )


@app.get("/api/seller/categories", response_model=list[CategoryResponse])
def get_seller_categories(
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Return all centrally managed product categories for product assignment."""
    return db.query(Category).order_by(Category.name.asc()).all()


# -----------------------------------------------------------------------------
# 4.2 Product Asset Upload & Media Handling
# -----------------------------------------------------------------------------

MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_TYPES = {
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
    b"GIF87a": ("image/gif", "gif"),
    b"GIF89a": ("image/gif", "gif"),
}


def detect_image_type(data: bytes) -> str | None:
    """Detect image file format by inspecting file signatures (magic bytes)."""
    for sig, (_, ext) in ALLOWED_IMAGE_TYPES.items():
        if data.startswith(sig):
            return ext
    # WebP signature: RIFF????WEBP
    if data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return "webp"
    return None


def cleanup_orphaned_product_image(db: Session, image_url: str | None, exclude_product_id: int | None = None) -> None:
    """Safely unlink and remove an unreferenced local uploaded product image file."""
    if not image_url or not isinstance(image_url, str):
        return
    if not image_url.startswith("/uploads/products/"):
        return

    filename = os.path.basename(image_url)
    if not filename or filename in (".", "..") or "/" in filename or "\\" in filename:
        return

    query = db.query(Product).filter(Product.image_url == image_url)
    if exclude_product_id is not None:
        query = query.filter(Product.id != exclude_product_id)
    if query.first():
        return

    dest_path = os.path.abspath(os.path.join(PRODUCT_UPLOAD_DIR, filename))
    if dest_path.startswith(os.path.abspath(PRODUCT_UPLOAD_DIR)) and os.path.isfile(dest_path):
        try:
            os.remove(dest_path)
        except OSError:
            pass


@app.post("/api/seller/upload-image", response_model=ImageUploadResponse)
async def upload_seller_product_image(
    file: UploadFile = File(...),
    seller: SellerContext = Depends(get_current_approved_seller),
):
    """Securely upload a product image. Validates magic bytes, file size, and generates safe filename."""
    contents = await file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    if len(contents) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds the maximum allowable limit of 5MB.",
        )
    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    ext = detect_image_type(contents)
    if not ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image format. Supported formats are JPEG, PNG, WebP, and GIF.",
        )

    unique_suffix = f"{uuid.uuid4().hex}_{int(time.time())}"
    safe_filename = f"prod_{unique_suffix}.{ext}"

    dest_path = os.path.abspath(os.path.join(PRODUCT_UPLOAD_DIR, safe_filename))
    if not dest_path.startswith(os.path.abspath(PRODUCT_UPLOAD_DIR)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Illegal filename or destination path.",
        )

    try:
        with open(dest_path, "wb") as f:
            f.write(contents)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save image to disk.",
        )

    relative_url = f"/uploads/products/{safe_filename}"
    return ImageUploadResponse(
        image_url=relative_url,
        filename=safe_filename,
        message="Image uploaded successfully",
    )


# -----------------------------------------------------------------------------
# 4.3 Product Management
# -----------------------------------------------------------------------------

@app.get("/api/seller/products")
def list_seller_products(
    category_id: int | None = Query(None, description="Filter by category ID"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    search: str | None = Query(None, description="Search by product name or SKU"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """List products belonging exclusively to the authenticated seller's boutique."""
    query = (
        db.query(Product, Category.name.label("category_name"))
        .join(Category, Product.category_id == Category.id)
        .filter(Product.seller_id == seller.seller_id)
    )

    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if is_active is not None:
        query = query.filter(Product.is_active == is_active)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(Product.name.ilike(term), Product.sku.ilike(term)))

    total = query.count()
    rows = query.order_by(desc(Product.id)).offset(offset).limit(limit).all()

    prod_ids = [p.id for p, _ in rows]
    variant_counts = {}
    if prod_ids:
        variant_counts = dict(
            db.query(ProductVariant.product_id, func.count(ProductVariant.id))
            .filter(ProductVariant.product_id.in_(prod_ids))
            .group_by(ProductVariant.product_id)
            .all()
        )

    products = [
        {
            "id": p.id,
            "seller_id": p.seller_id,
            "category_id": p.category_id,
            "category_name": cat_name,
            "name": p.name,
            "description": p.description,
            "price": p.price,
            "sku": p.sku,
            "image_url": p.image_url,
            "stock_quantity": p.stock_quantity,
            "is_active": p.is_active,
            "variants_count": variant_counts.get(p.id, 0),
            "moderation_status": getattr(p, "moderation_status", "APPROVED") or "APPROVED",
            "moderation_reason": getattr(p, "moderation_reason", None),
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        }
        for p, cat_name in rows
    ]

    return {"total": total, "products": products}


@app.post("/api/seller/products", status_code=status.HTTP_201_CREATED, response_model=ProductResponse)
def create_seller_product(
    product_data: ProductCreate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Add a new product to the seller's storefront."""
    if product_data.price <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Price must be a positive number greater than 0",
        )
    if product_data.stock_quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stock quantity cannot be negative",
        )

    # Verify assigned category exists
    cat = db.query(Category).filter(Category.id == product_data.category_id).first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category with ID {product_data.category_id} does not exist",
        )

    new_prod = Product(
        seller_id=seller.seller_id,
        category_id=product_data.category_id,
        name=product_data.name,
        description=product_data.description,
        price=product_data.price,
        sku=product_data.sku,
        image_url=product_data.image_url,
        images=product_data.images or ([] if not product_data.image_url else [product_data.image_url]),
        stock_quantity=product_data.stock_quantity,
        specifications=product_data.specifications or {},
        is_cod_eligible=product_data.is_cod_eligible if product_data.is_cod_eligible is not None else True,
        is_returnable=product_data.is_returnable if product_data.is_returnable is not None else True,
        return_window_days=product_data.return_window_days or 7,
        warranty_duration=product_data.warranty_duration,
        warranty_details=product_data.warranty_details,
        is_active=product_data.is_active,
        moderation_status="APPROVED",
    )
    db.add(new_prod)
    db.flush()

    # Enqueue transactional outbox job before commit
    search_sync.enqueue_product_sync(db, new_prod.id)

    # If product initialized with stock, record an audit adjustment log
    if product_data.stock_quantity > 0:
        log_adj = InventoryAdjustment(
            product_id=new_prod.id,
            seller_id=seller.seller_id,
            change_quantity=product_data.stock_quantity,
            previous_stock=0,
            new_stock=product_data.stock_quantity,
            reason="INITIAL_STOCK",
            notes="Initial stock recorded on product creation",
        )
        db.add(log_adj)

    db.commit()
    db.refresh(new_prod)

    return ProductResponse(
        id=new_prod.id,
        seller_id=new_prod.seller_id,
        category_id=new_prod.category_id,
        category_name=cat.name,
        name=new_prod.name,
        description=new_prod.description,
        price=new_prod.price,
        sku=new_prod.sku,
        image_url=new_prod.image_url,
        images=new_prod.images or [],
        stock_quantity=new_prod.stock_quantity,
        specifications=new_prod.specifications or {},
        is_cod_eligible=new_prod.is_cod_eligible,
        is_returnable=new_prod.is_returnable,
        return_window_days=new_prod.return_window_days,
        warranty_duration=new_prod.warranty_duration,
        warranty_details=new_prod.warranty_details,
        is_active=new_prod.is_active,
        moderation_status=new_prod.moderation_status,
        moderation_reason=new_prod.moderation_reason,
        variants=[],
        created_at=new_prod.created_at.isoformat() if new_prod.created_at else None,
        updated_at=new_prod.updated_at.isoformat() if new_prod.updated_at else None,
    )


@app.get("/api/seller/products/{product_id}", response_model=ProductResponse)
def get_seller_product(
    product_id: int,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve details for a single product owned by the seller."""
    prod = (
        db.query(Product)
        .filter(Product.id == product_id, Product.seller_id == seller.seller_id)
        .first()
    )
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or does not belong to your shop",
        )

    cat = db.query(Category).filter(Category.id == prod.category_id).first()
    db_variants = (
        db.query(ProductVariant)
        .filter(ProductVariant.product_id == prod.id)
        .order_by(ProductVariant.id.asc())
        .all()
    )
    variants_list = [
        ProductVariantItem(
            id=v.id,
            product_id=v.product_id,
            sku=v.sku,
            title=v.title,
            attributes=v.attributes or {},
            price=v.price,
            stock_quantity=v.stock_quantity,
            is_active=v.is_active,
            is_in_stock=(v.stock_quantity > 0),
        )
        for v in db_variants
    ]

    return ProductResponse(
        id=prod.id,
        seller_id=prod.seller_id,
        category_id=prod.category_id,
        category_name=cat.name if cat else None,
        name=prod.name,
        description=prod.description,
        price=prod.price,
        sku=prod.sku,
        image_url=prod.image_url,
        images=prod.images or [],
        stock_quantity=prod.stock_quantity,
        specifications=prod.specifications or {},
        is_cod_eligible=prod.is_cod_eligible if prod.is_cod_eligible is not None else True,
        is_returnable=prod.is_returnable if prod.is_returnable is not None else True,
        return_window_days=prod.return_window_days or 7,
        warranty_duration=prod.warranty_duration,
        warranty_details=prod.warranty_details,
        is_active=prod.is_active,
        moderation_status=getattr(prod, "moderation_status", "APPROVED") or "APPROVED",
        moderation_reason=getattr(prod, "moderation_reason", None),
        variants=variants_list,
        created_at=prod.created_at.isoformat() if prod.created_at else None,
        updated_at=prod.updated_at.isoformat() if prod.updated_at else None,
    )


@app.patch("/api/seller/products/{product_id}", response_model=ProductResponse)
def update_seller_product(
    product_id: int,
    update_data: ProductUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Update details of a product owned by the seller."""
    prod = (
        db.query(Product)
        .filter(Product.id == product_id, Product.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or does not belong to your shop",
        )

    if update_data.category_id is not None:
        cat = db.query(Category).filter(Category.id == update_data.category_id).first()
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category with ID {update_data.category_id} does not exist",
            )
        prod.category_id = update_data.category_id

    if update_data.name is not None:
        prod.name = update_data.name
    if update_data.description is not None:
        prod.description = update_data.description
    if update_data.price is not None:
        if update_data.price <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Price must be a positive number greater than 0",
            )
        prod.price = update_data.price
    if update_data.sku is not None:
        prod.sku = update_data.sku
    if update_data.image_url is not None:
        if update_data.image_url != prod.image_url:
            old_image = prod.image_url
            prod.image_url = update_data.image_url
            cleanup_orphaned_product_image(db, old_image, exclude_product_id=prod.id)
    if update_data.images is not None:
        prod.images = update_data.images
    if update_data.specifications is not None:
        prod.specifications = update_data.specifications
    if update_data.is_cod_eligible is not None:
        prod.is_cod_eligible = update_data.is_cod_eligible
    if update_data.is_returnable is not None:
        prod.is_returnable = update_data.is_returnable
    if update_data.return_window_days is not None:
        prod.return_window_days = update_data.return_window_days
    if update_data.warranty_duration is not None:
        prod.warranty_duration = update_data.warranty_duration
    if update_data.warranty_details is not None:
        prod.warranty_details = update_data.warranty_details
    if update_data.is_active is not None:
        prod.is_active = update_data.is_active

    if update_data.stock_quantity is not None:
        if _has_product_variants(db, prod.id):
            raise HTTPException(
                status_code=409,
                detail="This product uses variant inventory; adjust stock on its variants instead",
            )
        if update_data.stock_quantity < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stock quantity cannot be negative",
            )
        if update_data.stock_quantity != prod.stock_quantity:
            diff = update_data.stock_quantity - prod.stock_quantity
            prev = prod.stock_quantity
            prod.stock_quantity = update_data.stock_quantity
            log_adj = InventoryAdjustment(
                product_id=prod.id,
                seller_id=seller.seller_id,
                change_quantity=diff,
                previous_stock=prev,
                new_stock=update_data.stock_quantity,
                reason="MANUAL_EDIT",
                notes="Direct stock edit in product details",
            )
            db.add(log_adj)

    # Enqueue transactional outbox job before commit
    search_sync.enqueue_product_sync(db, prod.id)

    db.commit()
    db.refresh(prod)

    cat = db.query(Category).filter(Category.id == prod.category_id).first()
    db_variants = (
        db.query(ProductVariant)
        .filter(ProductVariant.product_id == prod.id)
        .order_by(ProductVariant.id.asc())
        .all()
    )
    variants_list = [
        ProductVariantItem(
            id=v.id,
            product_id=v.product_id,
            sku=v.sku,
            title=v.title,
            attributes=v.attributes or {},
            price=v.price,
            stock_quantity=v.stock_quantity,
            is_active=v.is_active,
            is_in_stock=(v.stock_quantity > 0),
        )
        for v in db_variants
    ]

    return ProductResponse(
        id=prod.id,
        seller_id=prod.seller_id,
        category_id=prod.category_id,
        category_name=cat.name if cat else None,
        name=prod.name,
        description=prod.description,
        price=prod.price,
        sku=prod.sku,
        image_url=prod.image_url,
        images=prod.images or [],
        stock_quantity=prod.stock_quantity,
        specifications=prod.specifications or {},
        is_cod_eligible=prod.is_cod_eligible if prod.is_cod_eligible is not None else True,
        is_returnable=prod.is_returnable if prod.is_returnable is not None else True,
        return_window_days=prod.return_window_days or 7,
        warranty_duration=prod.warranty_duration,
        warranty_details=prod.warranty_details,
        is_active=prod.is_active,
        moderation_status=getattr(prod, "moderation_status", "APPROVED") or "APPROVED",
        moderation_reason=getattr(prod, "moderation_reason", None),
        variants=variants_list,
        created_at=prod.created_at.isoformat() if prod.created_at else None,
        updated_at=prod.updated_at.isoformat() if prod.updated_at else None,
    )


@app.delete("/api/seller/products/{product_id}", response_model=MessageResponse)
def delete_seller_product(
    product_id: int,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Safely delete or deactivate a product owned by the seller.

    Ensures the deletion transaction is atomic and cleans up uploaded media files
    only after successful database deletion.
    """
    prod = (
        db.query(Product)
        .filter(Product.id == product_id, Product.seller_id == seller.seller_id)
        .first()
    )
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or does not belong to your shop",
        )

    # Check if product is referenced in order items or returns
    has_orders = db.query(OrderItem).filter(OrderItem.product_id == prod.id).first()
    if has_orders:
        prod.is_active = False
        search_sync.enqueue_product_removal(db, prod.id)
        db.commit()
        return {"message": "Product has existing order history; successfully deactivated rather than hard-deleted."}

    old_img = prod.image_url
    prod_id = prod.id

    try:
        # 1. Clean up associated inventory adjustment logs
        db.query(InventoryAdjustment).filter(InventoryAdjustment.product_id == prod_id).delete()
        # 2. Delete product entity
        db.delete(prod)
        # 3. Enqueue transactional outbox job before commit
        search_sync.enqueue_product_removal(db, prod_id)
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete product: {str(e)}",
        )

    # 4. Clean up orphaned media file strictly after successful database deletion
    cleanup_orphaned_product_image(db, old_img, exclude_product_id=prod_id)
    return {"message": "Product deleted successfully"}


# -----------------------------------------------------------------------------
# 4.4 Inventory & Stock Management
# -----------------------------------------------------------------------------

@app.get("/api/seller/inventory")
def list_seller_inventory(
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve full inventory list with low-stock indicators for the seller's catalog."""
    rows = (
        db.query(Product, Category.name.label("category_name"))
        .join(Category, Product.category_id == Category.id)
        .filter(Product.seller_id == seller.seller_id)
        .order_by(Product.stock_quantity.asc())
        .all()
    )

    prod_ids = [p.id for p, _ in rows]
    variant_counts = {}
    if prod_ids:
        variant_counts = dict(
            db.query(ProductVariant.product_id, func.count(ProductVariant.id))
            .filter(ProductVariant.product_id.in_(prod_ids))
            .group_by(ProductVariant.product_id)
            .all()
        )

    inventory_items = []
    for p, cat_name in rows:
        v_count = variant_counts.get(p.id, 0)
        inventory_items.append({
            "id": p.id,
            "name": p.name,
            "sku": p.sku or "N/A",
            "category_name": cat_name,
            "price": float(round(p.price, 2)) if p.price is not None else 0.0,
            "stock_quantity": p.stock_quantity,
            "is_active": p.is_active,
            "has_variants": v_count > 0,
            "variants_count": v_count,
            "is_low_stock": p.stock_quantity <= 5 and p.stock_quantity > 0,
            "is_out_of_stock": p.stock_quantity == 0,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        })

    return {"total": len(inventory_items), "inventory": inventory_items}


@app.post("/api/seller/inventory/{product_id}/adjust", response_model=InventoryAdjustmentResponse)
def adjust_inventory_stock(
    product_id: int,
    adj_data: InventoryAdjustmentCreate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Adjust product inventory count (restock or deduction) and log an audit trail."""
    prod = (
        db.query(Product)
        .filter(Product.id == product_id, Product.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or does not belong to your shop",
        )

    if _has_product_variants(db, prod.id):
        raise HTTPException(
            status_code=409,
            detail="This product uses variant inventory; adjust stock on its variants instead",
        )
    if adj_data.change_quantity == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Adjustment quantity cannot be zero",
        )

    new_stock = prod.stock_quantity + adj_data.change_quantity
    if new_stock < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient inventory. Current stock is {prod.stock_quantity}, deduction of {-adj_data.change_quantity} would result in negative stock.",
        )

    previous_stock = prod.stock_quantity
    prod.stock_quantity = new_stock

    log_entry = InventoryAdjustment(
        product_id=prod.id,
        seller_id=seller.seller_id,
        change_quantity=adj_data.change_quantity,
        previous_stock=previous_stock,
        new_stock=new_stock,
        reason=adj_data.reason.upper(),
        notes=adj_data.notes,
    )
    db.add(log_entry)

    # Enqueue transactional outbox job before commit
    search_sync.enqueue_product_sync(db, prod.id)

    db.commit()
    db.refresh(log_entry)

    return InventoryAdjustmentResponse(
        id=log_entry.id,
        product_id=log_entry.product_id,
        product_name=prod.name,
        seller_id=log_entry.seller_id,
        change_quantity=log_entry.change_quantity,
        previous_stock=log_entry.previous_stock,
        new_stock=log_entry.new_stock,
        reason=log_entry.reason,
        notes=log_entry.notes,
        created_at=log_entry.created_at.isoformat() if log_entry.created_at else None,
    )


@app.get("/api/seller/inventory/adjustments", response_model=list[InventoryAdjustmentResponse])
def get_inventory_adjustments(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve audit trail of past stock adjustments for the seller's catalog."""
    rows = (
        db.query(InventoryAdjustment, Product.name.label("product_name"))
        .join(Product, InventoryAdjustment.product_id == Product.id)
        .filter(InventoryAdjustment.seller_id == seller.seller_id)
        .order_by(desc(InventoryAdjustment.id))
        .offset(offset)
        .limit(limit)
        .all()
    )

    return [
        InventoryAdjustmentResponse(
            id=adj.id,
            product_id=adj.product_id,
            product_name=prod_name,
            seller_id=adj.seller_id,
            change_quantity=adj.change_quantity,
            previous_stock=adj.previous_stock,
            new_stock=adj.new_stock,
            reason=adj.reason,
            notes=adj.notes,
            created_at=adj.created_at.isoformat() if adj.created_at else None,
        )
        for adj, prod_name in rows
    ]


# -----------------------------------------------------------------------------
# 4.4 Order Management & Fulfillment
# -----------------------------------------------------------------------------

@app.get("/api/seller/orders")
def list_seller_orders(
    status: str | None = Query(None, description="Filter by fulfillment status"),
    search: str | None = Query(None, description="Search by customer name, email, or product"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve orders containing line items belonging to the authenticated seller."""
    query = (
        db.query(OrderItem, Order, Product)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
        .filter(OrderItem.seller_id == seller.seller_id)
    )

    if status and status.upper() != "ALL":
        query = query.filter(OrderItem.fulfillment_status == status.upper())

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Order.customer_name.ilike(term),
                Order.customer_email.ilike(term),
                Product.name.ilike(term),
            )
        )

    total = query.count()
    rows = query.order_by(desc(OrderItem.id)).offset(offset).limit(limit).all()

    orders_list = [
        {
            "id": item.id,
            "order_id": order.id,
            "product_id": product.id,
            "product_name": product.name,
            "product_image": product.image_url,
            "quantity": item.quantity,
            "price_at_purchase": float(round(item.price_at_purchase, 2)) if item.price_at_purchase is not None else 0.0,
            "total_item_price": float(round(Decimal(str(item.quantity)) * Decimal(str(item.price_at_purchase)), 2)) if item.price_at_purchase is not None else 0.0,
            "fulfillment_status": item.fulfillment_status,
            "tracking_number": item.tracking_number,
            "order_date": order.created_at.isoformat() if order.created_at else None,
            "customer_name": order.customer_name,
            "customer_email": order.customer_email,
            "shipping_address": order.shipping_address,
            "payment_status": order.payment_status,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        }
        for item, order, product in rows
    ]

    return {"total": total, "orders": orders_list}


@app.patch("/api/seller/orders/{order_item_id}/fulfillment", response_model=SellerOrderItemResponse)
def update_order_fulfillment(
    order_item_id: int,
    fulfillment_data: OrderItemFulfillmentUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Update fulfillment progression for an item owned by the seller."""
    item = (
        db.query(OrderItem)
        .filter(OrderItem.id == order_item_id, OrderItem.seller_id == seller.seller_id)
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order item not found or does not belong to your shop",
        )

    # Valid status transitions check
    valid_transitions = {
        "PENDING": ["PROCESSING", "CANCELLED"],
        "PROCESSING": ["READY_TO_SHIP", "SHIPPED", "CANCELLED"],
        "READY_TO_SHIP": ["SHIPPED", "CANCELLED"],
        "SHIPPED": ["DELIVERED"],
        "DELIVERED": [],
        "CANCELLED": [],
    }

    target = fulfillment_data.fulfillment_status
    current = item.fulfillment_status

    if target != current and target not in valid_transitions.get(current, []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid fulfillment transition from {current} to {target}",
        )

    order = (
        db.query(Order)
        .filter(Order.id == item.order_id)
        .with_for_update()
        .first()
    )
    if not order:
        raise HTTPException(status_code=409, detail="Order no longer exists")
    if (
        order.payment_method == "PREPAID_PENDING"
        and order.payment_status != "PAID"
        and target != "CANCELLED"
    ):
        raise HTTPException(status_code=409, detail="This order is awaiting verified prepaid payment and cannot be fulfilled")
    item = (
        db.query(OrderItem)
        .filter(OrderItem.id == order_item_id, OrderItem.seller_id == seller.seller_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    current = item.fulfillment_status
    if target != current and target not in valid_transitions.get(current, []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid fulfillment transition from {current} to {target}",
        )

    sync_product_id = None
    if target == "CANCELLED" and current != "CANCELLED":
        sync_product_id = _restore_order_item_inventory(db, item, order, "ORDER_CANCELLED")
    now = datetime.now(timezone.utc)
    if target == "SHIPPED" and current != "SHIPPED" and item.shipped_at is None:
        item.shipped_at = now
    if target == "DELIVERED" and current != "DELIVERED" and item.delivered_at is None:
        item.delivered_at = now
    item.fulfillment_status = target
    if fulfillment_data.tracking_number is not None:
        item.tracking_number = fulfillment_data.tracking_number
    if fulfillment_data.carrier_name is not None:
        item.carrier_name = fulfillment_data.carrier_name

    order_items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order.id)
        .order_by(OrderItem.id.asc())
        .all()
    )
    _refresh_order_status(order, order_items)
    if sync_product_id is not None:
        search_sync.enqueue_product_sync(db, sync_product_id)
    db.commit()
    db.refresh(item)

    product = db.query(Product).filter(Product.id == item.product_id).first()

    return SellerOrderItemResponse(
        id=item.id,
        order_id=order.id,
        product_id=product.id,
        product_name=product.name,
        product_image=product.image_url,
        quantity=item.quantity,
        price_at_purchase=item.price_at_purchase,
        total_item_price=Decimal(str(item.quantity)) * Decimal(str(item.price_at_purchase)),
        fulfillment_status=item.fulfillment_status,
        tracking_number=item.tracking_number,
        carrier_name=item.carrier_name,
        order_date=order.created_at.isoformat() if order.created_at else None,
        customer_name=order.customer_name,
        customer_email=order.customer_email,
        shipping_address=order.shipping_address,
        payment_status=order.payment_status,
        updated_at=item.updated_at.isoformat() if item.updated_at else None,
    )


# -----------------------------------------------------------------------------
# 4.5 Returns & Refunds Management
# -----------------------------------------------------------------------------

ACTIVE_RETURN_STATUSES = (
    "PENDING",
    "ACCEPTED",
    "PICKUP_IN_PROGRESS",
    "RECEIVED",
    "INSPECTION",
    "APPROVED",
)

PICKUP_STATUS_TRANSITIONS = {
    "NOT_SCHEDULED": {"SCHEDULED"},
    "SCHEDULED": {"ASSIGNED", "FAILED", "CANCELLED"},
    "ASSIGNED": {"PICKED_UP", "FAILED", "CANCELLED"},
    "PICKED_UP": {"IN_TRANSIT", "FAILED"},
    "IN_TRANSIT": {"DELIVERED_TO_SELLER", "FAILED"},
    "FAILED": {"SCHEDULED", "CANCELLED"},
    "DELIVERED_TO_SELLER": set(),
    "CANCELLED": set(),
}


def _record_return_event(
    db: Session,
    return_request: ReturnRequest,
    status_text: str,
    description: str,
    user_id: int | None,
    location: str | None = None,
    source: str = "MANUAL",
) -> None:
    db.add(
        ReturnTrackingEvent(
            return_request_id=return_request.id,
            status=status_text,
            description=description,
            location=location,
            source=source,
            created_by_user_id=user_id,
        )
    )


def _return_payload(
    ret: ReturnRequest,
    item: OrderItem,
    product: Product,
    buyer: User,
) -> dict:
    try:
        evidence_urls = json.loads(ret.evidence_urls or "[]")
    except (TypeError, ValueError):
        logger.exception("Invalid evidence URL data for return request %s", ret.id)
        evidence_urls = []
    return {
        "id": ret.id,
        "order_item_id": item.id,
        "order_id": item.order_id,
        "product_id": product.id,
        "product_name": item.product_name_snapshot or product.name,
        "quantity": ret.quantity,
        "reason": ret.reason,
        "status": ret.status,
        "request_type": ret.request_type or "RETURN",
        "requested_variant_id": ret.requested_variant_id,
        "price_difference_amount": ret.price_difference_amount,
        "price_difference_status": ret.price_difference_status,
        "evidence_urls": evidence_urls,
        "pickup_status": ret.pickup.status if ret.pickup else "NOT_SCHEDULED",
        "pickup": {
            "pickup_mode": ret.pickup.pickup_mode,
            "pickup_name": ret.pickup.pickup_name,
            "pickup_phone": ret.pickup.pickup_phone,
            "pickup_address": ret.pickup.pickup_address,
            "pickup_city": ret.pickup.pickup_city,
            "pickup_state": ret.pickup.pickup_state,
            "pickup_pincode": ret.pickup.pickup_pincode,
            "scheduled_at": ret.pickup.scheduled_at,
            "courier_name": ret.pickup.courier_name,
            "tracking_number": ret.pickup.tracking_number,
            "tracking_url": ret.pickup.tracking_url,
        } if ret.pickup else None,
        "inspection_passed": ret.inspection_passed,
        "inspection_notes": ret.inspection_notes,
        "replacement_carrier_name": ret.replacement_carrier_name,
        "replacement_tracking_number": ret.replacement_tracking_number,
        "replacement_tracking_url": ret.replacement_tracking_url,
        "replacement_dispatched_at": ret.replacement_dispatched_at,
        "seller_notes": ret.seller_notes,
        "customer_name": buyer.name,
        "created_at": ret.created_at.isoformat() if ret.created_at else None,
        "updated_at": ret.updated_at.isoformat() if ret.updated_at else None,
    }


def _serialize_return(
    db: Session,
    ret: ReturnRequest,
) -> dict:
    item = db.query(OrderItem).filter(OrderItem.id == ret.order_item_id).first()
    product = db.query(Product).filter(Product.id == item.product_id).first() if item else None
    buyer = db.query(User).filter(User.id == ret.buyer_id).first()
    if not item or not product or not buyer:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Return request is missing its order, product, or buyer record.",
        )
    return _return_payload(ret, item, product, buyer)


def _change_replacement_stock(
    db: Session,
    ret: ReturnRequest,
    item: OrderItem,
    adjustment: int,
    returning_original: bool = False,
) -> None:
    product = (
        db.query(Product)
        .filter(Product.id == item.product_id)
        .with_for_update()
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product no longer exists")

    variant = None
    if returning_original:
        variant_id = item.variant_id
    elif ret.request_type == "EXCHANGE":
        variant_id = ret.requested_variant_id
    else:
        variant_id = item.variant_id

    if variant_id is not None:
        variant_query = (
            db.query(ProductVariant)
            .filter(
                ProductVariant.id == variant_id,
                ProductVariant.product_id == product.id,
            )
        )
        if not returning_original:
            variant_query = variant_query.filter(ProductVariant.is_active.is_(True))
        variant = variant_query.with_for_update().first()
        if not variant:
            raise HTTPException(status_code=409, detail="Replacement variant is unavailable")

    if variant is None and _has_product_variants(db, product.id):
        raise HTTPException(status_code=409, detail="Inventory adjustment requires the original product variant")
    if adjustment < 0:
        quantity = -adjustment
        if variant and variant.stock_quantity < quantity:
            raise HTTPException(status_code=409, detail="Insufficient variant stock to reserve replacement")
        if not variant and product.stock_quantity < quantity:
            raise HTTPException(status_code=409, detail="Insufficient product stock to reserve replacement")

    if variant:
        previous_stock = variant.stock_quantity
        variant.stock_quantity += adjustment
        new_stock = variant.stock_quantity
        _sync_parent_stock_from_variants(db, product)
    else:
        previous_stock = product.stock_quantity
        product.stock_quantity += adjustment
        new_stock = product.stock_quantity
    if new_stock < 0:
        raise HTTPException(status_code=409, detail="Inventory reservation would make stock negative")

    db.add(
        InventoryAdjustment(
            product_id=product.id,
            variant_id=variant.id if variant else None,
            seller_id=ret.seller_id,
            change_quantity=adjustment,
            previous_stock=previous_stock,
            new_stock=new_stock,
            reason=(
                "RETURN_INSPECTION_RESTOCK"
                if returning_original
                else "EXCHANGE_RESERVATION"
                if ret.request_type == "EXCHANGE"
                else "REPLACEMENT_RESERVATION"
            ),
            notes=f"Return workflow request #{ret.id}",
        )
    )
    search_sync.enqueue_product_sync(db, product.id)


@app.get("/api/seller/returns")
def list_seller_returns(
    status: str | None = Query(None, description="Status filter: ALL, PENDING, ACCEPTED, REJECTED, COMPLETED"),
    request_type: str | None = Query(None, description="RETURN, EXCHANGE, or REPLACEMENT"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve the seller's return, exchange, and replacement requests."""
    query = (
        db.query(ReturnRequest, OrderItem, Product, User)
        .join(OrderItem, ReturnRequest.order_item_id == OrderItem.id)
        .join(Product, OrderItem.product_id == Product.id)
        .join(User, ReturnRequest.buyer_id == User.id)
        .options(joinedload(ReturnRequest.pickup))
        .filter(ReturnRequest.seller_id == seller.seller_id)
    )

    if status and status.upper() != "ALL":
        query = query.filter(ReturnRequest.status == status.upper())
    if request_type and request_type.upper() != "ALL":
        if request_type.upper() not in ("RETURN", "EXCHANGE", "REPLACEMENT"):
            raise HTTPException(status_code=422, detail="Unsupported request type")
        query = query.filter(ReturnRequest.request_type == request_type.upper())

    total = query.count()
    rows = query.order_by(desc(ReturnRequest.id)).offset(offset).limit(limit).all()
    returns_list = [_return_payload(ret, item, product, buyer) for ret, item, product, buyer in rows]

    return {"total": total, "returns": returns_list}


@app.patch("/api/seller/returns/{return_id}", response_model=SellerReturnResponse)
def review_return_request(
    return_id: int,
    decision: ReturnStatusUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Accept or reject a request without prematurely restocking returned goods."""
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not ret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Return request not found or does not belong to your shop",
        )

    if ret.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending requests can be reviewed")
    if decision.status == "REJECTED" and not (decision.seller_notes or "").strip():
        raise HTTPException(status_code=422, detail="A rejection note is required")

    item = (
        db.query(OrderItem)
        .filter(OrderItem.id == ret.order_item_id)
        .with_for_update()
        .first()
    )
    if not item:
        raise HTTPException(status_code=409, detail="Original order item no longer exists")

    try:
        if decision.status == "ACCEPTED":
            if ret.request_type in ("EXCHANGE", "REPLACEMENT"):
                _change_replacement_stock(db, ret, item, -ret.quantity)
                ret.inventory_reserved = True
            order = db.query(Order).filter(Order.id == item.order_id).first()
            if not order:
                raise HTTPException(status_code=409, detail="Original order no longer exists")
            ret.pickup = ReturnPickup(
                pickup_mode="MANUAL",
                status="NOT_SCHEDULED",
                pickup_name=order.customer_name,
                pickup_phone=order.shipping_phone,
                pickup_address=order.shipping_address,
                pickup_city=order.shipping_city,
                pickup_state=order.shipping_state,
                pickup_pincode=order.shipping_pincode,
            )
            ret.status = "ACCEPTED"
        else:
            ret.status = "REJECTED"
        ret.seller_notes = (decision.seller_notes or "").strip() or None
        _record_return_event(
            db,
            ret,
            ret.status,
            "Seller accepted the request." if ret.status == "ACCEPTED" else f"Seller rejected the request: {ret.seller_notes}",
            seller.seller_id,
        )
        db.commit()
        db.refresh(ret)
    except Exception:
        db.rollback()
        raise

    return _serialize_return(db, ret)


@app.post("/api/seller/returns/{return_id}/pickup/schedule")
def schedule_return_pickup(
    return_id: int,
    payload: PickupScheduleUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    if payload.pickup_mode == "SHIPROCKET":
        raise HTTPException(
            status_code=501,
            detail="Shiprocket reverse-pickup operations are not enabled or verified. Use manual pickup scheduling.",
        )
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    if ret.status not in ("ACCEPTED", "PICKUP_IN_PROGRESS"):
        raise HTTPException(status_code=409, detail="Pickup can only be scheduled for an accepted request")
    pickup = (
        db.query(ReturnPickup)
        .filter(ReturnPickup.return_request_id == ret.id)
        .with_for_update()
        .first()
    )
    if pickup and pickup.status not in ("NOT_SCHEDULED", "FAILED"):
        raise HTTPException(status_code=409, detail=f"Pickup cannot be scheduled from {pickup.status}")
    scheduled_at = payload.scheduled_at
    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
    if scheduled_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="Pickup time cannot be in the past")

    required_fields = (
        "pickup_name",
        "pickup_phone",
        "pickup_address",
        "pickup_city",
        "pickup_state",
        "pickup_pincode",
    )
    fields = (
        *required_fields,
        "courier_name",
        "tracking_number",
        "tracking_url",
    )
    values = {}
    for field in fields:
        value = getattr(payload, field)
        if value is not None:
            values[field] = value.strip()
    if not all(
        values.get(field, getattr(pickup, field) if pickup else None)
        for field in required_fields
    ):
        raise HTTPException(status_code=422, detail="Pickup name, phone, full address, city, state, and pincode are required")

    if not pickup:
        pickup = ReturnPickup(
            return_request_id=ret.id,
            pickup_mode="MANUAL",
            status="NOT_SCHEDULED",
        )
        ret.pickup = pickup
        db.add(pickup)
    for field, value in values.items():
        setattr(pickup, field, value)

    pickup.scheduled_at = scheduled_at
    pickup.pickup_mode = "MANUAL"
    pickup.status = "SCHEDULED"
    ret.status = "PICKUP_IN_PROGRESS"
    _record_return_event(
        db,
        ret,
        "PICKUP_SCHEDULED",
        f"Manual pickup scheduled for {scheduled_at.isoformat()}.",
        seller.seller_id,
    )
    db.commit()
    db.refresh(ret)
    return _serialize_return(db, ret)


@app.post("/api/webhooks/returns/tracking")
def shiprocket_return_tracking_webhook(
    payload: ShiprocketTrackingWebhook,
    secret: str | None = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    configured_secret = os.getenv("SHIPROCKET_WEBHOOK_SECRET")
    if not configured_secret:
        raise HTTPException(status_code=503, detail="Shiprocket webhook is not configured")
    if not secret or not hmac.compare_digest(secret, configured_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook authentication")
    if not payload.shipment_id and not payload.provider_order_id and not payload.awb:
        raise HTTPException(status_code=422, detail="Shipment ID, Shiprocket order ID, or AWB is required")

    identifiers = []
    if payload.shipment_id:
        identifiers.append(ReturnPickup.provider_shipment_id == payload.shipment_id)
    if payload.provider_order_id:
        identifiers.append(ReturnPickup.provider_order_id == str(payload.provider_order_id))
    if payload.awb:
        identifiers.extend(
            [
                ReturnPickup.provider_awb == payload.awb,
                ReturnPickup.tracking_number == payload.awb,
            ]
        )
    pickup_query = db.query(ReturnPickup).filter(or_(*identifiers))
    pickup = pickup_query.with_for_update().first()
    if not pickup or pickup.pickup_mode != "SHIPROCKET":
        raise HTTPException(status_code=404, detail="Shiprocket return shipment not found")

    status_map = {
        "PICKED UP": "PICKED_UP",
        "PICKED_UP": "PICKED_UP",
        "IN TRANSIT": "IN_TRANSIT",
        "IN_TRANSIT": "IN_TRANSIT",
        "DELIVERED": "DELIVERED_TO_SELLER",
        "DELIVERED TO SELLER": "DELIVERED_TO_SELLER",
        "FAILED": "FAILED",
        "CANCELLED": "CANCELLED",
    }
    latest_scan = payload.scans[-1] if payload.scans else {}
    source_status = (
        payload.status
        or latest_scan.get("sr-status-label")
        or latest_scan.get("status")
        or ""
    )
    mapped_status = status_map.get(str(source_status).strip().upper())
    if not mapped_status:
        raise HTTPException(status_code=422, detail="Unsupported Shiprocket pickup status")
    if mapped_status == pickup.status:
        return {"message": "Tracking status already recorded", "status": pickup.status}
    if mapped_status not in PICKUP_STATUS_TRANSITIONS.get(pickup.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Invalid pickup status transition from {pickup.status} to {mapped_status}",
        )

    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == pickup.return_request_id)
        .with_for_update()
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    pickup.status = mapped_status
    if mapped_status == "PICKED_UP":
        pickup.picked_up_at = datetime.now(timezone.utc)
    if payload.courier_name:
        pickup.courier_name = payload.courier_name
    if payload.awb:
        pickup.provider_awb = payload.awb
        pickup.tracking_number = payload.awb
    if mapped_status == "DELIVERED_TO_SELLER":
        pickup.received_at = datetime.now(timezone.utc)
        ret.status = "RECEIVED"
    elif mapped_status not in ("FAILED", "CANCELLED"):
        ret.status = "PICKUP_IN_PROGRESS"
    _record_return_event(
        db,
        ret,
        mapped_status,
        payload.description
        or latest_scan.get("activity")
        or f"Carrier tracking update: {source_status}",
        None,
        location=payload.location or latest_scan.get("location"),
        source="SHIPROCKET",
    )
    db.commit()
    return {"message": "Tracking status updated", "status": mapped_status}


@app.patch("/api/seller/returns/{return_id}/pickup")
def update_return_pickup_status(
    return_id: int,
    payload: PickupStatusUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    pickup = (
        db.query(ReturnPickup)
        .filter(ReturnPickup.return_request_id == ret.id)
        .with_for_update()
        .first()
    )
    if not pickup:
        raise HTTPException(status_code=409, detail="Pickup has not been scheduled")
    if payload.status not in PICKUP_STATUS_TRANSITIONS.get(pickup.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Invalid pickup status transition from {pickup.status} to {payload.status}",
        )
    if payload.status == "FAILED" and not (payload.failure_reason or "").strip():
        raise HTTPException(status_code=422, detail="A failure reason is required")

    if payload.status == "CANCELLED" and ret.inventory_reserved:
        item = (
            db.query(OrderItem)
            .filter(OrderItem.id == ret.order_item_id)
            .with_for_update()
            .first()
        )
        if not item:
            raise HTTPException(status_code=409, detail="Original order item no longer exists")
        _change_replacement_stock(db, ret, item, ret.quantity)
        ret.inventory_reserved = False

    pickup.status = payload.status
    if payload.courier_name is not None:
        pickup.courier_name = payload.courier_name.strip()
    if payload.tracking_number is not None:
        pickup.tracking_number = payload.tracking_number.strip()
    if payload.tracking_url is not None:
        pickup.tracking_url = payload.tracking_url.strip()
    if payload.failure_reason is not None:
        pickup.failure_reason = payload.failure_reason.strip()
    if payload.status == "PICKED_UP":
        pickup.picked_up_at = datetime.now(timezone.utc)
    if payload.status == "DELIVERED_TO_SELLER":
        pickup.received_at = datetime.now(timezone.utc)
        ret.status = "RECEIVED"
    elif payload.status == "CANCELLED":
        ret.status = "CANCELLED"
    elif payload.status not in ("FAILED", "CANCELLED"):
        ret.status = "PICKUP_IN_PROGRESS"
    description = (payload.description or "").strip() or f"Pickup status updated to {payload.status}."
    _record_return_event(
        db,
        ret,
        payload.status,
        description,
        seller.seller_id,
        location=payload.location,
    )
    db.commit()
    db.refresh(ret)
    return _serialize_return(db, ret)


@app.get("/api/seller/returns/{return_id}/tracking")
def get_seller_return_tracking(
    return_id: int,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.seller_id == seller.seller_id)
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    return {
        "pickup": {
            "status": ret.pickup.status,
            "scheduled_at": ret.pickup.scheduled_at,
            "courier_name": ret.pickup.courier_name,
            "tracking_number": ret.pickup.tracking_number,
            "tracking_url": ret.pickup.tracking_url,
            "provider_shipment_id": ret.pickup.provider_shipment_id,
            "provider_awb": ret.pickup.provider_awb,
        } if ret.pickup else None,
        "events": [
            {
                "status": event.status,
                "description": event.description,
                "location": event.location,
                "source": event.source,
                "created_at": event.created_at,
            }
            for event in ret.tracking_events
        ],
    }


@app.post("/api/seller/returns/{return_id}/inspection")
def inspect_returned_item(
    return_id: int,
    payload: ReturnInspectionUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    if ret.status != "RECEIVED" or not ret.pickup or ret.pickup.status != "DELIVERED_TO_SELLER":
        raise HTTPException(status_code=409, detail="Inspection is only allowed after the item is delivered to the seller")
    if ret.inspection_passed is not None:
        raise HTTPException(status_code=409, detail="This item has already been inspected")
    item = (
        db.query(OrderItem)
        .filter(OrderItem.id == ret.order_item_id)
        .with_for_update()
        .first()
    )
    if not item:
        raise HTTPException(status_code=409, detail="Original order item no longer exists")

    try:
        ret.status = "INSPECTION"
        _record_return_event(db, ret, "INSPECTION", "Seller inspection started.", seller.seller_id)
        ret.inspection_passed = payload.passed
        ret.inspection_notes = payload.notes.strip()
        if payload.passed:
            if ret.request_type in ("RETURN", "EXCHANGE"):
                _change_replacement_stock(db, ret, item, ret.quantity, returning_original=True)
            ret.status = "APPROVED"
            refund_amount = Decimal("0.00")
            refund_reason = ""
            if ret.request_type == "RETURN":
                refund_amount = Decimal(str(item.price_at_purchase)) * ret.quantity
                refund_reason = f"Approved return #{ret.id}"
            elif ret.request_type == "EXCHANGE" and ret.price_difference_amount is not None and ret.price_difference_amount < 0:
                refund_amount = abs(Decimal(str(ret.price_difference_amount)))
                refund_reason = f"Exchange price difference for request #{ret.id}"
            if refund_amount > 0:
                existing_refund = (
                    db.query(RefundRequest)
                    .filter(RefundRequest.return_request_id == ret.id)
                    .with_for_update()
                    .first()
                )
                if existing_refund:
                    raise HTTPException(status_code=409, detail="A refund is already linked to this request")
                db.add(
                    RefundRequest(
                        order_item_id=item.id,
                        seller_id=ret.seller_id,
                        buyer_id=ret.buyer_id,
                        return_request_id=ret.id,
                        amount=refund_amount,
                        reason=refund_reason,
                        status="REQUESTED",
                    )
                )
                db.flush()
                ret.price_difference_status = "REFUND_REQUESTED" if ret.request_type == "EXCHANGE" else ret.price_difference_status
            _record_return_event(db, ret, "INSPECTION_PASSED", payload.notes.strip(), seller.seller_id)
        else:
            if ret.inventory_reserved:
                _change_replacement_stock(db, ret, item, ret.quantity)
                ret.inventory_reserved = False
            ret.status = "REJECTED"
            ret.seller_notes = f"Inspection failed: {payload.notes.strip()}"
            _record_return_event(db, ret, "INSPECTION_FAILED", payload.notes.strip(), seller.seller_id)
        db.commit()
        db.refresh(ret)
    except Exception:
        db.rollback()
        raise
    return _serialize_return(db, ret)


@app.post("/api/seller/returns/{return_id}/replacement-dispatch")
def dispatch_replacement(
    return_id: int,
    payload: ReplacementDispatchUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    if ret.request_type not in ("EXCHANGE", "REPLACEMENT") or ret.status != "APPROVED":
        raise HTTPException(status_code=409, detail="Only inspected and approved exchanges or replacements can be dispatched")
    if ret.replacement_dispatched_at:
        raise HTTPException(status_code=409, detail="Replacement shipment has already been recorded")
    if not ret.inventory_reserved:
        raise HTTPException(status_code=409, detail="Replacement inventory is not reserved")
    if ret.request_type == "EXCHANGE" and ret.price_difference_amount and ret.price_difference_amount > 0:
        raise HTTPException(
            status_code=409,
            detail="Additional payment is required before dispatch; no payment gateway is connected to confirm it.",
        )
    ret.replacement_carrier_name = payload.carrier_name.strip()
    ret.replacement_tracking_number = payload.tracking_number.strip()
    ret.replacement_tracking_url = payload.tracking_url.strip() if payload.tracking_url else None
    ret.replacement_dispatched_at = datetime.now(timezone.utc)
    ret.inventory_reserved = False
    _record_return_event(
        db,
        ret,
        "REPLACEMENT_DISPATCHED",
        f"Replacement shipped via {ret.replacement_carrier_name}, tracking {ret.replacement_tracking_number}.",
        seller.seller_id,
    )
    db.commit()
    db.refresh(ret)
    return _serialize_return(db, ret)


@app.get("/api/seller/refunds")
def list_seller_refunds(
    status: str | None = Query(None, description="Status filter: ALL, REQUESTED, APPROVED, PROCESSED, REJECTED"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve refund requests linked to the seller's sales."""
    query = (
        db.query(RefundRequest, OrderItem, Product, User)
        .join(OrderItem, RefundRequest.order_item_id == OrderItem.id)
        .join(Product, OrderItem.product_id == Product.id)
        .join(User, RefundRequest.buyer_id == User.id)
        .filter(RefundRequest.seller_id == seller.seller_id)
    )

    if status and status.upper() != "ALL":
        query = query.filter(RefundRequest.status == status.upper())

    total = query.count()
    rows = query.order_by(desc(RefundRequest.id)).offset(offset).limit(limit).all()

    refunds_list = [
        {
            "id": ref.id,
            "return_request_id": ref.return_request_id,
            "order_item_id": ref.order_item_id,
            "order_id": item.order_id,
            "product_name": prod.name,
            "amount": ref.amount,
            "reason": ref.reason,
            "status": ref.status,
            "notes": ref.notes,
            "customer_name": buyer.name,
            "created_at": ref.created_at.isoformat() if ref.created_at else None,
            "updated_at": ref.updated_at.isoformat() if ref.updated_at else None,
        }
        for ref, item, prod, buyer in rows
    ]

    return {"total": total, "refunds": refunds_list}


@app.patch("/api/seller/refunds/{refund_id}", response_model=SellerRefundResponse)
def review_refund_request(
    refund_id: int,
    decision: RefundStatusUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Update status of a refund request."""
    ref = (
        db.query(RefundRequest)
        .filter(RefundRequest.id == refund_id, RefundRequest.seller_id == seller.seller_id)
        .with_for_update()
        .first()
    )
    if not ref:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found or does not belong to your shop",
        )
    if decision.status == "PROCESSED":
        raise HTTPException(
            status_code=409,
            detail="No payment gateway is connected. A refund cannot be marked processed without provider confirmation.",
        )
    if ref.status != "REQUESTED":
        raise HTTPException(
            status_code=409,
            detail=f"Refund cannot transition from {ref.status} to {decision.status}",
        )
    ref.status = decision.status
    if decision.notes is not None:
        ref.notes = decision.notes.strip()

    db.commit()
    db.refresh(ref)

    item = db.query(OrderItem).filter(OrderItem.id == ref.order_item_id).first()
    prod = db.query(Product).filter(Product.id == item.product_id).first()
    buyer = db.query(User).filter(User.id == ref.buyer_id).first()

    return SellerRefundResponse(
        id=ref.id,
        return_request_id=ref.return_request_id,
        order_item_id=ref.order_item_id,
        order_id=item.order_id if item else 0,
        product_name=prod.name if prod else "Unknown",
        amount=ref.amount,
        reason=ref.reason,
        status=ref.status,
        notes=ref.notes,
        customer_name=buyer.name if buyer else "Customer",
        created_at=ref.created_at.isoformat() if ref.created_at else None,
        updated_at=ref.updated_at.isoformat() if ref.updated_at else None,
    )



# -----------------------------------------------------------------------------
# 4.7 Shop Profile
# -----------------------------------------------------------------------------

@app.get("/api/seller/profile")
def get_seller_profile(
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve seller's verified shop profile and metadata."""
    product_count = db.query(func.count(Product.id)).filter(Product.seller_id == seller.seller_id).scalar() or 0
    orders_count = db.query(func.count(OrderItem.id)).filter(OrderItem.seller_id == seller.seller_id).scalar() or 0

    return {
        "seller_id": seller.seller_id,
        "seller_name": seller.user.name,
        "seller_email": seller.user.email,
        "shop_name": seller.shop_name,
        "logo_url": seller.application.logo_url,
        "banner_url": seller.application.banner_url,
        "business_description": seller.application.business_description,
        "business_type": seller.application.business_type,
        "city": seller.application.city,
        "state": seller.application.state,
        "application_status": seller.application.status,
        "member_since": seller.user.created_at.isoformat() if seller.user.created_at else None,
        "approved_at": seller.application.created_at.isoformat() if seller.application.created_at else None,
        "total_products": product_count,
        "total_orders": orders_count,
    }


@app.patch("/api/seller/profile")
def update_seller_profile(
    profile_data: SellerApplicationCreate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Update seller's shop name."""
    seller.application.shop_name = profile_data.shop_name
    db.commit()
    db.refresh(seller.application)
    return {
        "message": "Shop name updated successfully",
        "shop_name": seller.application.shop_name,
    }


# -----------------------------------------------------------------------------
# 4.8 Seller Reviews, Inquiries & Variant Management
# -----------------------------------------------------------------------------

@app.get("/api/seller/reviews")
def get_seller_reviews(
    rating: int | None = Query(None, ge=1, le=5),
    search: str | None = Query(None),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve all customer reviews for products published by this merchant with pagination."""
    query = (
        db.query(
            ProductReview,
            Product.name.label("product_name"),
        )
        .join(Product, Product.id == ProductReview.product_id)
        .filter(Product.seller_id == seller.seller_id)
    )

    if rating is not None:
        query = query.filter(ProductReview.rating == rating)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                ProductReview.user_name.ilike(term),
                ProductReview.title.ilike(term),
                ProductReview.comment.ilike(term),
                Product.name.ilike(term),
            )
        )

    total = query.count()
    reviews_query = (
        query.order_by(ProductReview.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    result = []
    for r, prod_name in reviews_query:
        result.append({
            "id": r.id,
            "product_id": r.product_id,
            "product_name": prod_name,
            "buyer_id": r.user_id,
            "customer_name": r.user_name,
            "rating": r.rating,
            "review_title": r.title,
            "review_text": r.comment,
            "verified_purchase": r.verified_purchase,
            "helpful_count": r.helpful_count,
            "seller_response": r.seller_response,
            "seller_response_at": r.seller_response_at.isoformat() if r.seller_response_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return {"total": total, "reviews": result}


@app.post("/api/seller/reviews/{review_id}/reply")
def reply_to_seller_review(
    review_id: int,
    payload: SellerReviewReplyRequest,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Post an official merchant response to a customer review for a product owned by the seller."""
    review = (
        db.query(ProductReview)
        .join(Product, ProductReview.product_id == Product.id)
        .filter(ProductReview.id == review_id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")

    product = db.query(Product).filter(Product.id == review.product_id).first()
    if not product or (product.seller_id != seller.seller_id and seller.user.role != "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to respond to reviews for other merchants' listings",
        )

    review.seller_response = payload.response.strip()
    review.seller_response_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(review)

    return {
        "message": "Seller reply posted successfully",
        "review_id": review.id,
        "seller_response": review.seller_response,
        "seller_response_at": review.seller_response_at.isoformat() if review.seller_response_at else None,
    }


@app.get("/api/seller/inquiries", response_model=SellerInquiriesListResponse)
def get_seller_inquiries(
    status: str | None = Query(None),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve customer product inquiries directed to this merchant's boutique."""
    query = (
        db.query(SupportQuery)
        .options(
            joinedload(SupportQuery.product),
            selectinload(SupportQuery.replies).joinedload(SupportQueryReply.admin),
        )
        .filter(SupportQuery.seller_id == seller.seller_id)
    )

    if status and status.upper() != "ALL":
        query = query.filter(SupportQuery.status == status.upper())

    total = query.count()
    queries = (
        query.order_by(SupportQuery.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    inquiry_items = []
    for q in queries:
        prod_name = q.product.name if q.product else None
        reply_items = []
        for rep in q.replies:
            sender_name = "Merchant Partner"
            if rep.sender_role == "SELLER":
                sender_name = f"{seller.shop_name or 'Store'} (Seller)"
            elif rep.admin:
                sender_name = f"{rep.admin.name} (MarketHub Support)"

            reply_items.append(
                ProductInquiryReplyItem(
                    id=rep.id,
                    query_id=rep.query_id,
                    sender_id=rep.sender_id or rep.admin_id,
                    sender_role=rep.sender_role,
                    sender_name=sender_name,
                    message=rep.message,
                    created_at=rep.created_at.isoformat() if rep.created_at else None,
                )
            )

        inquiry_items.append(
            SellerInquiryItem(
                id=q.id,
                product_id=q.product_id or 0,
                product_name=prod_name,
                product_title=prod_name,
                user_id=q.user_id,
                customer_name=q.name,
                user_name=q.name,
                customer_email=q.email,
                subject=q.subject,
                question=q.message,
                message=q.message,
                status=q.status,
                created_at=q.created_at.isoformat() if q.created_at else None,
                replies=reply_items,
            )
        )

    return SellerInquiriesListResponse(
        total=len(inquiry_items),
        inquiries=inquiry_items,
    )


@app.post("/api/seller/inquiries/{query_id}/replies", response_model=ProductInquiryReplyItem, status_code=status.HTTP_201_CREATED)
def reply_to_seller_inquiry(
    query_id: int,
    reply_data: SellerInquiryReplyCreate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Post a merchant response to a customer product inquiry."""
    inquiry = db.query(SupportQuery).filter(SupportQuery.id == query_id).first()
    if not inquiry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inquiry not found")

    if inquiry.seller_id != seller.seller_id and seller.user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to respond to inquiries for other merchants",
        )

    new_reply = SupportQueryReply(
        query_id=query_id,
        sender_id=seller.seller_id,
        sender_role="SELLER",
        message=reply_data.message.strip(),
        delivery_status="SAVED_TO_HISTORY",
    )
    inquiry.status = "RESOLVED"
    db.add(new_reply)
    db.commit()
    db.refresh(new_reply)

    shop_name = seller.shop_name or "Merchant"
    return ProductInquiryReplyItem(
        id=new_reply.id,
        query_id=new_reply.query_id,
        sender_id=new_reply.sender_id,
        sender_role="SELLER",
        sender_name=f"{shop_name} (Seller)",
        message=new_reply.message,
        created_at=new_reply.created_at.isoformat() if new_reply.created_at else None,
    )


@app.get("/api/seller/products/{product_id}/variants", response_model=list[ProductVariantItem])
def list_seller_product_variants(
    product_id: int,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Retrieve all SKU variants for a product owned by the seller."""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if prod.seller_id != seller.seller_id and seller.user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this product")
    variants = (
        db.query(ProductVariant)
        .filter(ProductVariant.product_id == product_id)
        .order_by(ProductVariant.id.asc())
        .all()
    )
    return variants


@app.post("/api/seller/products/{product_id}/variants", response_model=ProductVariantItem, status_code=status.HTTP_201_CREATED)
def create_product_variant(
    product_id: int,
    variant_data: ProductVariantCreate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Create a database-backed product variant (size, color, storage, style, etc.) for a listing."""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if prod.seller_id != seller.seller_id and seller.user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to edit this product")
    if not _has_product_variants(db, prod.id, active_only=False) and prod.stock_quantity > 0:
        raise HTTPException(
            status_code=409,
            detail="Set legacy product stock to zero before creating its first variant, then assign stock to variants",
        )

    existing_sku = db.query(ProductVariant).filter(ProductVariant.sku == variant_data.sku.strip()).first()
    if existing_sku:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Variant SKU '{variant_data.sku}' already exists.")

    new_var = ProductVariant(
        product_id=product_id,
        sku=variant_data.sku.strip(),
        title=variant_data.title.strip(),
        attributes=variant_data.attributes,
        price=variant_data.price,
        stock_quantity=variant_data.stock_quantity,
        is_active=variant_data.is_active,
    )
    db.add(new_var)
    _sync_parent_stock_from_variants(db, prod)
    if new_var.stock_quantity:
        db.add(
            InventoryAdjustment(
                product_id=prod.id,
                variant_id=new_var.id,
                seller_id=prod.seller_id,
                change_quantity=new_var.stock_quantity,
                previous_stock=0,
                new_stock=new_var.stock_quantity,
                reason="INITIAL_STOCK",
                notes="Initial variant stock recorded on variant creation",
            )
        )
    search_sync.enqueue_product_sync(db, prod.id)
    db.commit()
    db.refresh(new_var)

    return ProductVariantItem(
        id=new_var.id,
        product_id=new_var.product_id,
        sku=new_var.sku,
        title=new_var.title,
        attributes=new_var.attributes,
        price=new_var.price,
        stock_quantity=new_var.stock_quantity,
        is_active=new_var.is_active,
        is_in_stock=(new_var.stock_quantity > 0),
    )


@app.put("/api/seller/variants/{variant_id}", response_model=ProductVariantItem)
def update_product_variant(
    variant_id: int,
    variant_data: ProductVariantUpdate,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Update variant details, price, inventory stock, or attributes."""
    initial_variant = db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
    if not initial_variant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found")
    product = (
        db.query(Product)
        .filter(Product.id == initial_variant.product_id)
        .with_for_update()
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    var = (
        db.query(ProductVariant)
        .filter(ProductVariant.id == variant_id, ProductVariant.product_id == product.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not var:
        raise HTTPException(status_code=404, detail="Variant not found")
    if product.seller_id != seller.seller_id and seller.user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if variant_data.title is not None and variant_data.title.strip():
        var.title = variant_data.title.strip()
    if variant_data.attributes is not None:
        var.attributes = variant_data.attributes
    if variant_data.price is not None:
        if variant_data.price <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Price must be positive")
        var.price = variant_data.price
    previous_stock = var.stock_quantity
    was_active = var.is_active
    if variant_data.stock_quantity is not None:
        if variant_data.stock_quantity < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Stock cannot be negative")
        var.stock_quantity = variant_data.stock_quantity
    if variant_data.is_active is not None:
        var.is_active = variant_data.is_active

    stock_changed = var.stock_quantity != previous_stock
    active_changed = var.is_active != was_active
    if stock_changed or active_changed:
        previous_available = previous_stock if was_active else 0
        new_available = var.stock_quantity if var.is_active else 0
        db.add(
            InventoryAdjustment(
                product_id=product.id,
                variant_id=var.id,
                seller_id=product.seller_id,
                change_quantity=new_available - previous_available,
                previous_stock=previous_available,
                new_stock=new_available,
                reason="VARIANT_AVAILABILITY" if active_changed else "VARIANT_STOCK_EDIT",
                notes="Variant inventory or availability updated",
            )
        )
    _sync_parent_stock_from_variants(db, product)
    search_sync.enqueue_product_sync(db, product.id)
    db.commit()
    db.refresh(var)

    return ProductVariantItem(
        id=var.id,
        product_id=var.product_id,
        sku=var.sku,
        title=var.title,
        attributes=var.attributes,
        price=var.price,
        stock_quantity=var.stock_quantity,
        is_active=var.is_active,
        is_in_stock=(var.stock_quantity > 0),
    )


@app.delete("/api/seller/variants/{variant_id}")
def delete_product_variant(
    variant_id: int,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Delete a product variant."""
    initial_variant = db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
    if not initial_variant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found")
    product = (
        db.query(Product)
        .filter(Product.id == initial_variant.product_id)
        .with_for_update()
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    var = (
        db.query(ProductVariant)
        .filter(ProductVariant.id == variant_id, ProductVariant.product_id == product.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not var:
        raise HTTPException(status_code=404, detail="Variant not found")
    if product.seller_id != seller.seller_id and seller.user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if db.query(OrderItem.id).filter(OrderItem.variant_id == var.id).first():
        raise HTTPException(status_code=409, detail="A variant referenced by an order cannot be deleted")

    product_id = product.id
    if var.is_active and var.stock_quantity:
        db.add(
            InventoryAdjustment(
                product_id=product.id,
                variant_id=var.id,
                seller_id=product.seller_id,
                change_quantity=-var.stock_quantity,
                previous_stock=var.stock_quantity,
                new_stock=0,
                reason="VARIANT_DELETED",
                notes="Available variant stock removed with variant",
            )
        )
    db.delete(var)
    db.flush()
    remaining = _sync_parent_stock_from_variants(db, product)
    if remaining is None:
        product.stock_quantity = 0
    search_sync.enqueue_product_sync(db, product_id)
    db.commit()
    return {"message": "Variant deleted successfully"}



# --- 5. Administrator Portal Endpoints ---

@app.get("/api/admin/stats", response_model=AdminStatsResponse)
def get_admin_dashboard_stats(
    start_date: str | None = Query(None, description="Start date (YYYY-MM-DD or ISO string)"),
    end_date: str | None = Query(None, description="End date (YYYY-MM-DD or ISO string)"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Aggregate live platform statistics, registration trends, and activity for Admin Overview with date range filtering."""
    today = date.today()
    if not end_date:
        end_d = today
    else:
        try:
            if "T" in end_date:
                end_d = datetime.fromisoformat(end_date.replace("Z", "+00:00")).date()
            else:
                end_d = date.fromisoformat(end_date.strip())
        except Exception:
            end_d = today

    if not start_date:
        start_d = end_d - timedelta(days=29)
    else:
        try:
            if "T" in start_date:
                start_d = datetime.fromisoformat(start_date.replace("Z", "+00:00")).date()
            else:
                start_d = date.fromisoformat(start_date.strip())
        except Exception:
            start_d = end_d - timedelta(days=29)

    if start_d > end_d:
        start_d, end_d = end_d, start_d

    start_dt = datetime.combine(start_d, dt_time.min)
    end_dt = datetime.combine(end_d, dt_time.max)
    start_str = start_d.isoformat()
    end_str = end_d.isoformat()
    num_days = (end_d - start_d).days + 1

    # 1. Total counts by user role in period
    total_users = (
        db.query(func.count(User.id))
        .filter(User.created_at >= start_dt, User.created_at <= end_dt)
        .scalar()
        or 0
    )
    role_counts = dict(
        db.query(User.role, func.count(User.id))
        .filter(User.created_at >= start_dt, User.created_at <= end_dt)
        .group_by(User.role)
        .all()
    )
    total_buyers = role_counts.get("BUYER", 0)
    total_sellers = role_counts.get("SELLER", 0)
    total_admins = role_counts.get("ADMIN", 0)

    # Approved sellers in period
    approved_sellers = (
        db.query(func.count(func.distinct(User.id)))
        .join(SellerApplication, User.id == SellerApplication.user_id)
        .filter(
            User.role == "SELLER",
            SellerApplication.status == "APPROVED",
            SellerApplication.created_at >= start_dt,
            SellerApplication.created_at <= end_dt,
        )
        .scalar()
        or 0
    )
    active_sellers = approved_sellers

    # 2. Total counts by seller application status in period
    total_applications = (
        db.query(func.count(SellerApplication.id))
        .filter(
            SellerApplication.created_at >= start_dt,
            SellerApplication.created_at <= end_dt,
        )
        .scalar()
        or 0
    )
    status_counts = dict(
        db.query(SellerApplication.status, func.count(SellerApplication.id))
        .filter(
            SellerApplication.created_at >= start_dt,
            SellerApplication.created_at <= end_dt,
        )
        .group_by(SellerApplication.status)
        .all()
    )
    pending_applications = status_counts.get("PENDING", 0)
    approved_applications = status_counts.get("APPROVED", 0)
    rejected_applications = status_counts.get("REJECTED", 0)
    draft_applications = status_counts.get("DRAFT", 0)

    # 3. Marketplace catalog products (catalog totals)
    total_products = db.query(func.count(Product.id)).scalar() or 0
    active_products = (
        db.query(func.count(Product.id)).filter(Product.is_active == True).scalar() or 0
    )
    inactive_products = max(0, total_products - active_products)

    # 4. Live order and revenue aggregations in period
    order_period_query = db.query(Order).filter(
        Order.created_at >= start_dt,
        Order.created_at <= end_dt,
    )
    total_orders = order_period_query.count()
    cancelled_orders = order_period_query.filter(Order.status == "CANCELLED").count()
    completed_orders = order_period_query.filter(Order.status == "DELIVERED").count()
    pending_orders = order_period_query.filter(
        Order.status.in_(["PENDING", "PROCESSING", "CONFIRMED", "SHIPPED"])
    ).count()

    gross_sales = (
        db.query(func.coalesce(func.sum(Order.total_amount), Decimal("0.00")))
        .filter(
            Order.created_at >= start_dt,
            Order.created_at <= end_dt,
            Order.status != "CANCELLED",
            Order.payment_status == "PAID",
        )
        .scalar()
    ) or Decimal("0.00")

    pending_payments = order_period_query.filter(Order.payment_status == "PENDING").count()
    completed_payments = order_period_query.filter(Order.payment_status == "PAID").count()
    failed_payments = order_period_query.filter(Order.payment_status == "FAILED").count()
    refunded_payments = order_period_query.filter(Order.payment_status == "REFUNDED").count()

    # Returns, refunds and support queries in period
    return_requests_count = (
        db.query(func.count(ReturnRequest.id))
        .filter(
            ReturnRequest.created_at >= start_dt,
            ReturnRequest.created_at <= end_dt,
        )
        .scalar()
        or 0
    )
    refund_requests_count = (
        db.query(func.count(ReturnRequest.id))
        .filter(
            ReturnRequest.created_at >= start_dt,
            ReturnRequest.created_at <= end_dt,
            ReturnRequest.request_type == "RETURN",
        )
        .scalar()
        or 0
    )
    customer_queries_count = (
        db.query(func.count(SupportQuery.id))
        .filter(
            SupportQuery.created_at >= start_dt,
            SupportQuery.created_at <= end_dt,
        )
        .scalar()
        or 0
    )

    # 5. Daily user registration trends for the SVG bar chart
    user_day_col = cast(User.created_at, Date).label("reg_date")
    trends_raw = dict(
        db.query(user_day_col, func.count(User.id))
        .filter(User.created_at >= start_dt, User.created_at <= end_dt)
        .group_by(user_day_col)
        .all()
    )
    if num_days <= 90:
        registration_trends = [
            {
                "date": (start_d + timedelta(days=i)).isoformat(),
                "count": trends_raw.get(start_d + timedelta(days=i), 0),
            }
            for i in range(num_days)
        ]
    else:
        registration_trends = [
            {"date": str(d), "count": count}
            for d, count in sorted(trends_raw.items())
        ]

    # 6. Application status percentage distribution
    application_distribution = []
    for st in ["APPROVED", "PENDING", "REJECTED", "DRAFT"]:
        cnt = status_counts.get(st, 0)
        pct = (
            round((cnt / total_applications * 100), 1)
            if total_applications > 0
            else 0.0
        )
        application_distribution.append({
            "status": st,
            "count": cnt,
            "percentage": pct,
        })

    # 7. Activity trends for Paid Gross Sales Trend chart
    order_day_col = cast(Order.created_at, Date).label("order_date")
    order_trends_raw = (
        db.query(
            order_day_col,
            func.count(Order.id).label("orders"),
            func.coalesce(func.sum(Order.total_amount), Decimal("0.00")).label("sales"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at <= end_dt,
            Order.status != "CANCELLED",
            Order.payment_status == "PAID",
        )
        .group_by(order_day_col)
        .all()
    )
    order_trends_map = {d: (orders, sales) for d, orders, sales in order_trends_raw}

    if num_days <= 90:
        activity_trends = []
        for i in range(num_days):
            cur_d = start_d + timedelta(days=i)
            o_cnt, o_sales = order_trends_map.get(cur_d, (0, Decimal("0.00")))
            u_cnt = trends_raw.get(cur_d, 0)
            activity_trends.append({
                "date": cur_d.isoformat(),
                "users": u_cnt,
                "orders": o_cnt,
                "gross_sales": o_sales,
            })
    else:
        activity_trends = [
            {
                "date": str(d),
                "users": trends_raw.get(d, 0),
                "orders": o_cnt,
                "gross_sales": o_sales,
            }
            for d, (o_cnt, o_sales) in sorted(order_trends_map.items())
        ]

    # 8. Order status breakdown
    order_status_raw = (
        db.query(Order.status, func.count(Order.id))
        .filter(Order.created_at >= start_dt, Order.created_at <= end_dt)
        .group_by(Order.status)
        .order_by(func.count(Order.id).desc())
        .all()
    )
    order_status_distribution = [
        {"label": str(st), "count": count}
        for st, count in order_status_raw
    ]

    # 9. Payment status breakdown
    payment_status_raw = (
        db.query(Order.payment_status, func.count(Order.id))
        .filter(Order.created_at >= start_dt, Order.created_at <= end_dt)
        .group_by(Order.payment_status)
        .order_by(func.count(Order.id).desc())
        .all()
    )
    payment_status_distribution = [
        {"label": str(st), "count": count}
        for st, count in payment_status_raw
    ]

    # 10. Product category distribution (catalog-wide)
    cat_dist_raw = (
        db.query(Category.name, func.count(Product.id))
        .join(Category, Product.category_id == Category.id)
        .group_by(Category.name)
        .order_by(func.count(Product.id).desc())
        .all()
    )
    product_category_distribution = [
        {"label": str(cat_name), "count": count}
        for cat_name, count in cat_dist_raw
    ]

    # 11. Top products in period
    top_prods_raw = (
        db.query(
            OrderItem.product_id,
            func.coalesce(Product.name, OrderItem.product_name_snapshot, 'Product').label('prod_name'),
            OrderItem.seller_id,
            func.sum(OrderItem.quantity).label('units_sold'),
            func.sum(func.coalesce(OrderItem.subtotal, OrderItem.price_at_purchase * OrderItem.quantity)).label('gross_sales'),
        )
        .join(Order, OrderItem.order_id == Order.id)
        .outerjoin(Product, OrderItem.product_id == Product.id)
        .filter(
            Order.created_at >= start_dt,
            Order.created_at <= end_dt,
            Order.status != 'CANCELLED',
            Order.payment_status == 'PAID',
        )
        .group_by(OrderItem.product_id, Product.name, OrderItem.product_name_snapshot, OrderItem.seller_id)
        .order_by(func.sum(func.coalesce(OrderItem.subtotal, OrderItem.price_at_purchase * OrderItem.quantity)).desc())
        .limit(5)
        .all()
    )
    top_products = []
    for p in top_prods_raw:
        seller = db.query(User).filter(User.id == p.seller_id).first()
        top_products.append({
            "product_id": p.product_id,
            "product_name": p.prod_name,
            "seller_id": p.seller_id,
            "seller_name": seller.name if seller else f"Seller #{p.seller_id}",
            "units_sold": int(p.units_sold or 0),
            "gross_sales": Decimal(str(p.gross_sales or 0)),
        })

    # 12. Top sellers in period
    top_sellers_raw = (
        db.query(
            OrderItem.seller_id,
            func.count(func.distinct(Order.id)).label('orders'),
            func.sum(func.coalesce(OrderItem.subtotal, OrderItem.price_at_purchase * OrderItem.quantity)).label('gross_sales'),
        )
        .join(Order, OrderItem.order_id == Order.id)
        .filter(
            Order.created_at >= start_dt,
            Order.created_at <= end_dt,
            Order.status != 'CANCELLED',
            Order.payment_status == 'PAID',
        )
        .group_by(OrderItem.seller_id)
        .order_by(func.sum(func.coalesce(OrderItem.subtotal, OrderItem.price_at_purchase * OrderItem.quantity)).desc())
        .limit(5)
        .all()
    )
    top_sellers = []
    for s in top_sellers_raw:
        user = db.query(User).filter(User.id == s.seller_id).first()
        app = (
            db.query(SellerApplication)
            .filter(SellerApplication.user_id == s.seller_id)
            .order_by(SellerApplication.id.desc())
            .first()
        )
        shop_name = app.shop_name if app and app.shop_name else (user.name if user else f"Shop #{s.seller_id}")
        seller_name = user.name if user else f"Seller #{s.seller_id}"
        top_sellers.append({
            "seller_id": s.seller_id,
            "seller_name": seller_name,
            "shop_name": shop_name,
            "orders": int(s.orders or 0),
            "gross_sales": Decimal(str(s.gross_sales or 0)),
        })

    # 13. Recent users in period (with fallback to latest)
    recent_users_db = (
        db.query(User)
        .filter(User.created_at >= start_dt, User.created_at <= end_dt)
        .order_by(User.id.desc())
        .limit(5)
        .all()
    )
    if not recent_users_db:
        recent_users_db = db.query(User).order_by(User.id.desc()).limit(5).all()

    recent_users = [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in recent_users_db
    ]

    # 14. Recent applications in period (with fallback to latest)
    recent_apps_db = (
        db.query(SellerApplication, User)
        .join(User, SellerApplication.user_id == User.id)
        .filter(SellerApplication.created_at >= start_dt, SellerApplication.created_at <= end_dt)
        .order_by(SellerApplication.id.desc())
        .limit(5)
        .all()
    )
    if not recent_apps_db:
        recent_apps_db = (
            db.query(SellerApplication, User)
            .join(User, SellerApplication.user_id == User.id)
            .order_by(SellerApplication.id.desc())
            .limit(5)
            .all()
        )

    recent_applications = [
        {
            "id": app.id,
            "user_id": app.user_id,
            "applicant_name": u.name,
            "applicant_email": u.email,
            "shop_name": app.shop_name,
            "status": app.status,
            "created_at": app.created_at.isoformat() if app.created_at else None,
        }
        for app, u in recent_apps_db
    ]

    return {
        "overview": {
            "period_start": start_str,
            "period_end": end_str,
            "total_users": total_users,
            "total_buyers": total_buyers,
            "total_sellers": total_sellers,
            "active_sellers": active_sellers,
            "approved_sellers": approved_sellers,
            "total_admins": total_admins,
            "total_applications": total_applications,
            "pending_applications": pending_applications,
            "approved_applications": approved_applications,
            "rejected_applications": rejected_applications,
            "draft_applications": draft_applications,
            "total_products": total_products,
            "active_products": active_products,
            "inactive_products": inactive_products,
            "products_supported": True,
            "products_note": "Merchant catalog items",
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "completed_orders": completed_orders,
            "cancelled_orders": cancelled_orders,
            "orders_supported": True,
            "orders_note": "Live order records across all vendors",
            "gross_sales": gross_sales,
            "pending_payments": pending_payments,
            "completed_payments": completed_payments,
            "failed_payments": failed_payments,
            "refunded_payments": refunded_payments,
            "payment_totals_supported": True,
            "total_revenue": gross_sales,
            "revenue_supported": True,
            "return_requests": return_requests_count,
            "refund_requests": refund_requests_count,
            "customer_queries": customer_queries_count,
        },
        "registration_trends": registration_trends,
        "application_distribution": application_distribution,
        "activity_trends": activity_trends,
        "order_status_distribution": order_status_distribution,
        "payment_status_distribution": payment_status_distribution,
        "product_category_distribution": product_category_distribution,
        "top_products": top_products,
        "top_sellers": top_sellers,
        "recent_users": recent_users,
        "recent_applications": recent_applications,
    }


@app.get("/api/admin/users", response_model=AdminUsersListResponse)
def list_admin_users(
    role: str | None = Query(None, description="Filter by role: ALL, BUYER, SELLER, ADMIN"),
    search: str | None = Query(None, description="Search term across name, email, or shop name"),
    application_status: str | None = Query(
        None,
        description="Filter by latest application status: ALL, APPROVED, PENDING, REJECTED, DRAFT, NO_APPLICATION",
    ),
    sort_by: str = Query(
        "registered_desc",
        description="Sort by registered_desc, registered_asc, name_asc, or name_desc",
    ),
    limit: int = Query(10, ge=1, le=500, description="Records per page"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Return paginated platform users with optional role filtering, search, and boutique shop status."""
    # Validate role filter parameter
    if role and role.upper() != "ALL":
        if role.upper() not in ["BUYER", "SELLER", "ADMIN"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid role filter. Allowed values: ALL, BUYER, SELLER, ADMIN",
            )
    allowed_application_statuses = {
        "ALL",
        "APPROVED",
        "PENDING",
        "REJECTED",
        "DRAFT",
        "NO_APPLICATION",
    }
    if application_status and application_status.upper() not in allowed_application_statuses:
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid application status filter. Allowed values: ALL, APPROVED, "
                "PENDING, REJECTED, DRAFT, NO_APPLICATION"
            ),
        )
    allowed_sorts = {"registered_desc", "registered_asc", "name_asc", "name_desc"}
    if sort_by not in allowed_sorts:
        raise HTTPException(
            status_code=400,
            detail="Invalid sort order. Allowed values: registered_desc, registered_asc, name_asc, name_desc",
        )

    # Subquery to ensure at most one application per user (prevents duplicate user rows)
    latest_app = (
        db.query(
            SellerApplication.user_id,
            func.max(SellerApplication.id).label("max_app_id")
        )
        .group_by(SellerApplication.user_id)
        .subquery()
    )

    query = (
        db.query(User, SellerApplication)
        .outerjoin(latest_app, User.id == latest_app.c.user_id)
        .outerjoin(SellerApplication, SellerApplication.id == latest_app.c.max_app_id)
    )

    # Apply role filter
    if role and role.upper() != "ALL":
        query = query.filter(User.role == role.upper())

    if application_status and application_status.upper() != "ALL":
        if application_status.upper() == "NO_APPLICATION":
            query = query.filter(SellerApplication.id.is_(None))
        else:
            query = query.filter(SellerApplication.status == application_status.upper())

    # Apply search filter (matches user name, email, or shop name)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (User.name.ilike(term))
            | (User.email.ilike(term))
            | (SellerApplication.shop_name.ilike(term))
        )

    # Get total count of matching records for pagination
    total = query.count()

    # Slice page with offset and limit
    if sort_by == "registered_asc":
        ordering = (User.created_at.asc(), User.id.asc())
    elif sort_by == "name_asc":
        ordering = (func.lower(User.name).asc(), User.id.asc())
    elif sort_by == "name_desc":
        ordering = (func.lower(User.name).desc(), User.id.desc())
    else:
        ordering = (User.created_at.desc(), User.id.desc())

    results = (
        query
        .order_by(*ordering)
        .offset(offset)
        .limit(limit)
        .all()
    )

    user_ids = [user.id for user, _ in results]
    product_counts = {}
    order_counts = {}
    if user_ids:
        product_counts = dict(
            db.query(Product.seller_id, func.count(Product.id))
            .filter(Product.seller_id.in_(user_ids))
            .group_by(Product.seller_id)
            .all()
        )
        order_counts = dict(
            db.query(OrderItem.seller_id, func.count(func.distinct(OrderItem.order_id)))
            .filter(OrderItem.seller_id.in_(user_ids))
            .group_by(OrderItem.seller_id)
            .all()
        )

    users_list = []
    for user, app in results:
        users_list.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "shop_name": app.shop_name if app else None,
            "application_status": app.status if app else None,
            "application_id": app.id if app else None,
            "application_created_at": app.created_at.isoformat() if app and app.created_at else None,
            "business_type": app.business_type if app else None,
            "business_description": app.business_description if app else None,
            "business_address": app.business_address if app else None,
            "business_phone": app.business_phone if app else None,
            "city": app.city if app else None,
            "state": app.state if app else None,
            "pincode": app.pincode if app else None,
            "rejection_reason": app.rejection_reason if app else None,
            "product_count": product_counts.get(user.id, 0),
            "order_count": order_counts.get(user.id, 0),
        })

    return {
        "total": total,
        "users": users_list,
    }


@app.get("/api/admin/seller-applications", response_model=AdminApplicationsListResponse)
def list_seller_applications(
    status: str | None = Query(None, description="Status filter: ALL, PENDING, APPROVED, REJECTED"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Return seller applications filtered by status with applicant details."""
    query = (
        db.query(SellerApplication, User)
        .join(User, SellerApplication.user_id == User.id)
    )

    # Incomplete drafts do not appear in general review queue unless specifically requested
    if status and status.upper() == "DRAFT":
        query = query.filter(SellerApplication.status == "DRAFT")
    elif status and status.upper() != "ALL":
        query = query.filter(SellerApplication.status == status.upper())
    elif not status:
        query = query.filter(SellerApplication.status == "PENDING")
    else:
        # ALL submissions in the review queue excludes unsubmitted drafts
        query = query.filter(SellerApplication.status != "DRAFT")

    results = query.order_by(SellerApplication.created_at.desc(), SellerApplication.id.desc()).all()

    return {
        "count": len(results),
        "applications": [
            {
                "id": application.id,
                "user_id": application.user_id,
                "applicant_name": user.name,
                "applicant_email": user.email,
                "shop_name": application.shop_name,
                "status": application.status,
                "phone": application.phone,
                "business_type": application.business_type,
                "gstin": application.gstin,
                "pan_number": application.pan_number,
                "business_email": application.business_email,
                "business_phone": application.business_phone,
                "business_address": application.business_address,
                "city": application.city,
                "state": application.state,
                "pincode": application.pincode,
                "country": application.country,
                "pickup_address": application.pickup_address,
                "categories": application.categories,
                "business_description": application.business_description,
                "created_at": application.created_at.isoformat() if application.created_at else None,
                "reviewed_at": application.reviewed_at.isoformat() if application.reviewed_at else None,
                "rejection_reason": application.rejection_reason,
                "reapplication_eligible_at": application.reapplication_eligible_at.isoformat() if application.reapplication_eligible_at else None,
                "notification_status": application.notification_status,
                "notification_sent_at": application.notification_sent_at.isoformat() if application.notification_sent_at else None,
                "notification_error": application.notification_error,
                "notification_type": application.notification_type,
            }
            for application, user in results
        ],
    }


@app.patch("/api/admin/seller-applications/{application_id}")
def review_seller_application(
    application_id: int,
    review_data: SellerApplicationReview,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Review a pending seller application (approve or reject), update role, calculate reapplication eligibility, and notify applicant."""
    application = (
        db.query(SellerApplication)
        .filter(SellerApplication.id == application_id)
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller application not found",
        )

    if application.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application has already been reviewed",
        )

    application.status = review_data.status
    now_utc = datetime.now(timezone.utc)
    application.reviewed_at = now_utc

    user = db.query(User).filter(User.id == application.user_id).first()

    if review_data.status == "REJECTED":
        clean_reason = review_data.rejection_reason.strip() if review_data.rejection_reason else None
        if not clean_reason or len(clean_reason) < 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A clear rejection reason (at least 5 characters) is required when rejecting an application.",
            )
        application.rejection_reason = clean_reason
        # Store next eligible reapplication date: exactly 30 days from review
        application.reapplication_eligible_at = now_utc + timedelta(days=SELLER_REAPPLICATION_COOLDOWN_DAYS)

        # Deactivate all active products owned by this seller
        rejected_products = (
            db.query(Product)
            .filter(Product.seller_id == application.user_id, Product.is_active == True)
            .all()
        )
        for rp in rejected_products:
            rp.is_active = False
            search_sync.enqueue_product_removal(db, rp.id)

    # Ensure user has role SELLER (unless ADMIN); access is determined by application.status
    if user and user.role != "ADMIN":
        user.role = "SELLER"

    # Enqueue transactional outbox job before commit
    search_sync.enqueue_seller_sync(db, application.user_id)

    db.commit()
    db.refresh(application)

    # Dispatch notification to applicant (optional background notification; never blocks or fails review)
    notification_result = {"status": "SKIPPED", "message": "No user linked"}
    if user:
        notif_type = "APPROVAL" if review_data.status == "APPROVED" else "REJECTION"
        try:
            success, notif_msg = send_seller_notification(db, application, user, notif_type)
            notification_result = {"success": success, "message": notif_msg}
        except Exception as e:
            notification_result = {"success": False, "message": f"Notification delivery skipped: {str(e)}"}

    return {
        "message": f"Seller application {review_data.status.lower()} successfully",
        "application": {
            "id": application.id,
            "shop_name": application.shop_name,
            "status": application.status,
            "rejection_reason": application.rejection_reason,
            "reviewed_at": application.reviewed_at.isoformat() if application.reviewed_at else None,
            "reapplication_eligible_at": application.reapplication_eligible_at.isoformat() if application.reapplication_eligible_at else None,
            "notification_status": application.notification_status,
            "notification_sent_at": application.notification_sent_at.isoformat() if application.notification_sent_at else None,
            "notification_error": application.notification_error,
        },
        "notification": notification_result,
    }


@app.post("/api/admin/seller-applications/{application_id}/notify")
def retry_seller_application_notification(
    application_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Trigger or retry sending an applicant notification for an approved or rejected seller application."""
    application = (
        db.query(SellerApplication)
        .filter(SellerApplication.id == application_id)
        .first()
    )
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller application not found",
        )

    if application.status not in ["APPROVED", "REJECTED"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Notifications can only be dispatched for APPROVED or REJECTED applications.",
        )

    user = db.query(User).filter(User.id == application.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant user account not found",
        )

    notification_type = "APPROVAL" if application.status == "APPROVED" else "REJECTION"
    success, message = send_seller_notification(db, application, user, notification_type)

    return {
        "success": success,
        "message": message,
        "notification_status": application.notification_status,
        "notification_sent_at": application.notification_sent_at.isoformat() if application.notification_sent_at else None,
        "notification_error": application.notification_error,
    }


# =============================================================================
# 6. Customer Support Query Endpoints (Contact Support & Admin Management)
# =============================================================================

@app.post(
    "/api/support/queries",
    response_model=SupportQuerySubmitResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_support_query(
    query_data: SupportQueryCreate,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    """Submit a customer support ticket from the Contact Support modal.
    Accessible to both authenticated users and guests.
    """
    clean_name = query_data.name.strip()
    clean_email = str(query_data.email).strip().lower()
    clean_subject = query_data.subject.strip()
    clean_message = query_data.message.strip()

    if len(clean_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Full name must be at least 2 characters.",
        )
    if len(clean_subject) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Subject must be at least 3 characters.",
        )
    if len(clean_message) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a detailed description of at least 10 characters.",
        )

    # Resolve authenticated user_id if valid Bearer token was provided
    resolved_user_id = query_data.user_id
    if credentials and credentials.credentials:
        try:
            payload = decode_access_token(credentials.credentials)
            user_id_raw = payload.get("sub")
            if user_id_raw:
                token_uid = int(user_id_raw)
                # Verify user exists
                user_record = db.query(User).filter(User.id == token_uid).first()
                if user_record:
                    resolved_user_id = user_record.id
        except Exception:
            # Continue as guest or fallback user_id without breaking submission
            pass

    # Associate inquiry with product and seller if product_id provided
    associated_prod_id = None
    associated_seller_id = None
    is_public = False
    if query_data.product_id:
        prod = db.query(Product).filter(Product.id == query_data.product_id).first()
        if prod:
            associated_prod_id = prod.id
            associated_seller_id = prod.seller_id
            is_public = True

    new_query = SupportQuery(
        user_id=resolved_user_id,
        product_id=associated_prod_id,
        seller_id=associated_seller_id,
        is_public=is_public,
        name=clean_name,
        email=clean_email,
        subject=clean_subject,
        message=clean_message,
        status="OPEN",
    )
    db.add(new_query)
    db.commit()
    db.refresh(new_query)

    return {
        "id": new_query.id,
        "message": "Support query submitted successfully. Our team will review your inquiry shortly.",
        "query": {
            "id": new_query.id,
            "user_id": new_query.user_id,
            "product_id": new_query.product_id,
            "seller_id": new_query.seller_id,
            "is_public": new_query.is_public,
            "name": new_query.name,
            "email": new_query.email,
            "subject": new_query.subject,
            "message": new_query.message,
            "status": new_query.status,
            "admin_notes": new_query.admin_notes,
            "created_at": new_query.created_at.isoformat() if new_query.created_at else None,
            "updated_at": new_query.updated_at.isoformat() if new_query.updated_at else None,
        },
    }


# -----------------------------------------------------------------------------
# 5.4 Admin Product Catalog & Moderation
# -----------------------------------------------------------------------------

@app.get("/api/admin/products", response_model=AdminProductsListResponse)
def list_admin_products(
    category_id: int | None = Query(None, description="Filter by category ID"),
    seller_id: int | None = Query(None, ge=1, description="Filter by seller account ID"),
    status_filter: str | None = Query(None, alias="status", description="ALL, ACTIVE, INACTIVE"),
    stock_status: str | None = Query(None, description="ALL, IN_STOCK, LOW_STOCK, OUT_OF_STOCK"),
    moderation_status: str | None = Query(None, description="ALL, APPROVED, SUSPENDED"),
    search: str | None = Query(None, description="Search by title, SKU, seller name, or shop name"),
    page: int | None = Query(None, ge=1, description="1-based page number"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """List platform-wide merchant products with store details for administrative moderation."""
    if page is not None:
        offset = (page - 1) * limit

    query = (
        db.query(
            Product,
            Category.name.label("category_name"),
            User.name.label("seller_name"),
            SellerApplication.shop_name.label("shop_name"),
        )
        .join(Category, Product.category_id == Category.id)
        .join(User, Product.seller_id == User.id)
        .outerjoin(
            SellerApplication,
            (SellerApplication.user_id == Product.seller_id) & (SellerApplication.status == "APPROVED"),
        )
    )

    if category_id is not None:
        query = query.filter(Product.category_id == category_id)

    if seller_id is not None:
        query = query.filter(Product.seller_id == seller_id)

    if status_filter and status_filter.upper() != "ALL":
        if status_filter.upper() == "ACTIVE":
            query = query.filter(Product.is_active == True)
        elif status_filter.upper() == "INACTIVE":
            query = query.filter(Product.is_active == False)

    if stock_status and stock_status.upper() != "ALL":
        if stock_status.upper() == "IN_STOCK":
            query = query.filter(Product.stock_quantity > 5)
        elif stock_status.upper() == "LOW_STOCK":
            query = query.filter(Product.stock_quantity <= 5, Product.stock_quantity > 0)
        elif stock_status.upper() == "OUT_OF_STOCK":
            query = query.filter(Product.stock_quantity == 0)

    if moderation_status and moderation_status.upper() != "ALL":
        query = query.filter(Product.moderation_status == moderation_status.upper())

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Product.name.ilike(term),
                Product.sku.ilike(term),
                User.name.ilike(term),
                SellerApplication.shop_name.ilike(term),
            )
        )

    total = query.count()
    rows = query.order_by(desc(Product.id)).offset(offset).limit(limit).all()

    prod_ids = [p.id for p, _, _, _ in rows]
    variant_counts = {}
    if prod_ids:
        variant_counts = dict(
            db.query(ProductVariant.product_id, func.count(ProductVariant.id))
            .filter(ProductVariant.product_id.in_(prod_ids))
            .group_by(ProductVariant.product_id)
            .all()
        )

    items = []
    for p, cat_name, s_name, sh_name in rows:
        gallery_images = []
        if getattr(p, "images", None):
            if isinstance(p.images, list):
                gallery_images = p.images
            elif isinstance(p.images, str):
                try:
                    gallery_images = json.loads(p.images)
                except Exception:
                    gallery_images = [img.strip() for img in p.images.split(",") if img.strip()]
        items.append(
            AdminProductItem(
                id=p.id,
                seller_id=p.seller_id,
                seller_name=s_name or "Unknown Seller",
                shop_name=sh_name or f"Merchant #{p.seller_id}",
                category_id=p.category_id,
                category_name=cat_name,
                name=p.name,
                description=p.description,
                price=p.price,
                discount=float(p.discount) if getattr(p, "discount", None) is not None else None,
                sku=p.sku,
                image_url=p.image_url,
                images=gallery_images,
                stock_quantity=p.stock_quantity,
                is_active=p.is_active,
                moderation_status=getattr(p, "moderation_status", "APPROVED") or "APPROVED",
                moderation_reason=getattr(p, "moderation_reason", None),
                variants_count=variant_counts.get(p.id, 0),
                created_at=p.created_at.isoformat() if p.created_at else None,
                updated_at=p.updated_at.isoformat() if p.updated_at else None,
            )
        )

    current_page = (offset // limit) + 1 if limit > 0 else 1
    total_pages = max(1, (total + limit - 1) // limit) if limit > 0 else 1

    return AdminProductsListResponse(
        total=total,
        total_count=total,
        current_page=current_page,
        page_size=limit,
        total_pages=total_pages,
        products=items,
    )


@app.patch("/api/admin/products/{product_id}/moderate", response_model=AdminProductItem)
def moderate_admin_product(
    product_id: int,
    payload: AdminProductModerationPayload,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Moderate a merchant's product listing (APPROVED or SUSPENDED) with an optional reason."""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} does not exist",
        )

    prev_status = prod.moderation_status
    prev_reason = prod.moderation_reason
    prod.moderation_status = payload.moderation_status
    prod.moderation_reason = payload.moderation_reason

    record_admin_audit(
        db, admin, "MODERATE_PRODUCT", "PRODUCT",
        prod.id,
        {"moderation_status": prev_status, "moderation_reason": prev_reason},
        {"moderation_status": prod.moderation_status, "moderation_reason": prod.moderation_reason},
        payload.moderation_reason or f"Product {payload.moderation_status.lower()} by admin",
    )

    # Enqueue transactional outbox job before commit
    search_sync.enqueue_product_sync(db, prod.id)

    db.commit()
    db.refresh(prod)

    cat = db.query(Category).filter(Category.id == prod.category_id).first()
    seller_user = db.query(User).filter(User.id == prod.seller_id).first()
    seller_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == prod.seller_id, SellerApplication.status == "APPROVED")
        .first()
    )

    return AdminProductItem(
        id=prod.id,
        seller_id=prod.seller_id,
        seller_name=seller_user.name if seller_user else "Unknown Seller",
        shop_name=seller_app.shop_name if seller_app else f"Merchant #{prod.seller_id}",
        category_id=prod.category_id,
        category_name=cat.name if cat else None,
        name=prod.name,
        description=prod.description,
        price=prod.price,
        sku=prod.sku,
        image_url=prod.image_url,
        stock_quantity=prod.stock_quantity,
        is_active=prod.is_active,
        moderation_status=prod.moderation_status,
        moderation_reason=prod.moderation_reason,
        created_at=prod.created_at.isoformat() if prod.created_at else None,
        updated_at=prod.updated_at.isoformat() if prod.updated_at else None,
    )


@app.get("/api/admin/support/queries", response_model=SupportQueryListResponse)
def get_admin_support_queries(
    status: str | None = Query(None, description="Filter by ticket status: ALL, OPEN, IN_PROGRESS, RESOLVED, CLOSED"),
    search: str | None = Query(None, description="Search by submitter name, email, subject, or query ID"),
    sort: str | None = Query("newest", description="Sort order: newest or oldest"),
    limit: int = Query(50, ge=1, le=100, description="Max records to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve support queries submitted via Contact Support for Admin review (Admin-only)."""
    base_query = db.query(SupportQuery)

    if status and status.upper().strip() != "ALL":
        base_query = base_query.filter(SupportQuery.status == status.upper().strip())

    if search and search.strip():
        cleaned_search = search.strip()
        term = f"%{cleaned_search.lower()}%"
        # Support searching by query ID format e.g. #SQ-2 or SQ-2 or 2
        id_str = cleaned_search.upper().replace("#SQ-", "").replace("SQ-", "").replace("#", "").strip()

        search_clauses = [
            func.lower(SupportQuery.name).like(term),
            func.lower(SupportQuery.email).like(term),
            func.lower(SupportQuery.subject).like(term),
        ]
        if id_str.isdigit():
            search_clauses.append(SupportQuery.id == int(id_str))

        base_query = base_query.filter(or_(*search_clauses))

    total = base_query.count()

    if sort and sort.lower().strip() == "oldest":
        order_clause = (SupportQuery.created_at.asc(), SupportQuery.id.asc())
    else:
        order_clause = (SupportQuery.created_at.desc(), SupportQuery.id.desc())

    records = (
        base_query
        .order_by(*order_clause)
        .offset(offset)
        .limit(limit)
        .all()
    )

    formatted = [
        {
            "id": q.id,
            "user_id": q.user_id,
            "name": q.name,
            "email": q.email,
            "subject": q.subject,
            "message": q.message,
            "status": q.status,
            "admin_notes": q.admin_notes,
            "created_at": q.created_at.isoformat() if q.created_at else None,
            "updated_at": q.updated_at.isoformat() if q.updated_at else None,
        }
        for q in records
    ]

    # Calculate real-time database summary statistics across all tickets
    status_counts = dict(
        db.query(SupportQuery.status, func.count(SupportQuery.id))
        .group_by(SupportQuery.status)
        .all()
    )
    total_all = db.query(func.count(SupportQuery.id)).scalar() or 0
    summary = {
        "total": total_all,
        "open": status_counts.get("OPEN", 0),
        "in_progress": status_counts.get("IN_PROGRESS", 0),
        "resolved": status_counts.get("RESOLVED", 0),
        "closed": status_counts.get("CLOSED", 0),
    }

    return {"total": total, "queries": formatted, "summary": summary}


@app.get("/api/admin/support/queries/{query_id}", response_model=SupportQueryResponse)
def get_admin_support_query_detail(
    query_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve full details of a specific customer support query ticket (Admin-only)."""
    item = db.query(SupportQuery).filter(SupportQuery.id == query_id).first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support query not found",
        )

    formatted_replies = [
        {
            "id": r.id,
            "query_id": r.query_id,
            "admin_id": r.admin_id,
            "admin_name": r.admin.name if r.admin else "MarketHub Support",
            "message": r.message,
            "email_sent": r.email_sent,
            "delivery_status": r.delivery_status,
            "delivery_error": r.delivery_error,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in item.replies
    ]

    return {
        "id": item.id,
        "user_id": item.user_id,
        "name": item.name,
        "email": item.email,
        "subject": item.subject,
        "message": item.message,
        "status": item.status,
        "admin_notes": item.admin_notes,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        "replies": formatted_replies,
    }


@app.patch("/api/admin/support/queries/{query_id}", response_model=SupportQueryResponse)
def update_admin_support_query_status(
    query_id: int,
    update_data: SupportQueryStatusUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update status and optional internal notes for a support ticket (Admin-only)."""
    item = db.query(SupportQuery).filter(SupportQuery.id == query_id).first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support query not found",
        )

    item.status = update_data.status
    if update_data.admin_notes is not None:
        item.admin_notes = update_data.admin_notes.strip()
    item.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(item)

    formatted_replies = [
        {
            "id": r.id,
            "query_id": r.query_id,
            "admin_id": r.admin_id,
            "admin_name": r.admin.name if r.admin else "MarketHub Support",
            "message": r.message,
            "email_sent": r.email_sent,
            "delivery_status": r.delivery_status,
            "delivery_error": r.delivery_error,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in item.replies
    ]

    return {
        "id": item.id,
        "user_id": item.user_id,
        "name": item.name,
        "email": item.email,
        "subject": item.subject,
        "message": item.message,
        "status": item.status,
        "admin_notes": item.admin_notes,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        "replies": formatted_replies,
    }


@app.post("/api/admin/support/queries/{query_id}/replies", response_model=SupportQueryReplyResponse, status_code=status.HTTP_201_CREATED)
def create_admin_support_query_reply(
    query_id: int,
    reply_data: SupportQueryReplyCreate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Post an administrator reply to a support ticket and dispatch email notification if configured (Admin-only)."""
    item = db.query(SupportQuery).filter(SupportQuery.id == query_id).first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support query not found",
        )

    clean_message = reply_data.message.strip()
    if len(clean_message) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Reply message must contain at least 2 characters.",
        )

    # Attempt email dispatch via notification service
    email_sent, delivery_status, delivery_msg = send_support_reply_notification(
        query=item,
        reply_text=clean_message,
        admin_name=current_admin.name,
    )

    new_reply = SupportQueryReply(
        query_id=item.id,
        admin_id=current_admin.id,
        message=clean_message,
        email_sent=email_sent,
        delivery_status=delivery_status,
        delivery_error=delivery_msg if not email_sent and delivery_status == "FAILED" else None,
    )
    db.add(new_reply)

    # Optionally update status alongside sending reply
    if reply_data.status and reply_data.status.upper().strip() in ("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"):
        item.status = reply_data.status.upper().strip()

    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(new_reply)

    return {
        "id": new_reply.id,
        "query_id": new_reply.query_id,
        "admin_id": new_reply.admin_id,
        "admin_name": current_admin.name,
        "message": new_reply.message,
        "email_sent": new_reply.email_sent,
        "delivery_status": new_reply.delivery_status,
        "delivery_error": new_reply.delivery_error,
        "created_at": new_reply.created_at.isoformat() if new_reply.created_at else None,
    }


@app.get("/api/admin/support/queries/{query_id}/replies", response_model=list[SupportQueryReplyResponse])
def get_admin_support_query_replies(
    query_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve full chronological conversation reply history for a support ticket (Admin-only)."""
    item = db.query(SupportQuery).filter(SupportQuery.id == query_id).first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support query not found",
        )

    return [
        {
            "id": r.id,
            "query_id": r.query_id,
            "admin_id": r.admin_id,
            "admin_name": r.admin.name if r.admin else "MarketHub Support",
            "message": r.message,
            "email_sent": r.email_sent,
            "delivery_status": r.delivery_status,
            "delivery_error": r.delivery_error,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in item.replies
    ]


# =============================================================================
# 7. Customer Delivery Addresses Management (/api/addresses)
# =============================================================================

@app.get("/api/addresses", response_model=list[AddressResponse])
def get_user_addresses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve saved delivery addresses for the authenticated user."""
    addresses = (
        db.query(UserAddress)
        .filter(UserAddress.user_id == current_user.id)
        .order_by(UserAddress.is_default.desc(), UserAddress.id.desc())
        .all()
    )
    return addresses


@app.post("/api/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
def create_user_address(
    payload: AddressCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a new delivery address for the authenticated user."""
    existing_count = db.query(UserAddress).filter(UserAddress.user_id == current_user.id).count()
    should_be_default = payload.is_default or (existing_count == 0)

    if should_be_default:
        db.query(UserAddress).filter(UserAddress.user_id == current_user.id).update({"is_default": False})

    new_address = UserAddress(
        user_id=current_user.id,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        street_address=payload.street_address.strip(),
        apartment=payload.apartment.strip() if payload.apartment else None,
        city=payload.city.strip(),
        state=payload.state.strip(),
        pincode=payload.pincode.strip(),
        country=payload.country.strip() or "India",
        is_default=should_be_default,
        address_type=payload.address_type.upper() if payload.address_type else "HOME",
    )
    db.add(new_address)
    db.commit()
    db.refresh(new_address)
    return new_address


@app.put("/api/addresses/{address_id}", response_model=AddressResponse)
def update_user_address(
    address_id: int,
    payload: AddressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update an existing delivery address."""
    addr = (
        db.query(UserAddress)
        .filter(UserAddress.id == address_id, UserAddress.user_id == current_user.id)
        .first()
    )
    if not addr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    if payload.is_default:
        db.query(UserAddress).filter(UserAddress.user_id == current_user.id, UserAddress.id != addr.id).update({"is_default": False})

    if payload.full_name is not None:
        addr.full_name = payload.full_name.strip()
    if payload.phone is not None:
        addr.phone = payload.phone.strip()
    if payload.street_address is not None:
        addr.street_address = payload.street_address.strip()
    if payload.apartment is not None:
        addr.apartment = payload.apartment.strip()
    if payload.city is not None:
        addr.city = payload.city.strip()
    if payload.state is not None:
        addr.state = payload.state.strip()
    if payload.pincode is not None:
        addr.pincode = payload.pincode.strip()
    if payload.country is not None:
        addr.country = payload.country.strip()
    if payload.is_default is not None:
        addr.is_default = payload.is_default
    if payload.address_type is not None:
        addr.address_type = payload.address_type.upper()

    db.commit()
    db.refresh(addr)
    return addr


@app.delete("/api/addresses/{address_id}")
def delete_user_address(
    address_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a saved delivery address."""
    addr = (
        db.query(UserAddress)
        .filter(UserAddress.id == address_id, UserAddress.user_id == current_user.id)
        .first()
    )
    if not addr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    was_default = addr.is_default
    db.delete(addr)
    db.commit()

    if was_default:
        first_rem = (
            db.query(UserAddress)
            .filter(UserAddress.user_id == current_user.id)
            .order_by(UserAddress.id.desc())
            .first()
        )
        if first_rem:
            first_rem.is_default = True
            db.commit()

    return {"message": "Address deleted successfully"}


@app.patch("/api/addresses/{address_id}/default", response_model=AddressResponse)
def set_default_user_address(
    address_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Set an address as the primary/default delivery address."""
    addr = (
        db.query(UserAddress)
        .filter(UserAddress.id == address_id, UserAddress.user_id == current_user.id)
        .first()
    )
    if not addr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    db.query(UserAddress).filter(UserAddress.user_id == current_user.id).update({"is_default": False})
    addr.is_default = True
    db.commit()
    db.refresh(addr)
    return addr


# =============================================================================
# 8. Persistent Shopping Cart (/api/cart)
# =============================================================================

def get_or_create_cart(user_id: int, db: Session) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user_id).first()
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def build_cart_response(cart: Cart, db: Session) -> CartResponse:
    item_details: list[CartItemDetail] = []
    subtotal = Decimal("0.00")

    for item in cart.items:
        prod = db.query(Product).filter(Product.id == item.product_id).first()
        if not prod:
            continue

        var = None
        if item.variant_id:
            var = db.query(ProductVariant).filter(ProductVariant.id == item.variant_id).first()

        unit_price = Decimal(str(var.price)) if var else Decimal(str(prod.price))
        max_stock = var.stock_quantity if var else prod.stock_quantity
        is_available = (max_stock > 0) and bool(prod.is_active)

        s_app = db.query(SellerApplication).filter(SellerApplication.user_id == prod.seller_id).first()
        store_name = s_app.shop_name if s_app and s_app.shop_name else "Merchant Storefront"

        line_subtotal = unit_price * Decimal(str(item.quantity))
        subtotal += line_subtotal

        item_details.append(
            CartItemDetail(
                id=item.id,
                product_id=prod.id,
                product_name=prod.name,
                price=float(round(unit_price, 2)),
                image_url=prod.image_url,
                variant_id=var.id if var else None,
                variant_title=var.title if var else None,
                sku=var.sku if var else prod.sku,
                quantity=item.quantity,
                max_stock=max_stock,
                seller_id=prod.seller_id,
                store_name=store_name,
                subtotal=float(round(line_subtotal, 2)),
                is_available=is_available,
            )
        )

    shipping_fee = Decimal("0.00")
    discount_amount = Decimal("0.00")
    grand_total = subtotal + shipping_fee - discount_amount

    return CartResponse(
        id=cart.id,
        items=item_details,
        item_count=sum(i.quantity for i in item_details),
        subtotal=float(round(subtotal, 2)),
        shipping_estimate=float(round(shipping_fee, 2)),
        discount_amount=float(round(discount_amount, 2)),
        total=float(round(grand_total, 2)),
    )


@app.get("/api/cart", response_model=CartResponse)
def get_user_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated buyer's persistent shopping cart."""
    cart = get_or_create_cart(current_user.id, db)
    return build_cart_response(cart, db)


@app.post("/api/cart", response_model=CartResponse)
@app.post("/api/cart/items", response_model=CartResponse)
def add_to_cart(
    payload: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a product or variant to the buyer's persistent shopping cart."""
    prod = _get_sellable_product(db, payload.product_id)
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or unavailable")

    var = None
    if payload.variant_id:
        var = db.query(ProductVariant).filter(
            ProductVariant.id == payload.variant_id,
            ProductVariant.product_id == prod.id,
            ProductVariant.is_active == True,
        ).first()
        if not var:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product variant not found")
    elif _has_product_variants(db, prod.id):
        var = _get_default_variant(db, prod.id)
        if not var:
            raise HTTPException(status_code=409, detail="This product has no active variants available for purchase")

    available_stock = var.stock_quantity if var else prod.stock_quantity
    if available_stock < payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Requested quantity ({payload.quantity}) exceeds available stock ({available_stock})",
        )

    cart = get_or_create_cart(current_user.id, db)
    # Lock the cart row to serialize concurrent additions and avoid duplicate rows
    db.query(Cart).filter(Cart.id == cart.id).with_for_update().first()

    target_variant_id = var.id if var else None
    existing_items = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == payload.product_id,
            CartItem.variant_id == target_variant_id,
        )
        .order_by(CartItem.id.asc())
        .all()
    )

    if existing_items:
        existing_item = existing_items[0]
        total_quantity = sum(item.quantity for item in existing_items)
        for extra in existing_items[1:]:
            db.delete(extra)
        new_quantity = total_quantity + payload.quantity
        if new_quantity > available_stock:
            existing_item.quantity = available_stock
        else:
            existing_item.quantity = new_quantity
    else:
        new_item = CartItem(
            cart_id=cart.id,
            product_id=prod.id,
            variant_id=target_variant_id,
            quantity=payload.quantity,
        )
        db.add(new_item)

    db.commit()
    db.refresh(cart)
    return build_cart_response(cart, db)


@app.patch("/api/cart/items/{item_id}", response_model=CartResponse)
def update_cart_item_quantity(
    item_id: int,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update item quantity in cart. Passing quantity=0 removes the item."""
    cart = get_or_create_cart(current_user.id, db)
    db.query(Cart).filter(Cart.id == cart.id).with_for_update().first()
    item = db.query(CartItem).filter(CartItem.id == item_id, CartItem.cart_id == cart.id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    if payload.quantity <= 0:
        db.delete(item)
    else:
        prod = _get_sellable_product(db, item.product_id)
        if not prod:
            raise HTTPException(status_code=409, detail="This product is no longer available for purchase")
        var = None
        if item.variant_id:
            var = (
                db.query(ProductVariant)
                .filter(
                    ProductVariant.id == item.variant_id,
                    ProductVariant.product_id == prod.id,
                    ProductVariant.is_active.is_(True),
                )
                .first()
            )
            if not var:
                raise HTTPException(status_code=409, detail="This product variant is no longer available")
        elif _has_product_variants(db, prod.id):
            var = _get_default_variant(db, prod.id)
            if var:
                item.variant_id = var.id
        available_stock = var.stock_quantity if var else (prod.stock_quantity if prod else 0)
        item.quantity = min(payload.quantity, available_stock)

    db.commit()
    db.refresh(cart)
    return build_cart_response(cart, db)


@app.delete("/api/cart/items/{item_id}", response_model=CartResponse)
def remove_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a single line item from the shopping cart."""
    cart = get_or_create_cart(current_user.id, db)
    db.query(Cart).filter(Cart.id == cart.id).with_for_update().first()
    item = db.query(CartItem).filter(CartItem.id == item_id, CartItem.cart_id == cart.id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    db.delete(item)
    db.commit()
    db.refresh(cart)
    return build_cart_response(cart, db)


@app.delete("/api/cart", response_model=CartResponse)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Empty the buyer's shopping cart."""
    cart = get_or_create_cart(current_user.id, db)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    db.commit()
    db.refresh(cart)
    return build_cart_response(cart, db)


@app.post("/api/cart/sync", response_model=CartResponse)
def sync_guest_cart(
    payload: CartSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Merge guest cart items into authenticated user's persistent cart without duplicates."""
    cart = get_or_create_cart(current_user.id, db)
    db.query(Cart).filter(Cart.id == cart.id).with_for_update().first()
    for g_item in payload.items:
        prod_id = g_item.productId or g_item.product_id
        if not prod_id:
            continue
        prod = _get_sellable_product(db, prod_id)
        if not prod:
            continue

        var = None
        var_id = g_item.variantId or g_item.variant_id
        if var_id:
            var = db.query(ProductVariant).filter(
                ProductVariant.id == var_id,
                ProductVariant.product_id == prod.id,
                ProductVariant.is_active == True,
            ).first()
            if not var:
                continue
        elif _has_product_variants(db, prod.id):
            var = _get_default_variant(db, prod.id)
            if not var:
                continue

        max_stock = var.stock_quantity if var else prod.stock_quantity
        if max_stock <= 0:
            continue

        target_variant_id = var.id if var else None
        existing_items = (
            db.query(CartItem)
            .filter(
                CartItem.cart_id == cart.id,
                CartItem.product_id == prod.id,
                CartItem.variant_id == target_variant_id,
            )
            .order_by(CartItem.id.asc())
            .all()
        )

        if existing_items:
            existing = existing_items[0]
            for extra in existing_items[1:]:
                db.delete(extra)
            existing.quantity = min(existing.quantity + g_item.quantity, max_stock)
        else:
            db.add(
                CartItem(
                    cart_id=cart.id,
                    product_id=prod.id,
                    variant_id=target_variant_id,
                    quantity=min(g_item.quantity, max_stock),
                )
            )

    db.commit()
    db.refresh(cart)
    return build_cart_response(cart, db)


# =============================================================================
# 9. Persistent Wishlist (/api/wishlist)
# =============================================================================

def get_or_create_wishlist(user_id: int, db: Session) -> Wishlist:
    wl = db.query(Wishlist).filter(Wishlist.user_id == user_id).first()
    if not wl:
        wl = Wishlist(user_id=user_id)
        db.add(wl)
        db.commit()
        db.refresh(wl)
    return wl


@app.get("/api/wishlist", response_model=WishlistResponse)
def get_user_wishlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve saved wishlist items for the authenticated user."""
    wl = get_or_create_wishlist(current_user.id, db)
    items: list[WishlistItemDetail] = []
    for wi in wl.items:
        p = wi.product
        if not p:
            continue
        cat_name = p.category.name if p.category else None
        items.append(
            WishlistItemDetail(
                id=wi.id,
                product_id=p.id,
                name=p.name,
                price=float(round(p.price, 2)),
                image_url=p.image_url,
                category_name=cat_name,
                is_in_stock=p.stock_quantity > 0 and bool(p.is_active),
                added_at=wi.created_at,
            )
        )
    return WishlistResponse(items=items, total=len(items))


@app.post("/api/wishlist")
def add_to_wishlist(
    payload: WishlistAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a product to the user's persistent wishlist."""
    prod = db.query(Product).filter(Product.id == payload.product_id).first()
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    wl = get_or_create_wishlist(current_user.id, db)
    existing = db.query(WishlistItem).filter(
        WishlistItem.wishlist_id == wl.id,
        WishlistItem.product_id == prod.id,
    ).first()

    if not existing:
        db.add(WishlistItem(wishlist_id=wl.id, product_id=prod.id))
        db.commit()

    return {"message": f"Saved {prod.name} to wishlist", "in_wishlist": True}


@app.delete("/api/wishlist/items/{product_id}")
def remove_from_wishlist(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a product from the user's persistent wishlist."""
    wl = get_or_create_wishlist(current_user.id, db)
    item = db.query(WishlistItem).filter(
        WishlistItem.wishlist_id == wl.id,
        WishlistItem.product_id == product_id,
    ).first()

    if item:
        db.delete(item)
        db.commit()

    return {"message": "Product removed from wishlist", "in_wishlist": False}


@app.post("/api/wishlist/move-to-cart", response_model=CartResponse)
def move_wishlist_to_cart(
    payload: WishlistAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Move an item from the wishlist into the shopping cart."""
    prod = _get_sellable_product(db, payload.product_id)
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or unavailable")
    var = None
    if _has_product_variants(db, prod.id):
        var = _get_default_variant(db, prod.id)
        if not var:
            raise HTTPException(status_code=409, detail="This product has no active variants available for purchase")

    wl = get_or_create_wishlist(current_user.id, db)
    w_item = db.query(WishlistItem).filter(
        WishlistItem.wishlist_id == wl.id,
        WishlistItem.product_id == prod.id,
    ).first()
    if w_item:
        db.delete(w_item)

    cart = get_or_create_cart(current_user.id, db)
    db.query(Cart).filter(Cart.id == cart.id).with_for_update().first()
    target_variant_id = var.id if var else None
    available_stock = var.stock_quantity if var else prod.stock_quantity

    existing_items = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == prod.id,
            CartItem.variant_id == target_variant_id,
        )
        .order_by(CartItem.id.asc())
        .all()
    )

    if existing_items:
        c_item = existing_items[0]
        for extra in existing_items[1:]:
            db.delete(extra)
        c_item.quantity = min(c_item.quantity + 1, available_stock)
    else:
        db.add(CartItem(cart_id=cart.id, product_id=prod.id, variant_id=target_variant_id, quantity=1))

    db.commit()
    db.refresh(cart)
    return build_cart_response(cart, db)


# =============================================================================
# 10. Multi-Seller Checkout & Order Processing (/api/checkout, /api/orders)
# =============================================================================

@app.post("/api/checkout/summary", response_model=CheckoutSummaryResponse)
def get_checkout_summary(
    payload: CheckoutSummaryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calculate authoritative checkout totals grouped by seller with inventory validation."""
    items_to_checkout: list[tuple[Product, ProductVariant | None, int]] = []

    if payload.direct_buy_item:
        # Direct Buy Now flow
        d_item = payload.direct_buy_item
        prod = _get_sellable_product(db, d_item.product_id)
        if not prod:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected product is unavailable")

        var = None
        if d_item.variant_id:
            var = db.query(ProductVariant).filter(
                ProductVariant.id == d_item.variant_id,
                ProductVariant.product_id == prod.id,
                ProductVariant.is_active == True,
            ).first()
            if not var:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected variant is unavailable")
        elif _has_product_variants(db, prod.id):
            var = _get_default_variant(db, prod.id)
            if not var:
                raise HTTPException(status_code=409, detail="Select an active variant before checkout")

        items_to_checkout.append((prod, var, d_item.quantity))
    else:
        # Cart checkout flow
        cart = get_or_create_cart(current_user.id, db)
        if not cart.items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your shopping cart is empty")

        for c_item in cart.items:
            prod = _get_sellable_product(db, c_item.product_id)
            if not prod:
                raise HTTPException(status_code=409, detail=f"Product #{c_item.product_id} is no longer available")
            var = None
            if c_item.variant_id:
                var = (
                    db.query(ProductVariant)
                    .filter(
                        ProductVariant.id == c_item.variant_id,
                        ProductVariant.product_id == prod.id,
                        ProductVariant.is_active.is_(True),
                    )
                    .first()
                )
                if not var:
                    raise HTTPException(status_code=409, detail=f"Variant for product #{prod.id} is no longer available")
            elif _has_product_variants(db, prod.id):
                var = _get_default_variant(db, prod.id)
                if not var:
                    raise HTTPException(status_code=409, detail=f"Select an active variant for product #{prod.id}")
                c_item.variant_id = var.id
            items_to_checkout.append((prod, var, c_item.quantity))

    if not items_to_checkout:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No valid products available for checkout")

    # Group by seller_id
    seller_map: dict[int, list[CheckoutLineItem]] = {}
    seller_shop_names: dict[int, str] = {}
    grand_subtotal = Decimal("0.00")
    total_items = 0
    cod_eligible_all = True

    for prod, var, qty in items_to_checkout:
        unit_price = Decimal(str(var.price)) if var else Decimal(str(prod.price))
        max_stock = var.stock_quantity if var else prod.stock_quantity
        is_available = (max_stock >= qty) and bool(prod.is_active)
        if not prod.is_cod_eligible:
            cod_eligible_all = False

        if prod.seller_id not in seller_shop_names:
            s_app = db.query(SellerApplication).filter(SellerApplication.user_id == prod.seller_id).first()
            seller_shop_names[prod.seller_id] = s_app.shop_name if s_app and s_app.shop_name else "Merchant Store"

        line_subtotal = unit_price * Decimal(str(qty))
        grand_subtotal += line_subtotal
        total_items += qty

        line_item = CheckoutLineItem(
            product_id=prod.id,
            product_name=prod.name,
            variant_id=var.id if var else None,
            variant_title=var.title if var else None,
            sku=var.sku if var else prod.sku,
            image_url=prod.image_url,
            unit_price=float(round(unit_price, 2)),
            quantity=qty,
            subtotal=float(round(line_subtotal, 2)),
            is_available=is_available,
            seller_id=prod.seller_id,
            store_name=seller_shop_names[prod.seller_id],
        )

        seller_map.setdefault(prod.seller_id, []).append(line_item)

    groups: list[CheckoutSellerGroup] = []
    for s_id, s_items in seller_map.items():
        g_subtotal = sum(i.subtotal for i in s_items)
        groups.append(
            CheckoutSellerGroup(
                seller_id=s_id,
                store_name=seller_shop_names[s_id],
                items=s_items,
                group_subtotal=float(round(Decimal(str(g_subtotal)), 2)),
                group_shipping=0.0,
            )
        )

    shipping_fee = Decimal("0.00")
    discount_amount = Decimal("0.00")
    final_total = grand_subtotal + shipping_fee - discount_amount

    return CheckoutSummaryResponse(
        groups=groups,
        item_count=total_items,
        subtotal=float(round(grand_subtotal, 2)),
        shipping_fee=float(round(shipping_fee, 2)),
        discount_amount=float(round(discount_amount, 2)),
        total=float(round(final_total, 2)),
        cod_eligible_all=cod_eligible_all,
    )


@app.post("/api/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_customer_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a multi-vendor customer order with atomic inventory deduction and seller separation."""
    # 1. Resolve Shipping Address
    formatted_address = ""
    phone = payload.shipping_phone or ""
    city = payload.shipping_city or ""
    state_str = payload.shipping_state or ""
    pincode = payload.shipping_pincode or ""
    customer_name = payload.customer_name or current_user.name

    if payload.address_id:
        addr = (
            db.query(UserAddress)
            .filter(UserAddress.id == payload.address_id, UserAddress.user_id == current_user.id)
            .first()
        )
        if addr:
            formatted_address = f"{addr.street_address}, {addr.apartment + ', ' if addr.apartment else ''}{addr.city}, {addr.state} - {addr.pincode}"
            phone = addr.phone
            city = addr.city
            state_str = addr.state
            pincode = addr.pincode
            customer_name = addr.full_name

    if not formatted_address:
        if payload.shipping_address:
            formatted_address = payload.shipping_address.strip()
        else:
            def_addr = (
                db.query(UserAddress)
                .filter(UserAddress.user_id == current_user.id)
                .order_by(UserAddress.is_default.desc(), UserAddress.id.desc())
                .first()
            )
            if def_addr:
                formatted_address = f"{def_addr.street_address}, {def_addr.apartment + ', ' if def_addr.apartment else ''}{def_addr.city}, {def_addr.state} - {def_addr.pincode}"
                phone = def_addr.phone
                city = def_addr.city
                state_str = def_addr.state
                pincode = def_addr.pincode
                customer_name = def_addr.full_name
            else:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please select or provide a valid shipping address.")

    # 2. Collect Checkout Items
    items_to_process: list[tuple[int, int | None, int]] = []
    from_cart = False

    if payload.direct_buy_item:
        items_to_process.append(
            (payload.direct_buy_item.product_id, payload.direct_buy_item.variant_id, payload.direct_buy_item.quantity)
        )
    else:
        cart = get_or_create_cart(current_user.id, db)
        if not cart.items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your shopping cart is empty")
        for ci in cart.items:
            items_to_process.append((ci.product_id, ci.variant_id, ci.quantity))
        from_cart = True

    items_to_process.sort(key=lambda item: (item[0], item[1] or 0))

    # 3. Lock eligible products and variants & Validate Inventory.
    order_line_items_data = []
    grand_subtotal = Decimal("0.00")

    for pid, vid, qty in items_to_process:
        prod = _get_sellable_product(db, pid, for_update=True)
        if not prod:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Product #{pid} is unavailable for purchase")

        var = None
        if vid:
            var = (
                db.query(ProductVariant)
                .filter(ProductVariant.id == vid, ProductVariant.product_id == prod.id, ProductVariant.is_active == True)
                .with_for_update()
                .first()
            )
            if not var:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Variant #{vid} is unavailable")
        elif _has_product_variants(db, prod.id, active_only=False):
            var = _get_default_variant(db, prod.id)
            if not var:
                raise HTTPException(status_code=409, detail=f"Select an active variant for product #{prod.id}")

        available_stock = var.stock_quantity if var else prod.stock_quantity
        if available_stock < qty:
            item_name = f"{prod.name} ({var.title})" if var else prod.name
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient inventory for {item_name}. Only {available_stock} item(s) available.",
            )

        unit_price = Decimal(str(var.price)) if var else Decimal(str(prod.price))
        line_subtotal = unit_price * Decimal(str(qty))
        grand_subtotal += line_subtotal

        order_line_items_data.append({
            "product": prod,
            "variant": var,
            "quantity": qty,
            "unit_price": unit_price,
            "subtotal": line_subtotal,
        })

    payment_method = (payload.payment_method or "COD").upper()
    if payment_method == "COD" and any(not item["product"].is_cod_eligible for item in order_line_items_data):
        raise HTTPException(status_code=400, detail="Cash on Delivery is unavailable for one or more products in this order")
    if payment_method not in ("COD", "PREPAID_PENDING"):
        raise HTTPException(status_code=422, detail="Unsupported payment method")

    # 4. Generate Unique Order Number
    now = datetime.now(timezone.utc)
    order_num = f"MH-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

    shipping_fee = Decimal("0.00")
    discount_amount = Decimal("0.00")
    total_amount = grand_subtotal + shipping_fee - discount_amount

    # 5. Create Parent Order
    new_order = Order(
        order_number=order_num,
        buyer_id=current_user.id,
        customer_name=customer_name,
        customer_email=current_user.email,
        shipping_address=formatted_address,
        shipping_city=city,
        shipping_state=state_str,
        shipping_pincode=pincode,
        shipping_phone=phone,
        subtotal=grand_subtotal,
        shipping_fee=shipping_fee,
        discount_amount=discount_amount,
        total_amount=total_amount,
        payment_method=payment_method,
        payment_status="PENDING",
        status="PENDING" if payment_method == "PREPAID_PENDING" else "CONFIRMED",
    )
    db.add(new_order)
    db.flush()

    # 6. Create OrderItems & Deduct Inventory & Record Audit Adjustment
    created_items: list[OrderItem] = []
    changed_product_ids: set[int] = set()
    for item_data in order_line_items_data:
        p: Product = item_data["product"]
        v: ProductVariant | None = item_data["variant"]
        qty = item_data["quantity"]
        u_price = item_data["unit_price"]
        l_subtotal = item_data["subtotal"]

        if v:
            prev_var_stock = v.stock_quantity
            v.stock_quantity -= qty
            previous_stock = prev_var_stock
            new_stock = v.stock_quantity
            _sync_parent_stock_from_variants(db, p)
        else:
            previous_stock = p.stock_quantity
            p.stock_quantity -= qty
            new_stock = p.stock_quantity

        new_order_item = OrderItem(
            order_id=new_order.id,
            product_id=p.id,
            variant_id=v.id if v else None,
            seller_id=p.seller_id,
            quantity=qty,
            price_at_purchase=u_price,
            subtotal=l_subtotal,
            product_name_snapshot=p.name,
            variant_title_snapshot=v.title if v else None,
            sku_snapshot=v.sku if v else p.sku,
            fulfillment_status="PROCESSING",
        )
        db.add(new_order_item)
        created_items.append(new_order_item)

        # Audit Adjustment
        db.add(
            InventoryAdjustment(
                product_id=p.id,
                variant_id=v.id if v else None,
                seller_id=p.seller_id,
                change_quantity=-qty,
                previous_stock=previous_stock,
                new_stock=new_stock,
                reason="ORDER_PURCHASE",
                notes=f"Order #{order_num}",
            )
        )
        changed_product_ids.add(p.id)

    # 7. Clear Cart if checked out from cart
    if from_cart:
        cart = get_or_create_cart(current_user.id, db)
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()

    for product_id in sorted(changed_product_ids):
        search_sync.enqueue_product_sync(db, product_id)
    db.commit()
    db.refresh(new_order)

    # 8. Build OrderResponse with seller groups
    return format_order_response(new_order, db)


def format_order_response(order: Order, db: Session) -> OrderResponse:
    public_items: list[OrderItemPublic] = []
    seller_groups_map: dict[int, list[OrderItemPublic]] = {}
    seller_names: dict[int, str] = {}

    order_item_ids = [item.id for item in order.items]

    return_requests_by_item: dict[int, ReturnRequest] = {}

    if order_item_ids:
        return_requests = (
            db.query(ReturnRequest)
            .filter(
                ReturnRequest.order_item_id.in_(order_item_ids),
                ReturnRequest.buyer_id == order.buyer_id
            )
            .order_by(ReturnRequest.id.desc())
            .all()
        )

        for return_request in return_requests:
            return_requests_by_item.setdefault(
                return_request.order_item_id,
                return_request
            )

    for oi in order.items:
        prod = oi.product
        var = oi.variant
        seller_id = oi.seller_id

        if seller_id not in seller_names:
            s_app = db.query(SellerApplication).filter(SellerApplication.user_id == seller_id).first()
            seller_names[seller_id] = s_app.shop_name if s_app and s_app.shop_name else "Merchant Partner"

        return_request = return_requests_by_item.get(oi.id)

        p_item = OrderItemPublic(
            id=oi.id,
            order_id=order.id,
            product_id=oi.product_id,
            product_name=oi.product_name_snapshot or (prod.name if prod else "Marketplace Item"),
            variant_id=oi.variant_id,
            variant_title=oi.variant_title_snapshot or (var.title if var else None),
            sku=oi.sku_snapshot or (var.sku if var else (prod.sku if prod else None)),
            image_url=prod.image_url if prod else None,
            seller_id=seller_id,
            store_name=seller_names[seller_id],
            quantity=oi.quantity,
            price_at_purchase=float(round(oi.price_at_purchase, 2)),
            subtotal=float(round(oi.subtotal or (oi.price_at_purchase * oi.quantity), 2)),
            fulfillment_status=oi.fulfillment_status,
            carrier_name=oi.carrier_name,
            tracking_number=oi.tracking_number,
            shipped_at=oi.shipped_at,
            delivered_at=oi.delivered_at,
            return_request_id=return_request.id if return_request else None,
            return_status=return_request.status if return_request else None,
            return_request_type=return_request.request_type if return_request else None,
            return_pickup_status=(
                return_request.pickup.status
                if return_request and return_request.pickup
                else None
            ),
            return_reason=return_request.reason if return_request else None,
            return_seller_notes=return_request.seller_notes if return_request else None,
            return_requested_at=return_request.created_at if return_request else None,
        )
        public_items.append(p_item)
        seller_groups_map.setdefault(seller_id, []).append(p_item)

    seller_groups: list[OrderSellerFulfillmentGroup] = []
    for s_id, s_items in seller_groups_map.items():
        statuses = {item.fulfillment_status for item in s_items}
        group_status = (
            "DELIVERED" if statuses == {"DELIVERED"}
            else "CANCELLED" if statuses == {"CANCELLED"}
            else "SHIPPED" if "SHIPPED" in statuses
            else "READY_TO_SHIP" if "READY_TO_SHIP" in statuses
            else "PROCESSING"
        )
        g_subtotal = sum(i.subtotal for i in s_items)
        seller_groups.append(
            OrderSellerFulfillmentGroup(
                seller_id=s_id,
                store_name=seller_names[s_id],
                fulfillment_status=group_status,
                items=s_items,
                group_subtotal=float(round(Decimal(str(g_subtotal)), 2)),
            )
        )

    # Derive effective overall status based on fulfillment of items
    effective_status = order.status
    if order.status not in ("DELIVERED", "CANCELLED") and public_items:
        item_statuses = {item.fulfillment_status for item in public_items if item.fulfillment_status}
        if item_statuses == {"DELIVERED"}:
            effective_status = "DELIVERED"
        elif item_statuses == {"CANCELLED"}:
            effective_status = "CANCELLED"
        elif "SHIPPED" in item_statuses:
            effective_status = "SHIPPED"
        elif "PROCESSING" in item_statuses or "READY_TO_SHIP" in item_statuses:
            effective_status = "PROCESSING"

    return OrderResponse(
        id=order.id,
        order_number=order.order_number or f"MH-ORD-{order.id}",
        buyer_id=order.buyer_id,
        customer_name=order.customer_name,
        customer_email=order.customer_email,
        shipping_address=order.shipping_address,
        shipping_phone=order.shipping_phone,
        shipping_city=order.shipping_city,
        shipping_state=order.shipping_state,
        shipping_pincode=order.shipping_pincode,
        subtotal=float(round(order.subtotal or order.total_amount, 2)),
        shipping_fee=float(round(order.shipping_fee, 2)),
        discount_amount=float(round(order.discount_amount, 2)),
        total_amount=float(round(order.total_amount, 2)),
        payment_status=order.payment_status,
        payment_method=order.payment_method,
        status=effective_status,
        created_at=order.created_at,
        items=public_items,
        seller_groups=seller_groups,
    )


@app.get("/api/orders", response_model=OrderListResponse)
def list_buyer_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve all order history for the authenticated buyer."""
    orders = (
        db.query(Order)
        .filter(Order.buyer_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    formatted = [format_order_response(o, db) for o in orders]
    return OrderListResponse(orders=formatted, total=len(formatted))


@app.get("/api/orders/{order_id:int}", response_model=OrderResponse)
def get_order_detail(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve detailed order information (Author or Admin only)."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.buyer_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    return format_order_response(order, db)


@app.post("/api/orders/{order_id:int}/cancel", response_model=OrderResponse)
def cancel_buyer_order(
    order_id: int,
    payload: OrderCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel an order before shipment and restock available inventory."""
    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.buyer_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order.id)
        .order_by(OrderItem.id.asc())
        .with_for_update()
        .all()
    )
    if order.status == "CANCELLED" or (items and all(item.fulfillment_status == "CANCELLED" for item in items)):
        return format_order_response(order, db)

    if order.status in ("SHIPPED", "DELIVERED") or any(
        item.fulfillment_status in ("SHIPPED", "DELIVERED") for item in items
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order cannot be cancelled in status {order.status}",
        )

    changed_product_ids: set[int] = set()
    for item in sorted(items, key=lambda row: (row.product_id, row.variant_id or 0, row.id)):
        if item.fulfillment_status == "CANCELLED":
            continue
        item.cancellation_reason = payload.reason.strip()
        changed_product_ids.add(
            _restore_order_item_inventory(db, item, order, "ORDER_CANCELLED")
        )
        item.fulfillment_status = "CANCELLED"

    order.status = "CANCELLED"
    for product_id in sorted(changed_product_ids):
        search_sync.enqueue_product_sync(db, product_id)
    db.commit()
    db.refresh(order)
    return format_order_response(order, db)


@app.post("/api/orders/items/{order_item_id}/return")
def submit_order_item_return(
    order_item_id: int,
    payload: ReturnRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a return, same-product exchange, or replacement request."""
    if current_user.role != "BUYER":
        raise HTTPException(status_code=403, detail="Only buyers can create return requests")

    item = (
        db.query(OrderItem)
        .filter(OrderItem.id == order_item_id)
        .with_for_update()
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order item not found")

    order = db.query(Order).filter(Order.id == item.order_id).first()
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    if item.fulfillment_status != "DELIVERED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only delivered items can be returned")

    product = db.query(Product).filter(Product.id == item.product_id).first()
    if not product:
        raise HTTPException(status_code=409, detail="Purchased product no longer exists")
    if payload.request_type in ("RETURN", "EXCHANGE") and not product.is_returnable:
        raise HTTPException(status_code=400, detail="This product is not eligible for return or exchange")
    if not item.delivered_at:
        raise HTTPException(status_code=400, detail="Delivery date is unavailable; contact support to verify eligibility")
    delivered_at = item.delivered_at
    if delivered_at.tzinfo is None:
        delivered_at = delivered_at.replace(tzinfo=timezone.utc)
    if product.return_window_days <= 0 or datetime.now(timezone.utc) > delivered_at + timedelta(days=product.return_window_days):
        raise HTTPException(status_code=400, detail="The return window for this item has expired")

    if payload.request_type == "EXCHANGE":
        if not payload.requested_variant_id:
            raise HTTPException(status_code=422, detail="Choose a variant for an exchange")
        requested_variant = (
            db.query(ProductVariant)
            .filter(
                ProductVariant.id == payload.requested_variant_id,
                ProductVariant.product_id == item.product_id,
                ProductVariant.is_active.is_(True),
            )
            .first()
        )
        if not requested_variant:
            raise HTTPException(status_code=422, detail="Exchange variant must be an available variant of the same product")
        if requested_variant.id == item.variant_id:
            raise HTTPException(status_code=422, detail="Choose a different variant for an exchange")
        price_difference = (
            Decimal(str(requested_variant.price)) - Decimal(str(item.price_at_purchase))
        ) * payload.quantity
        price_difference_status = (
            "PAYMENT_REQUIRED" if price_difference > 0
            else "REFUND_ELIGIBLE" if price_difference < 0
            else "NONE"
        )
    else:
        if payload.requested_variant_id is not None:
            raise HTTPException(status_code=422, detail="A replacement variant is only valid for an exchange")
        requested_variant = None
        price_difference = None
        price_difference_status = None

    evidence_prefix = "/api/orders/returns/evidence/"
    if any(
        not url.startswith(evidence_prefix)
        or not re.fullmatch(r"return_[0-9a-f]{32}_\d+\.(?:jpg|jpeg|png|webp|gif)", url[len(evidence_prefix):])
        for url in payload.evidence_urls
    ):
        raise HTTPException(status_code=422, detail="Evidence must be uploaded through the authenticated evidence upload endpoint")

    existing_active = (
        db.query(ReturnRequest)
        .filter(
            ReturnRequest.order_item_id == item.id,
            ReturnRequest.status.in_(ACTIVE_RETURN_STATUSES),
        )
        .first()
    )
    if existing_active:
        raise HTTPException(status_code=409, detail="An active return workflow already exists for this order item")
    reserved_quantity = (
        db.query(func.coalesce(func.sum(ReturnRequest.quantity), 0))
        .filter(
            ReturnRequest.order_item_id == item.id,
            ReturnRequest.status.notin_(("REJECTED", "CANCELLED")),
        )
        .scalar()
    )
    if payload.quantity + int(reserved_quantity or 0) > item.quantity:
        raise HTTPException(
            status_code=422,
            detail=f"Requested quantity exceeds the {item.quantity - int(reserved_quantity or 0)} unit(s) still eligible",
        )
    if payload.request_type == "REPLACEMENT" and not payload.reason.strip():
        raise HTTPException(status_code=422, detail="A replacement reason is required")

    return_req = ReturnRequest(
        order_item_id=item.id,
        seller_id=item.seller_id,
        buyer_id=current_user.id,
        quantity=payload.quantity,
        reason=payload.reason.strip(),
        request_type=payload.request_type,
        requested_variant_id=requested_variant.id if requested_variant else None,
        price_difference_amount=price_difference,
        price_difference_status=price_difference_status,
        evidence_urls=json.dumps(payload.evidence_urls),
        status="PENDING",
    )
    try:
        db.add(return_req)
        db.flush()
        _record_return_event(
            db,
            return_req,
            "REQUESTED",
            f"Buyer submitted a {payload.request_type.lower()} request.",
            current_user.id,
        )
        db.commit()
        db.refresh(return_req)
    except Exception:
        db.rollback()
        raise

    return {
        "message": f"{payload.request_type.title()} request submitted successfully",
        "request_id": return_req.id,
        "status": return_req.status,
        "price_difference_amount": float(price_difference) if price_difference is not None else None,
        "price_difference_status": price_difference_status,
    }


@app.get("/api/orders/items/{order_item_id}/return-options", response_model=list[ReturnVariantOption])
def get_order_item_exchange_options(
    order_item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(OrderItem).filter(OrderItem.id == order_item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    order = db.query(Order).filter(Order.id == item.order_id).first()
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    variant_query = (
        db.query(ProductVariant)
        .filter(
            ProductVariant.product_id == item.product_id,
            ProductVariant.is_active.is_(True),
            ProductVariant.stock_quantity > 0,
        )
    )
    if item.variant_id:
        variant_query = variant_query.filter(ProductVariant.id != item.variant_id)
    variants = variant_query.order_by(ProductVariant.id.asc()).all()
    return [
        {
            "id": variant.id,
            "title": variant.title,
            "sku": variant.sku,
            "price": variant.price,
            "stock_quantity": variant.stock_quantity,
            "attributes": variant.attributes or {},
        }
        for variant in variants
    ]


@app.post("/api/orders/returns/evidence", response_model=ImageUploadResponse)
async def upload_return_evidence(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "BUYER":
        raise HTTPException(status_code=403, detail="Only buyers can upload return evidence")
    contents = await file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    if not contents or len(contents) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Evidence image must be between 1 byte and 5 MB")
    ext = detect_image_type(contents)
    if not ext:
        raise HTTPException(status_code=400, detail="Invalid image format. Use JPEG, PNG, WebP, or GIF.")
    safe_filename = f"return_{uuid.uuid4().hex}_{int(time.time())}.{ext}"
    dest_path = os.path.abspath(os.path.join(RETURN_UPLOAD_DIR, safe_filename))
    if not dest_path.startswith(os.path.abspath(RETURN_UPLOAD_DIR) + os.sep):
        raise HTTPException(status_code=400, detail="Illegal destination path")
    try:
        with open(dest_path, "wb") as file_handle:
            file_handle.write(contents)
    except OSError:
        logger.exception("Could not save uploaded return evidence")
        raise HTTPException(status_code=500, detail="Could not save evidence image")
    return ImageUploadResponse(
        image_url=f"/api/orders/returns/evidence/{safe_filename}",
        filename=safe_filename,
        message="Evidence uploaded successfully",
    )


@app.get("/api/orders/returns/evidence/{filename}")
def get_return_evidence(
    filename: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not re.fullmatch(r"return_[0-9a-f]{32}_\d+\.(?:jpg|jpeg|png|webp|gif)", filename):
        raise HTTPException(status_code=404, detail="Evidence file not found")

    evidence_urls_query = db.query(ReturnRequest.evidence_urls)
    if current_user.role == "BUYER":
        evidence_urls_query = evidence_urls_query.filter(ReturnRequest.buyer_id == current_user.id)
    elif current_user.role == "SELLER":
        approved_application = (
            db.query(SellerApplication.id)
            .filter(
                SellerApplication.user_id == current_user.id,
                SellerApplication.status == "APPROVED",
            )
            .exists()
        )
        if not db.query(User.id).filter(User.id == current_user.id, User.role == "SELLER", approved_application).first():
            raise HTTPException(status_code=403, detail="Approved seller access required")
        evidence_urls_query = evidence_urls_query.filter(ReturnRequest.seller_id == current_user.id)
    elif current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Return evidence access denied")

    expected_urls = {
        f"/api/orders/returns/evidence/{filename}",
        f"/uploads/returns/{filename}",
    }
    is_authorized = False
    for (serialized_urls,) in evidence_urls_query.all():
        try:
            urls = json.loads(serialized_urls or "[]")
        except (TypeError, ValueError):
            continue
        if isinstance(urls, list) and any(url in expected_urls for url in urls):
            is_authorized = True
            break
    if not is_authorized:
        raise HTTPException(status_code=404, detail="Evidence file not found")

    private_path = os.path.join(RETURN_UPLOAD_DIR, filename)
    legacy_path = os.path.join(LEGACY_RETURN_UPLOAD_DIR, filename)
    file_path = private_path if os.path.isfile(private_path) else legacy_path
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Evidence file not found")
    return FileResponse(file_path)


@app.get("/api/orders/returns")
def list_buyer_return_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    requests = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.buyer_id == current_user.id)
        .order_by(ReturnRequest.created_at.desc(), ReturnRequest.id.desc())
        .all()
    )
    results = []
    for ret in requests:
        payload = _serialize_return(db, ret)
        payload["tracking_events"] = [
            {
                "status": event.status,
                "description": event.description,
                "location": event.location,
                "created_at": event.created_at,
            }
            for event in ret.tracking_events
        ]
        payload["refunds"] = [
            {
                "id": refund.id,
                "amount": refund.amount,
                "status": refund.status,
                "notes": refund.notes,
            }
            for refund in db.query(RefundRequest)
            .filter(RefundRequest.return_request_id == ret.id, RefundRequest.buyer_id == current_user.id)
            .all()
        ]
        results.append(payload)
    return {"total": len(results), "requests": results}


@app.get("/api/orders/returns/{return_id}")
def get_buyer_return_request(
    return_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ret = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.id == return_id, ReturnRequest.buyer_id == current_user.id)
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    payload = _serialize_return(db, ret)
    payload["pickup"] = {
        "status": ret.pickup.status,
        "pickup_mode": ret.pickup.pickup_mode,
        "pickup_name": ret.pickup.pickup_name,
        "pickup_phone": ret.pickup.pickup_phone,
        "pickup_address": ret.pickup.pickup_address,
        "pickup_city": ret.pickup.pickup_city,
        "pickup_state": ret.pickup.pickup_state,
        "pickup_pincode": ret.pickup.pickup_pincode,
        "scheduled_at": ret.pickup.scheduled_at,
        "courier_name": ret.pickup.courier_name,
        "tracking_number": ret.pickup.tracking_number,
        "tracking_url": ret.pickup.tracking_url,
    } if ret.pickup else None
    payload["tracking_events"] = [
        {
            "status": event.status,
            "description": event.description,
            "location": event.location,
            "created_at": event.created_at,
        }
        for event in ret.tracking_events
    ]
    payload["refunds"] = [
        {
            "id": refund.id,
            "amount": refund.amount,
            "status": refund.status,
            "notes": refund.notes,
            "created_at": refund.created_at,
        }
        for refund in db.query(RefundRequest)
        .filter(RefundRequest.return_request_id == ret.id, RefundRequest.buyer_id == current_user.id)
        .all()
    ]
    return payload


# =============================================================================
# 11. Public Storefront & Seller Store Profile (/api/stores, /api/seller/store)
# =============================================================================

@app.get("/api/stores/{seller_id_or_slug}", response_model=PublicStoreProfileResponse)
def get_public_store_profile(
    seller_id_or_slug: str,
    db: Session = Depends(get_db),
):
    """Retrieve public boutique store profile, statistics, and product catalog by seller ID or shop slug."""
    seller_user = None
    app_rec = None

    if seller_id_or_slug.isdigit():
        s_id = int(seller_id_or_slug)
        seller_user = (
            db.query(User)
            .filter(User.id == s_id, User.role.in_(("SELLER", "ADMIN")))
            .first()
        )
        if seller_user:
            app_rec = (
                db.query(SellerApplication)
                .filter(
                    SellerApplication.user_id == s_id,
                    SellerApplication.status == "APPROVED",
                )
                .order_by(SellerApplication.id.desc())
                .first()
            )
    else:
        # Match by slug or shop name
        raw_slug = seller_id_or_slug.strip().lower()
        clean_name = raw_slug.replace("-", " ")
        app_rec = (
            db.query(SellerApplication)
            .filter(
                func.lower(SellerApplication.shop_name) == clean_name,
                SellerApplication.status == "APPROVED",
            )
            .order_by(SellerApplication.id.desc())
            .first()
        )
        if not app_rec:
            # Check all approved applications for slugified match
            all_apps = db.query(SellerApplication).filter(SellerApplication.status == "APPROVED").all()
            for a in all_apps:
                if a.shop_name:
                    slug_candidate = re.sub(r'[^a-zA-Z0-9]+', '-', a.shop_name.lower()).strip('-')
                    if slug_candidate == raw_slug:
                        app_rec = a
                        break
        if app_rec:
            seller_user = (
                db.query(User)
                .filter(User.id == app_rec.user_id, User.role.in_(("SELLER", "ADMIN")))
                .first()
            )

    if not seller_user or not app_rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Store not found or is currently not an approved merchant",
        )

    seller_id = seller_user.id
    shop_name = app_rec.shop_name if app_rec.shop_name else seller_user.name
    store_slug = re.sub(r'[^a-zA-Z0-9]+', '-', shop_name.lower()).strip('-') if shop_name else str(seller_id)

    # Public products strictly scoped to this seller
    prods = (
        db.query(Product)
        .filter(
            Product.seller_id == seller_id,
            Product.is_active.is_(True),
            Product.moderation_status == "APPROVED",
            Product.price > 0,
            Product.name.isnot(None),
            func.length(func.trim(Product.name)) > 0,
        )
        .order_by(Product.created_at.desc())
        .all()
    )

    # Categories list
    cats_set = {p.category.name for p in prods if p.category}

    # Genuine seller rating calculation
    reviews = (
        db.query(ProductReview)
        .join(Product, ProductReview.product_id == Product.id)
        .filter(Product.seller_id == seller_id)
        .all()
    )
    total_revs = len(reviews)
    avg_rating = round(sum(r.rating for r in reviews) / total_revs, 1) if total_revs > 0 else None
    has_sufficient = total_revs >= 3

    product_items = [
        PublicProductItem(
            id=p.id,
            name=p.name,
            description=p.description,
            price=float(round(p.price, 2)),
            stock_quantity=p.stock_quantity,
            sku=p.sku,
            image_url=p.image_url,
            category_id=p.category_id,
            category_name=p.category.name if p.category else None,
            category=p.category.name if p.category else None,
            seller_id=p.seller_id,
            store_name=shop_name,
            store_slug=store_slug,
            is_active=p.is_active,
            is_in_stock=p.stock_quantity > 0,
            availability_status="OUT_OF_STOCK" if p.stock_quantity <= 0 else ("LOW_STOCK" if p.stock_quantity <= 5 else "IN_STOCK"),
            created_at=p.created_at.isoformat() if p.created_at else None,
            specifications=p.specifications or {},
            is_cod_eligible=p.is_cod_eligible,
            is_returnable=p.is_returnable,
            return_window_days=p.return_window_days,
            warranty_duration=p.warranty_duration,
            warranty_details=p.warranty_details,
        )
        for p in prods
    ]

    return PublicStoreProfileResponse(
        seller_id=seller_id,
        shop_name=shop_name,
        slug=store_slug,
        business_type=app_rec.business_type if app_rec else None,
        business_description=app_rec.business_description if app_rec else None,
        city=app_rec.city if app_rec else None,
        state=app_rec.state if app_rec else None,
        logo_url=app_rec.logo_url if app_rec else None,
        banner_url=app_rec.banner_url if app_rec else None,
        is_verified=(app_rec is not None and app_rec.status == "APPROVED"),
        member_since=seller_user.created_at.strftime("%B %Y") if seller_user.created_at else "2026",
        product_count=len(product_items),
        rating=avg_rating,
        average_rating=avg_rating,
        total_reviews=total_revs,
        has_sufficient_ratings=has_sufficient,
        categories=sorted(list(cats_set)),
        products=product_items,
    )


@app.patch("/api/seller/store")
def update_seller_store(
    payload: dict,
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Update seller store branding (shop_name, logo_url, banner_url, business_description)."""
    app_rec = seller.application
    if not app_rec or app_rec.status != "APPROVED":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seller profile not found")

    if "shop_name" in payload and payload["shop_name"]:
        app_rec.shop_name = str(payload["shop_name"]).strip()
    if "logo_url" in payload:
        app_rec.logo_url = payload["logo_url"]
    if "banner_url" in payload:
        app_rec.banner_url = payload["banner_url"]
    if "business_description" in payload:
        app_rec.business_description = payload["business_description"]
    elif "description" in payload:
        app_rec.business_description = payload["description"]
    if "business_type" in payload:
        app_rec.business_type = payload["business_type"]
    if "city" in payload:
        app_rec.city = payload["city"]
    if "state" in payload:
        app_rec.state = payload["state"]

    db.commit()
    db.refresh(app_rec)
    return {
        "message": "Store profile updated successfully",
        "shop_name": app_rec.shop_name,
        "logo_url": app_rec.logo_url,
        "banner_url": app_rec.banner_url,
        "business_description": app_rec.business_description,
        "business_type": app_rec.business_type,
        "city": app_rec.city,
        "state": app_rec.state,
    }


# =============================================================================
# 12. Seller Analytics (/api/seller/analytics)
# =============================================================================

@app.get("/api/seller/analytics")
def get_seller_analytics(
    period: str = Query("30d", description="Time period: today, 7d, 30d, 90d, year, all, custom"),
    start_date: str | None = Query(None, description="Start date YYYY-MM-DD"),
    end_date: str | None = Query(None, description="End date YYYY-MM-DD"),
    seller: SellerContext = Depends(get_current_approved_seller),
    db: Session = Depends(get_db),
):
    """Calculate live database analytics, sales trends, orders trends, and product performance for the authenticated merchant."""
    s_id = seller.seller_id
    today = date.today()

    if end_date:
        try:
            end_d = date.fromisoformat(end_date.strip())
        except Exception:
            end_d = today
    else:
        end_d = today

    period_lower = (period or "30d").lower()
    if period_lower == "today":
        start_d = end_d
    elif period_lower == "7d":
        start_d = end_d - timedelta(days=6)
    elif period_lower == "30d":
        start_d = end_d - timedelta(days=29)
    elif period_lower == "90d":
        start_d = end_d - timedelta(days=89)
    elif period_lower == "year":
        start_d = date(end_d.year, 1, 1)
    elif period_lower == "all":
        earliest = (
            db.query(func.min(Order.created_at))
            .join(OrderItem, OrderItem.order_id == Order.id)
            .filter(OrderItem.seller_id == s_id)
            .scalar()
        )
        if earliest:
            start_d = earliest.date() if hasattr(earliest, "date") else earliest
        else:
            start_d = end_d - timedelta(days=29)
    elif period_lower == "custom" and start_date:
        try:
            start_d = date.fromisoformat(start_date.strip())
        except Exception:
            start_d = end_d - timedelta(days=29)
    else:
        start_d = end_d - timedelta(days=29)

    if start_d > end_d:
        start_d, end_d = end_d, start_d

    start_str = start_d.isoformat()
    end_str = end_d.isoformat()

    # Query all order items for this seller within the time period
    order_day_col = cast(Order.created_at, Date)
    items_in_period = (
        db.query(OrderItem, Order)
        .join(Order, OrderItem.order_id == Order.id)
        .filter(
            OrderItem.seller_id == s_id,
            order_day_col >= start_d,
            order_day_col <= end_d,
        )
        .all()
    )

    # Financials
    valid_items = [
        it for it, ord in items_in_period
        if (it.fulfillment_status or "").upper() != "CANCELLED" and (ord.status or "").upper() != "CANCELLED"
    ]
    gross_sales = float(round(sum(
        Decimal(str(it.subtotal if it.subtotal is not None else (it.quantity * it.price_at_purchase)))
        for it in valid_items
    ), 2))

    paid_items = [
        it for it, ord in items_in_period
        if (it.fulfillment_status or "").upper() != "CANCELLED" and (ord.status or "").upper() != "CANCELLED" and ord.payment_status == "PAID"
    ]
    paid_revenue = float(round(sum(
        Decimal(str(it.subtotal if it.subtotal is not None else (it.quantity * it.price_at_purchase)))
        for it in paid_items
    ), 2))

    order_ids = {ord.id for it, ord in items_in_period}
    total_orders = len(order_ids)
    aov = float(round(gross_sales / total_orders, 2)) if total_orders > 0 else 0.0

    # Fulfillment Breakdown
    status_counts = {"pending": 0, "processing": 0, "ready_to_ship": 0, "shipped": 0, "delivered": 0, "cancelled": 0}
    for it, ord in items_in_period:
        st = (it.fulfillment_status or "PENDING").lower()
        if st in status_counts:
            status_counts[st] += 1

    # Returns & Refunds in period
    ret_day_col = cast(ReturnRequest.created_at, Date)
    returns_query = db.query(ReturnRequest).filter(
        ReturnRequest.seller_id == s_id,
        ret_day_col >= start_d,
        ret_day_col <= end_d,
    )
    total_returns = returns_query.count()
    pending_returns = returns_query.filter(ReturnRequest.status == "PENDING").count()

    ref_day_col = cast(RefundRequest.created_at, Date)
    refunds_query = db.query(RefundRequest).filter(
        RefundRequest.seller_id == s_id,
        ref_day_col >= start_d,
        ref_day_col <= end_d,
    )
    total_refunds = refunds_query.count()
    pending_refunds = refunds_query.filter(RefundRequest.status == "REQUESTED").count()
    refunds_amount = float(round(
        refunds_query.filter(RefundRequest.status.in_(["APPROVED", "PROCESSED"]))
        .with_entities(func.coalesce(func.sum(RefundRequest.amount), Decimal("0.00")))
        .scalar() or Decimal("0.00"),
        2
    ))
    seller_earnings = float(round(max(0.0, paid_revenue - refunds_amount), 2))

    # Product Metrics (current storefront inventory)
    total_products = db.query(Product).filter(Product.seller_id == s_id).count()
    active_products = db.query(Product).filter(Product.seller_id == s_id, Product.is_active == True).count()
    inactive_products = max(0, total_products - active_products)
    total_inventory = int(db.query(func.coalesce(func.sum(Product.stock_quantity), 0)).filter(Product.seller_id == s_id).scalar() or 0)
    low_stock_products = db.query(Product).filter(Product.seller_id == s_id, Product.stock_quantity <= 5, Product.stock_quantity > 0).count()
    out_of_stock_products = db.query(Product).filter(Product.seller_id == s_id, Product.stock_quantity == 0).count()

    # Daily trend buckets for Sales and Orders
    num_days = (end_d - start_d).days + 1
    trend_buckets = {}
    day_orders = {}

    if num_days <= 90:
        for i in range(num_days):
            dt = start_d + timedelta(days=i)
            dt_str = dt.isoformat()
            trend_buckets[dt_str] = {
                "date": dt_str,
                "sales": 0.0,
                "paid_sales": 0.0,
                "orders": 0,
                "units": 0,
                "delivered": 0,
                "in_progress": 0,
                "cancelled": 0,
            }
            day_orders[dt_str] = set()
    else:
        for i in range(min(num_days, 365)):
            dt = start_d + timedelta(days=i)
            dt_str = dt.isoformat()
            trend_buckets[dt_str] = {
                "date": dt_str,
                "sales": 0.0,
                "paid_sales": 0.0,
                "orders": 0,
                "units": 0,
                "delivered": 0,
                "in_progress": 0,
                "cancelled": 0,
            }
            day_orders[dt_str] = set()

    for it, ord in items_in_period:
        if ord.created_at:
            d_val = ord.created_at.date() if hasattr(ord.created_at, "date") else ord.created_at
            d_str = d_val.isoformat()
            if d_str in trend_buckets:
                day_orders[d_str].add(ord.id)
                sub = float(it.subtotal if it.subtotal is not None else (it.quantity * it.price_at_purchase))
                st_upper = (it.fulfillment_status or "").upper()
                ord_st = (ord.status or "").upper()
                if st_upper != "CANCELLED" and ord_st != "CANCELLED":
                    trend_buckets[d_str]["sales"] = round(trend_buckets[d_str]["sales"] + sub, 2)
                    trend_buckets[d_str]["units"] += it.quantity
                    if ord.payment_status == "PAID":
                        trend_buckets[d_str]["paid_sales"] = round(trend_buckets[d_str]["paid_sales"] + sub, 2)
                if st_upper == "DELIVERED":
                    trend_buckets[d_str]["delivered"] += 1
                elif st_upper == "CANCELLED":
                    trend_buckets[d_str]["cancelled"] += 1
                else:
                    trend_buckets[d_str]["in_progress"] += 1

    for d_str, oset in day_orders.items():
        if d_str in trend_buckets:
            trend_buckets[d_str]["orders"] = len(oset)

    sales_trend = [
        {
            "date": v["date"],
            "sales": v["sales"],
            "paid_sales": v["paid_sales"],
            "orders": v["orders"],
            "units": v["units"],
        }
        for v in trend_buckets.values()
    ]

    orders_trend = [
        {
            "date": v["date"],
            "orders": v["orders"],
            "delivered": v["delivered"],
            "in_progress": v["in_progress"],
            "cancelled": v["cancelled"],
        }
        for v in trend_buckets.values()
    ]

    # Top selling products
    prod_perf = {}
    for it, ord in items_in_period:
        if (it.fulfillment_status or "").upper() != "CANCELLED":
            pid = it.product_id
            if pid not in prod_perf:
                prod = db.query(Product).filter(Product.id == pid).first()
                prod_perf[pid] = {
                    "product_id": pid,
                    "name": prod.name if prod else (it.product_name_snapshot or f"Product #{pid}"),
                    "image_url": prod.image_url if prod else None,
                    "sku": prod.sku if prod else (it.sku_snapshot or None),
                    "current_stock": prod.stock_quantity if prod else 0,
                    "is_active": prod.is_active if prod else True,
                    "units_sold": 0,
                    "revenue": 0.0,
                }
            prod_perf[pid]["units_sold"] += it.quantity
            sub = float(it.subtotal if it.subtotal is not None else (it.quantity * it.price_at_purchase))
            prod_perf[pid]["revenue"] = round(prod_perf[pid]["revenue"] + sub, 2)

    top_products = sorted(prod_perf.values(), key=lambda x: x["revenue"], reverse=True)[:5]

    return {
        "period": period,
        "period_start": start_str,
        "period_end": end_str,
        "gross_sales": gross_sales,
        "total_sales": gross_sales,
        "paid_revenue": paid_revenue,
        "refunds_amount": refunds_amount,
        "seller_earnings": seller_earnings,
        "total_orders": total_orders,
        "average_order_value": aov,
        "total_products": total_products,
        "active_products": active_products,
        "inactive_products": inactive_products,
        "total_inventory": total_inventory,
        "low_stock_products": low_stock_products,
        "out_of_stock_products": out_of_stock_products,
        "pending_orders": status_counts.get("pending", 0),
        "processing_orders": status_counts.get("processing", 0),
        "ready_to_ship_orders": status_counts.get("ready_to_ship", 0),
        "shipped_orders": status_counts.get("shipped", 0),
        "delivered_orders": status_counts.get("delivered", 0),
        "cancelled_orders": status_counts.get("cancelled", 0),
        "total_returns": total_returns,
        "pending_returns": pending_returns,
        "total_refunds": total_refunds,
        "pending_refunds": pending_refunds,
        "sales_trend": sales_trend,
        "orders_trend": orders_trend,
        "top_products": top_products,
    }


# =============================================================================
# 13. Admin Orders Oversight (/api/admin/orders)
# =============================================================================

@app.get("/api/admin/orders")
def list_admin_orders(
    status: str | None = Query(None),
    search: str | None = Query(None),
    seller_id: int | None = Query(None, ge=1, description="Filter by seller account ID"),
    payment_status: str | None = Query(None, description="Filter by payment status"),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all marketplace customer orders with multi-vendor breakdowns (Admin only)."""
    query = db.query(Order)
    if seller_id is not None:
        seller = (
            db.query(User.id)
            .filter(User.id == seller_id, User.role == "SELLER")
            .first()
        )
        if not seller:
            raise HTTPException(status_code=404, detail="Seller not found")
        seller_order_ids = (
            db.query(OrderItem.order_id)
            .filter(OrderItem.seller_id == seller_id)
            .distinct()
        )
        query = query.filter(Order.id.in_(seller_order_ids))

    if status and status.upper() != "ALL":
        query = query.filter(Order.status == status.upper())

    if payment_status and payment_status.upper() != "ALL":
        query = query.filter(Order.payment_status == payment_status.upper())

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Order.order_number.ilike(term),
                Order.customer_name.ilike(term),
                Order.customer_email.ilike(term),
            )
        )

    if start_date:
        try:
            s_dt = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            query = query.filter(Order.created_at >= s_dt)
        except Exception:
            pass

    if end_date:
        try:
            e_dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
            query = query.filter(Order.created_at <= e_dt)
        except Exception:
            pass

    total = query.count()
    orders = query.order_by(Order.created_at.desc()).offset(offset).limit(limit).all()
    formatted = [format_order_response(o, db) for o in orders]
    return {"total": total, "orders": formatted}


@app.get("/api/admin/orders/{order_id}", response_model=OrderResponse)
def get_admin_order_detail(
    order_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve single customer order details for administrative review (Admin only)."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return format_order_response(order, db)


# =============================================================================
# 14. Categories Management (Public & Admin)
# =============================================================================

@app.get("/api/categories", response_model=list[CategoryResponse])
@app.get("/api/public/categories", response_model=list[CategoryResponse])
def list_public_categories(db: Session = Depends(get_db)):
    """Public categories catalogue reflecting active merchant products."""
    categories = (
        db.query(Category)
        .filter(
            ~Category.name.ilike("%test%"),
            ~Category.slug.ilike("%test%"),
        )
        .order_by(Category.name.asc())
        .all()
    )
    cat_ids = [c.id for c in categories]
    approved_seller_ids_query = (
        db.query(SellerApplication.user_id)
        .join(User, User.id == SellerApplication.user_id)
        .filter(
            User.role.in_(["SELLER", "ADMIN"]),
            SellerApplication.status == "APPROVED",
        )
        .distinct()
    )
    counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(
            Product.category_id.in_(cat_ids),
            Product.seller_id.in_(approved_seller_ids_query),
            Product.is_active == True,
            Product.moderation_status == "APPROVED",
            Product.price > 0,
            Product.name.isnot(None),
            func.length(func.trim(Product.name)) > 0,
        )
        .group_by(Product.category_id)
        .all()
    ) if cat_ids else {}

    return [
        CategoryResponse(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            image_url=cat.image_url,
            product_count=counts.get(cat.id, 0),
        )
        for cat in categories
    ]


@app.get("/api/admin/categories")
def list_admin_categories(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin categories management with product counts."""
    categories = db.query(Category).order_by(Category.id.asc()).all()
    cat_ids = [c.id for c in categories]
    counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.category_id.in_(cat_ids))
        .group_by(Product.category_id)
        .all()
    ) if cat_ids else {}

    return [
        {
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "description": cat.description,
            "image_url": cat.image_url,
            "product_count": counts.get(cat.id, 0),
        }
        for cat in categories
    ]


@app.post("/api/admin/categories", status_code=status.HTTP_201_CREATED)
def create_admin_category(
    payload: AdminCategoryCreate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin creates a new category."""
    existing_slug = db.query(Category).filter(Category.slug == payload.slug).first()
    if existing_slug:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A category with slug '{payload.slug}' already exists.",
        )
    existing_name = db.query(Category).filter(func.lower(Category.name) == payload.name.lower().strip()).first()
    if existing_name:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A category with name '{payload.name}' already exists.",
        )

    cat = Category(
        name=payload.name.strip(),
        slug=payload.slug.strip(),
        description=payload.description,
        image_url=payload.image_url,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)

    record_admin_audit(
        db, current_admin, "CREATE_CATEGORY", "CATEGORY",
        cat.id, None, {"name": cat.name, "slug": cat.slug},
        f"Created category '{cat.name}'", request
    )
    db.commit()

    return {
        "id": cat.id,
        "name": cat.name,
        "slug": cat.slug,
        "description": cat.description,
        "image_url": cat.image_url,
        "product_count": 0,
    }


@app.patch("/api/admin/categories/{category_id}")
def update_admin_category(
    category_id: int,
    payload: AdminCategoryUpdate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin updates an existing category."""
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    prev_val = {"name": cat.name, "slug": cat.slug, "description": cat.description, "image_url": cat.image_url}

    if payload.slug and payload.slug != cat.slug:
        dup = db.query(Category).filter(Category.slug == payload.slug, Category.id != category_id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Slug '{payload.slug}' is already in use.")
        cat.slug = payload.slug.strip()

    if payload.name and payload.name.strip() != cat.name:
        dup = db.query(Category).filter(func.lower(Category.name) == payload.name.lower().strip(), Category.id != category_id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Category name '{payload.name}' is already in use.")
        cat.name = payload.name.strip()

    if payload.description is not None:
        cat.description = payload.description
    if payload.image_url is not None:
        cat.image_url = payload.image_url

    new_val = {"name": cat.name, "slug": cat.slug, "description": cat.description, "image_url": cat.image_url}
    record_admin_audit(
        db, current_admin, "UPDATE_CATEGORY", "CATEGORY",
        cat.id, prev_val, new_val,
        f"Updated category #{cat.id}", request
    )
    db.commit()
    db.refresh(cat)

    prod_count = db.query(func.count(Product.id)).filter(Product.category_id == cat.id).scalar() or 0
    return {
        "id": cat.id,
        "name": cat.name,
        "slug": cat.slug,
        "description": cat.description,
        "image_url": cat.image_url,
        "product_count": prod_count,
    }


@app.delete("/api/admin/categories/{category_id}")
def delete_admin_category(
    category_id: int,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin deletes a category if and only if it has zero associated products."""
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    product_count = db.query(func.count(Product.id)).filter(Product.category_id == category_id).scalar() or 0
    if product_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete category '{cat.name}' because it contains products ({product_count} associated products). Please reassign or delete these products first.",
        )

    cat_name = cat.name
    cat_slug = cat.slug
    record_admin_audit(
        db, current_admin, "category.deleted", "category",
        category_id, {"name": cat_name, "slug": cat_slug}, None,
        f"Deleted empty category '{cat_name}'", request
    )
    db.delete(cat)
    db.commit()

    return {"message": f"Category '{cat_name}' deleted successfully.", "deleted_id": category_id}


# =============================================================================
# 15. Admin User Management & Safe Account Deletion
# =============================================================================

@app.get("/api/admin/users/{user_id}")
def get_admin_user_profile(
    user_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Fetch complete user profile, boutique shop status, orders and products summary."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    latest_app = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == user_id)
        .order_by(SellerApplication.id.desc())
        .first()
    )

    buyer_order_count = db.query(func.count(Order.id)).filter(Order.buyer_id == user_id).scalar() or 0
    seller_product_count = db.query(func.count(Product.id)).filter(Product.seller_id == user_id).scalar() or 0
    seller_order_count = (
        db.query(func.count(func.distinct(OrderItem.order_id)))
        .filter(OrderItem.seller_id == user_id)
        .scalar()
        or 0
    )

    recent_orders = (
        db.query(Order)
        .filter(Order.buyer_id == user_id)
        .order_by(Order.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "account_status": getattr(user, "account_status", "ACTIVE") or "ACTIVE",
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "shop": {
            "shop_name": latest_app.shop_name if latest_app else None,
            "status": latest_app.status if latest_app else None,
            "business_type": latest_app.business_type if latest_app else None,
            "business_address": latest_app.business_address if latest_app else None,
            "business_phone": latest_app.business_phone if latest_app else None,
            "city": latest_app.city if latest_app else None,
            "state": latest_app.state if latest_app else None,
            "pincode": latest_app.pincode if latest_app else None,
        } if latest_app else None,
        "buyer_order_count": buyer_order_count,
        "seller_product_count": seller_product_count,
        "seller_order_count": seller_order_count,
        "recent_orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "total_amount": float(o.total_amount),
                "status": o.status,
                "payment_status": o.payment_status,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in recent_orders
        ],
    }


@app.patch("/api/admin/users/{user_id}")
def update_admin_user_profile(
    user_id: int,
    payload: AdminUserUpdatePayload,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin updates user profile fields (role, status, name, email, phone) with last admin protection."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    prev_state = {
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "account_status": getattr(user, "account_status", "ACTIVE"),
    }

    is_demoting = payload.role and payload.role != "ADMIN" and user.role == "ADMIN"
    is_disabling = payload.account_status and payload.account_status in ("SUSPENDED", "DEACTIVATED") and user.role == "ADMIN"
    if is_demoting or is_disabling:
        active_admins = (
            db.query(func.count(User.id))
            .filter(User.role == "ADMIN", User.account_status == "ACTIVE", User.id != user_id)
            .scalar()
            or 0
        )
        if active_admins == 0:
            raise HTTPException(
                status_code=400,
                detail="Cannot demote or deactivate the last active administrator.",
            )

    if payload.email and payload.email.lower() != user.email.lower():
        dup = db.query(User).filter(func.lower(User.email) == payload.email.lower(), User.id != user_id).first()
        if dup:
            raise HTTPException(status_code=400, detail="Email is already registered to another account.")
        user.email = payload.email.lower().strip()

    if payload.name:
        user.name = payload.name.strip()
    if payload.role:
        user.role = payload.role
    if payload.account_status:
        user.account_status = payload.account_status

    new_state = {
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "account_status": user.account_status,
    }

    record_admin_audit(
        db, current_admin, "UPDATE_USER", "USER",
        user_id, prev_state, new_state,
        payload.reason or f"Admin updated user #{user_id}", request
    )
    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "account_status": user.account_status,
        "message": "User profile updated successfully.",
    }


@app.patch("/api/admin/users/{user_id}/account-status")
def update_admin_user_account_status(
    user_id: int,
    payload: AdminAccountStatusUpdate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Suspend or reactivate any user account with last admin protection and mandatory reason."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if user.role == "ADMIN" and payload.account_status == "SUSPENDED":
        active_admins = (
            db.query(func.count(User.id))
            .filter(User.role == "ADMIN", User.account_status == "ACTIVE", User.id != user_id)
            .scalar()
            or 0
        )
        if active_admins == 0:
            raise HTTPException(
                status_code=400,
                detail="Cannot suspend the last active administrator.",
            )

    prev_status = getattr(user, "account_status", "ACTIVE")
    user.account_status = payload.account_status

    record_admin_audit(
        db, current_admin,
        "SUSPEND_USER" if payload.account_status == "SUSPENDED" else "REACTIVATE_USER",
        "USER",
        user_id,
        {"account_status": prev_status},
        {"account_status": payload.account_status},
        payload.reason,
        request,
    )
    db.commit()

    return {
        "user_id": user.id,
        "account_status": user.account_status,
        "reason": payload.reason,
    }


@app.delete("/api/admin/users/{user_id}")
def delete_admin_user(
    user_id: int,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Safely delete or soft-deactivate a user account while preserving historical records."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if user.role == "ADMIN":
        active_admins = (
            db.query(func.count(User.id))
            .filter(User.role == "ADMIN", User.account_status == "ACTIVE", User.id != user_id)
            .scalar()
            or 0
        )
        if active_admins == 0:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete the last active administrator.",
            )

    active_buyer_orders = (
        db.query(func.count(Order.id))
        .filter(Order.buyer_id == user_id, Order.status.in_(["PENDING", "CONFIRMED", "PROCESSING", "SHIPPED"]))
        .scalar()
        or 0
    )
    if active_buyer_orders > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete user with {active_buyer_orders} active order(s) in progress.",
        )

    active_seller_items = (
        db.query(func.count(OrderItem.id))
        .filter(OrderItem.seller_id == user_id, OrderItem.fulfillment_status.in_(["PENDING", "PROCESSING", "READY_TO_SHIP", "SHIPPED"]))
        .scalar()
        or 0
    )
    if active_seller_items > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete seller with {active_seller_items} unfulfilled customer order(s).",
        )

    has_orders = db.query(Order.id).filter(Order.buyer_id == user_id).first() is not None
    has_seller_items = db.query(OrderItem.id).filter(OrderItem.seller_id == user_id).first() is not None
    has_products = db.query(Product.id).filter(Product.seller_id == user_id).first() is not None

    prev_status = getattr(user, "account_status", "ACTIVE")
    if has_orders or has_seller_items or has_products:
        user.account_status = "DEACTIVATED"
        if has_products:
            db.query(Product).filter(Product.seller_id == user_id).update({"is_active": False})
        record_admin_audit(
            db, current_admin, "DEACTIVATE_USER", "USER",
            user_id, {"account_status": prev_status}, {"account_status": "DEACTIVATED"},
            "Safely deactivated user with existing orders or products to preserve data integrity", request
        )
        db.commit()
        return {
            "message": "User account has existing orders or products and was safely deactivated to preserve historical records.",
            "user_id": user_id,
            "action": "DEACTIVATED",
        }
    else:
        db.query(SellerApplication).filter(SellerApplication.user_id == user_id).delete()
        db.query(Cart).filter(Cart.user_id == user_id).delete()
        db.query(Wishlist).filter(Wishlist.user_id == user_id).delete()
        record_admin_audit(
            db, current_admin, "DELETE_USER", "USER",
            user_id, {"name": user.name, "email": user.email, "role": user.role}, None,
            f"Permanently deleted user '{user.name}'", request
        )
        db.delete(user)
        db.commit()
        return {
            "message": "User deleted successfully",
            "user_id": user_id,
            "action": "DELETED",
        }


# =============================================================================
# 16. Admin Seller Oversight (/api/admin/sellers/{seller_id})
# =============================================================================

@app.get("/api/admin/sellers/{seller_id}")
def get_admin_seller_details(
    seller_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve detailed boutique merchant performance, shop profile and statistics."""
    seller = db.query(User).filter(User.id == seller_id).first()
    if not seller:
        raise HTTPException(status_code=404, detail="Seller not found.")

    app_rec = (
        db.query(SellerApplication)
        .filter(SellerApplication.user_id == seller_id)
        .order_by(SellerApplication.id.desc())
        .first()
    )

    total_products = db.query(func.count(Product.id)).filter(Product.seller_id == seller_id).scalar() or 0
    active_products = db.query(func.count(Product.id)).filter(Product.seller_id == seller_id, Product.is_active == True).scalar() or 0

    sales_query = (
        db.query(func.sum(OrderItem.subtotal or (OrderItem.price_at_purchase * OrderItem.quantity)))
        .filter(OrderItem.seller_id == seller_id, OrderItem.fulfillment_status != "CANCELLED")
        .scalar()
    )
    gross_sales = float(round(sales_query, 2)) if sales_query is not None else 0.0

    total_orders = (
        db.query(func.count(func.distinct(OrderItem.order_id)))
        .filter(OrderItem.seller_id == seller_id)
        .scalar()
        or 0
    )

    return {
        "seller_id": seller.id,
        "name": seller.name,
        "email": seller.email,
        "role": seller.role,
        "account_status": getattr(seller, "account_status", "ACTIVE") or "ACTIVE",
        "created_at": seller.created_at.isoformat() if seller.created_at else None,
        "shop": {
            "shop_name": app_rec.shop_name if app_rec else f"Merchant #{seller.id}",
            "status": app_rec.status if app_rec else "NO_APPLICATION",
            "business_type": app_rec.business_type if app_rec else None,
            "business_description": app_rec.business_description if app_rec else None,
            "business_address": app_rec.business_address if app_rec else None,
            "business_phone": app_rec.business_phone if app_rec else None,
            "city": app_rec.city if app_rec else None,
            "state": app_rec.state if app_rec else None,
            "pincode": app_rec.pincode if app_rec else None,
            "gstin": app_rec.gstin if app_rec else None,
            "pan_number": app_rec.pan_number if app_rec else None,
        } if app_rec else None,
        "metrics": {
            "total_products": total_products,
            "active_products": active_products,
            "total_orders": total_orders,
            "gross_sales": gross_sales,
        },
    }


# =============================================================================
# 17. Admin Global Products, Inventory & Variants
# =============================================================================

@app.post("/api/admin/products")
def create_admin_product(
    payload: AdminProductCreatePayload,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin creates a product and assigns it to any merchant or the platform."""
    cat = db.query(Category).filter(Category.id == payload.category_id).first()
    if not cat:
        raise HTTPException(status_code=400, detail="Specified category does not exist.")

    seller_id = payload.seller_id or current_admin.id
    seller = db.query(User).filter(User.id == seller_id).first()
    if not seller:
        raise HTTPException(status_code=400, detail="Assigned seller does not exist.")

    sku = payload.sku or f"SKU-{uuid.uuid4().hex[:8].upper()}"
    prod = Product(
        seller_id=seller_id,
        category_id=payload.category_id,
        name=payload.name.strip(),
        description=payload.description,
        price=Decimal(str(payload.price)),
        discount=Decimal(str(payload.discount)) if payload.discount is not None else None,
        stock_quantity=payload.stock_quantity,
        sku=sku,
        image_url=payload.image_url,
        images=json.dumps(payload.images) if payload.images else "[]",
        is_active=payload.is_active,
        moderation_status="APPROVED",
    )
    db.add(prod)
    db.flush()

    if payload.stock_quantity > 0:
        adj = InventoryAdjustment(
            product_id=prod.id,
            seller_id=seller_id,
            change_quantity=payload.stock_quantity,
            previous_stock=0,
            new_stock=payload.stock_quantity,
            reason="INITIAL_STOCK",
            notes="Admin initial inventory setup",
        )
        db.add(adj)

    record_admin_audit(
        db, current_admin, "CREATE_PRODUCT", "PRODUCT",
        prod.id, None, {"name": prod.name, "seller_id": seller_id, "stock": prod.stock_quantity},
        f"Admin created product '{prod.name}' assigned to seller #{seller_id}", request
    )
    search_sync.enqueue_product_sync(db, prod.id)
    db.commit()
    db.refresh(prod)

    seller_app = db.query(SellerApplication).filter(SellerApplication.user_id == seller_id, SellerApplication.status == "APPROVED").first()
    return AdminProductItem(
        id=prod.id,
        seller_id=prod.seller_id,
        seller_name=seller.name,
        shop_name=seller_app.shop_name if seller_app else f"Merchant #{prod.seller_id}",
        category_id=prod.category_id,
        category_name=cat.name,
        name=prod.name,
        description=prod.description,
        price=prod.price,
        discount=float(prod.discount) if prod.discount is not None else None,
        sku=prod.sku,
        image_url=prod.image_url,
        images=payload.images,
        stock_quantity=prod.stock_quantity,
        is_active=prod.is_active,
        moderation_status=prod.moderation_status,
        variants_count=0,
        created_at=prod.created_at.isoformat() if prod.created_at else None,
    )


@app.patch("/api/admin/products/{product_id}")
def update_admin_product(
    product_id: int,
    payload: AdminProductUpdatePayload,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin updates any product attributes including reassigning seller or modifying stock."""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found.")

    prev_state = {
        "name": prod.name,
        "price": float(prod.price),
        "stock_quantity": prod.stock_quantity,
        "category_id": prod.category_id,
        "seller_id": prod.seller_id,
        "is_active": prod.is_active,
    }

    if payload.name:
        prod.name = payload.name.strip()
    if payload.description is not None:
        prod.description = payload.description
    if payload.price is not None:
        prod.price = Decimal(str(payload.price))
    if payload.discount is not None:
        prod.discount = Decimal(str(payload.discount))
    if payload.category_id is not None:
        cat = db.query(Category).filter(Category.id == payload.category_id).first()
        if not cat:
            raise HTTPException(status_code=400, detail="Invalid category ID.")
        prod.category_id = payload.category_id
    if payload.seller_id is not None:
        seller = db.query(User).filter(User.id == payload.seller_id).first()
        if not seller:
            raise HTTPException(status_code=400, detail="Invalid seller ID.")
        prod.seller_id = payload.seller_id
    if payload.sku:
        prod.sku = payload.sku.strip()
    if payload.image_url is not None:
        prod.image_url = payload.image_url
    if payload.images is not None:
        prod.images = json.dumps(payload.images)
    if payload.is_active is not None:
        prod.is_active = payload.is_active
    if payload.moderation_status:
        prod.moderation_status = payload.moderation_status
    if payload.moderation_reason is not None:
        prod.moderation_reason = payload.moderation_reason

    # Stock update
    if payload.stock_quantity is not None and payload.stock_quantity != prod.stock_quantity:
        diff = payload.stock_quantity - prod.stock_quantity
        prev_stock = prod.stock_quantity
        prod.stock_quantity = payload.stock_quantity
        adj = InventoryAdjustment(
            product_id=prod.id,
            seller_id=prod.seller_id,
            change_quantity=diff,
            previous_stock=prev_stock,
            new_stock=prod.stock_quantity,
            reason="ADMIN_UPDATE",
            notes="Admin direct product update",
        )
        db.add(adj)

    new_state = {
        "name": prod.name,
        "price": float(prod.price),
        "stock_quantity": prod.stock_quantity,
        "category_id": prod.category_id,
        "seller_id": prod.seller_id,
        "is_active": prod.is_active,
    }

    record_admin_audit(
        db, current_admin, "UPDATE_PRODUCT", "PRODUCT",
        prod.id, prev_state, new_state,
        f"Admin updated product #{prod.id}", request
    )
    search_sync.enqueue_product_sync(db, prod.id)
    db.commit()
    db.refresh(prod)

    cat = db.query(Category).filter(Category.id == prod.category_id).first()
    seller = db.query(User).filter(User.id == prod.seller_id).first()
    seller_app = db.query(SellerApplication).filter(SellerApplication.user_id == prod.seller_id, SellerApplication.status == "APPROVED").first()

    return AdminProductItem(
        id=prod.id,
        seller_id=prod.seller_id,
        seller_name=seller.name if seller else "Unknown",
        shop_name=seller_app.shop_name if seller_app else f"Merchant #{prod.seller_id}",
        category_id=prod.category_id,
        category_name=cat.name if cat else None,
        name=prod.name,
        description=prod.description,
        price=prod.price,
        discount=float(prod.discount) if prod.discount is not None else None,
        sku=prod.sku,
        image_url=prod.image_url,
        images=json.loads(prod.images) if isinstance(prod.images, str) else (prod.images or []),
        stock_quantity=prod.stock_quantity,
        is_active=prod.is_active,
        moderation_status=prod.moderation_status,
        moderation_reason=prod.moderation_reason,
        created_at=prod.created_at.isoformat() if prod.created_at else None,
        updated_at=prod.updated_at.isoformat() if prod.updated_at else None,
    )


@app.delete("/api/admin/products/{product_id}")
def delete_admin_product(
    product_id: int,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin safe deletion: deactivates if referenced in orders, otherwise deletes."""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found.")

    is_ordered = db.query(OrderItem.id).filter(OrderItem.product_id == product_id).first() is not None
    if is_ordered:
        prod.is_active = False
        prod.moderation_status = "SUSPENDED"
        prod.moderation_reason = "Archived by administrator"
        record_admin_audit(
            db, current_admin, "ARCHIVE_PRODUCT", "PRODUCT",
            product_id, {"is_active": True}, {"is_active": False},
            "Product has order history and was deactivated/archived to preserve records", request
        )
        search_sync.enqueue_product_removal(db, product_id)
        db.commit()
        return {
            "message": "Product has existing order records and has been deactivated/archived.",
            "product_id": product_id,
            "action": "ARCHIVED",
        }
    else:
        db.query(ProductVariant).filter(ProductVariant.product_id == product_id).delete()
        db.query(InventoryAdjustment).filter(InventoryAdjustment.product_id == product_id).delete()
        record_admin_audit(
            db, current_admin, "DELETE_PRODUCT", "PRODUCT",
            product_id, {"name": prod.name, "sku": prod.sku}, None,
            f"Permanently deleted product '{prod.name}'", request
        )
        search_sync.enqueue_product_removal(db, product_id)
        db.delete(prod)
        db.commit()
        return {
            "message": "Product deleted successfully",
            "product_id": product_id,
            "action": "DELETED",
        }


@app.post("/api/admin/products/{product_id}/inventory")
def adjust_admin_product_inventory(
    product_id: int,
    payload: AdminInventoryAdjustRequest,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin increases, decreases, or manually sets product stock with audit log."""
    prod = db.query(Product).filter(Product.id == product_id).with_for_update().first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found.")

    prev_stock = prod.stock_quantity
    if payload.mode == "SET":
        if payload.quantity < 0:
            raise HTTPException(status_code=400, detail="Stock quantity cannot be negative.")
        diff = payload.quantity - prev_stock
        new_stock = payload.quantity
    else:
        diff = payload.quantity
        new_stock = prev_stock + diff
        if new_stock < 0:
            raise HTTPException(
                status_code=400,
                detail=f"Stock cannot be negative (current: {prev_stock}, adjustment: {diff}).",
            )

    prod.stock_quantity = new_stock
    adj = InventoryAdjustment(
        product_id=prod.id,
        seller_id=prod.seller_id,
        change_quantity=diff,
        previous_stock=prev_stock,
        new_stock=new_stock,
        reason=payload.reason,
        notes=payload.notes or f"Admin inventory adjustment via mode {payload.mode}",
    )
    db.add(adj)

    record_admin_audit(
        db, current_admin, "ADJUST_INVENTORY", "PRODUCT",
        prod.id, {"stock_quantity": prev_stock}, {"stock_quantity": new_stock},
        payload.notes or f"Stock adjusted from {prev_stock} to {new_stock} ({payload.reason})", request
    )
    search_sync.enqueue_product_sync(db, prod.id)
    db.commit()

    return {
        "product_id": prod.id,
        "previous_stock": prev_stock,
        "new_stock": new_stock,
        "change_quantity": diff,
        "reason": payload.reason,
        "adjustment_id": adj.id,
    }


@app.get("/api/admin/inventory/adjustments")
def list_admin_inventory_adjustments(
    product_id: int | None = Query(None),
    seller_id: int | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Paginated list of all inventory adjustments across the marketplace."""
    query = (
        db.query(InventoryAdjustment, Product.name.label("product_name"), User.name.label("seller_name"))
        .join(Product, InventoryAdjustment.product_id == Product.id)
        .join(User, InventoryAdjustment.seller_id == User.id)
    )
    if product_id is not None:
        query = query.filter(InventoryAdjustment.product_id == product_id)
    if seller_id is not None:
        query = query.filter(InventoryAdjustment.seller_id == seller_id)

    total = query.count()
    rows = query.order_by(InventoryAdjustment.created_at.desc(), InventoryAdjustment.id.desc()).offset(offset).limit(limit).all()

    items = [
        {
            "id": a.id,
            "product_id": a.product_id,
            "product_name": p_name,
            "seller_id": a.seller_id,
            "seller_name": s_name,
            "change_quantity": a.change_quantity,
            "previous_stock": a.previous_stock,
            "new_stock": a.new_stock,
            "reason": a.reason,
            "notes": a.notes,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a, p_name, s_name in rows
    ]
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "adjustments": items,
    }


# --- Product Variants Admin Endpoints ---

@app.get("/api/admin/products/{product_id}/variants", response_model=list[ProductVariantItem])
def list_admin_product_variants(
    product_id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all SKU variants for a product."""
    variants = db.query(ProductVariant).filter(ProductVariant.product_id == product_id).order_by(ProductVariant.id.asc()).all()
    return variants


@app.post("/api/admin/products/{product_id}/variants", response_model=ProductVariantItem)
def create_admin_product_variant(
    product_id: int,
    payload: ProductVariantCreate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin creates a SKU variant for a product."""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found.")

    dup_sku = db.query(ProductVariant).filter(ProductVariant.sku == payload.sku).first()
    if dup_sku:
        raise HTTPException(status_code=400, detail=f"Variant SKU '{payload.sku}' already exists.")

    variant = ProductVariant(
        product_id=product_id,
        sku=payload.sku.strip(),
        title=payload.title.strip(),
        attributes=payload.attributes,
        price=payload.price,
        stock_quantity=payload.stock_quantity,
        is_active=payload.is_active,
    )
    db.add(variant)
    record_admin_audit(
        db, current_admin, "CREATE_VARIANT", "PRODUCT_VARIANT",
        variant.id, None, {"sku": variant.sku, "title": variant.title, "stock": variant.stock_quantity},
        f"Admin added variant '{variant.title}' to product #{product_id}", request
    )
    db.commit()
    db.refresh(variant)
    return variant


@app.put("/api/admin/variants/{variant_id}", response_model=ProductVariantItem)
def update_admin_product_variant(
    variant_id: int,
    payload: ProductVariantUpdate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin updates variant title, attributes, price, stock, or status."""
    variant = db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
    if not variant:
        raise HTTPException(status_code=404, detail="Variant not found.")

    prev = {"title": variant.title, "price": float(variant.price), "stock": variant.stock_quantity}
    if payload.title:
        variant.title = payload.title.strip()
    if payload.attributes is not None:
        variant.attributes = payload.attributes
    if payload.price is not None:
        variant.price = payload.price
    if payload.stock_quantity is not None:
        variant.stock_quantity = payload.stock_quantity
    if payload.is_active is not None:
        variant.is_active = payload.is_active

    record_admin_audit(
        db, current_admin, "UPDATE_VARIANT", "PRODUCT_VARIANT",
        variant.id, prev, {"title": variant.title, "price": float(variant.price), "stock": variant.stock_quantity},
        f"Admin updated variant #{variant.id}", request
    )
    db.commit()
    db.refresh(variant)
    return variant


@app.delete("/api/admin/variants/{variant_id}")
def delete_admin_product_variant(
    variant_id: int,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin deletes a variant if not referenced in customer orders."""
    variant = db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
    if not variant:
        raise HTTPException(status_code=404, detail="Variant not found.")

    ordered = db.query(OrderItem.id).filter(OrderItem.variant_id == variant_id).first() is not None
    if ordered:
        variant.is_active = False
        record_admin_audit(
            db, current_admin, "DEACTIVATE_VARIANT", "PRODUCT_VARIANT",
            variant_id, {"is_active": True}, {"is_active": False},
            "Variant referenced in order items; deactivated instead of hard delete", request
        )
        db.commit()
        return {"message": "Variant has order history and was deactivated.", "variant_id": variant_id}

    record_admin_audit(
        db, current_admin, "DELETE_VARIANT", "PRODUCT_VARIANT",
        variant_id, {"sku": variant.sku, "title": variant.title}, None,
        f"Admin deleted variant #{variant.id}", request
    )
    db.delete(variant)
    db.commit()
    return {"message": "Variant deleted successfully", "variant_id": variant_id}


# =============================================================================
# 18. Admin Orders, Returns, Refunds & Payments Monitoring
# =============================================================================

@app.patch("/api/admin/orders/{order_id}/status", response_model=OrderResponse)
def update_admin_order_status(
    order_id: int,
    payload: AdminOrderStatusUpdatePayload,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin manually updates order status with optional restocking and audit trail."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")

    prev_status = order.status
    target_status = payload.status

    if target_status == "CANCELLED" and prev_status != "CANCELLED" and payload.restock:
        for item in order.items:
            prod = db.query(Product).filter(Product.id == item.product_id).first()
            if prod:
                old_p_stock = prod.stock_quantity
                prod.stock_quantity += item.quantity
                db.add(
                    InventoryAdjustment(
                        product_id=prod.id,
                        seller_id=item.seller_id,
                        change_quantity=item.quantity,
                        previous_stock=old_p_stock,
                        new_stock=prod.stock_quantity,
                        reason="ORDER_CANCELLED_RESTOCK",
                        notes=f"Restocked from cancelled order {order.order_number}",
                    )
                )
                search_sync.enqueue_product_sync(db, prod.id)
            if item.variant_id:
                var = db.query(ProductVariant).filter(ProductVariant.id == item.variant_id).first()
                if var:
                    var.stock_quantity += item.quantity

    order.status = target_status
    if target_status == "CANCELLED":
        for item in order.items:
            item.fulfillment_status = "CANCELLED"
    elif target_status == "DELIVERED":
        for item in order.items:
            item.fulfillment_status = "DELIVERED"
            item.delivered_at = datetime.now(timezone.utc)

    record_admin_audit(
        db, current_admin, "UPDATE_ORDER_STATUS", "ORDER",
        order.id, {"status": prev_status}, {"status": target_status},
        payload.reason or f"Admin changed status to {target_status}", request
    )
    db.commit()
    db.refresh(order)
    return format_order_response(order, db)


@app.get("/api/admin/returns")
def list_admin_returns(
    status: Literal[
        "ALL",
        "PENDING",
        "ACCEPTED",
        "REJECTED",
        "PICKUP_IN_PROGRESS",
        "RECEIVED",
        "INSPECTION",
        "APPROVED",
        "COMPLETED",
        "CANCELLED",
    ] = "ALL",
    search: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all return requests across all merchants (Admin only)."""
    buyer_user = aliased(User, name="buyer_user")
    seller_user = aliased(User, name="seller_user")

    query = (
        db.query(ReturnRequest, OrderItem, Order, buyer_user, seller_user)
        .join(OrderItem, ReturnRequest.order_item_id == OrderItem.id)
        .join(Order, OrderItem.order_id == Order.id)
        .join(buyer_user, ReturnRequest.buyer_id == buyer_user.id)
        .join(seller_user, ReturnRequest.seller_id == seller_user.id)
    )

    if status and status != "ALL":
        query = query.filter(ReturnRequest.status == status)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Order.order_number.ilike(term),
                OrderItem.product_name_snapshot.ilike(term),
                buyer_user.name.ilike(term),
                buyer_user.email.ilike(term),
                seller_user.name.ilike(term),
                ReturnRequest.reason.ilike(term),
            )
        )

    if start_date:
        try:
            s_dt = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            query = query.filter(ReturnRequest.created_at >= s_dt)
        except Exception:
            pass

    if end_date:
        try:
            e_dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
            query = query.filter(ReturnRequest.created_at <= e_dt)
        except Exception:
            pass

    total = query.count()
    rows = query.order_by(ReturnRequest.created_at.desc(), ReturnRequest.id.desc()).offset(offset).limit(limit).all()

    ret_ids = [ret.id for ret, _, _, _, _ in rows]
    refund_map = {}
    tracking_map = {}
    if ret_ids:
        refunds = db.query(RefundRequest).filter(RefundRequest.return_request_id.in_(ret_ids)).all()
        for ref in refunds:
            refund_map[ref.return_request_id] = ref

        events = (
            db.query(ReturnTrackingEvent)
            .filter(ReturnTrackingEvent.return_request_id.in_(ret_ids))
            .order_by(ReturnTrackingEvent.created_at.asc())
            .all()
        )
        for ev in events:
            tracking_map.setdefault(ev.return_request_id, []).append({
                "status": ev.status,
                "description": ev.description,
                "location": ev.location,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            })

    results = []
    for ret, item, order, buyer, seller in rows:
        ref = refund_map.get(ret.id)
        pickup = ret.pickup
        results.append({
            "id": ret.id,
            "order_id": order.id,
            "order_number": order.order_number,
            "order_item_id": item.id,
            "product_name": item.product_name_snapshot or f"Product #{item.product_id}",
            "quantity": ret.quantity,
            "request_type": ret.request_type,
            "reason": ret.reason,
            "status": ret.status,
            "seller_notes": ret.seller_notes,
            "buyer_id": buyer.id,
            "buyer_name": buyer.name,
            "buyer_email": buyer.email,
            "seller_id": seller.id,
            "seller_name": seller.name,
            "refund_amount": float(ref.amount) if ref and ref.amount is not None else None,
            "refund_status": ref.status if ref else None,
            "pickup_status": pickup.status if pickup else "NOT_SCHEDULED",
            "tracking_events": tracking_map.get(ret.id, []),
            "created_at": ret.created_at.isoformat() if ret.created_at else None,
        })

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "returns": results,
    }


@app.patch("/api/admin/returns/{return_id}")
def update_admin_return_decision(
    return_id: int,
    payload: ReturnStatusUpdate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin reviews and sets status on a return request."""
    ret = db.query(ReturnRequest).filter(ReturnRequest.id == return_id).first()
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found.")

    prev_status = ret.status
    ret.status = payload.status
    if payload.seller_notes:
        ret.seller_notes = payload.seller_notes

    record_admin_audit(
        db, current_admin, "UPDATE_RETURN_STATUS", "RETURN_REQUEST",
        ret.id, {"status": prev_status}, {"status": ret.status},
        payload.seller_notes or f"Admin changed return status to {ret.status}", request
    )
    db.commit()
    return {"message": f"Return status updated to {ret.status}", "id": ret.id, "status": ret.status}


@app.get("/api/admin/refunds")
def list_admin_refunds(
    status: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all refund requests across the marketplace (Admin only)."""
    buyer_user = aliased(User, name="buyer_user")
    seller_user = aliased(User, name="seller_user")

    query = (
        db.query(RefundRequest, OrderItem, Order, buyer_user, seller_user)
        .join(OrderItem, RefundRequest.order_item_id == OrderItem.id)
        .join(Order, OrderItem.order_id == Order.id)
        .join(buyer_user, RefundRequest.buyer_id == buyer_user.id)
        .join(seller_user, RefundRequest.seller_id == seller_user.id)
    )

    if status and status.upper() != "ALL":
        query = query.filter(RefundRequest.status == status.upper())

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Order.order_number.ilike(term),
                buyer_user.name.ilike(term),
                buyer_user.email.ilike(term),
                seller_user.name.ilike(term),
                RefundRequest.reason.ilike(term),
            )
        )

    total = query.count()
    rows = query.order_by(RefundRequest.created_at.desc(), RefundRequest.id.desc()).offset(offset).limit(limit).all()

    refunds_list = [
        {
            "id": ref.id,
            "order_id": order.id,
            "order_number": order.order_number,
            "order_item_id": item.id,
            "product_name": item.product_name_snapshot or f"Product #{item.product_id}",
            "buyer_name": buyer.name,
            "buyer_email": buyer.email,
            "seller_id": seller.id,
            "seller_name": seller.name,
            "amount": float(ref.amount),
            "reason": ref.reason,
            "status": ref.status,
            "notes": ref.notes,
            "created_at": ref.created_at.isoformat() if ref.created_at else None,
        }
        for ref, item, order, buyer, seller in rows
    ]

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "refunds": refunds_list,
    }


@app.patch("/api/admin/refunds/{refund_id}")
def update_admin_refund_status(
    refund_id: int,
    payload: RefundStatusUpdate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin reviews and updates refund status (APPROVED, PROCESSED, REJECTED)."""
    ref = db.query(RefundRequest).filter(RefundRequest.id == refund_id).first()
    if not ref:
        raise HTTPException(status_code=404, detail="Refund request not found.")

    prev_status = ref.status
    ref.status = payload.status
    if payload.notes:
        ref.notes = payload.notes

    record_admin_audit(
        db, current_admin, "UPDATE_REFUND_STATUS", "REFUND_REQUEST",
        ref.id, {"status": prev_status}, {"status": ref.status},
        payload.notes or f"Admin changed refund status to {ref.status}", request
    )
    db.commit()
    return {"message": f"Refund status updated to {ref.status}", "id": ref.id, "status": ref.status}


@app.get("/api/admin/payments", response_model=AdminPaymentsListResponse)
def list_admin_payments(
    payment_status: str | None = Query(None, description="ALL, PENDING, COMPLETED, FAILED, REFUNDED"),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve platform payment transactions and methods (Admin only)."""
    offset = (page - 1) * limit
    query = (
        db.query(Order, User)
        .join(User, Order.buyer_id == User.id)
    )

    if payment_status and payment_status.upper() != "ALL":
        query = query.filter(Order.payment_status == payment_status.upper())

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Order.order_number.ilike(term),
                User.name.ilike(term),
                User.email.ilike(term),
                Order.payment_method.ilike(term),
            )
        )

    total = query.count()
    rows = query.order_by(Order.created_at.desc(), Order.id.desc()).offset(offset).limit(limit).all()

    items = [
        AdminPaymentItem(
            id=order.id,
            order_id=order.id,
            order_number=order.order_number,
            buyer_id=buyer.id,
            buyer_name=buyer.name,
            buyer_email=buyer.email,
            amount=float(order.total_amount),
            payment_method=order.payment_method or "COD",
            payment_status=order.payment_status or "PENDING",
            created_at=order.created_at.isoformat() if order.created_at else None,
        )
        for order, buyer in rows
    ]

    total_pages = max(1, (total + limit - 1) // limit)
    return AdminPaymentsListResponse(
        total=total,
        page=page,
        page_size=limit,
        total_pages=total_pages,
        payments=items,
    )


# =============================================================================
# 19. Admin Customer Reviews Moderation
# =============================================================================

@app.get("/api/admin/reviews", response_model=AdminReviewsListResponse)
def list_admin_reviews(
    product_id: int | None = Query(None),
    rating: int | None = Query(None, ge=1, le=5),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all platform product reviews for content moderation (Admin only)."""
    offset = (page - 1) * limit
    query = (
        db.query(ProductReview, Product.name.label("product_name"), User.name.label("user_name"), User.email.label("user_email"))
        .join(Product, ProductReview.product_id == Product.id)
        .join(User, ProductReview.user_id == User.id)
    )

    if product_id is not None:
        query = query.filter(ProductReview.product_id == product_id)
    if rating is not None:
        query = query.filter(ProductReview.rating == rating)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Product.name.ilike(term),
                User.name.ilike(term),
                User.email.ilike(term),
                ProductReview.comment.ilike(term),
            )
        )

    total = query.count()
    rows = query.order_by(ProductReview.created_at.desc(), ProductReview.id.desc()).offset(offset).limit(limit).all()

    items = [
        AdminReviewItem(
            id=rev.id,
            product_id=rev.product_id,
            product_name=p_name,
            user_id=rev.user_id,
            user_name=u_name,
            user_email=u_email,
            rating=rev.rating,
            comment=rev.comment,
            is_verified_purchase=getattr(rev, "is_verified_purchase", True),
            created_at=rev.created_at.isoformat() if rev.created_at else None,
            helpful_count=getattr(rev, "helpful_count", 0) or 0,
        )
        for rev, p_name, u_name, u_email in rows
    ]

    total_pages = max(1, (total + limit - 1) // limit)
    return AdminReviewsListResponse(
        total=total,
        page=page,
        page_size=limit,
        total_pages=total_pages,
        reviews=items,
    )


@app.patch("/api/admin/reviews/{review_id}/moderate")
def moderate_admin_review(
    review_id: int,
    payload: AdminReviewModerationPayload,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Approve, hide or delete an inappropriate product review."""
    rev = db.query(ProductReview).filter(ProductReview.id == review_id).first()
    if not rev:
        raise HTTPException(status_code=404, detail="Review not found.")

    prod_id = rev.product_id
    action = payload.action

    if action == "DELETE":
        record_admin_audit(
            db, current_admin, "DELETE_REVIEW", "PRODUCT_REVIEW",
            review_id, {"comment": rev.comment, "rating": rev.rating}, None,
            "Permanently deleted review", request
        )
        db.delete(rev)
    elif action == "HIDE":
        prev_comment = rev.comment
        rev.comment = "[This review has been removed by platform moderation for violating guidelines.]"
        record_admin_audit(
            db, current_admin, "HIDE_REVIEW", "PRODUCT_REVIEW",
            review_id, {"comment": prev_comment}, {"comment": rev.comment},
            "Moderated review content", request
        )
    elif action == "APPROVE":
        record_admin_audit(
            db, current_admin, "APPROVE_REVIEW", "PRODUCT_REVIEW",
            review_id, None, {"status": "APPROVED"},
            "Moderator approved review", request
        )

    db.commit()

    ratings = db.query(ProductReview.rating).filter(ProductReview.product_id == prod_id).all()
    prod = db.query(Product).filter(Product.id == prod_id).first()
    if prod:
        if ratings:
            avg_rating = sum(r[0] for r in ratings) / len(ratings)
            prod.rating = Decimal(str(round(avg_rating, 2)))
        else:
            prod.rating = None
        db.commit()

    return {"message": f"Review {action.lower()}d successfully", "review_id": review_id, "action": action}


# =============================================================================
# 20. Platform Settings & Audit Logs
# =============================================================================

@app.get("/api/admin/settings", response_model=list[PlatformSettingResponse])
def get_admin_platform_settings(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Retrieve platform configuration settings."""
    settings = db.query(PlatformSetting).order_by(PlatformSetting.key.asc()).all()
    if not settings:
        defaults = [
            ("seller_reapplication_cooldown_days", "30", "Cooldown period in days before a rejected seller can reapply"),
            ("platform_commission_percent", "5", "Platform commission fee percentage on order totals"),
            ("return_window_days", "7", "Default customer return window in days after delivery"),
            ("minimum_payout_threshold", "100", "Minimum seller wallet payout amount"),
        ]
        for k, v, d in defaults:
            db.add(PlatformSetting(key=k, value=v, description=d))
        db.commit()
        settings = db.query(PlatformSetting).order_by(PlatformSetting.key.asc()).all()
    return settings


@app.patch("/api/admin/settings/{key}", response_model=PlatformSettingResponse)
def update_admin_platform_setting(
    key: str,
    payload: PlatformSettingUpdate,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update a specific platform configuration setting."""
    setting = db.query(PlatformSetting).filter(PlatformSetting.key == key).first()
    if not setting:
        setting = PlatformSetting(key=key, value=payload.value, description="Platform setting")
        db.add(setting)

    prev_val = setting.value
    setting.value = payload.value
    setting.updated_at = datetime.now(timezone.utc)

    record_admin_audit(
        db, current_admin, "UPDATE_SETTING", "PLATFORM_SETTING",
        key, {"value": prev_val}, {"value": payload.value},
        f"Updated platform setting '{key}' to '{payload.value}'", request
    )
    db.commit()
    db.refresh(setting)
    return setting


@app.get("/api/admin/audit-logs")
def get_admin_audit_logs(
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Paginated list of platform administrative actions for compliance and security audit."""
    query = db.query(AdminAuditLog)
    if action and action.strip():
        query = query.filter(AdminAuditLog.action.ilike(f"%{action.strip()}%"))
    if entity_type and entity_type.strip():
        query = query.filter(AdminAuditLog.entity_type.ilike(f"%{entity_type.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AdminAuditLog.admin_name.ilike(term),
                AdminAuditLog.reason.ilike(term),
                AdminAuditLog.action.ilike(term),
                AdminAuditLog.entity_type.ilike(term),
                AdminAuditLog.entity_id.ilike(term),
            )
        )

    total = query.count()
    logs = query.order_by(AdminAuditLog.created_at.desc(), AdminAuditLog.id.desc()).offset(offset).limit(limit).all()

    today_utc = datetime.now(timezone.utc).date()
    today_count = db.query(func.count(AdminAuditLog.id)).filter(cast(AdminAuditLog.created_at, Date) == today_utc).scalar() or 0

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "stats": {
            "total_events": total,
            "today_events": today_count,
            "admin_actions": total,
            "security_events": 0,
        },
        "logs": [
            {
                "id": l.id,
                "admin_user_id": l.admin_user_id,
                "admin_name": l.admin_name,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "previous_value": l.previous_value,
                "new_value": l.new_value,
                "reason": l.reason,
                "request_ip": l.request_ip,
                "user_agent": l.user_agent,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
    }


# ============================================================================
# HOMEPAGE MANAGEMENT SYSTEM (ADMIN-CONTROLLED STOREFRONT)
# ============================================================================

DEFAULT_HOMEPAGE_SECTIONS_SPEC = [
    {
        "section_key": "categories",
        "title": "Shop by Category",
        "subtitle": "Explore our curated lifestyle collections",
        "display_order": 1,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "trending",
        "title": "Trending Now",
        "subtitle": "Most popular styles and viral essentials this week",
        "display_order": 2,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "deals",
        "title": "Deals of the Day",
        "subtitle": "Unbeatable flash discounts and limited-time savings",
        "display_order": 3,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "featured",
        "title": "Featured Products",
        "subtitle": "Handpicked selections curated by our styling editors",
        "display_order": 4,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "new_arrivals",
        "title": "New Arrivals",
        "subtitle": "Fresh drops and the latest arrivals added daily",
        "display_order": 5,
        "mode": "AUTOMATIC",
        "max_items": 8,
    },
]


def init_homepage_sections(db: Session):
    """Seed initial default homepage sections and items if table is empty.
    Populates both draft (is_published=False) and published (is_published=True) records
    using genuine database catalog records.
    """
    if db.query(HomepageSection).count() > 0:
        return

    # Fetch genuine products and categories from database
    products = (
        db.query(Product)
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .order_by(Product.id.asc())
        .limit(50)
        .all()
    )
    categories = db.query(Category).order_by(Category.id.asc()).all()

    # Create for both published and draft states
    for is_published in [True, False]:
        for spec in DEFAULT_HOMEPAGE_SECTIONS_SPEC:
            sec = HomepageSection(
                section_key=spec["section_key"],
                title=spec["title"],
                subtitle=spec["subtitle"],
                is_enabled=True,
                display_order=spec["display_order"],
                mode=spec["mode"],
                max_items=spec["max_items"],
                is_published=is_published,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(sec)
            db.flush()

            # Attach initial genuine catalog items
            if spec["section_key"] == "categories":
                for idx, cat in enumerate(categories[:8]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        category_id=cat.id,
                        display_order=idx + 1,
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "trending":
                for idx, p in enumerate(products[0:8]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="TRENDING",
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "deals":
                for idx, p in enumerate(products[8:16]):
                    orig_p = round(float(p.price) * 1.25, 2)
                    deal_p = float(p.price)
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="FLASH DEAL",
                        original_price=orig_p,
                        deal_price=deal_p,
                        discount_percentage=20,
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "featured":
                for idx, p in enumerate(products[16:24]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="FEATURED",
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "new_arrivals":
                for idx, p in enumerate(products[24:32]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="NEW",
                        is_active=True,
                    )
                    db.add(item)

    db.commit()


def serialize_public_product_model(
    p: Product,
    deal_item: HomepageSectionItem | None = None,
    store_names: dict[int, str] | None = None,
) -> PublicProductItem:
    """Serializes a Product ORM model into PublicProductItem, enriched with deal data if applicable."""
    cat_name = p.category.name if p.category else ""
    s_name = (store_names.get(p.seller_id) if store_names else None) or "MarketHub Official"

    if p.stock_quantity <= 0:
        is_in_stock = False
        avail_status = "OUT_OF_STOCK"
    elif p.stock_quantity <= 5:
        is_in_stock = True
        avail_status = "LOW_STOCK"
    else:
        is_in_stock = True
        avail_status = "IN_STOCK"

    specs = dict(p.specifications or {})
    price_val = p.price
    if deal_item and deal_item.deal_price is not None:
        price_val = deal_item.deal_price
        if deal_item.original_price is not None:
            specs["original_price"] = deal_item.original_price
        if deal_item.discount_percentage is not None:
            specs["discount_percent"] = deal_item.discount_percentage
        if deal_item.badge_text:
            specs["badge"] = deal_item.badge_text
    elif deal_item and deal_item.badge_text:
        specs["badge"] = deal_item.badge_text

    return PublicProductItem(
        id=p.id,
        name=p.name,
        description=p.description,
        price=price_val,
        category_id=p.category_id,
        category_name=cat_name,
        category=cat_name,
        image_url=p.image_url,
        images=p.images or ([] if not p.image_url else [p.image_url]),
        stock_quantity=p.stock_quantity,
        is_in_stock=is_in_stock,
        availability_status=avail_status,
        store_name=s_name,
        seller_id=p.seller_id,
        specifications=specs,
        is_cod_eligible=p.is_cod_eligible,
        is_returnable=p.is_returnable,
        return_window_days=p.return_window_days,
        warranty_duration=p.warranty_duration,
        warranty_details=p.warranty_details,
    )


def serialize_category_model(cat: Category, product_counts: dict[int, int]) -> CategoryResponse:
    """Serializes a Category ORM model into CategoryResponse."""
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        image_url=cat.image_url,
        product_count=product_counts.get(cat.id, 0),
    )


def serialize_homepage_section(db: Session, sec: HomepageSection, is_public: bool = True) -> HomepageSectionResponse:
    """Serializes a HomepageSection with populated products/categories according to mode and active items."""
    now = datetime.now(timezone.utc)

    # Query items for this section
    item_query = (
        db.query(HomepageSectionItem)
        .options(
            joinedload(HomepageSectionItem.product).joinedload(Product.category),
            joinedload(HomepageSectionItem.category),
        )
        .filter(HomepageSectionItem.section_id == sec.id)
    )
    if is_public:
        item_query = item_query.filter(HomepageSectionItem.is_active == True)
        item_query = item_query.filter(
            or_(HomepageSectionItem.start_date == None, HomepageSectionItem.start_date <= now)
        ).filter(
            or_(HomepageSectionItem.end_date == None, HomepageSectionItem.end_date >= now)
        )

    raw_items = item_query.order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc()).all()

    # Pre-fetch category counts and store names for fast serialization
    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    store_names = dict(
        db.query(SellerApplication.user_id, SellerApplication.shop_name)
        .filter(SellerApplication.status == "APPROVED")
        .all()
    )

    items_resp: list[HomepageItemResponse] = []
    products_resp: list[PublicProductItem] = []
    categories_resp: list[CategoryResponse] = []

    if sec.mode == "MANUAL":
        for it in raw_items:
            if it.product:
                if is_public and (it.product.moderation_status != "APPROVED" or not it.product.is_active):
                    continue
                p_item = serialize_public_product_model(it.product, it, store_names=store_names)
                products_resp.append(p_item)
                items_resp.append(
                    HomepageItemResponse(
                        id=it.id,
                        section_id=it.section_id,
                        product_id=it.product_id,
                        category_id=it.category_id,
                        display_order=it.display_order,
                        badge_text=it.badge_text,
                        original_price=it.original_price,
                        deal_price=it.deal_price,
                        discount_percentage=it.discount_percentage,
                        start_date=it.start_date,
                        end_date=it.end_date,
                        is_active=it.is_active,
                        product=p_item,
                        category=None,
                    )
                )
            elif it.category:
                c_item = serialize_category_model(it.category, cat_counts)
                categories_resp.append(c_item)
                items_resp.append(
                    HomepageItemResponse(
                        id=it.id,
                        section_id=it.section_id,
                        product_id=it.product_id,
                        category_id=it.category_id,
                        display_order=it.display_order,
                        badge_text=it.badge_text,
                        original_price=it.original_price,
                        deal_price=it.deal_price,
                        discount_percentage=it.discount_percentage,
                        start_date=it.start_date,
                        end_date=it.end_date,
                        is_active=it.is_active,
                        product=None,
                        category=c_item,
                    )
                )

        if sec.max_items and sec.max_items > 0:
            products_resp = products_resp[:sec.max_items]
            categories_resp = categories_resp[:sec.max_items]
            if is_public:
                items_resp = items_resp[:sec.max_items]

    else:
        # AUTOMATIC MODE
        limit = sec.max_items or 8
        if sec.section_key == "new_arrivals":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category))
                .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
                .order_by(Product.created_at.desc(), Product.id.desc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]
        elif sec.section_key == "trending":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category))
                .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
                .order_by(Product.stock_quantity.desc(), Product.id.desc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]
        elif sec.section_key == "deals":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category))
                .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
                .order_by(Product.price.asc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]
        elif sec.section_key == "categories":
            all_cats = db.query(Category).order_by(Category.name.asc()).limit(limit).all()
            categories_resp = [serialize_category_model(c, cat_counts) for c in all_cats]
        elif sec.section_key == "featured":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category))
                .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
                .order_by(Product.id.asc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]

        # For admin view, include configured items for draft review
        if not is_public:
            for it in raw_items:
                p_item = serialize_public_product_model(it.product, it, store_names=store_names) if it.product else None
                c_item = serialize_category_model(it.category, cat_counts) if it.category else None
                items_resp.append(
                    HomepageItemResponse(
                        id=it.id,
                        section_id=it.section_id,
                        product_id=it.product_id,
                        category_id=it.category_id,
                        display_order=it.display_order,
                        badge_text=it.badge_text,
                        original_price=it.original_price,
                        deal_price=it.deal_price,
                        discount_percentage=it.discount_percentage,
                        start_date=it.start_date,
                        end_date=it.end_date,
                        is_active=it.is_active,
                        product=p_item,
                        category=c_item,
                    )
                )

    return HomepageSectionResponse(
        id=sec.id,
        section_key=sec.section_key,
        title=sec.title,
        subtitle=sec.subtitle,
        is_enabled=sec.is_enabled,
        display_order=sec.display_order,
        mode=sec.mode,
        max_items=sec.max_items,
        is_published=sec.is_published,
        updated_at=sec.updated_at,
        items=items_resp,
        products=products_resp,
        categories=categories_resp,
    )


def check_has_unpublished_changes(db: Session) -> bool:
    """Determines whether the admin draft configuration differs from the published live state."""
    draft_secs = db.query(HomepageSection).filter(HomepageSection.is_published == False).all()
    pub_secs = db.query(HomepageSection).filter(HomepageSection.is_published == True).all()

    if len(draft_secs) != len(pub_secs):
        return True

    pub_dict = {p.section_key: p for p in pub_secs}
    for ds in draft_secs:
        ps = pub_dict.get(ds.section_key)
        if not ps:
            return True
        if (
            ds.title != ps.title
            or ds.subtitle != ps.subtitle
            or ds.is_enabled != ps.is_enabled
            or ds.display_order != ps.display_order
            or ds.mode != ps.mode
            or ds.max_items != ps.max_items
        ):
            return True

        d_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == ds.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        p_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == ps.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        if len(d_items) != len(p_items):
            return True

        for di, pi in zip(d_items, p_items):
            if (
                di.product_id != pi.product_id
                or di.category_id != pi.category_id
                or di.display_order != pi.display_order
                or di.badge_text != pi.badge_text
                or di.original_price != pi.original_price
                or di.deal_price != pi.deal_price
                or di.discount_percentage != pi.discount_percentage
                or di.is_active != pi.is_active
            ):
                return True

    return False


# ============================================================================
# PUBLIC HOMEPAGE ENDPOINT
# ============================================================================

@app.get("/api/homepage", response_model=HomepageConfigResponse)
def get_public_homepage(db: Session = Depends(get_db)):
    """Public endpoint to get live published homepage layout and curated items."""
    init_homepage_sections(db)
    pub_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == True, HomepageSection.is_enabled == True)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    serialized_sections = [serialize_homepage_section(db, s, is_public=True) for s in pub_sections]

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


# ============================================================================
# ADMIN HOMEPAGE ENDPOINTS
# ============================================================================

@app.get("/api/admin/homepage", response_model=HomepageConfigResponse)
def get_admin_homepage_draft(
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to retrieve the working draft of homepage sections and items."""
    init_homepage_sections(db)
    draft_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == False)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    serialized_sections = [serialize_homepage_section(db, s, is_public=False) for s in draft_sections]
    has_changes = check_has_unpublished_changes(db)
    latest_pub = (
        db.query(func.max(HomepageSection.updated_at))
        .filter(HomepageSection.is_published == True)
        .scalar()
    )
    return HomepageConfigResponse(
        sections=serialized_sections,
        is_published=False,
        has_unpublished_changes=has_changes,
        published_at=latest_pub,
    )


@app.get("/api/admin/homepage/catalog/products")
def admin_homepage_catalog_products(
    search: str | None = Query(None),
    category_id: int | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Search genuine catalog products for homepage curation."""
    query = (
        db.query(Product)
        .options(joinedload(Product.category))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
    )
    if search and search.strip():
        s = f"%{search.strip().lower()}%"
        query = query.filter(or_(func.lower(Product.name).ilike(s), func.lower(Product.description).ilike(s)))
    if category_id:
        query = query.filter(Product.category_id == category_id)

    store_names = dict(
        db.query(SellerApplication.user_id, SellerApplication.shop_name)
        .filter(SellerApplication.status == "APPROVED")
        .all()
    )
    total = query.count()
    prods = query.order_by(Product.id.desc()).offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [serialize_public_product_model(p, store_names=store_names) for p in prods],
    }


@app.get("/api/admin/homepage/catalog/categories")
def admin_homepage_catalog_categories(
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """List genuine catalog categories with real product counts for homepage curation."""
    categories = db.query(Category).order_by(Category.name.asc()).all()
    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    return [serialize_category_model(c, cat_counts) for c in categories]


@app.put("/api/admin/homepage/sections/{section_key}", response_model=HomepageSectionResponse)
def update_admin_homepage_section(
    section_key: str,
    payload: HomepageSectionUpdatePayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update section settings (title, subtitle, is_enabled, display_order, mode, max_items)."""
    init_homepage_sections(db)
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    if payload.title is not None:
        sec.title = payload.title.strip()
    if payload.subtitle is not None:
        sec.subtitle = payload.subtitle.strip()
    if payload.is_enabled is not None:
        sec.is_enabled = payload.is_enabled
    if payload.display_order is not None:
        sec.display_order = payload.display_order
    if payload.mode is not None:
        sec.mode = payload.mode
    if payload.max_items is not None:
        sec.max_items = payload.max_items

    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    db.refresh(sec)
    return serialize_homepage_section(db, sec, is_public=False)


@app.put("/api/admin/homepage/reorder")
def reorder_admin_homepage_sections(
    payload: HomepageReorderSectionsPayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Reorder multiple draft homepage sections at once."""
    init_homepage_sections(db)
    for item in payload.section_orders:
        s_key = item.get("section_key")
        order = item.get("display_order")
        if s_key and order is not None:
            sec = (
                db.query(HomepageSection)
                .filter(HomepageSection.section_key == s_key, HomepageSection.is_published == False)
                .first()
            )
            if sec:
                sec.display_order = int(order)
                sec.updated_at = datetime.now(timezone.utc)
                sec.updated_by_admin_id = current_user.id
    db.commit()
    return {"message": "Sections reordered successfully."}


@app.post("/api/admin/homepage/sections/{section_key}/items", response_model=HomepageItemResponse)
def add_admin_homepage_section_item(
    section_key: str,
    payload: HomepageItemCreatePayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Add a product or category item to a draft section."""
    init_homepage_sections(db)
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    if not payload.product_id and not payload.category_id:
        raise HTTPException(status_code=400, detail="Either product_id or category_id must be provided.")

    if payload.product_id:
        prod = db.query(Product).filter(Product.id == payload.product_id).first()
        if not prod:
            raise HTTPException(status_code=404, detail=f"Product #{payload.product_id} not found.")

    if payload.category_id:
        cat = db.query(Category).filter(Category.id == payload.category_id).first()
        if not cat:
            raise HTTPException(status_code=404, detail=f"Category #{payload.category_id} not found.")

    if payload.display_order is not None:
        order = payload.display_order
    else:
        max_order = (
            db.query(func.coalesce(func.max(HomepageSectionItem.display_order), 0))
            .filter(HomepageSectionItem.section_id == sec.id)
            .scalar()
        )
        order = max_order + 1

    item = HomepageSectionItem(
        section_id=sec.id,
        product_id=payload.product_id,
        category_id=payload.category_id,
        display_order=order,
        badge_text=payload.badge_text,
        original_price=payload.original_price,
        deal_price=payload.deal_price,
        discount_percentage=payload.discount_percentage,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=payload.is_active,
    )
    db.add(item)
    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    db.refresh(item)

    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    prod_resp = serialize_public_product_model(item.product, item) if item.product else None
    cat_resp = serialize_category_model(item.category, cat_counts) if item.category else None
    return HomepageItemResponse(
        id=item.id,
        section_id=item.section_id,
        product_id=item.product_id,
        category_id=item.category_id,
        display_order=item.display_order,
        badge_text=item.badge_text,
        original_price=item.original_price,
        deal_price=item.deal_price,
        discount_percentage=item.discount_percentage,
        start_date=item.start_date,
        end_date=item.end_date,
        is_active=item.is_active,
        product=prod_resp,
        category=cat_resp,
    )


@app.put("/api/admin/homepage/sections/{section_key}/items/{item_id}", response_model=HomepageItemResponse)
def update_admin_homepage_section_item(
    section_key: str,
    item_id: int,
    payload: HomepageItemUpdatePayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update a specific item in a draft section."""
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    item = (
        db.query(HomepageSectionItem)
        .filter(HomepageSectionItem.id == item_id, HomepageSectionItem.section_id == sec.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail=f"Item #{item_id} not found in section '{section_key}'.")

    if payload.display_order is not None:
        item.display_order = payload.display_order
    if payload.badge_text is not None:
        item.badge_text = payload.badge_text.strip() if payload.badge_text else None
    if payload.original_price is not None:
        item.original_price = payload.original_price
    if payload.deal_price is not None:
        item.deal_price = payload.deal_price
    if payload.discount_percentage is not None:
        item.discount_percentage = payload.discount_percentage
    if payload.start_date is not None:
        item.start_date = payload.start_date
    if payload.end_date is not None:
        item.end_date = payload.end_date
    if payload.is_active is not None:
        item.is_active = payload.is_active

    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    db.refresh(item)

    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    prod_resp = serialize_public_product_model(item.product, item) if item.product else None
    cat_resp = serialize_category_model(item.category, cat_counts) if item.category else None
    return HomepageItemResponse(
        id=item.id,
        section_id=item.section_id,
        product_id=item.product_id,
        category_id=item.category_id,
        display_order=item.display_order,
        badge_text=item.badge_text,
        original_price=item.original_price,
        deal_price=item.deal_price,
        discount_percentage=item.discount_percentage,
        start_date=item.start_date,
        end_date=item.end_date,
        is_active=item.is_active,
        product=prod_resp,
        category=cat_resp,
    )


@app.delete("/api/admin/homepage/sections/{section_key}/items/{item_id}")
def delete_admin_homepage_section_item(
    section_key: str,
    item_id: int,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Delete an item from a draft homepage section."""
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    item = (
        db.query(HomepageSectionItem)
        .filter(HomepageSectionItem.id == item_id, HomepageSectionItem.section_id == sec.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail=f"Item #{item_id} not found in section '{section_key}'.")

    db.delete(item)
    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    return {"message": "Item deleted successfully from section."}


@app.put("/api/admin/homepage/sections/{section_key}/items/reorder")
def reorder_admin_homepage_section_items(
    section_key: str,
    payload: HomepageReorderItemsPayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Reorder items within a draft homepage section."""
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    for o in payload.item_orders:
        i_id = o.get("id")
        order = o.get("display_order")
        if i_id is not None and order is not None:
            it = (
                db.query(HomepageSectionItem)
                .filter(HomepageSectionItem.id == i_id, HomepageSectionItem.section_id == sec.id)
                .first()
            )
            if it:
                it.display_order = int(order)

    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    return {"message": "Items reordered successfully."}


@app.post("/api/admin/homepage/publish", response_model=HomepageConfigResponse)
def publish_admin_homepage(
    request: Request,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Atomically publish draft homepage configuration to the live buyer storefront."""
    init_homepage_sections(db)
    draft_sections = db.query(HomepageSection).filter(HomepageSection.is_published == False).all()
    now = datetime.now(timezone.utc)

    for draft_sec in draft_sections:
        pub_sec = (
            db.query(HomepageSection)
            .filter(HomepageSection.section_key == draft_sec.section_key, HomepageSection.is_published == True)
            .first()
        )
        if not pub_sec:
            pub_sec = HomepageSection(
                section_key=draft_sec.section_key,
                is_published=True,
            )
            db.add(pub_sec)
            db.flush()

        pub_sec.title = draft_sec.title
        pub_sec.subtitle = draft_sec.subtitle
        pub_sec.is_enabled = draft_sec.is_enabled
        pub_sec.display_order = draft_sec.display_order
        pub_sec.mode = draft_sec.mode
        pub_sec.max_items = draft_sec.max_items
        pub_sec.updated_at = now
        pub_sec.updated_by_admin_id = current_user.id

        # Delete existing published items and copy draft items
        db.query(HomepageSectionItem).filter(HomepageSectionItem.section_id == pub_sec.id).delete()
        db.flush()

        draft_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == draft_sec.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        for di in draft_items:
            pi = HomepageSectionItem(
                section_id=pub_sec.id,
                product_id=di.product_id,
                category_id=di.category_id,
                display_order=di.display_order,
                badge_text=di.badge_text,
                original_price=di.original_price,
                deal_price=di.deal_price,
                discount_percentage=di.discount_percentage,
                start_date=di.start_date,
                end_date=di.end_date,
                is_active=di.is_active,
            )
            db.add(pi)

    record_admin_audit(
        db=db,
        admin_user=current_user,
        action="PUBLISH_HOMEPAGE",
        entity_type="HOMEPAGE",
        entity_id="GLOBAL",
        new_value={"sections": [s.section_key for s in draft_sections if s.is_enabled]},
        reason="Published homepage configuration changes to live storefront",
        request=request,
    )
    db.commit()

    pub_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == True)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    serialized_sections = [serialize_homepage_section(db, s, is_public=False) for s in pub_sections]
    return HomepageConfigResponse(
        sections=serialized_sections,
        is_published=True,
        has_unpublished_changes=False,
        published_at=now,
    )


@app.post("/api/admin/homepage/discard-draft", response_model=HomepageConfigResponse)
def discard_admin_homepage_draft(
    request: Request,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Atomically discard unpublished draft changes and revert to live published configuration."""
    init_homepage_sections(db)
    pub_sections = db.query(HomepageSection).filter(HomepageSection.is_published == True).all()
    draft_sections = db.query(HomepageSection).filter(HomepageSection.is_published == False).all()
    now = datetime.now(timezone.utc)

    # Delete all draft items and draft sections
    for ds in draft_sections:
        db.query(HomepageSectionItem).filter(HomepageSectionItem.section_id == ds.id).delete()
        db.delete(ds)
    db.flush()

    # Re-clone published sections to draft
    for ps in pub_sections:
        ds = HomepageSection(
            section_key=ps.section_key,
            title=ps.title,
            subtitle=ps.subtitle,
            is_enabled=ps.is_enabled,
            display_order=ps.display_order,
            mode=ps.mode,
            max_items=ps.max_items,
            is_published=False,
            updated_at=now,
            updated_by_admin_id=current_user.id,
        )
        db.add(ds)
        db.flush()

        pub_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == ps.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        for pi in pub_items:
            di = HomepageSectionItem(
                section_id=ds.id,
                product_id=pi.product_id,
                category_id=pi.category_id,
                display_order=pi.display_order,
                badge_text=pi.badge_text,
                original_price=pi.original_price,
                deal_price=pi.deal_price,
                discount_percentage=pi.discount_percentage,
                start_date=pi.start_date,
                end_date=pi.end_date,
                is_active=pi.is_active,
            )
            db.add(di)

    record_admin_audit(
        db=db,
        admin_user=current_user,
        action="DISCARD_HOMEPAGE_DRAFT",
        entity_type="HOMEPAGE",
        entity_id="GLOBAL",
        reason="Discarded unpublished draft homepage changes",
        request=request,
    )
    db.commit()

    draft_secs = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == False)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    serialized_sections = [serialize_homepage_section(db, s, is_public=False) for s in draft_secs]
    latest_pub = (
        db.query(func.max(HomepageSection.updated_at))
        .filter(HomepageSection.is_published == True)
        .scalar()
    )
    return HomepageConfigResponse(
        sections=serialized_sections,
        is_published=False,
        has_unpublished_changes=False,
        published_at=latest_pub,
    )
