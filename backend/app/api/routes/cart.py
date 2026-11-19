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


@router.get("/api/cart", response_model=CartResponse)
def get_user_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated buyer's persistent shopping cart."""
    cart = get_or_create_cart(current_user.id, db)
    return build_cart_response(cart, db)


@router.post("/api/cart", response_model=CartResponse)
@router.post("/api/cart/items", response_model=CartResponse)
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


@router.patch("/api/cart/items/{item_id}", response_model=CartResponse)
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


@router.delete("/api/cart/items/{item_id}", response_model=CartResponse)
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


@router.delete("/api/cart", response_model=CartResponse)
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


@router.post("/api/cart/sync", response_model=CartResponse)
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
