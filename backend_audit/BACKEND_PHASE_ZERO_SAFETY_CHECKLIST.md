# MarketHub – Phase Zero Non-Destructive Safety Checklist

**Execution Mandate:** Zero data loss, zero uncommitted code loss, zero destructive git resets.  
**Purpose:** Pre-flight safety verification, working-tree quarantine, physical snapshotting, and database backup verification **before** executing any restructuring phase.

---

## 1. Working-Tree Ownership & Git State Audit

Before any branch is switched or any commit is created, the current git working tree state is documented:

### 1.1 Staged in Git Index (6 Files)
These files were staged by the developer prior to this audit and belong to the ongoing Admin UI redesign:
```text
M src/components/admin/AdminDashboard.tsx
M src/components/admin/AdminOverviewTab.tsx
M src/components/admin/AdminSidebar.tsx
M src/pages/admin/AdminDashboardPage.tsx
M src/styles/components/AdminDashboard.css
M src/styles/variables.css
```
*Rule:* **DO NOT** unstage, modify, or commit these files without developer sign-off.

### 1.2 Unstaged Modifications in Working Tree (27 Files)
Active uncommitted changes across backend, frontend, and tests:
- **Backend (9 files):** `backend/.env.example`, `backend/main.py`, `backend/meilisearch_client.py`, `backend/notifications.py`, `backend/product_document.py`, `backend/requirements.txt`, `backend/schemas.py`, `backend/search_service.py`, `backend/tests/search/test_hybrid_search.py`.
- **Frontend (10 files):** `src/components/admin/AdminApplicationsTab.tsx`, `AdminOverviewTab.tsx`, `AdminQueriesTab.tsx`, `src/components/buyer/BuyerOrdersModal.tsx`, `src/components/seller/SellerDashboard.tsx`, `SellerInventoryTab.tsx`, `src/constants/auth.ts`, `src/pages/seller/SellerDashboardPage.tsx`, `src/services/adminService.ts`, `orderService.ts`, `sellerService.ts`, `src/types/order.ts`, `seller.ts`.
- **Tests (8 files):** `tests/test_intelligent_discovery.py`, `test_product_document.py`, `test_public_homepage_products.py`, `test_search_optimization_phase_1.py`, `test_search_relevance.py`, `test_search_service.py`, `test_stage_7_e2e_audit.py`, `test_support_system.py`.

### 1.3 Untracked Files (Working-Tree Additions)
Active new features and audit deliverables currently not tracked by git:
- **Backend features:** `backend/email_templates.py`, `backend/product_visibility.py`, `backend/test_brevo.py`.
- **Frontend features:** `src/components/admin/AdminNotificationMonitoring.tsx`.
- **New tests:** `tests/test_email_infrastructure.py`, `tests/test_email_integration.py`, `tests/test_phase1_pagination.py`.
- **Audit reports:** `backend_audit/*`.

---

## 2. Mandatory Non-Destructive Snapshot Procedure

To eliminate any possibility of losing uncommitted work through git operations or accidental deletions, execute this **physical backup protocol** first:

```powershell
# 1. Create a timestamped backup directory outside git tracking
$BACKUP_DIR = "backups\pre_restructuring_snapshot_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path "$BACKUP_DIR\backend" -Force
New-Item -ItemType Directory -Path "$BACKUP_DIR\tests" -Force
New-Item -ItemType Directory -Path "$BACKUP_DIR\src" -Force

# 2. Copy all uncommitted backend files into safety quarantine
Copy-Item -Path "backend\*" -Destination "$BACKUP_DIR\backend" -Recurse -Exclude ".venv","__pycache__"
Copy-Item -Path "tests\*" -Destination "$BACKUP_DIR\tests" -Recurse -Exclude "__pycache__"

# 3. Specifically verify untracked features are securely archived
Copy-Item -Path "backend\email_templates.py" -Destination "$BACKUP_DIR\backend\" -Force
Copy-Item -Path "backend\product_visibility.py" -Destination "$BACKUP_DIR\backend\" -Force
Copy-Item -Path "src\components\admin\AdminNotificationMonitoring.tsx" -Destination "$BACKUP_DIR\src\" -Force
```
*Verification:* Confirm that `$BACKUP_DIR` contains complete physical copies of all 1,130 lines of `email_templates.py` and 72 lines of `product_visibility.py` before executing any restructuring step.

