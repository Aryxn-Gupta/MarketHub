# MarketHub Phase 2: Return Deduction Rule Correction Report

**Date:** November 23, 2026  
**Status:** COMPLETE (100% PASS)  
**Branch:** `refactor/codebase-cleanup`  
**Database:** PostgreSQL 17.8 (`markethub`) & SQLite (Test Environment)  
**Scope:** Phase 2 Sales Aggregation & Ranking Engine — Return & Refund Deduction Correction  

---

## 1. Executive Summary & Root Cause Analysis

### The Issue
In the initial Phase 2 implementation, sales aggregation queries deducted returned units whenever `ReturnRequest.status == 'APPROVED'`. 
Inspection of the actual MarketHub application workflow revealed that `ReturnRequest.status == 'APPROVED'` is **not** a terminal completed state:
- When a buyer submits a return request, the seller can accept it (`ACCEPTED`).
- Reverse logistics proceeds through `PICKUP_IN_PROGRESS` (scheduled, in transit) until delivered to the seller (`RECEIVED`).
- The seller performs inspection (`INSPECTION`).
- If inspection passes, the seller sets `ReturnRequest.status = 'APPROVED'` and creates a `RefundRequest` with initial status `'REQUESTED'`.
- At this point, the return has been inspected/approved, but financial disbursement or customer settlement is **not completed**.
- The actual return/refund lifecycle completes only when the Platform Administrator confirms disbursement (`RefundRequest.status = 'PROCESSED'`) or the return request reaches a terminal completed status (`ReturnRequest.status = 'COMPLETED'`).

### The Correction
The ranking aggregation engine has been updated so that returned quantities are deducted from ranking sales **ONLY after the return/refund lifecycle is actually completed**. Approved, accepted, scheduled, in-transit, inspection-pending, or rejected returns result in **zero deduction**.

---

## 2. Real Application Workflow & Actual Terminal Statuses

Inspection of `backend/app/api/routes/orders.py`, `backend/app/api/routes/seller.py`, `backend/app/api/routes/admin.py`, and `backend/app/services/seller_service.py` confirmed the exact status progression:

### Return Lifecycle States:
1. `PENDING`: Return requested by buyer. (**No deduction**)
2. `ACCEPTED`: Seller/Admin approved the return for reverse pickup. (**No deduction**)
3. `PICKUP_IN_PROGRESS`: Reverse shipment scheduled or in transit (`ReturnPickup.status` in `SCHEDULED`, `ASSIGNED`, `PICKED_UP`, `IN_TRANSIT`). (**No deduction**)
4. `RECEIVED`: Package delivered to seller facility (`ReturnPickup.status == 'DELIVERED_TO_SELLER'`). (**No deduction**)
5. `INSPECTION`: Seller inspection in progress. (**No deduction**)
6. `REJECTED`: Inspection failed or seller/admin declined (`inspection_passed == False`). (**No deduction**)
7. `APPROVED`: Inspection passed (`inspection_passed == True`). `RefundRequest` generated in `REQUESTED` status. (**No deduction until refund is processed**)
8. **COMPLETED / PROCESSED**:
   - `ReturnRequest.status == 'COMPLETED'`
   - `ReturnRequest.status == 'PROCESSED'`
   - `ReturnRequest.status == 'APPROVED' AND RefundRequest.status == 'PROCESSED'`
   - **This is the ONLY state where returned units are deducted from verified sales.**

### Refund Lifecycle States:
1. `REQUESTED`: Initial state created after inspection passes.
2. `APPROVED`: Admin approved disbursement, awaiting gateway dispatch.
3. **`PROCESSED`**: Terminal state — admin verified financial disbursement with live gateway confirmation (`stripe`, `razorpay`, or transaction reference).

---

## 3. Aggregation Logic & Deduplication Protection

