# MarketHub Phase 2 — Standalone Refund Edge Case Investigation

**Date:** 2026-11-23  
**Status:** COMPLETE (READ-ONLY INVESTIGATION)  
**Target:** Edge cases identified in `PHASE_2_FINAL_VERIFICATION_REPORT.md`  
**Execution Mode:** STRICT READ-ONLY. No source code, database schema, live records, migrations, tests, or workflows were modified. Phase 3 has NOT been started.

---

## Executive Summary

During the final safety verification of MarketHub Phase 2 (Sales Aggregation & Homepage Ranking Engine), two specific edge cases regarding standalone refunds were documented in `PHASE_2_FINAL_VERIFICATION_REPORT.md`:

1. **Issue 1:** Standalone refunds are excluded whenever *any* `ReturnRequest` exists for an `OrderItem` via the SQL clause:
   ```python
   ~RefundRequest.order_item_id.in_(select(ReturnRequest.order_item_id))
   ```
2. **Issue 2:** The reliability of deriving returned physical units from monetary `RefundRequest` records using:
   ```python
   func.floor(RefundRequest.amount / OrderItem.price_at_purchase)
   ```
   specifically when multiple partial refunds occur or when refunds represent monetary price concessions rather than physical merchandise returns.

This investigation conducted a deep, empirical code and database audit across `backend/app/models/order.py`, `backend/app/api/routes/orders.py`, `backend/app/api/routes/seller.py`, `backend/app/api/routes/admin.py`, `backend/app/services/ranking_service.py`, Alembic migrations (`0001_baseline_schema.py`, `ada6ba64881e`, `0020_homepage_rankings_cache`), test suites, and live PostgreSQL tables (`order_items`, `orders`, `return_requests`, `refund_requests`).

### Key Investigation Findings

| Investigation Topic | Finding | Architectural Assessment |
| :--- | :--- | :--- |
| **Coexistence of Rejected/Cancelled Returns with Standalone Refunds** | **YES**, they can coexist. A rejected or cancelled `ReturnRequest` and a legitimate standalone `RefundRequest` can both point to the same `OrderItem`. | The current exclusion clause `~RefundRequest.order_item_id.in_(select(ReturnRequest.order_item_id))` is **overly broad**. It drops valid standalone refunds simply because a non-completed/rejected return record exists. |
| **Admin Direct Refund Creation Workflow** | **NO** dedicated Admin UI endpoint exists to arbitrarily create standalone refunds from scratch on delivered items. Admin manages and approves/processes existing refunds via `PATCH /api/admin/refunds/{id}`. | Standalone refunds in current production code only originate from pre-fulfillment cancellations (`orders.py:672`, `seller.py:2457`), which are already excluded from sales volume by fulfillment status filters. |
| **Multiple `RefundRequest` Records per `OrderItem`** | **YES**, multiple `RefundRequest` rows can physically exist for the same `order_item_id` in PostgreSQL (`order_item_id` foreign key is NOT unique). | Application cancellation code has an `existing_ref` guard, but manual scripts, gateway webhooks, or test fixtures can and do insert multiple or unlinked refund rows. |
| **Monetary Concessions vs Returned Merchandise** | Monetary refunds represent concessions, shipping refunds, price appeasements, or dispute settlements just as often as returned merchandise. | A monetary refund does **NOT** inherently indicate that a physical unit was returned to seller inventory. |
| **Database Capability to Reliably Determine Refunded Physical Units** | **CANNOT RELIABLY DETERMINE.** `RefundRequest` has only `amount: Numeric(10,2)`. It lacks `quantity` and classification fields. | Attempting to calculate physical units via `floor(amount / price_at_purchase)` is a mathematical heuristic that fails under split partial refunds (`floor(50/100) + floor(50/100) = 0`) and misclassifies full-amount concessions. |
| **Practical Impact on Live Ranking Today** | **NEGLIGIBLE TODAY.** All customer returns go through `ReturnRequest` (which tracks `quantity` reliably). Pre-fulfillment cancellations are already filtered out by `fulfillment_status != 'CANCELLED'`. | While currently benign in production, this is technical debt that must be addressed when admin price concessions / partial refund features are introduced. |

