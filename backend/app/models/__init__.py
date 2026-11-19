"""Database models package re-exporting all declarative models."""

from sqlalchemy import func
from app.db.session import Base
from app.models.user import (
    User,
    SellerApplication,
    RevokedToken,
    PasswordResetToken,
    VerificationCode,
    UserAddress,
)
from app.models.product import (
    Category,
    Product,
    ProductVariant,
    ProductReview,
    ProductReviewVote,
    InventoryAdjustment,
    ProductEmbedding,
    SearchSyncOutbox,
)
from app.models.order import (
    Order,
    OrderItem,
    ReturnRequest,
    ReturnPickup,
    ReturnTrackingEvent,
    RefundRequest,
)
from app.models.cart import (
    Cart,
    CartItem,
)
from app.models.wishlist import (
    Wishlist,
    WishlistItem,
)
from app.models.homepage import (
    HomepageSection,
    HomepageSectionItem,
)
from app.models.support import (
    SupportQuery,
    SupportQueryReply,
)
from app.models.admin import (
    AdminAuditLog,
    PlatformSetting,
)
from app.models.seller import (
    SellerNotification,
    SellerCoupon,
    SellerAuditLog,
)

__all__ = [
    "Base",
    "func",
    "User",
    "SellerApplication",
    "RevokedToken",
    "PasswordResetToken",
    "VerificationCode",
    "UserAddress",
    "SellerNotification",
    "SellerCoupon",
    "SellerAuditLog",
    "Category",
    "Product",
    "ProductVariant",
    "ProductReview",
    "ProductReviewVote",
    "InventoryAdjustment",
    "ProductEmbedding",
    "SearchSyncOutbox",
    "Order",
    "OrderItem",
    "ReturnRequest",
    "ReturnPickup",
    "ReturnTrackingEvent",
    "RefundRequest",
    "Cart",
    "CartItem",
    "Wishlist",
    "WishlistItem",
    "HomepageSection",
    "HomepageSectionItem",
    "SupportQuery",
    "SupportQueryReply",
    "AdminAuditLog",
    "PlatformSetting",
]