### 3.1 Completed Returns Subquery (`get_verified_sales_query`)
In `backend/app/services/ranking_service.py`:
```python
# 1. Completed return requests (linked to optional refund)
completed_returns_sub = (
    select(
        ReturnRequest.order_item_id.label("item_id"),
        func.coalesce(func.sum(ReturnRequest.quantity), 0).label("returned_units"),
    )
    .outerjoin(
        RefundRequest,
        RefundRequest.return_request_id == ReturnRequest.id,
    )
    .where(
        or_(
            ReturnRequest.status.in_(("COMPLETED", "PROCESSED")),
            and_(
                ReturnRequest.status == "APPROVED",
                RefundRequest.status == "PROCESSED",
            ),
        )
    )
    .group_by(ReturnRequest.order_item_id)
    .subquery()
)
```

### 3.2 Standalone Refunds Subquery (Zero Double-Deduction Guarantee)
```python
# 2. Standalone completed refunds (where return_request_id is NULL)
# Strictly excludes any order_item that has a ReturnRequest to eliminate double counting
standalone_refunds_sub = (
    select(
        RefundRequest.order_item_id.label("item_id"),
        func.coalesce(
            func.sum(
                case(
                    (
                        OrderItem.price_at_purchase > 0,
                        func.cast(
                            func.floor(RefundRequest.amount / OrderItem.price_at_purchase),
                            Integer,
                        ),
                    ),
                    else_=OrderItem.quantity,
                )
            ),
            0,
        ).label("refunded_units"),
    )
    .join(OrderItem, OrderItem.id == RefundRequest.order_item_id)
    .where(
        RefundRequest.return_request_id.is_(None),
        RefundRequest.status == "PROCESSED",
        ~RefundRequest.order_item_id.in_(
            select(ReturnRequest.order_item_id)
        ),
    )
    .group_by(RefundRequest.order_item_id)
    .subquery()
)
```

### 3.3 Guarantees Enforced:
1. **Never Deducts Twice:** Because `RefundRequest.return_request_id` has a unique constraint, a `ReturnRequest` is joined with at most one `RefundRequest`. If `ReturnRequest.status == 'COMPLETED'` and `RefundRequest.status == 'PROCESSED'`, it is grouped on `ReturnRequest.order_item_id` and counted **once**.
2. **Partial Return Accuracy:** If an order item had 4 units and 1 unit is returned, `ReturnRequest.quantity == 1` is deducted, yielding exactly 3 net units.
3. **No Event Duplication:** `ReturnTrackingEvent` records are independent timeline events and do not duplicate `ReturnRequest` rows.
4. **Standalone Refund Isolation:** Standalone refunds with `return_request_id IS NULL` only apply to items without any `ReturnRequest`, preventing cross-record duplication.

---

## 4. Popular Ranking Penalty Correction

In `calculate_popular_scores` (`backend/app/services/ranking_service.py`):
Previously, the return ratio penalty queried `ReturnRequest.status == 'APPROVED'`. This has been updated to use the exact same completed return criteria:
```python
returns_rows = (
    db.query(
        OrderItem.product_id,
        func.coalesce(func.sum(ReturnRequest.quantity), 0),
    )
    .join(ReturnRequest, ReturnRequest.order_item_id == OrderItem.id)
    .outerjoin(RefundRequest, RefundRequest.return_request_id == ReturnRequest.id)
    .filter(
        or_(
            ReturnRequest.status.in_(("COMPLETED", "PROCESSED")),
            and_(
                ReturnRequest.status == "APPROVED",
                RefundRequest.status == "PROCESSED",
            ),
        ),
        ReturnRequest.created_at >= t90_filter,
    )
    .group_by(OrderItem.product_id)
    .all()
)
```
- Approved-but-incomplete returns do **not** penalize a product's Popular Picks ranking.
- Only genuinely completed returns apply the return ratio penalty.

---

## 5. Exact Files Changed

1. `backend/app/services/ranking_service.py`:
   - Updated `get_verified_sales_query`: Replaced `ReturnRequest.status == 'APPROVED'` with `completed_returns_sub` (requiring `COMPLETED`/`PROCESSED` or `APPROVED` with `RefundRequest.status == 'PROCESSED'`) and `standalone_refunds_sub`.
   - Updated `calculate_popular_scores`: Replaced `ReturnRequest.status == 'APPROVED'` with completed return lifecycle filter.
   - Added imports for `Integer` and `RefundRequest`.