---

## 3. Test Artifact & Ghost Bytecode Quarantine (Non-Destructive)

Instead of deleting files directly, move candidate artifacts into a designated quarantine directory:

```powershell
# 1. Create quarantine directories
New-Item -ItemType Directory -Path "backups\quarantine\ghost_pyc" -Force
New-Item -ItemType Directory -Path "backups\quarantine\return_uploads" -Force

# 2. Copy ghost .pyc files to quarantine before touching backend/app
Get-ChildItem -Path "backend\app" -Recurse -Filter "*.pyc" | Copy-Item -Destination "backups\quarantine\ghost_pyc\" -Force

# 3. Copy test return uploads to quarantine
Get-ChildItem -Path "backend\private_uploads\returns" -Filter "return_*" | Copy-Item -Destination "backups\quarantine\return_uploads\" -Force

# 4. Guarantee directory retention
New-Item -ItemType File -Path "backend\private_uploads\returns\.gitkeep" -Force
```

---

## 4. Database Backup & Verification Protocol

### 4.1 Database Connectivity & Credentials
From [`backend/.env`](file:///c:/Users/Asus/Desktop/MarketHub/backend/.env):
- **Host:** `localhost`
- **Port:** `5432`
- **Database:** `markethub`
- **User:** `postgres`

### 4.2 Backup Execution Command (Run in developer shell outside sandbox)
```bash
# Execute native PostgreSQL compressed custom backup
pg_dump -h localhost -p 5432 -U postgres -d markethub -F c -b -v -f "backups/markethub_pre_restructure.dump"
```

### 4.3 Backup Verification Checklist
- [ ] Confirm file `backups/markethub_pre_restructure.dump` exists and has size > 100 KB.
- [ ] Run `pg_restore -l backups/markethub_pre_restructure.dump` to verify the TOC (Table of Contents) contains all 28 tables (`users`, `products`, `orders`, `seller_applications`, `homepage_sections`, etc.).
- [ ] Record pre-restructuring table row counts:
  ```sql
  SELECT 'users', COUNT(*) FROM users
  UNION ALL SELECT 'products', COUNT(*) FROM products
  UNION ALL SELECT 'orders', COUNT(*) FROM orders
  UNION ALL SELECT 'categories', COUNT(*) FROM categories;
  ```

---

## 5. Baseline Test Execution Gate

Before beginning Phase 1, run the baseline pytest suite across all non-network domain suites to confirm current system health:

```bash
# Execute non-network core regression suites
python -m pytest tests/test_role_login_matrix.py tests/test_stabilization_regressions.py tests/test_multi_vendor_marketplace.py tests/test_category_deletion.py tests/test_cart_sync_409_fix.py
```
- **Exit Gate:** 100% test pass rate required. Zero failures allowed.

---

## 6. Pre-Flight Safety Go / No-Go Checklist

| Checkpoint | Requirement | Verified By | Status |
|---|---|---|:---:|
| **CP-01** | Physical worktree snapshot created in `backups/pre_restructuring_snapshot_*` | Developer / Tool | [ ] |
| **CP-02** | Untracked `email_templates.py` and `product_visibility.py` safely backed up | Developer / Tool | [ ] |
| **CP-03** | Staged Admin UI changes identified and preserved | Developer / Tool | [ ] |
| **CP-04** | Ghost `.pyc` files quarantined in `backups/quarantine/ghost_pyc` | Developer / Tool | [ ] |
| **CP-05** | Return proof uploads quarantined; `.gitkeep` created in `private_uploads/returns/` | Developer / Tool | [ ] |
| **CP-06** | PostgreSQL backup created and TOC verified | Developer / Tool | [ ] |
| **CP-07** | Baseline test run completed with 100% pass rate | Developer / Tool | [ ] |
| **CP-08** | Dedicated restructuring git branch created (`refactor/backend-restructuring-v2`) | Developer / Tool | [ ] |

**Readiness Ruling:** Once all 8 checkpoints are marked verified, the restructuring plan is **SAFE TO BEGIN**.