---

## Part 1 — Issue 1: Exclusion of Standalone Refunds when Any ReturnRequest Exists

### 1.1 The Implemented Query in `ranking_service.py`

In `backend/app/services/ranking_service.py` (lines 152–181), standalone refunds are queried as follows:

```python
# Subquery for standalone completed refunds (where return_request_id is NULL)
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

### 1.2 Purpose of the Clause vs What it Actually Executes

- **Original Developer Intent:** Prevent double-counting. If an order item went through reverse logistics, the physical units are already deducted via `completed_returns_sub` (`func.sum(ReturnRequest.quantity)`). The author wanted to ensure that if a refund was also processed for that return, the ranking engine would not deduct units twice.
- **What the SQL Actually Does:**  
  The subquery `select(ReturnRequest.order_item_id)` selects *every* `order_item_id` that has *any* row in `return_requests`, regardless of its `status` (`PENDING`, `REJECTED`, `CANCELLED`, `DRAFT`, etc.).
  The `~` operator (NOT IN) completely filters out the `order_item_id` from `standalone_refunds_sub`.

### 1.3 Can Rejected or Cancelled Returns Coexist with a Standalone Refund?

**Yes.** In real-world eCommerce operations and MarketHub data models, several valid scenarios cause a rejected or cancelled `ReturnRequest` to coexist with a legitimate standalone refund:

#### Scenario A: Hazardous / Non-Returnable Goods with Appeasement Refund
1. A customer buys an item (e.g., perfume, liquid cosmetic, lithium battery, or fragile glassware) for ₹1,500 (`DELIVERED`).
2. Item arrives shattered or leaking. Customer files a `ReturnRequest` (`POST /api/orders/returns`).
3. Reverse logistics courier cannot ship hazardous/broken glass. The seller or Admin marks the `ReturnRequest` as `REJECTED` (with note: *"Return shipping rejected: item hazardous/damaged glass; do not return"*).
4. Customer escalates to Platform Support. Admin or seller agrees that the buyer should not pay for a ruined product, and issues a full refund directly (`RefundRequest(amount=1500, return_request_id=None, status="PROCESSED")`).
5. **Ranking Engine Behavior:**
   - In `completed_returns_sub`: `ReturnRequest.status == 'REJECTED'`, so 0 units are deducted.
   - In `standalone_refunds_sub`: `order_item_id` is present in `ReturnRequest`, so `~RefundRequest.order_item_id.in_(...)` evaluates to FALSE and drops the refund entirely.
   - **Net Result:** 0 units deducted. The product receives credit for a successful sale, even though the merchandise was destroyed and fully refunded.

#### Scenario B: Buyer Cancels Return Request, Followed by Lost Transit / Merchant Refund
1. Buyer initiates a return request, but cancels it (`CANCELLED`) intending to keep the item.
2. Later, a delivery dispute or latent defect reveals the item was defective or undelivered.
3. Seller/Admin processes a standalone refund.
4. Because the cancelled `ReturnRequest` record remains permanently in the database, the standalone refund is forever barred from ranking deduction.

#### Scenario C: Direct DB Operations or Synthetic Test Fixtures
In `tests/test_seller_dashboard.py` (lines 407–428):
```python
# Seller accepted return:
r = session.patch(f"{BASE_URL}/api/seller/returns/{ret_id}", json={"status": "ACCEPTED", ...})
# Refund Workflow:
ref_req = RefundRequest(
    order_item_id=order_item_a_id,
    seller_id=user_a_id,
    buyer_id=buyer_id_val,
    amount=79.99,
    reason="Returned item processed for full store credit / refund",
    status="REQUESTED"
)
db.add(ref_req)
```
In this test, the developer created a `RefundRequest` directly without setting `return_request_id = ret_id`. This created a live record in PostgreSQL:
- `order_item_id: 1103` has `ReturnRequest id: 757` (`status: 'ACCEPTED'`)
- `order_item_id: 1103` has `RefundRequest id: 160` (`status: 'REQUESTED'`, `return_request_id: None`)

If `RefundRequest #160` transitions to `PROCESSED`, it is completely ignored by `standalone_refunds_sub` because `ReturnRequest #757` exists.

