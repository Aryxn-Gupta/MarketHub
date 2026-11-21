"""Domain Pydantic schemas for seller."""

from typing import Optional, List, Dict, Any, Literal
from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field

from app.schemas.base import (
    OrderItemFulfillmentUpdate,
    PublicStoreProfileResponse,
    SellerApplicationCreate,
    SellerApplicationItem,
    SellerApplicationReview,
    SellerDraftData,
    SellerDraftResponse,
    SellerDraftSave,
    SellerFulfillmentUpdateRequest,
    SellerInquiriesListResponse,
    SellerInquiryItem,
    SellerInquiryReplyCreate,
    SellerOrderItemDetail,
    SellerOrderItemResponse,
    SellerOrdersListResponse,
    SellerOverviewStatsResponse,
    SellerPublicInfo,
    SellerRefundResponse,
    SellerRegisterRequest,
    SellerRegisterResponse,
    SellerReturnResponse,
    SellerReviewReplyRequest,
    DirectBuyItem,
)


class SellerCouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=50, description="Coupon code")
    discount_type: Literal["PERCENTAGE", "FIXED"] = Field(default="PERCENTAGE")
    discount_value: Decimal = Field(gt=Decimal("0"), description="Percentage off or fixed rupee amount")
    min_order_value: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), description="Minimum store subtotal required")
    max_discount_amount: Decimal | None = Field(None, ge=Decimal("0"), description="Cap for percentage discounts")
    usage_limit: int | None = Field(None, ge=1, description="Max redemptions allowed")
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    is_active: bool = True


class SellerCouponUpdate(BaseModel):
    discount_type: Literal["PERCENTAGE", "FIXED"] | None = None
    discount_value: Decimal | None = Field(None, gt=Decimal("0"))
    min_order_value: Decimal | None = Field(None, ge=Decimal("0"))
    max_discount_amount: Decimal | None = Field(None, ge=Decimal("0"))
    usage_limit: int | None = Field(None, ge=1)
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    is_active: bool | None = None


class SellerCouponResponse(BaseModel):
    id: int
    seller_id: int
    code: str
    discount_type: str
    discount_value: float
    min_order_value: float
    max_discount_amount: float | None = None
    usage_limit: int | None = None
    used_count: int = 0
    valid_from: str | None = None
    valid_until: str | None = None
    is_active: bool
    created_at: str | None = None
    updated_at: str | None = None

    model_config = {"from_attributes": True}


class ApplyCouponRequest(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    direct_buy_item: DirectBuyItem | None = None


class ApplyCouponResponse(BaseModel):
    valid: bool
    code: str
    seller_id: int
    discount_amount: float
    message: str


class SellerNotificationItem(BaseModel):
    id: int
    seller_id: int
    category: str
    title: str
    message: str
    link: str | None = None
    is_read: bool
    created_at: str | None = None

    model_config = {"from_attributes": True}


class SellerNotificationListResponse(BaseModel):
    items: list[SellerNotificationItem]
    total: int
    unread_count: int
    page: int
    limit: int


class SellerAuditLogItem(BaseModel):
    id: int
    seller_id: int
    actor_id: int | None = None
    actor_name: str | None = None
    category: str
    action: str
    entity_type: str | None = None
    entity_id: str | None = None
    entity_name: str | None = None
    previous_values: dict[str, Any] | None = None
    new_values: dict[str, Any] | None = None
    status: str = "SUCCESS"
    reason: str | None = None
    ip_address: str | None = None
    created_at: str | None = None

    model_config = {"from_attributes": True}


class SellerAuditLogListResponse(BaseModel):
    items: list[SellerAuditLogItem]
    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool
    page_size: int | None = None
    total_records: int | None = None
    has_prev: bool | None = None


__all__ = [
    "OrderItemFulfillmentUpdate",
    "PublicStoreProfileResponse",
    "SellerApplicationCreate",
    "SellerApplicationItem",
    "SellerApplicationReview",
    "SellerDraftData",
    "SellerDraftResponse",
    "SellerDraftSave",
    "SellerFulfillmentUpdateRequest",
    "SellerInquiriesListResponse",
    "SellerInquiryItem",
    "SellerInquiryReplyCreate",
    "SellerOrderItemDetail",
    "SellerOrderItemResponse",
    "SellerOrdersListResponse",
    "SellerOverviewStatsResponse",
    "SellerPublicInfo",
    "SellerRefundResponse",
    "SellerRegisterRequest",
    "SellerRegisterResponse",
    "SellerReturnResponse",
    "SellerReviewReplyRequest",
    "SellerCouponCreate",
    "SellerCouponUpdate",
    "SellerCouponResponse",
    "ApplyCouponRequest",
    "ApplyCouponResponse",
    "SellerNotificationItem",
    "SellerNotificationListResponse",
    "SellerAuditLogItem",
    "SellerAuditLogListResponse",
]
