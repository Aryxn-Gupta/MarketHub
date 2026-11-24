# MarketHub Product Pricing Architecture Audit & Correction Report

## Executive Summary

An architectural audit of MarketHub identified core inconsistencies between parent-level product pricing and variant-level SKU pricing across the storefront, Seller Dashboard, Admin moderation flows, Meilisearch indexing, Cart, and Checkout.

Historically, parent `products.price` was treated as an independent selling price even when active product variants were defined. This caused edge cases where:
1. Multi-variant products leaked parent prices on listing pages or during checkout.
2. Single-variant products forced users through redundant variant selectors or duplicated price displays.
3. Promotional deals applied at the product or variant level were not consistently isolated.
4. Legacy cart and checkout pricing snapshots lacked uniform server-side recalculation rules.

This implementation successfully refactors and unifies the pricing architecture across MarketHub according to the mandated business rules without deleting legacy database columns, preserving full backward compatibility, passing all 14 regression test scenarios, and ensuring clean frontend production builds.

---

## 1. Existing Pricing Architecture vs. Corrected Rules

### A. Prior Architecture Deficiencies
* **Ambiguous Source of Truth**: The database schema retained `Product.price` as a non-null numeric column alongside `ProductVariant.price`. For multi-variant products, `Product.price` was frequently read as a flat fallback or overridden unpredictably.
* **Redundant Variant Selection for Single-SKU Products**: Products having exactly 1 child variant still rendered option chips and could trigger false selection errors if a buyer did not actively select the only existing option.
* **Lack of Range Aggregation in Public APIs**: Storefront APIs returned only a single scalar `price` without explicit `min_price`, `max_price`, `has_variants`, or `variant_count` fields, forcing frontends to guess whether a product had multiple purchasable tiers.
* **Search Synchronization Gaps**: The Meilisearch document builder did not aggregate variant price bounds (`min_variant_price` / `max_variant_price`), indexing either a stale parent price or an arbitrary variant price.
* **Admin Mutation Desynchronization**: Admin variant updates in `backend/app/api/routes/admin.py` failed to sync parent stock and price bounds, or enqueue Meilisearch document re-indexing.

### B. Corrected Pricing Rules

| Product Configuration | Price Source of Truth | Display on Listing Card | Display on PDP | Cart / Checkout Behavior |
| :--- | :--- | :--- | :--- | :--- |
| **1. Products WITHOUT Variants** (`variant_count == 0`) | Parent `Product.price` and `specifications['mrp']`. | Standard single selling price `₹X` with genuine MRP discount if applicable. | Standard single selling price `₹X`. Uses parent stock and availability. | Direct cart addition with `product_id`, `variant_id = None`. |
| **2. Products WITH Multiple Variants** (`variant_count > 1`) | Individual `ProductVariant.price`, `mrp`, SKU, and stock. | Formatted price range: `₹min – ₹max` (or `From ₹min`). | Displays the selected variant's authoritative price. Shows `Available options: ₹min – ₹max` range indicator. Parent price NEVER overrides variant price. | Line items strictly bind `variant_id`. Unit price is variant price (or variant promotional deal). |
| **3. Products with ONE Child Variant** (`variant_count == 1`) | Sole child variant's `ProductVariant.price`, `mrp`, and stock. | Single selling price of the child variant. | Single selling price of the child variant. No redundant variant selection chips rendered. | Automatically resolves and binds the child variant `variant_id` even if the buyer did not pass it. |

---

## 2. Global Price Synchronization Flow

The end-to-end synchronization pipeline guarantees that whenever a price or inventory level changes anywhere in MarketHub, the update propagates authoritatively:

```mermaid
flowchart TD
    subgraph Mutations [Price & Variant Mutations]
        A1[Seller Dashboard / API] --> M1[Mutation Transaction]
        A2[Admin Dashboard / API] --> M1
        A3[Order Placement / Cancellation] --> M1
    end

    subgraph ServiceLayer [Business Logic & Sync]
        M1 --> S1[_sync_parent_stock_from_variants]
        M1 --> S2[_sync_parent_price_from_variants]
        M1 --> S3[offer_service.get_effective_pricing]
        S1 & S2 --> DB[(PostgreSQL Database)]
        M1 --> Q1[search_sync.enqueue_product_sync]
    end

    subgraph Indexing [Meilisearch Engine]
        Q1 --> DOC[product_document._format_row_to_document]
        DOC --> MEILI[(Meilisearch Storefront Index)]
    end

    subgraph Storefront [Customer Surfaces]
        DB & MEILI --> P1[Product Listing / Search: min_price - max_price]
        DB --> P2[Product Detail Page: Selected Variant Price]
        DB --> C1[Cart: get_effective_pricing Re-evaluation]
        DB --> O1[Checkout: Authoritative Price Snapshot]
    end
```