### 1.4 Analysis of Admin Refund Creation Workflows

An inspection of `backend/app/api/routes/admin.py` reveals:
- There is **no endpoint** allowing an Admin to create an arbitrary new `RefundRequest` from the Admin panel UI (e.g., there is no `POST /api/admin/refunds`).
- Admin endpoints for refunds are:
  - `GET /api/admin/refunds` (`list_admin_refunds`): lists refunds with filtering.
  - `PATCH /api/admin/refunds/{refund_id}` (`update_admin_refund_status`): reviews and transitions status (`APPROVED`, `PROCESSED`, `REJECTED`).
  - `POST /api/admin/refunds/{refund_id}/retry-notification` (`retry_refund_notification`).
- Automated `RefundRequest` creation in MarketHub happens only in:
  1. `backend/app/api/routes/orders.py:672`: Buyer cancels an unfulfilled paid order.
  2. `backend/app/api/routes/seller.py:2457`: Seller cancels an unfulfilled paid order item.
  3. `backend/app/api/routes/seller.py:3037`: Seller completes return inspection (`INSPECTION_PASSED`) on an approved return. In this case, `RefundRequest.return_request_id = ret.id` is **always populated**.

Because normal returns *always* populate `return_request_id`, any refund resulting from reverse logistics already has `return_request_id IS NOT NULL`!

### 1.5 Risk Assessment & Recommended Fix (When Phase 3 Begins)

The filter `RefundRequest.return_request_id.is_(None)` ALREADY guarantees that refunds linked to a `ReturnRequest` are excluded from `standalone_refunds_sub`.

Adding `~RefundRequest.order_item_id.in_(select(ReturnRequest.order_item_id))` was intended to catch edge cases where an unlinked refund and a return request target the same item. However, filtering against ALL `ReturnRequest` records creates a false omission risk.

**Recommended Query Correction (When authorized for code changes):**
If the ranking engine wishes to prevent double-deduction when an item has BOTH a completed return and an unlinked standalone refund, the exclusion should only check against **completed, deducted** returns, not rejected or cancelled returns:

```python
# Safer double-counting safeguard:
# Only exclude order items that were ACTUALLY deducted in completed_returns_sub
~RefundRequest.order_item_id.in_(
    select(completed_returns_sub.c.item_id)
)
```
This guarantees:
1. If a return was REJECTED or CANCELLED, `completed_returns_sub` has no entry for it, so any standalone refund processed for that item WILL be safely deducted.
2. If a return was COMPLETED and deducted, an unlinked duplicate refund on the same item will not double-deduct.

---

## Part 2 — Issue 2: Multiple Partial Standalone Refunds & Physical Quantity Determination

### 2.1 Database Relationships & Schema Constraints

An inspection of `backend/app/models/order.py` (lines 205–230) and migration `ada6ba64881e` reveals:

```python
class RefundRequest(Base):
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
    status = Column(String(20), nullable=False, default="REQUESTED")
    notes = Column(Text, nullable=True)
```

1. **`return_request_id`** has `unique=True`: At most one `RefundRequest` can be linked to a given `ReturnRequest`.
2. **`order_item_id`** does **NOT** have a unique constraint. Multiple `RefundRequest` records can legally be inserted for the same `order_item_id`.

### 2.2 Monetary Concessions vs Returned Merchandise

