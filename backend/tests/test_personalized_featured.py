"""Tests for Personalized Featured Products (Guest vs Authenticated Buyer)."""

from __future__ import annotations

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient

from app.main import app
from app.services.personalized_homepage_service import get_personalized_featured_products


def _make_prod(pid: int, cat_id: int, seller_id: int = 1, name: str | None = None):
    return SimpleNamespace(
        id=pid,
        name=name or f"Product {pid}",
        category_id=cat_id,
        seller_id=seller_id,
        stock_quantity=10,
        is_active=True,
        variants=[],
        category=SimpleNamespace(id=cat_id, name=f"Cat {cat_id}"),
        price=99.0,
        image_url=None,
        description="",
        specifications={},
        is_cod_eligible=True,
        is_returnable=True,
        return_window_days=7,
        warranty_duration=None,
        warranty_details=None,
    )


class TestPersonalizedFeaturedProducts(unittest.TestCase):
    """Verify guest fallback, invalid-token behavior, cart exclusion, repeat-purchase eligibility, and quality preservation."""

    def test_guest_user_returns_global_featured(self) -> None:
        global_prods = [_make_prod(1, 1), _make_prod(2, 2)]
        with patch("app.services.personalized_homepage_service.get_cached_ranking_products", return_value=global_prods):
            res = get_personalized_featured_products(MagicMock(), user_id=None, limit=8)
        self.assertEqual([p.id for p in res], [1, 2])

    def test_cold_start_authenticated_user_falls_back_to_global(self) -> None:
        global_prods = [_make_prod(1, 1), _make_prod(2, 2)]
        with (
            patch("app.services.personalized_homepage_service.get_cached_ranking_products", return_value=global_prods),
            patch("app.services.personalized_homepage_service._collect_user_signals", return_value=({}, set())),
        ):
            res = get_personalized_featured_products(MagicMock(), user_id=42, limit=8)
        self.assertEqual([p.id for p in res], [1, 2])

    def test_excludes_cart_items_but_keeps_past_purchases_and_preserves_quality(self) -> None:
        # Product 10 is in active cart (must be excluded).
        # Product 20 is a past purchase in preferred category 52 (must NOT be excluded).
        # Product 30 is high-quality in preferred category 52.
        # Product 40 is in non-preferred category 3.
        p10 = _make_prod(10, cat_id=52, seller_id=101, name="In-Cart Headphones")
        p20 = _make_prod(20, cat_id=52, seller_id=102, name="Repeat-Purchase Earbuds")
        p30 = _make_prod(30, cat_id=52, seller_id=103, name="High-Quality Studio Headphones")
        p40 = _make_prod(40, cat_id=3, seller_id=104, name="Lamp")
        global_prods = [p40, p10, p30, p20]

        mock_db = MagicMock()
        # Latest version query -> 1
        mock_db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.scalar.return_value = 1
        # Quality scores from HomepageRankingsCache: p30 & p40 have top quality (1.0), p20 has 0.9
        mock_db.query.return_value.filter.return_value.all.side_effect = [
            [(30, 1.0), (40, 1.0), (20, 0.9), (10, 0.9)],  # cache_rows
            [],  # category candidates (already in global_prods)
            [(20, [1.0, 0.0]), (30, [0.95, 0.05]), (40, [0.0, 1.0])],  # ProductEmbedding rows
        ]

        with (
            patch("app.services.personalized_homepage_service.get_cached_ranking_products", return_value=global_prods),
            patch("app.services.personalized_homepage_service._collect_user_signals", return_value=({10: 2.0, 20: 3.0}, {10})),
            patch("app.services.personalized_homepage_service._build_user_preference_profile", return_value=([1.0, 0.0], {52: 1.0})),
        ):
            res = get_personalized_featured_products(mock_db, user_id=7, limit=4)

        result_ids = [p.id for p in res]
        # Cart item 10 must be excluded
        self.assertNotIn(10, result_ids)
        # Past purchase 20 must remain eligible
        self.assertIn(20, result_ids)
        # Preferred category 52 items (20, 30) rank above non-preferred category 3 item (40)
        self.assertLess(result_ids.index(30), result_ids.index(40))
        self.assertLess(result_ids.index(20), result_ids.index(40))

    def test_homepage_endpoint_invalid_token_falls_back_to_guest_200(self) -> None:
        client = TestClient(app)
        with patch("app.api.routes.homepage.get_automatic_homepage_sections", return_value=[]) as mock_sections:
            resp = client.get(
                "/api/homepage",
                headers={"Authorization": "Bearer invalid.expired.jwt.token"},
            )
        self.assertEqual(resp.status_code, 200)
        mock_sections.assert_called_once()
        self.assertIsNone(mock_sections.call_args.kwargs.get("current_user_id"))


if __name__ == "__main__":
    unittest.main()