### Key Synchronization Invariants:
1. **Parent Price Invariant**: When variants exist, `Product.price` is automatically synchronized to the minimum active variant price (`min(active_variants.price)`). Direct attempts to modify `Product.price` on multi-variant items are safely overridden by active variant prices.
2. **Promotional Offer Isolation**: `get_effective_pricing(db, prod, var)` resolves variant-specific deals (`variant_id == var.id`). Product-level deals do not override variant-specific pricing, and variant-specific deals never leak into other variants.
3. **Cart Re-validation**: In `cart_service.py`, whenever a buyer retrieves their cart (`get_user_cart`), every line item is dynamically evaluated with `get_effective_pricing(db, prod, var)`. Stale prices from prior sessions are recalculated before display.
4. **Checkout & Order Snapshot Immutability**: At order placement (`create_customer_order`), prices are re-evaluated in the database transaction and recorded into `OrderItem.price_at_purchase`. Subsequent product or variant price edits leave historical order records completely immutable.

---

## 3. Files Modified & Added

### Backend Architecture
* [`backend/app/schemas/base.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/schemas/base.py):
  - Added `mrp: Money | None = None` to `ProductVariantItem`.
  - Added `min_price: Money | None = None`, `max_price: Money | None = None`, `has_variants: bool = False`, `variant_count: int = 0` to `ProductResponse` and `PublicProductItem`.
* [`backend/app/services/offer_service.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/services/offer_service.py):
  - Refactored `get_effective_pricing` to handle `variant is None` cases by detecting single-variant products and multi-variant bounds automatically, preventing parent price fallback leakage.
* [`backend/app/api/routes/products.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/products.py):
  - Updated `list_public_products` and `get_public_product` to calculate authoritative prices, `min_price`, `max_price`, `has_variants`, and `variant_count` across Rules A.1, A.2, and A.3.
  - Hardened pagination parameters against FastAPI `Query` object types when invoked programmatically.
* [`backend/product_document.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/product_document.py):
  - Augmented the `variant_inventory` subquery to calculate `min_variant_price` and `max_variant_price`.
  - Formatted Meilisearch search documents with `min_price`, `max_price`, `has_variants`, `variant_count`, and variant-authoritative `price`.
* [`backend/app/api/routes/seller.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/seller.py):
  - Updated `get_seller_product` and `update_seller_product` to populate `min_price`, `max_price`, `has_variants`, and `variant_count` in `ProductResponse`.
* [`backend/app/api/routes/admin.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/admin.py):
  - Added `_sync_parent_stock_from_variants`, `_sync_parent_price_from_variants`, and `search_sync.enqueue_product_sync` across admin variant creation, editing, and deletion endpoints.

