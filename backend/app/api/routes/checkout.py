"""MarketHub API Route Handler."""

import os
import uuid
import time
import json
import hmac
import ipaddress
import re
import logging
from typing import Optional, List, Dict, Any, Literal
from decimal import Decimal
from datetime import datetime, timezone, timedelta, date, time as dt_time

from fastapi import APIRouter, Depends, HTTPException, status, Query, Header, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.requests import Request
from starlette.responses import Response, FileResponse
from sqlalchemy.orm import Session, aliased, joinedload, selectinload
from sqlalchemy import func, cast, Date, or_, desc, and_, case
import jwt

from app.core.config import *
from app.core.security import *
from app.core.dependencies import *
from app.core.dependencies import (
    _sellable_products_query,
    _get_sellable_product,
    _has_product_variants,
    _get_default_variant,
)
from app.services.product_service import (
    _sync_parent_stock_from_variants,
    detect_image_type,
    cleanup_orphaned_product_image,
)
from app.services.order_service import (
    _restore_order_item_inventory,
    _refresh_order_status,
    format_order_response,
)
from app.services.cart_service import (
    get_or_create_cart,
    build_cart_response,
)
from app.services.wishlist_service import (
    get_or_create_wishlist,
)
from app.services.seller_service import (
    _record_return_event,
    _return_payload,
    _serialize_return,
    _change_replacement_stock,
)
from app.services.homepage_service import (
    init_homepage_sections,
    serialize_public_product_model,
    serialize_category_model,
    serialize_homepage_section,
    check_has_unpublished_changes,
)
from app.db.session import get_db
from app.models import *
from app.schemas import *
from notifications import send_seller_notification, send_support_reply_notification
import search_sync
import search_service

logger = logging.getLogger(__name__)

router = APIRouter()



@router.post("/api/checkout/summary", response_model=CheckoutSummaryResponse)
def get_checkout_summary(
    payload: CheckoutSummaryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calculate authoritative checkout totals grouped by seller with inventory validation (BUYER only)."""
    if current_user.role != "BUYER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Checkout is restricted to customer accounts with the BUYER role.",
        )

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

    shipping_fee = Decimal("0.00")
    discount_amount = Decimal("0.00")
    applied_coupon_code = None
    applied_coupon_seller_id = None

    if payload.coupon_code and payload.coupon_code.strip():
        c_code = payload.coupon_code.strip().upper()
        matching_coupons = (
            db.query(SellerCoupon)
            .filter(func.upper(SellerCoupon.code) == c_code, SellerCoupon.is_active == True)
            .all()
        )
        if not matching_coupons:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid or inactive coupon code '{payload.coupon_code.strip()}'.",
            )
        
        target_coupon = next((c for c in matching_coupons if c.seller_id in seller_map), None)
        if not target_coupon:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Coupon '{c_code}' is not applicable to any items from this seller.",
            )

        now = datetime.now(timezone.utc)
        if target_coupon.valid_from:
            vf = target_coupon.valid_from if target_coupon.valid_from.tzinfo else target_coupon.valid_from.replace(tzinfo=timezone.utc)
            if now < vf:
                raise HTTPException(status_code=400, detail="This coupon is not active yet.")
        if target_coupon.valid_until:
            vu = target_coupon.valid_until if target_coupon.valid_until.tzinfo else target_coupon.valid_until.replace(tzinfo=timezone.utc)
            if now > vu:
                raise HTTPException(status_code=400, detail="This coupon has expired.")
        if target_coupon.usage_limit is not None and (target_coupon.used_count or 0) >= target_coupon.usage_limit:
            raise HTTPException(status_code=400, detail="This coupon has reached its maximum redemption limit.")

        seller_subtotal = Decimal(str(sum(i.subtotal for i in seller_map[target_coupon.seller_id])))
        min_req = Decimal(str(target_coupon.min_order_value or 0))
        if seller_subtotal < min_req:
            raise HTTPException(
                status_code=400,
                detail=f"Minimum order value of ₹{min_req:.2f} from {seller_shop_names[target_coupon.seller_id]} required for this coupon.",
            )

        if (target_coupon.discount_type or "").upper() == "FIXED":
            disc = min(Decimal(str(target_coupon.discount_value)), seller_subtotal)
        else:
            disc = (seller_subtotal * Decimal(str(target_coupon.discount_value))) / Decimal("100")
            if target_coupon.max_discount_amount is not None:
                disc = min(disc, Decimal(str(target_coupon.max_discount_amount)))

        disc = round(disc, 2)
        discount_amount = disc
        applied_coupon_code = target_coupon.code
        applied_coupon_seller_id = target_coupon.seller_id

    groups: list[CheckoutSellerGroup] = []
    for s_id, s_items in seller_map.items():
        g_subtotal = sum(i.subtotal for i in s_items)
        g_disc = float(discount_amount) if s_id == applied_coupon_seller_id else 0.0
        g_coupon = applied_coupon_code if s_id == applied_coupon_seller_id else None
        groups.append(
            CheckoutSellerGroup(
                seller_id=s_id,
                store_name=seller_shop_names[s_id],
                items=s_items,
                group_subtotal=float(round(Decimal(str(g_subtotal)), 2)),
                group_shipping=0.0,
                group_discount=g_disc,
                coupon_applied=g_coupon,
            )
        )

    final_total = max(Decimal("0.00"), grand_subtotal + shipping_fee - discount_amount)

    return CheckoutSummaryResponse(
        groups=groups,
        item_count=total_items,
        subtotal=float(round(grand_subtotal, 2)),
        shipping_fee=float(round(shipping_fee, 2)),
        discount_amount=float(round(discount_amount, 2)),
        total=float(round(final_total, 2)),
        cod_eligible_all=cod_eligible_all,
        coupon_code=applied_coupon_code,
        coupon_seller_id=applied_coupon_seller_id,
        coupon_discount=float(discount_amount),
    )


@router.post("/api/checkout/apply-coupon", response_model=ApplyCouponResponse)
def validate_and_apply_coupon(
    payload: ApplyCouponRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Validate seller coupon against the user's active checkout cart or direct buy item."""
    summary_req = CheckoutSummaryRequest(
        direct_buy_item=payload.direct_buy_item,
        coupon_code=payload.code,
    )
    summary = get_checkout_summary(summary_req, current_user, db)
    if not summary.coupon_code or summary.discount_amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Coupon could not be applied.",
        )

    return ApplyCouponResponse(
        valid=True,
        code=summary.coupon_code,
        seller_id=summary.coupon_seller_id or 0,
        discount_amount=summary.discount_amount,
        message=f"Coupon {summary.coupon_code} applied successfully! You save ₹{summary.discount_amount:.2f}.",
    )
