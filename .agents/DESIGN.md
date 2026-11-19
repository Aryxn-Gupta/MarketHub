# MarketHub Seller Console — Design System (from Stitch)

## Brand Personality & Philosophy
- **Unwavering Reliability:** Built for high-volume B2B marketplace merchants and enterprise sellers. Prioritizes rapid scanability, instantaneous state comprehension, and trust in transactional integrity.
- **Data-First Utilitarianism:** Micro-typographic hierarchy, crisp data tabulation, and contextual status signifiers.
- **SaaS Precision:** Ultra-clean surfaces, micro-borders, and tactile interaction states.

---

## Colors & Semantic Tokens
- **Primary (`#0F172A` - Slate Navy):** Anchors core actions, structural headers, high-emphasis text, and primary callouts.
- **Secondary (`#3B82F6` - Royal Indigo / Blue):** Interactive links, active navigation items, fulfillment telemetry, and informational tags.
- **Tertiary / Success (`#10B981` - Emerald Green):** Revenue metrics, completed transactions, active storefront states, and positive variance indicators.
- **Warning (`#F59E0B` - Amber):** Pending actions, low-stock thresholds, and escrow holds.
- **Danger (`#EF4444` - Crimson Red):** Payment disputes, stockouts, cancelled orders, and critical platform errors.
- **Canvas Background:** `#F8FAFC`
- **Surface (Cards & Panels):** `#FFFFFF` with delicate 1px border `#E2E8F0`

---

## Typography
- **Font Family:** Inter (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`)
- **Tabular Figures:** All numeric displays (pricing, inventory balances, order counts, dates) use `font-feature-settings: 'tnum' 1, 'cv05' 1` for vertical decimal alignment.
- **Currency:** Indian Rupee (`₹`) with standard Indian numbering grouping (e.g., `₹12,45,890.00`).
- **Micro-Hierarchy:** Captions and status labels employ an uppercase style with letter spacing (`0.04em`) to establish visual anchor points in dense tables.

---

## Layout & Elevation
- **Card Radii:** 12px (`0.75rem`) for cards, panels, and modals.
- **Input & Button Radii:** 8px (`0.5rem`).
- **Status Pills:** Fully rounded (`9999px`).
- **Elevation Level 1 (Cards):** `0 1px 3px 0 rgba(15, 23, 42, 0.05), 0 1px 2px -1px rgba(15, 23, 42, 0.05)`.
- **Elevation Level 2 (Dropdowns):** `0 4px 6px -1px rgba(15, 23, 42, 0.08), 0 2px 4px -2px rgba(15, 23, 42, 0.06)`.
- **Elevation Level 3 (Modals):** `0 20px 25px -5px rgba(15, 23, 42, 0.1), 0 8px 10px -6px rgba(15, 23, 42, 0.08)`.
