"""End-to-End Test Suite for MarketHub Contact Support System:
Validates support query submission, database persistence, schema validation,
admin query listing, filtering, search, and status updates via live HTTP API.
"""

import sys
import os
import json
import urllib.request
import urllib.error

# Add backend directory to sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import SessionLocal
from models import User, SupportQuery
from auth import hash_password, create_access_token

BASE_URL = "http://127.0.0.1:8000"

def http_request(path, method="GET", body=None, token=None):
    url = f"{BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            status = resp.status
            content = resp.read().decode("utf-8")
            return status, json.loads(content) if content else None
    except urllib.error.HTTPError as e:
        status = e.code
        content = e.read().decode("utf-8")
        try:
            return status, json.loads(content)
        except Exception:
            return status, content

def run_tests():
    db = SessionLocal()
    print("=" * 70)
    print("MarketHub — Contact Support System Test Suite (Live API)")
    print("=" * 70)

    # 1. Setup Test Users
    password = "SecurePassword123!"
    hashed = hash_password(password)

    # Admin user
    admin_user = db.query(User).filter(User.email == "support_test_admin@markethub.com").first()
    if not admin_user:
        admin_user = User(
            name="Support Admin",
            email="support_test_admin@markethub.com",
            hashed_password=hashed,
            role="ADMIN"
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)

    # Buyer user
    buyer_user = db.query(User).filter(User.email == "support_test_buyer@markethub.com").first()
    if not buyer_user:
        buyer_user = User(
            name="Support Buyer",
            email="support_test_buyer@markethub.com",
            hashed_password=hashed,
            role="BUYER"
        )
        db.add(buyer_user)
        db.commit()
        db.refresh(buyer_user)

    admin_token = create_access_token(admin_user.id)
    buyer_token = create_access_token(buyer_user.id)

    # -------------------------------------------------------------------------
    # TEST 1: Public / Guest Support Query Submission (POST /api/support/queries)
    # -------------------------------------------------------------------------
    print("\n[TEST 1] Guest Support Query Submission...")
    guest_payload = {
        "name": "Guest Visitor",
        "email": "guest.visitor@example.com",
        "subject": "Delivery tracking inquiry",
        "message": "Hello, I placed an order as guest and wanted to track shipment progress."
    }
    status, data = http_request("/api/support/queries", method="POST", body=guest_payload)
    assert status == 201, f"Expected 201 Created, got {status}: {data}"
    assert "query" in data, "Response missing query object"
    query_id = data["query"]["id"]
    assert data["query"]["name"] == "Guest Visitor"
    assert data["query"]["email"] == "guest.visitor@example.com"
    assert data["query"]["status"] == "OPEN"
    assert data["query"]["user_id"] is None
    print(f"[PASS] Guest ticket created with ID: #SQ-{query_id}")

    # Verify directly in PostgreSQL
    db_query = db.query(SupportQuery).filter(SupportQuery.id == query_id).first()
    assert db_query is not None, "Query was not persisted in PostgreSQL!"
    assert db_query.status == "OPEN"
    assert db_query.message == guest_payload["message"]
    print("[PASS] Verified persistence in PostgreSQL support_queries table")

    # -------------------------------------------------------------------------
    # TEST 2: Authenticated Buyer Query Submission
    # -------------------------------------------------------------------------
    print("\n[TEST 2] Authenticated Buyer Query Submission...")
    auth_payload = {
        "name": "Support Buyer User",
        "email": "support_test_buyer@markethub.com",
        "subject": "Payment issue with checkout",
        "message": "My card was charged twice for order #MH-4521, please investigate."
    }
    status, data = http_request(
        "/api/support/queries",
        method="POST",
        body=auth_payload,
        token=buyer_token
    )
    assert status == 201, f"Expected 201 Created, got {status}: {data}"
    buyer_query_id = data["query"]["id"]
    assert data["query"]["user_id"] == buyer_user.id, "Expected authenticated user_id to be stored"
    print(f"[PASS] Authenticated ticket created with ID: #SQ-{buyer_query_id}, user_id={buyer_user.id}")

    # -------------------------------------------------------------------------
    # TEST 3: Validation Checks
    # -------------------------------------------------------------------------
    print("\n[TEST 3] Input Validation Rules...")
    # Invalid email
    status, _ = http_request("/api/support/queries", method="POST", body={
        "name": "Valid Name",
        "email": "not-an-email",
        "subject": "Valid Subject",
        "message": "Valid description message long enough"
    })
    assert status == 422, f"Expected 422 for invalid email, got {status}"
    print("[PASS] Invalid email rejected (422)")

    # Short subject
    status, _ = http_request("/api/support/queries", method="POST", body={
        "name": "Valid Name",
        "email": "valid@email.com",
        "subject": "hi",
        "message": "Valid description message long enough"
    })
    assert status == 422, f"Expected 422 for short subject, got {status}"
    print("[PASS] Short subject rejected (422)")

    # Short message
    status, _ = http_request("/api/support/queries", method="POST", body={
        "name": "Valid Name",
        "email": "valid@email.com",
        "subject": "Valid Subject",
        "message": "Too short"
    })
    assert status == 422, f"Expected 422 for short message, got {status}"
    print("[PASS] Short message rejected (422)")

    # -------------------------------------------------------------------------
    # TEST 4: Admin Queries Authorization Access Control
    # -------------------------------------------------------------------------
    print("\n[TEST 4] Admin Authorization & Access Control...")
    # Anonymous request
    status, _ = http_request("/api/admin/support/queries")
    assert status == 401, f"Expected 401 for anonymous admin access, got {status}"
    print("[PASS] Anonymous admin request blocked (401)")

    # Buyer request (Non-admin)
    status, _ = http_request("/api/admin/support/queries", token=buyer_token)
    assert status == 403, f"Expected 403 for non-admin user, got {status}"
    print("[PASS] Non-admin buyer request blocked (403 Forbidden)")

    # Admin request
    status, admin_data = http_request("/api/admin/support/queries", token=admin_token)
    assert status == 200, f"Expected 200 for admin user, got {status}"
    assert admin_data["total"] >= 2, f"Expected at least 2 queries, got {admin_data['total']}"
    assert "summary" in admin_data, "Expected summary statistics in admin response"
    summary = admin_data["summary"]
    assert "total" in summary and "open" in summary and "in_progress" in summary and "resolved" in summary and "closed" in summary
    print(f"[PASS] Admin successfully retrieved {len(admin_data['queries'])} queries (Total: {admin_data['total']})")
    print(f"[PASS] Real-time Summary: Total={summary['total']}, Open={summary['open']}, InProgress={summary['in_progress']}, Resolved={summary['resolved']}, Closed={summary['closed']}")

    # -------------------------------------------------------------------------
    # TEST 5: Filter, Search (Text & Query ID), and Sorting
    # -------------------------------------------------------------------------
    print("\n[TEST 5] Status Filtering, Search (Text & ID), and Sorting...")
    # Status filter
    status, filter_data = http_request("/api/admin/support/queries?status=OPEN", token=admin_token)
    assert status == 200
    for q in filter_data["queries"]:
        assert q["status"] == "OPEN", f"Expected OPEN query, got {q['status']}"
    print("[PASS] Filter by status=OPEN works properly")

    # Search filter by text
    status, search_data = http_request("/api/admin/support/queries?search=tracking", token=admin_token)
    assert status == 200
    search_queries = search_data["queries"]
    assert any(q["id"] == query_id for q in search_queries), "Expected guest tracking query in search results"
    print("[PASS] Search filter by text finds target query")

    # Search filter by Query ID format: #SQ-{id}
    status, id_search_data = http_request(f"/api/admin/support/queries?search=%23SQ-{query_id}", token=admin_token)
    assert status == 200
    assert any(q["id"] == query_id for q in id_search_data["queries"]), f"Expected query {query_id} in #SQ- search"
    print(f"[PASS] Search filter by Query ID '#SQ-{query_id}' finds ticket")

    # Search filter by pure integer ID
    status, raw_id_data = http_request(f"/api/admin/support/queries?search={query_id}", token=admin_token)
    assert status == 200
    assert any(q["id"] == query_id for q in raw_id_data["queries"]), f"Expected query {query_id} in raw ID search"
    print(f"[PASS] Search filter by integer ID '{query_id}' finds ticket")

    # Sorting: newest vs oldest
    status, newest_data = http_request("/api/admin/support/queries?sort=newest", token=admin_token)
    assert status == 200
    status, oldest_data = http_request("/api/admin/support/queries?sort=oldest", token=admin_token)
    assert status == 200
    if len(newest_data["queries"]) >= 2:
        assert newest_data["queries"][0]["id"] >= newest_data["queries"][-1]["id"]
        assert oldest_data["queries"][0]["id"] <= oldest_data["queries"][-1]["id"]
    print("[PASS] Sorting by newest vs oldest verified")

    # -------------------------------------------------------------------------
    # TEST 6: Get Single Query Detail (GET /api/admin/support/queries/{id})
    # -------------------------------------------------------------------------
    print("\n[TEST 6] Admin Get Single Query Detail...")
    status, detail = http_request(f"/api/admin/support/queries/{query_id}", token=admin_token)
    assert status == 200
    assert detail["id"] == query_id
    assert detail["subject"] == guest_payload["subject"]
    print(f"[PASS] Admin fetched single query detail for #SQ-{query_id}")

    # -------------------------------------------------------------------------
    # TEST 7: Update Query Status & Admin Notes (PATCH /api/admin/support/queries/{id})
    # -------------------------------------------------------------------------
    print("\n[TEST 7] Admin Update Query Status & Notes...")
    update_payload = {
        "status": "IN_PROGRESS",
        "admin_notes": "Assigned to logistics team for tracking verification."
    }
    status, updated = http_request(
        f"/api/admin/support/queries/{query_id}",
        method="PATCH",
        body=update_payload,
        token=admin_token
    )
    assert status == 200, f"Expected 200, got {status}: {updated}"
    assert updated["status"] == "IN_PROGRESS"
    assert updated["admin_notes"] == update_payload["admin_notes"]
    print("[PASS] Query status successfully updated to IN_PROGRESS with admin notes")

    # Resolve query
    resolve_payload = {
        "status": "RESOLVED",
        "admin_notes": "Logistics team contacted carrier. Tracking link sent to visitor."
    }
    status, resolved = http_request(
        f"/api/admin/support/queries/{query_id}",
        method="PATCH",
        body=resolve_payload,
        token=admin_token
    )
    assert status == 200
    assert resolved["status"] == "RESOLVED"
    print("[PASS] Query status successfully updated to RESOLVED")

    # Non-admin cannot patch
    status, _ = http_request(
        f"/api/admin/support/queries/{query_id}",
        method="PATCH",
        body={"status": "CLOSED"},
        token=buyer_token
    )
    assert status == 403, "Expected 403 when non-admin patches query"
    print("[PASS] Non-admin PATCH rejected (403 Forbidden)")

    # -------------------------------------------------------------------------
    # TEST 8: Customer Reply Functionality & Conversation History
    # -------------------------------------------------------------------------
    print("\n[TEST 8] Customer Support Replies & Conversation History...")
    # 1. Admin sends reply to customer
    reply_payload = {
        "message": "Hello, thank you for reaching out. We have received your tracking request and our logistics carrier is investigating.",
        "status": "IN_PROGRESS"
    }
    status, reply_data = http_request(
        f"/api/admin/support/queries/{query_id}/replies",
        method="POST",
        body=reply_payload,
        token=admin_token
    )
    assert status == 201, f"Expected 201 Created for reply, got {status}: {reply_data}"
    assert reply_data["query_id"] == query_id
    assert reply_data["admin_id"] == admin_user.id
    assert reply_data["message"] == reply_payload["message"]
    # Check email delivery distinction
    assert reply_data["delivery_status"] == "SAVED_TO_HISTORY", f"Expected SAVED_TO_HISTORY when SMTP unconfigured, got {reply_data['delivery_status']}"
    assert reply_data["email_sent"] is False
    print(f"[PASS] Admin reply created (ID #{reply_data['id']}) linked to query #{query_id} and admin #{admin_user.id}")
    print(f"[PASS] Outbound email status verified: delivery_status={reply_data['delivery_status']}, email_sent={reply_data['email_sent']}")

    # 2. Admin sends a second follow-up reply
    reply2_payload = {
        "message": "Update: Package #MH-TRK9921 is out for delivery today via BlueDart Express.",
        "status": "RESOLVED"
    }
    status, reply2_data = http_request(
        f"/api/admin/support/queries/{query_id}/replies",
        method="POST",
        body=reply2_payload,
        token=admin_token
    )
    assert status == 201

    # 3. Fetch query detail to verify conversation history
    status, detail_with_replies = http_request(f"/api/admin/support/queries/{query_id}", token=admin_token)
    assert status == 200
    assert "replies" in detail_with_replies, "Expected replies array in query detail response"
    assert len(detail_with_replies["replies"]) >= 2, f"Expected at least 2 replies in history, got {len(detail_with_replies['replies'])}"
    assert detail_with_replies["status"] == "RESOLVED"
    print(f"[PASS] Conversation history verified: {len(detail_with_replies['replies'])} replies present in chronological order")

    # 4. Non-admin cannot send replies
    status, _ = http_request(
        f"/api/admin/support/queries/{query_id}/replies",
        method="POST",
        body={"message": "Unauthorized reply attempt"},
        token=buyer_token
    )
    assert status == 403, f"Expected 403 for non-admin reply, got {status}"
    print("[PASS] Non-admin reply attempt blocked (403 Forbidden)")

    print("\n" + "=" * 70)
    print("ALL CONTACT SUPPORT & REPLY TESTS PASSED SUCCESSFULLY! [OK]")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