In standard eCommerce accounting and customer care workflows, monetary refunds fall into two fundamentally different categories:

1. **Merchandise Returns (Physical Inventory Flow):**
   - Buyer returns the physical item to the seller.
   - Inventory is restocked.
   - Sales volume decreases by the returned unit count.
2. **Monetary Concessions / Price Adjustments (Financial Concession Only):**
   - Buyer keeps the item, but receives a partial or full refund.
   - Examples:
     - Late delivery credit / appeasement (e.g., ₹200 refund for delayed shipping).
     - Damaged packaging or minor cosmetic blemish concession (e.g., ₹1,000 refund on a ₹20,000 television with a scratched bezel; buyer keeps and uses the TV).
     - Price match guarantee refund (price dropped by ₹500 within 7 days of purchase).
     - Missing accessory reimbursement (e.g., ₹300 refund for a missing HDMI cable in a monitor box).
     - Courtesy dispute resolution or goodwill credit.

In all concession scenarios, **zero physical units are returned**. The product was successfully sold and remains in the customer's hands.

### 2.3 Explicit Report: Can the Database Reliably Determine Refunded Physical Quantity?

> [!CAUTION]
> **EXPLICIT ARCHITECTURAL VERDICT:**  
> The MarketHub database **CANNOT** reliably determine refunded physical units from `RefundRequest` records alone.

#### Mathematical and Structural Proof:

1. **Absence of Quantity Attribute:**  
   `return_requests` has `quantity: Integer`.  
   `refund_requests` has **ONLY** `amount: Numeric(10, 2)`. It has NO `quantity` column.
2. **Absence of Concession Flag:**  
   `refund_requests` has no `is_merchandise_return`, `refund_type`, or `restock_inventory` indicator.
3. **Flaws in the Heuristic `floor(RefundRequest.amount / OrderItem.price_at_purchase)`:**
   - **Flaw A: Pre-aggregation `floor()` destroys split refunds.**  
     If a customer returns 1 unit of a ₹1,000 product, and the payment gateway issues two partial refunds of ₹500 each:
     $$\text{floor}\left(\frac{500}{1000}\right) + \text{floor}\left(\frac{500}{1000}\right) = 0 + 0 = 0$$
     The ranking query evaluates this to **0 units refunded**, failing to deduct the return.
   - **Flaw B: Full-amount concessions deduct legitimate sales.**  
     If a seller grants a 100% goodwill refund on an inexpensive ₹200 item (e.g. *"keep the defective cable, we will refund you ₹200"*):
     $$\text{floor}\left(\frac{200}{200}\right) = 1$$
     The ranking query deducts 1 unit from sales, even though no product was returned to inventory.
   - **Flaw C: Multi-item orders with partial concessions.**  
     If a customer orders 2 items at ₹1,000 each (total ₹2,000) and receives a ₹1,200 partial refund (representing 1 returned unit of ₹1,000 + ₹200 shipping appeasement):
     $$\text{floor}\left(\frac{1200}{1000}\right) = 1$$
     Here it fortuitously yields 1. But if the seller issued two separate vouchers of ₹600 each, it yields:
     $$\text{floor}\left(\frac{600}{1000}\right) + \text{floor}\left(\frac{600}{1000}\right) = 0$$

---

## Part 3 — Practical Ranking Impact on Sales Volume and Metrics

### 3.1 Why Current Production Ranking Remains Stable Today

Despite the theoretical edge cases analyzed above, an audit of live data and operational workflows confirms that **live ranking metrics are currently accurate**:

1. **Customer Returns Flow Authoritatively Through `ReturnRequest`:**
   In MarketHub, buyer-initiated returns for delivered items operate exclusively through `ReturnRequest` (`POST /api/orders/returns`).
   When a return is accepted and inspected, `ReturnRequest.quantity` is populated and verified.
   The ranking engine's `completed_returns_sub` aggregates `ReturnRequest.quantity` directly, which is 100% accurate and immune to monetary rounding.