### Frontend Architecture
* [`src/types/product.ts`](file:///c:/Users/Asus/Desktop/MarketHub/src/types/product.ts):
  - Added `mrp?: number | null` to `ProductVariant`.
  - Added `min_price?: number | null`, `max_price?: number | null`, `has_variants?: boolean`, `variant_count?: number` to `PublicProduct`.
* [`src/components/ProductCard.tsx`](file:///c:/Users/Asus/Desktop/MarketHub/src/components/ProductCard.tsx):
  - Enhanced listing price display: Multi-variant products render a clear price range (`₹min – ₹max` or `From ₹min`), while single-variant and variant-less products render exact prices.
* [`src/pages/buyer/ProductDetailPage.tsx`](file:///c:/Users/Asus/Desktop/MarketHub/src/pages/buyer/ProductDetailPage.tsx):
  - Conditioned variant option buttons to only render when `product.variants.length > 1`.
  - Automatically binds single child variants (`variant_count === 1`) to cart and checkout without redundant UI chips.
  - Added `pdp-price-range-callout` to display overall variant options price range alongside selected variant price.

### Test Suites
* [`backend/tests/test_pricing_architecture.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/tests/test_pricing_architecture.py):
  - 14 comprehensive regression test scenarios verifying the full pricing lifecycle.

---

## 4. Test Verification & Evidence

### Regression Suite Results (`backend/tests/test_pricing_architecture.py`)
All 14 mandated regression test scenarios were executed against an in-memory SQLite database session and passed:

| # | Test Scenario | Verified Invariant | Status |
| :---: | :--- | :--- | :---: |
| 1 | `test_scenario_01_product_without_variants` | Parent price and MRP are source of truth; `has_variants = False`, `variant_count = 0`. | **PASSED** |
| 2 | `test_scenario_02_product_with_one_variant` | Single variant price is authoritative; no redundant selection; auto-binds to cart with variant SKU & ID. | **PASSED** |
| 3 | `test_scenario_03_product_with_multiple_variants` | Multi-variant price range calculated from eligible variants; parent price never overrides variant prices. | **PASSED** |
| 4 | `test_scenario_04_parent_price_changed` | Price edit on variant-less product immediately propagates to listing and PDP. | **PASSED** |
| 5 | `test_scenario_05_variant_price_changed` | Editing variant price updates PDP, listing range, and cart for that specific variant. | **PASSED** |
| 6 | `test_scenario_06_variant_stock_changed` | Variant stock updates properly synchronize parent stock and available inventory. | **PASSED** |
| 7 | `test_scenario_07_parent_stock_zero_but_variant_stock_available` | Zero parent stock with available variant stock keeps product purchasable and in stock. | **PASSED** |
| 8 | `test_scenario_08_product_offer_changed` | Active product deal updates effective price on PDP and cart; reverts upon expiry. | **PASSED** |
| 9 | `test_scenario_09_variant_specific_offer_isolation` | Variant-specific offer isolates strictly to target variant and does not leak to other variants. | **PASSED** |
| 10 | `test_scenario_10_product_deactivated` | Deactivated product is excluded from storefront listing, PDP (404), and cart addition. | **PASSED** |
| 11 | `test_scenario_11_variant_deactivated` | Deactivated variant excluded from public range and cannot be purchased; active variants remain buyable. | **PASSED** |
| 12 | `test_scenario_12_price_changed_after_item_added_to_cart` | Price modified after cart addition dynamically re-evaluates authoritative price on cart fetch. | **PASSED** |
| 13 | `test_scenario_13_price_changed_before_checkout` | Order creation validates and applies current authoritative price at checkout time. | **PASSED** |
| 14 | `test_scenario_14_existing_order_price_snapshot_preserved` | Historical `OrderItem.price_at_purchase` snapshot remains frozen after product price changes. | **PASSED** |

### Complementary PDP Audit Suite (`backend/tests/test_pdp_deep_audit.py`)
The 6-stage functional PDP test suite was re-run to confirm zero regressions:
* `test_pdp_product_information_and_lifecycle`: **PASSED**
* `test_pdp_parent_variants_and_pricing_isolation`: **PASSED**
* `test_pdp_pricing_offers_and_cross_surface_consistency`: **PASSED**
* `test_pdp_user_interactions_delivery_reviews_inquiries`: **PASSED**
* `test_pdp_cart_and_checkout_integration_and_stock_validation`: **PASSED**
* `test_seller_to_pdp_synchronization_and_visibility`: **PASSED**

### Frontend TypeScript & Vite Production Build
* Executed `npm run build` (`tsc -b && vite build`):
  - 158 modules transformed.
  - Zero TypeScript diagnostic errors (`TS1005`, `TS2339`, etc.).
  - Production bundles generated cleanly in **493ms**.

---

## 5. Remaining Limitations & Recommendations

1. **Database Column Retention**:
   - As mandated, existing database columns (`products.price`, `products.stock_quantity`) were preserved to prevent migration failures and preserve backward compatibility with external integrations.
   - *Recommendation*: In a future major release, an Alembic migration could designate `products.price` as nullable or purely computed if all products are migrated to explicit SKU records.
2. **Meilisearch Async Worker**:
   - In production environments where the `search_sync` worker runs as an outbox daemon, Meilisearch index updates occur asynchronously within milliseconds. Storefront direct database calls (`get_public_product`, `list_public_products`) are immediately authoritative.
3. **Draft Product Moderation**:
   - Newly created seller variants on approved products take effect immediately on existing approved listings. If merchant variant additions require secondary moderation in high-compliance categories, a variant-level moderation status flag can be incorporated.
