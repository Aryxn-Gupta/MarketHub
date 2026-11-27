"""Personalized Featured Products Ranking Service for Authenticated Users.

Keeps the global Featured Products quality score intact while adding a personal
relevance layer derived from the authenticated buyer's own Cart, Wishlist, and
Past Orders (using existing 768-dimensional ProductEmbedding vectors).

Design Guarantees:
- Guest users (or authenticated users with no history) receive the global
  Featured Products list unchanged.
- No per-user in-memory cache (multi-worker safe; relies on indexed SQL queries
  and existing HomepageRankingsCache).
- Active Cart items are excluded from recommendations; past purchases are NOT
  permanently excluded so repeat-purchase items remain eligible.
- Existing Featured quality scores from HomepageRankingsCache are preserved as
  the quality backbone (55% quality + 45% personal relevance).
"""

from __future__ import annotations

from collections import defaultdict
import logging
import math
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.cart import Cart, CartItem
from app.models.homepage import HomepageRankingsCache
from app.models.order import Order, OrderItem
from app.models.product import Product, ProductEmbedding
from app.models.wishlist import Wishlist, WishlistItem
from app.services.ranking_service import get_cached_ranking_products
from embeddings import cosine_similarity

try:
    from app.search.product_visibility import effective_product_stock, public_product_filters
except ImportError:
    from product_visibility import effective_product_stock, public_product_filters

logger = logging.getLogger("markethub.personalized_homepage")

_WEIGHT_ORDER = 3.0
_WEIGHT_CART = 2.0
_WEIGHT_WISHLIST = 1.5