2. `backend/tests/test_homepage_ranking_engine.py`:
   - Updated `test_sales_eligibility_return_deductions_and_unit_cap` to test completed returns.
   - Added 10 dedicated test functions for all required return lifecycle states.
   - Added test for Popular Picks return ratio penalty using completed returns only.

---

## 6. Verification & Test Results

### 6.1 Ranking Engine Test Suite (`backend/tests/test_homepage_ranking_engine.py`)
All 22 automated tests passed:
```text
backend/tests/test_homepage_ranking_engine.py::test_sales_eligibility_cod_only_when_delivered PASSED [  4%]
backend/tests/test_homepage_ranking_engine.py::test_sales_eligibility_prepaid_paid_and_fulfillment PASSED [  9%]
backend/tests/test_homepage_ranking_engine.py::test_sales_eligibility_excludes_cancelled_orders_and_items PASSED [ 13%]
backend/tests/test_homepage_ranking_engine.py::test_sales_eligibility_return_deductions_and_unit_cap PASSED [ 18%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_1_requested_no_deduction PASSED [ 22%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_2_approved_no_deduction_until_completion PASSED [ 27%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_3_pickup_scheduled_no_deduction PASSED [ 31%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_4_in_transit_no_deduction PASSED [ 36%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_5_inspection_pending_no_deduction PASSED [ 40%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_6_rejected_no_deduction PASSED [ 45%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_7_completed_full_return_deduction PASSED [ 50%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_8_completed_partial_return_deduction PASSED [ 54%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_9_duplicate_status_transitions_no_double_deduction PASSED [ 59%]
backend/tests/test_homepage_ranking_engine.py::test_return_lifecycle_10_return_and_refund_overlap_no_double_deduction PASSED [ 63%]
backend/tests/test_homepage_ranking_engine.py::test_popular_return_ratio_penalty_uses_completed_returns_only PASSED [ 68%]
backend/tests/test_homepage_ranking_engine.py::test_trending_formula_scoring PASSED [ 72%]
backend/tests/test_homepage_ranking_engine.py::test_popular_scoring_and_trending_deduplication PASSED [ 77%]
backend/tests/test_homepage_ranking_engine.py::test_featured_products_category_diversity_interleaving PASSED [ 81%]
backend/tests/test_homepage_ranking_engine.py::test_request_time_exclusion_drops_suspended_or_out_of_stock PASSED [ 86%]
backend/tests/test_homepage_ranking_engine.py::test_cold_start_fallback_when_cache_empty PASSED [ 90%]
backend/tests/test_homepage_ranking_engine.py::test_atomic_versioned_cache_refresh PASSED [ 95%]
backend/tests/test_homepage_ranking_engine.py::test_advisory_lock_lifecycle PASSED [100%]

============================= 22 passed in 3.09s ==============================
```

### 6.2 Full Backend Regression Test Suite (`pytest backend/tests/`)
```text
======================= 131 passed, 17 skipped in 7.49s =======================
```
*(131 passed, 17 skipped for optional external Meilisearch server. Zero regressions across the entire platform).*

### 6.3 Live PostgreSQL Execution Verification
Executed against PostgreSQL 17.8 (`markethub`):
```text
1. Checking Advisory Lock...
Advisory lock acquired.
Advisory lock released.
2. Checking verified sales query with corrected return deduction...
Verified sales rows (last 30d): 109
3. Refreshing rankings cache...
Refresh stats: {'version': 2, 'trending_count': 30, 'popular_count': 30, 'featured_count': 30}
4. Testing get_cached_ranking_products...
Trending items: 8
Popular items: 8
Featured items: 8
ALL LIVE POSTGRESQL VERIFICATIONS PASSED!
```

### 6.4 Historical Order & Database Integrity
```text
DB verification: Orders=158, OrderItems=189, Returns=8, Refunds=6
```
Historical orders, order items, returns, and refunds are 100% intact and unchanged.

---

## 7. Blockers & Constraints

- **Blockers:** NONE. The existing database schema (`ReturnRequest.quantity`, `ReturnRequest.status`, `RefundRequest.return_request_id`, `RefundRequest.status`) completely and reliably supports tracking completed returns without any schema modifications.
- **Business Workflow:** No modification was made to return or refund business workflows.
- **Phase 3:** Phase 3 has NOT been started.