2. **Pre-fulfillment Cancellations are Filtered Out by Status:**
   Standalone refunds created by `orders.py:672` or `seller.py:2457` apply to pre-fulfillment cancellations.
   The ranking query filters:
   ```python
   Order.status != "CANCELLED",
   OrderItem.fulfillment_status != "CANCELLED",
   ```
   Cancelled items are never counted in gross sales, meaning that standalone refund deduction logic is not even invoked for them.
3. **Live Database Inspection:**
   Across all 189 live order items in PostgreSQL:
   - 8 `ReturnRequest` records exist.
   - 6 `RefundRequest` records exist:
     - 4 are on pre-fulfillment cancelled items (`status: CANCELLED`).
     - 1 is linked to `ReturnRequest #4` (`return_request_id: 4`).
     - 1 is on item 1103 (from integration test `test_seller_dashboard.py`).
   There are currently **zero** unprocessed, miscalculated standalone refunds affecting customer-facing homepage metrics.

---

## Part 4 — Long-Term Architecture Recommendations (For Phase 3 or Beyond)

If MarketHub implements an Admin Partial Refund / Goodwill Concession feature in the future, the following architectural enhancements are recommended:

### Recommendation 1: Query Enhancement in `ranking_service.py` (No Schema Change)
Change `standalone_refunds_sub` to aggregate total refund amount before flooring, and restrict the return exclusion to completed returns:
```python
standalone_refunds_sub = (
    select(
        RefundRequest.order_item_id.label("item_id"),
        func.coalesce(
            case(
                (
                    OrderItem.price_at_purchase > 0,
                    func.cast(
                        func.floor(
                            func.sum(RefundRequest.amount) / OrderItem.price_at_purchase
                        ),
                        Integer,
                    ),
                ),
                else_=OrderItem.quantity,
            ),
            0,
        ).label("refunded_units"),
    )
    .join(OrderItem, OrderItem.id == RefundRequest.order_item_id)
    .where(
        RefundRequest.return_request_id.is_(None),
        RefundRequest.status == "PROCESSED",
        ~RefundRequest.order_item_id.in_(
            select(completed_returns_sub.c.item_id)
        ),
    )
    .group_by(RefundRequest.order_item_id, OrderItem.price_at_purchase, OrderItem.quantity)
    .subquery()
)
```
*Benefits:*
- Summing amounts *before* flooring handles multi-installment split refunds (`floor((500 + 500) / 1000) = 1`).
- Only excludes order items whose returns were actually completed and deducted, eliminating the risk of omitting refunds on rejected/cancelled returns.

### Recommendation 2: Database Schema Enhancement (Future Migration)
To cleanly distinguish financial concessions from merchandise returns, add two optional columns to `refund_requests`:
- `refund_type`: `VARCHAR(30)` (`MERCHANDISE_RETURN`, `PRICE_CONCESSION`, `SHIPPING_REFUND`, `GOODWILL_CREDIT`). Default: `MERCHANDISE_RETURN`.
- `refunded_quantity`: `INTEGER`, nullable. Explicitly records the number of physical units credited.
With these fields, ranking algorithms can directly deduct `SUM(refunded_quantity)` where `refund_type == 'MERCHANDISE_RETURN'`, completely eliminating mathematical heuristics.

---

## Part 5 — Strict Safety & Read-Only Compliance Verification

- **Code Modifications:** ZERO lines of code modified.
- **Database Schema & Migrations:** ZERO migrations run or created. Alembic head remains `0020_homepage_rankings_cache`.
- **Database Records:** ZERO records added, updated, or deleted.
- **Tests:** ZERO tests modified or removed. Full backend test discovery remains 131 tests.
- **Phase 3 Status:** Phase 3 (Seller Offers / Homepage curation) has **NOT** been started.