def _collect_user_signals(
    db: Session,
    user_id: int,
) -> tuple[Dict[int, float], Set[int]]:
    """Return (product_weight_map, active_cart_product_ids) for a buyer.

    Cart items are returned both as preference signals and in the exclusion set.
    Past purchases are included as signals without permanent exclusion.
    """
    signal_weights: Dict[int, float] = defaultdict(float)
    cart_pids: Set[int] = set()

    # 1. Active Cart Items (weight 2.0 + excluded from recommendations)
    cart_rows = (
        db.query(CartItem.product_id)
        .join(Cart, Cart.id == CartItem.cart_id)
        .filter(Cart.user_id == user_id)
        .all()
    )
    for (pid,) in cart_rows:
        if pid is not None:
            cart_pids.add(int(pid))
            signal_weights[int(pid)] += _WEIGHT_CART

    # 2. Wishlist Items (weight 1.5)
    wish_rows = (
        db.query(WishlistItem.product_id)
        .join(Wishlist, Wishlist.id == WishlistItem.wishlist_id)
        .filter(Wishlist.user_id == user_id)
        .all()
    )
    for (pid,) in wish_rows:
        if pid is not None:
            signal_weights[int(pid)] += _WEIGHT_WISHLIST

    # 3. Past Non-Cancelled Orders (weight 3.0; not excluded for repeat purchases)
    order_rows = (
        db.query(OrderItem.product_id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(
            Order.buyer_id == user_id,
            Order.status != "CANCELLED",
        )
        .order_by(Order.created_at.desc(), OrderItem.id.desc())
        .limit(50)
        .all()
    )
    for (pid,) in order_rows:
        if pid is not None:
            signal_weights[int(pid)] += _WEIGHT_ORDER

    return dict(signal_weights), cart_pids


def _build_user_preference_profile(
    db: Session,
    signal_weights: Dict[int, float],
) -> tuple[Optional[List[float]], Dict[int, float]]:
    """Build normalized 768-dim user preference vector and category affinity map."""
    if not signal_weights:
        return None, {}

    signal_pids = list(signal_weights.keys())

    # Category affinity from interacted products
    cat_rows = (
        db.query(Product.id, Product.category_id)
        .filter(Product.id.in_(signal_pids))
        .all()
    )
    raw_cat_scores: Dict[int, float] = defaultdict(float)
    for pid, cid in cat_rows:
        if cid is not None:
            raw_cat_scores[int(cid)] += signal_weights.get(int(pid), 1.0)

    max_cat = max(raw_cat_scores.values(), default=0.0)
    cat_affinity: Dict[int, float] = (
        {cid: round(score / max_cat, 4) for cid, score in raw_cat_scores.items()}
        if max_cat > 0
        else {}
    )

    # Weighted average of precomputed 768-dim embeddings
    emb_rows = (
        db.query(ProductEmbedding.product_id, ProductEmbedding.embedding)
        .filter(ProductEmbedding.product_id.in_(signal_pids))
        .all()
    )

    pref_vec: Optional[List[float]] = None
    total_w = 0.0
    for pid, vec in emb_rows:
        if not vec or not isinstance(vec, (list, tuple)):
            continue
        w = signal_weights.get(int(pid), 1.0)
        if w <= 0:
            continue
        if pref_vec is None:
            pref_vec = [0.0] * len(vec)
        if len(vec) != len(pref_vec):
            continue
        for idx, val in enumerate(vec):
            pref_vec[idx] += float(val) * w
        total_w += w

    if pref_vec is not None and total_w > 0:
        norm = math.sqrt(sum(v * v for v in pref_vec))
        if norm > 1e-9:
            pref_vec = [v / norm for v in pref_vec]
        else:
            pref_vec = None

    return pref_vec, cat_affinity


def get_personalized_featured_products(
    db: Session,
    user_id: Optional[int],
    limit: int = 8,
) -> List[Product]:
    """Return Featured Products for either guest (global) or authenticated user.

    Preserves existing Featured quality scores from HomepageRankingsCache and layers
    personal semantic + category relevance on top for authenticated buyers.
    """
    global_featured = get_cached_ranking_products(db, "featured", limit=max(limit * 4, 32))
    if user_id is None:
        return global_featured[:limit]

    try:
        signal_weights, cart_pids = _collect_user_signals(db, user_id)
    except Exception as exc:
        logger.warning("Failed to collect user signals for user_id=%s: %s", user_id, exc)
        return global_featured[:limit]

    if not signal_weights:
        return global_featured[:limit]

    pref_vec, cat_affinity = _build_user_preference_profile(db, signal_weights)
    if pref_vec is None and not cat_affinity:
        return global_featured[:limit]

    # Load existing global featured quality scores from HomepageRankingsCache
    latest_ver = (
        db.query(HomepageRankingsCache.version)
        .filter(HomepageRankingsCache.section_key == "featured")
        .order_by(HomepageRankingsCache.version.desc())
        .limit(1)
        .scalar()
    )
    quality_scores: Dict[int, float] = {}
    if latest_ver is not None:
        cache_rows = (
            db.query(HomepageRankingsCache.product_id, HomepageRankingsCache.score)
            .filter(
                HomepageRankingsCache.section_key == "featured",
                HomepageRankingsCache.version == latest_ver,
            )
            .all()
        )
        raw_scores = {int(pid): float(sc or 0.0) for pid, sc in cache_rows}
        max_q = max(raw_scores.values(), default=1.0) or 1.0
        quality_scores = {pid: min(1.0, max(0.0, sc / max_q)) for pid, sc in raw_scores.items()}

    # Build candidate pool: global featured cache + in-stock products from preferred categories
    candidate_map: Dict[int, Product] = {
        p.id: p for p in global_featured if p.id not in cart_pids
    }

    preferred_cids = sorted(cat_affinity.keys(), key=lambda c: -cat_affinity[c])[:4]
    if preferred_cids:
        cat_candidates = (
            db.query(Product)
            .options(joinedload(Product.category), selectinload(Product.variants))
            .filter(
                *public_product_filters(),
                Product.category_id.in_(preferred_cids),
            )
            .order_by(Product.created_at.desc(), Product.id.desc())
            .limit(60)
            .all()
        )
        for p in cat_candidates:
            if p.id not in cart_pids and effective_product_stock(p) > 0:
                candidate_map.setdefault(p.id, p)

    if not candidate_map:
        return global_featured[:limit]

    candidate_pids = list(candidate_map.keys())
    emb_map: Dict[int, Sequence[float]] = {}
    if pref_vec is not None:
        emb_rows = (
            db.query(ProductEmbedding.product_id, ProductEmbedding.embedding)
            .filter(ProductEmbedding.product_id.in_(candidate_pids))
            .all()
        )
        for pid, vec in emb_rows:
            if vec and isinstance(vec, (list, tuple)):
                emb_map[int(pid)] = vec

    # Score candidates: 55% existing quality score (preserved) + 45% personal relevance layer
    scored: List[Tuple[float, int, Product]] = []
    for pid, prod in candidate_map.items():
        # Baseline quality for category candidates not in top-N featured cache
        q_score = quality_scores.get(pid, 0.35 if effective_product_stock(prod) >= 3 else 0.25)

        sim_score = 0.0
        if pref_vec is not None and pid in emb_map:
            raw_sim = cosine_similarity(pref_vec, emb_map[pid])
            sim_score = max(0.0, min(1.0, raw_sim))

        cat_score = cat_affinity.get(prod.category_id, 0.0)
        personal_score = (0.75 * sim_score + 0.25 * cat_score) if pref_vec is not None else cat_score

        combined = round(0.55 * q_score + 0.45 * personal_score, 6)
        scored.append((combined, pid, prod))

    scored.sort(key=lambda row: (-row[0], row[1]))

    # Enforce diversity in top results (max 1 per seller, max 2 per category), relaxing if needed
    selected: List[Product] = []
    deferred: List[Product] = []
    seller_counts: Dict[int, int] = defaultdict(int)
    cat_counts: Dict[int, int] = defaultdict(int)

    for _score, _pid, prod in scored:
        if seller_counts[prod.seller_id] < 1 and cat_counts[prod.category_id] < 2:
            seller_counts[prod.seller_id] += 1
            cat_counts[prod.category_id] += 1
            selected.append(prod)
            if len(selected) >= limit:
                break
        else:
            deferred.append(prod)

    if len(selected) < limit:
        for prod in deferred:
            selected.append(prod)
            if len(selected) >= limit:
                break

    return selected[:limit]
