# MarketHub – Restructuring Risk Assessment & Rollback Protocol

**Document Scope:** Risk matrix, contingency strategies, data preservation guarantees, and automated rollback protocols for the MarketHub backend restructuring.

---

## 1. Risk Matrix & Mitigation Strategies

| Risk Description | Probability | Impact | Severity | Built-In Mitigation Strategy |
|---|:---:|:---:|:---:|---|
| **API Contract Breakage** (URL path or response schema mismatch breaks React frontend) | Low | High | **CRITICAL** | Strict router parity matrix. Every URL path, query parameter, and response model is verified against the 146 runtime route registry. Backward-compatible route aliases (`/api/public/categories`) maintained. |
| **Alembic Migration Drift** (Partitioning models causes Alembic to generate false alter table statements) | Low | High | **CRITICAL** | `app/models/__init__.py` imports and re-exports all 28 models so `Base.metadata` remains 100% complete. Automated `alembic check` runs before any commit to verify zero schema drift. |
| **Circular Import Deadlock** (`auth` imports `models`, `models` imports `auth` or `database`) | Moderate | High | **HIGH** | Strict 3-tier unidirectional dependencies: `routes -> services -> models -> db`. `app/core/security.py` receives session via dependency injection rather than importing `models.py`. |
| **Missing Image Upload Tests** (Deleting legacy runner loses coverage for magic bytes & path traversal) | Low | Moderate | **MEDIUM** | Criterion 10 & 11 assertions from `test_product_and_inventory_system.py` extracted into dedicated pytest suite `tests/test_seller_image_upload.py`. Legacy runner not deleted until replacement passes. |
| **Broken External Script Imports** (CLI scripts fail because `from models import User` cannot find module) | Moderate | Moderate | **MEDIUM** | Backward-compatible root re-export shims placed at `backend/models.py`, `backend/schemas.py`, `backend/auth.py`, and `backend/database.py`. |
| **Brevo SMTP Notification Failure** (Email templates fail to resolve or format) | Low | High | **HIGH** | 48 dedicated unit and integration tests (`test_email_infrastructure.py` and `test_email_integration.py`) must pass with 100% success rate during Phase 3 and Phase 4. |
| **Outbox Background Worker Failure** (Search sync worker cannot deserialize product documents) | Low | High | **HIGH** | `test_persistent_outbox.py` and `test_search_sync.py` executed after search subsystem consolidation. |

---

## 2. Safety Pre-Conditions & Restructuring Branching Strategy

Before executing any file modifications, the following safety protocol must be established:

### Step 1: Create a Clean Git Safety Snapshot
Create an isolated safety branch from the current working tree state:
```bash
# 1. Commit all active work on refactor/codebase-cleanup
git add backend/email_templates.py backend/product_visibility.py backend/test_brevo.py tests/
git commit -m "chore: snapshot active email and visibility features before restructuring"

# 2. Create dedicated restructuring branch
git checkout -b refactor/backend-restructuring-v2

# 3. Tag current state as safety recovery point
git tag backup-restructuring-start-2026-11
```

### Step 2: Database Snapshot
Export a snapshot of the development PostgreSQL database before executing Phase 1:
```bash
# Optional local pg_dump backup
pg_dump -U postgres -d markethub -F c -b -v -f markethub_backup_pre_restructure.dump
```

---

## 3. Immediate Rollback Triggers

If any of the following events occur during any phase of restructuring, execution must **STOP IMMEDIATELY** and trigger the phase rollback playbook:

1. **Pytest Failure:** Any test that passed in Phase 0 fails in subsequent phases.
2. **Alembic Drift Detected:** Running `alembic check` reports pending schema changes or unapplied migrations.
3. **Frontend Communication Failure:** The React SPA reports HTTP 404, 422, or 500 errors on previously working tabs (Admin Dashboard, Seller Inventory, Buyer Checkout).
4. **Circular Import Traceback:** Python raises `ImportError: cannot import name ... from partially initialized module`.

---

## 4. Phase-by-Phase Rollback Playbooks

### Phase 1 Rollback (Core & Infrastructure)
If `app/core/` or `app/db/` causes import failures:
```bash
# Revert modified root files
git checkout backend/auth.py backend/database.py

# Remove newly created directories
rm -rf backend/app/core/ backend/app/db/
```
*Time to Recover:* < 1 minute. Zero database impact.

### Phase 2 Rollback (Models & Schemas)
If model partitioning causes Alembic errors or foreign key resolution bugs:
```bash
# Restore canonical monolithic models and schemas
git checkout backend/models.py backend/schemas.py

# Remove newly created model and schema directories
rm -rf backend/app/models/ backend/app/schemas/
```
*Time to Recover:* < 2 minutes. Zero database impact.

### Phase 3 Rollback (Subsystems)
If moving search or notifications causes import failures:
```bash
# Move files back to root
git checkout backend/notifications.py backend/email_templates.py backend/search_service.py
rm -rf backend/notifications/ backend/search/
```
*Time to Recover:* < 2 minutes.

### Phase 4 Rollback (Router Extraction & main.py)
If decomposing `main.py` introduces route resolution bugs:
```bash
# Restore canonical 11,669-line main.py
git checkout backend/main.py

# Remove extracted routes
rm -rf backend/app/api/
```
*Time to Recover:* < 1 minute. Restores the exact running monolithic application instantly.

### Phase 5 Rollback (Scripts & Tests)
If moving test files causes pytest discovery failures:
```bash
git checkout pytest.ini tests/conftest.py backend/scripts/
git checkout tests/ backend/tests/
```
*Time to Recover:* < 2 minutes.

### Nuclear Emergency Rollback (Complete Reset)
If unexpected composite errors emerge:
```bash
git reset --hard backup-restructuring-start-2026-11
```
*Recovery Guarantee:* Restores 100% of the repository to the exact working state before restructuring began within 10 seconds.

