# MarketHub – Premium Storefront UI/UX Design Blueprint (Corrected)

> **Document Type:** Architectural Design Blueprint & Visual Specification  
> **Status:** Proposal & Planning Only (Read-Only; 0 code, CSS, database, or API changes made)  
> **Target:** MarketHub Marketplace Storefront (`/`)  
> **Reference Audit:** [`MARKETHUB_HOMEPAGE_UI_UX_AUDIT.md`](file:///c:/Users/Asus/Desktop/MarketHub/MARKETHUB_HOMEPAGE_UI_UX_AUDIT.md)  
> **Design Direction:** Premium Editorial + Modern E-Commerce + Pinterest-Inspired Discovery  
> **Guiding Constraint:** Strictly grounded in existing application state, database schema, and public API capabilities. No fake claims, no unbacked policies, no hardcoded IDs, and no unsupported e-commerce features.

---

## 1. Overall Visual Direction

### 1.1 Aesthetic Philosophy
MarketHub’s visual direction combines:
- **Contemporary Editorial Design:** Generous negative space, structured typographic hierarchy, crisp 1px borders, and balanced proportions inspired by editorial publications and modern luxury e-commerce.
- **Pinterest-Inspired Visual Discovery:** Tactile photo presentation, clean aspect-ratio containers, smooth image scale transitions, and visual-first browsing that highlights authentic product imagery.
- **Modern Minimalist Utility:** Fast, intuitive storefront navigation where every element serves a functional purpose.

```
               [ Contemporary Editorial Design ]
             (Generous whitespace, refined type,
               understated luxury, clean rules)
                             ▲
                             │
       ┌─────────────────────┴─────────────────────┐
       │                                           │
       ▼                                           ▼
[ Modern Minimalist E-Commerce ]          [ Pinterest Visual Discovery ]
  - Structured, responsive grid              - Tactile image cards
  - Micro-elevation & crisp borders          - Visual moodboard storytelling
  - Authentic data-backed utility            - Intuitive department exploration
```

### 1.2 Core Design Principles
1. **Understated Luxury Over Neobrutalist Noise:** Transition from heavy, solid black drop shadows toward crisp 1px borders (`var(--border-subtle)` / `var(--border-medium)`), subtle ambient elevation (`var(--shadow-card)`), and refined margins.
2. **Harmonious Dual Themes:**
   - **Storefront Light:** Clean porcelain page canvas (`#FBFBFB`), crisp white surfaces (`#FFFFFF`), deep charcoal typography (`#111315`), and accessible dark-green text for lime accents (`#15803D`).
   - **Storefront Dark:** Volcanic charcoal page canvas (`#111211`), elevated dark surfaces (`#1E201E`), and warm alabaster text (`#F5F4EE`).
3. **Intentional Accent Accents:** The signature **Neon Lime (`#C8F169`)** and **Pastel Pink (`#F2A6B3`)** are preserved as deliberate accents for active tabs, button hover transitions, and subtle badge outlines.
4. **Strict Grounding in Reality:**
   - **NO unsupported claims:** Removed all unverified claims of "100% independent merchants", "worldwide artisan makers", or unbacked buyer protection guarantees.
   - **NO fake e-commerce features:** Does not imply cart, checkout, or ordering systems, as public order placement APIs do not exist in the current application.
   - **NO hardcoded IDs:** Categories are dynamically resolved from the database-backed `categories` array.
5. **Fluid Multi-Device Ergonomics:** Fixes the mobile search squashing via a dedicated two-tier mobile header, and reduces mobile scroll fatigue via a modern 2-column mobile catalog grid.

---

## 2. Proposed Homepage Layout (Top to Bottom)

The revised homepage layout structures content into a clear visual progression:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 1. NAVBAR (Sticky, 68px desktop / 2-tier mobile, glassmorphic backdrop blur)  │
│    [MarketHub Logo]   Categories · Featured · About        [ Search ⌘K ]     │
│    ─────────────────────────────────────── [Become a Seller] ☀️/🌙 [User/Sign In]│
├──────────────────────────────────────────────────────────────────────────────┤
│ 2. HERO SECTION (Editorial Split Showcase)                                   │
│    - Eyebrow Badge: "Curated Marketplace"                                    │
│    - Headline: "Crafted Goods & Timeless Essentials"                         │
│    - Subtitle: "Explore thoughtful collections published by approved         │
│      merchants across multiple departments."                                 │
│    - Dual Actions: [Explore Products ↓]  [Browse Categories →]               │
│    - Right Media: High-resolution editorial boutique photography frame       │
├──────────────────────────────────────────────────────────────────────────────┤
│ 3. EDITORIAL CURATION SHOWCASE ("Department Discovery")                      │
│    - Dynamic, Pinterest-inspired diptych dynamically mapped from the first   │
│      two active categories returned by the backend:                          │
│      • Left Card: First active category (e.g. Electronics / Fashion)         │
│      • Right Card: Second active category (e.g. Home & Living / Books)       │
│    - Clean visual links connecting editorial narrative to active catalog.    │
├──────────────────────────────────────────────────────────────────────────────┤
│ 4. SHOP BY CATEGORY SECTION (Refined Visual Cards)                           │
│    - Header: Eyebrow "Discover" + Title "Shop by Category"                   │
│    - Dynamic category cards derived directly from live database categories   │
│    - Shows real dynamic product counts calculated from loaded catalog        │
│    - Preserves existing handleCategoryCardClick selection & smooth scroll    │
├──────────────────────────────────────────────────────────────────────────────┤
│ 5. FEATURED CATALOG SECTION (Core Product Browsing)                          │
│    - Header: Eyebrow "Catalog" + Title "Featured Products"                   │
│    - Sticky Horizontal Filter Pill Bar (All Products + Dynamic Categories)   │
│    - High-Density Responsive Grid (4 col desktop / 3 tablet / 2 mobile):     │
│      ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐     │
│      │ [Photo 1:1]  │ │ [Photo 1:1]  │ │ [Photo 1:1]  │ │ [Photo 1:1]  │     │
│      │ Category Tag │ │ Category Tag │ │ Category Tag │ │ Category Tag │     │
│      │ Product Name │ │ Product Name │ │ Product Name │ │ Product Name │     │
│      │ $Price       │ │ $Price       │ │ $Price       │ │ $Price       │     │
│      │ [Stock Badge]│ │ [Stock Badge]│ │ [Stock Badge]│ │ [Stock Badge]│     │
│      └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘     │
│    - Interactive Card Click ➔ Opens Product Quick-View Modal                 │
├──────────────────────────────────────────────────────────────────────────────┤
│ 6. ABOUT MARKETHUB SECTION (Resolves broken #about anchor)                   │
│    - ID: #about                                                              │
│    - Factual platform overview: Multi-vendor marketplace platform connecting │
│      buyers with approved merchants across curated departments.              │
├──────────────────────────────────────────────────────────────────────────────┤
│ 7. STOREFRONT FOOTER (Integrated Theme Architecture)                         │
│    - Brand column + working navigation links (Categories, Become a Seller)   │
│    - Customer Support trigger (opens ContactSupportModal)                    │
│    - Social media icon links + dynamic copyright year                        │
│    - Seamless color transition matching active theme (no harsh black block)  │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Design Recommendations for Every Section

### 3.1 Sticky Navigation Header (Navbar)

#### Desktop Layout (≥ 1024px):
- **Height & Glassmorphic Surface:** Fixed `68px` height with `backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);`. Surface background: `rgba(255, 255, 255, 0.9)` (Light) / `rgba(18, 19, 18, 0.9)` (Dark).
- **Brand Logo:** Refined modern wordmark **Market**`Hub` where `Hub` features a subtle, restrained pill badge with delicate rounded corners (`border-radius: 6px`) in neon lime.
- **Center Navigation Links:** Clean anchor links (`Categories` `#categories`, `Featured` `#products`, `About` `#about`). Font: `0.92rem`, medium weight (`500`).
- **Search Bar:**
  - Width: `320px` default, expanding to `400px` on focus.
  - Border: `1.5px solid var(--border-medium)`, fully rounded pill (`border-radius: 9999px`).
  - Dropdown Preview: Preserves existing autocomplete dropdown showing thumbnails, highlighted match tokens, price, and "View all results →".
- **Right Utilities:**
  - **"Become a Seller" Button:** Displayed only for unauthenticated guests.
  - **Portal Buttons:** Displayed when authenticated as `SELLER` or `ADMIN`.
  - **Theme Toggle:** Preserves the existing `ThemeToggle` component.
  - **Profile Avatar / Sign In:** Preserves user initial avatar, `AuthModal` trigger, and profile dropdown menu.

#### Mobile & Small Screen Layout (< 640px) – Resolving Mobile Header Squashing:
- **Two-Tier Header Structure:**
  - **Tier 1 (Main Bar - 56px):**
    - Left: Brand Logo (compact).
    - Right: Theme Toggle (`36px`), Profile button (`36px`), Hamburger button (`36px`).
  - **Tier 2 (Search Sub-Bar - 44px):**
    - Full-width search input spanning `100%` of container width directly below the main bar.
    - Eliminates horizontal crowding: on `360px` screens, the search bar has `328px` of usable width instead of being crushed into `58px`.

---

### 3.2 Hero Section

```
Desktop Hero Wireframe:
┌───────────────────────────────────────────────┬──────────────────────────────┐
│ [ Curated Marketplace ]                       │   ┌──────────────────────┐   │
│                                               │   │                      │   │
│ Crafted Goods &                               │   │ Primary Hero Photo   │   │
│ Timeless Essentials                           │   │ (4:3 Ratio Frame)    │   │
│                                               │   │                      │   │
│ Explore thoughtful collections published by   │   └──────────────────────┘   │
│ approved merchants across multiple            │                              │
│ departments.                                  │                              │
│                                               │                              │
│ [ Explore Products ↓ ]   [ Browse Categories ]│                              │
└───────────────────────────────────────────────┴──────────────────────────────┘
```

- **Visual Tone:** Clean editorial layout with balanced spacing (`padding: 4.5rem 0 5.5rem`).
- **Typography:**
  - Eyebrow Pill: Small caps tag `0.78rem`, letter-spacing `0.08em`, outline badge in `--color-lime`.
  - H1 Headline: `clamp(2.65rem, 4.5vw, 4.25rem)`, font-weight `800`, line-height `1.08`, tracking `-0.035em`.
  - Subtitle: Max-width `540px`, font size `1.12rem`, line-height `1.65`, neutral text color (`var(--text-secondary)`). Factual text without unsupported marketing claims.
- **Dual Action Buttons:**
  - **Primary CTA ("Explore Products"):** Smooth scroll to `#products`. In Light mode: dark charcoal with white text; hover transitions to neon lime with black text. In Dark mode: neon lime with black text.
  - **Secondary CTA ("Browse Categories"):** Ghost button with `1.5px solid var(--border-medium)` and smooth hover (`#categories`).
- **Media Frame:** High-resolution boutique imagery in a `4:3` aspect ratio with `20px` border radius, subtle border, and soft ambient shadow.

---

### 3.3 Editorial / Curated Discovery Section (Dynamic & Grounded)

```
Editorial Discovery Grid (Pinterest-Inspired Layout):
┌─────────────────────────────────┬────────────────────────────────────────────┐
│ {categories[0].name}            │ {categories[1].name}                       │
│ Curated Department              │ Curated Department                         │
│ [Image: 16:9 Landscape Frame]   │ [Image: 16:9 Landscape Frame]              │
│ → Explore {categories[0].name}  │ → Explore {categories[1].name}             │
└─────────────────────────────────┴────────────────────────────────────────────┘
```

- **Strict Dynamic Binding (No Hardcoded IDs):**
  - Uses the actual runtime `categories` array passed from `App.tsx` (derived from `deriveStorefrontCategories(storefrontProducts)`).
  - Dynamically takes `categories[0]` and `categories[1]` (or first available items). If categories are still loading or empty, this section gracefully renders nothing or a skeleton placeholder.
- **Visual Design:** Pinterest-inspired 2-column asymmetric moodboard grid with subtle card hover zoom (`scale(1.03)`).
- **Interaction:** Clicking any editorial tile calls the existing handler:
  ```tsx
  handleCategoryCardClick(category.id)
  ```
  This selects that category and smoothly scrolls to `#products`.

---

### 3.4 Shop by Category Section

- **Layout:** High-density 5-column grid on desktop (`repeat(5, 1fr)`), 3 columns on tablet, and 2 columns on mobile.
- **Dynamic Category Mapping:**
  ```tsx
  {categories.map((category) => (
    <div key={category.id} onClick={() => handleCategoryCardClick(category.id)}>
      ...
    </div>
  ))}
  ```
- **Real Live Product Counts:**
  Displays dynamic item counts using the existing utility function from `src/services/productService.ts`:
  ```tsx
  const counts = calculateCategoryCounts(storefrontProducts)
  // Renders: formatProductCount(counts[category.id] || 0) -> "4 Products"
  ```
- **Card Aesthetics:**
  - Aspect Ratio: Consistent `3:4` or `4:3` image container with `16px` border radius.
  - Title: Category name in `1.15rem`, `font-weight: 700`.
  - Item Count: Subtle micro-label (`var(--text-muted)`).

---

### 3.5 Featured Products Section

#### Resolving Dead-End Product Cards (Authentic Interaction Flow):
- **Investigation of Existing Backend & Models:**
  - `PublicProductItem` schema exposes: `id`, `name`, `description`, `price`, `category_id`, `category_name`, `image_url`, `stock_quantity`, `is_in_stock`, `availability_status`.
  - Public order, cart, and checkout endpoints **do not exist**.
  - `ContactSupportModal` currently takes `{ isOpen, onClose, currentUser }` and sends general support queries to `/api/support/submit`.
- **Supported Product Interaction Flow:**
  Clicking a product card opens a focused **`ProductQuickViewModal`** presenting strictly available data:
  1. Full-size product image with fallback icon support.
  2. Product category name tag.
  3. Product title.
  4. Formatted price (`$XX.XX`).
  5. Product description (rendered from `product.description` when present).
  6. Live inventory badge (`In Stock · X items available`, `Only X Left`, or `Out of Stock`).
  7. **Supported Actions (No Fake Checkout):**
     - **"View in Search Results"**: Uses existing `handleSelectProduct(product)` / `handleSearchSubmit(product.name)` to navigate to `/search?q=...`.
     - **"Browse Category"**: Uses existing `handleCategoryCardClick(product.category_id)` to filter catalog by this item's category.
     - **"Close"**: Dismisses modal.

```
Product Card Specification:
┌──────────────────────────────────────────────┐
│ ┌──────────────────────────────────────────┐ │
│ │                                          │ │
│ │  [Product Image 1:1 Aspect Ratio]        │ │
│ │                                          │ │
│ │  [Tag: Electronics]        [In Stock]    │ │ <-- Real Stock Status Badge
│ │                                          │ │
│ │           [ Quick View ↗ ]               │ │ <-- Visible on Desktop Hover
│ └──────────────────────────────────────────┘ │
│                                              │
│ Apple iPhone 16 Pro                          │ <-- Max 2 lines (natural clamp)
│ $799.00                                      │ <-- Bold, prominent price
│ 5 items available                            │ <-- Subtle stock quantity note
└──────────────────────────────────────────────┘
```

#### Responsive Grid & Mobile 2-Column Catalog:
- **Desktop (≥ 1200px):** 4 columns (`repeat(4, 1fr)`).
- **Tablet (768px – 1199px):** 3 columns (`repeat(3, 1fr)`).
- **Mobile (< 768px):** **2 columns (`repeat(2, 1fr)`)**. Reduces mobile scroll height by 50% compared to the existing 1-column layout.
- **Filter Pills on Mobile:** Horizontal swipeable scroll container (`overflow-x: auto; flex-wrap: nowrap; -webkit-overflow-scrolling: touch; scrollbar-width: none;`).

---

### 3.6 About MarketHub Section (Resolving Broken `#about` Anchor)

- **DOM Anchor:** `<section id="about" className="section section-about">`
- **Factual, Accurate Content (No Unsupported Claims):**
  - Eyebrow: "About MarketHub"
  - Headline: "A Modern Marketplace for Curated Goods"
  - Narrative:
    > "MarketHub is a multi-vendor marketplace platform designed to connect shoppers with approved merchants. Our catalog is organized across curated departments, allowing sellers to showcase active products while buyers discover quality goods with transparent pricing and live inventory tracking."
  - 3 Real Platform Pillars:
    1. **Approved Merchants:** Products are listed by merchants verified through an administrator review workflow.
    2. **Curated Departments:** Structured catalog browsing across electronics, fashion, home, books, and art.
    3. **Live Inventory Visibility:** Transparent real-time stock levels and availability indicators on every product.

---

### 3.7 Storefront Footer

- **Visual Integration:** In Light Mode, uses an integrated dark surface (`#161816`) with subtle borders and clear contrast, avoiding an unstyled black block. In Dark Mode, maintains seamless charcoal integration.
- **Functional Navigation Links:**
  - "About MarketHub": Smooth scroll to `#about`.
  - "Contact Support": Triggers `setIsContactSupportModalOpen(true)` to open the existing `ContactSupportModal`.
  - "Shop Categories": Smooth scroll to `#categories`.
  - "Become a Seller": Navigates to `/become-a-seller`.
- **Social Media:** Accessible SVG icon links for Instagram, Facebook, LinkedIn, YouTube, and X.
- **Copyright:** Dynamic year `© {new Date().getFullYear()} MarketHub. All rights reserved.`

---

## 4. Responsive Viewport Specifications

| Viewport | Range | Navbar Behavior | Hero Section | Categories Section | Products Grid | Mobile Ergonomics |
|---|---|---|---|---|---|---|
| **Ultra-Wide Desktop** | `1920px+` | `1380px` max container width, centered, 320px search bar. | Split 2-column layout. | 5 columns in single row. | 4 columns (`~310px` per card). | Ample margin, eliminates blown-up sparse cards. |
| **Standard Desktop** | `1440px` | `1380px` max container width. | Split 2-column layout. | 5 columns in single row. | 4 columns. | Optimal desktop density and readability. |
| **Laptop** | `1200px – 1366px` | Standard header with desktop nav. | Split 2-column layout. | 5 columns in single row. | 4 columns. | Balanced negative space. |
| **Tablet Landscape** | `1024px` | Hamburger menu triggers. | Compact 2-column layout. | 5 columns with horizontal scroll or 5-col fluid. | 3 columns. | High density, smooth touch targets. |
| **Tablet Portrait** | `768px` | Drawer menu, full-width search. | Stacked hero with centered text. | 3 + 2 grid or swipeable row. | 3 columns. | No orphaned categories. |
| **Large Mobile** | `390px` (iPhone 14/15/16) | **Two-Tier Header:** Top bar (56px) + Search row (44px). | Stacked hero; 4:3 image. | 2 columns or swipeable cards. | **2 columns (`repeat(2, 1fr)`)**. | Cuts scroll length in half; touch targets ≥ 44px. |
| **Compact Mobile** | `360px` (Android) | **Two-Tier Header:** 100% full-width search input. | Compact typography. | 2 columns. | **2 columns (`repeat(2, 1fr)`)**. | **Search bar never squashed; 0 text truncation.** |

---

## 5. Design Tokens: Color Palette & Typography

### 5.1 Design Tokens (`variables.css`)

```css
:root {
  /* Brand Accent Tokens */
  --color-lime: #C8F169;
  --color-lime-hover: #b4dd52;
  --color-lime-muted: rgba(200, 241, 105, 0.15);
  --color-lime-text: #15803D;          /* WCAG AAA compliant text on light surfaces */
  --color-pink: #F2A6B3;
  --color-pink-hover: #e3919e;

  /* Refined Light Mode (Porcelain & Charcoal) */
  --bg-primary: #FBFBFB;               /* Clean warm porcelain page background */
  --bg-secondary: #FFFFFF;             /* Crisp pure white navbar & panels */
  --bg-surface: #FFFFFF;               /* Card backgrounds */
  --bg-surface-hover: #F4F5F6;         /* Soft hover highlight */
  --bg-muted: #EBECEF;                 /* Input fills and pill tags */
  
  --text-primary: #111315;             /* Deep charcoal heading and primary text */
  --text-secondary: #4A5056;           /* Editorial paragraph text */
  --text-muted: #71777E;               /* Captions and micro-labels */
  --text-on-lime: #111315;             /* Always high-contrast black on lime */

  --border-subtle: rgba(0, 0, 0, 0.06);
  --border-medium: rgba(0, 0, 0, 0.12);
  --border-bold: #111315;

  /* Ambient Elevation (Modern, Non-Brutalist) */
  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.04), 0 1px 2px rgba(0, 0, 0, 0.02);
  --shadow-card: 0 2px 8px rgba(0, 0, 0, 0.04);
  --shadow-card-hover: 0 12px 28px rgba(0, 0, 0, 0.08);
  --shadow-dropdown: 0 16px 40px rgba(0, 0, 0, 0.12);

  /* Layout Boundaries */
  --container-max-width: 1380px;       /* Constrained from 1680px for superior visual density */
  --radius-sm: 8px;
  --radius-md: 14px;
  --radius-lg: 20px;
  --radius-full: 9999px;
}

[data-theme="dark"] {
  /* Refined Dark Mode (Volcanic Charcoal) */
  --bg-primary: #111211;               /* Deep volcanic charcoal */
  --bg-secondary: #171817;             /* Elevated dark navbar */
  --bg-surface: #1E201E;               /* Dark card surface */
  --bg-surface-hover: #262926;         /* Elevated card hover */
  --bg-muted: #2A2D2A;                 /* Subtle dark fills */

  --text-primary: #F5F4EE;             /* Warm alabaster high-contrast text */
  --text-secondary: #C0C3BA;           /* Medium contrast muted text */
  --text-muted: #888C83;               /* Subdued captions */
  --text-on-lime: #111211;
  --color-lime-text: #C8F169;

  --border-subtle: rgba(245, 244, 238, 0.08);
  --border-medium: rgba(245, 244, 238, 0.15);
  --border-bold: rgba(245, 244, 238, 0.3);

  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.4);
  --shadow-card: 0 2px 8px rgba(0, 0, 0, 0.35);
  --shadow-card-hover: 0 12px 28px rgba(0, 0, 0, 0.55);
  --shadow-dropdown: 0 16px 40px rgba(0, 0, 0, 0.65);
}
```

### 5.2 Typography System
- **Font Stack:** Clean system font stack (`system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif`). Zero network font latency.
- **Hierarchy:**
  - H1 Hero: `font-size: clamp(2.65rem, 4.5vw, 4.25rem); font-weight: 800; letter-spacing: -0.035em;`
  - H2 Section Titles: `font-size: clamp(2rem, 3.2vw, 2.65rem); font-weight: 800; letter-spacing: -0.025em;`
  - Eyebrows: `font-size: 0.75rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.08em;`
  - Product Titles: `font-size: 1.05rem; font-weight: 700; line-height: 1.35; letter-spacing: -0.015em;`
  - Product Price: `font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em;`

---

## 6. Component-Level Changes Required

To decompose the monolithic 1,279 lines in `src/App.tsx`, modular storefront components will be introduced:

```
src/
├── components/
│   ├── storefront/
│   │   ├── ProductCard.tsx               # Reusable card component (used by App and SearchResultsPage)
│   │   ├── ProductQuickViewModal.tsx     # Authentic product inspection modal with live stock
│   │   ├── HeroSection.tsx               # Editorial headline, boutique image & dual CTAs
│   │   ├── CuratedDiscoverySection.tsx   # Dynamic 2-card moodboard bound to runtime categories
│   │   ├── CategorySection.tsx           # 5-col category grid with dynamic item counts
│   │   ├── FeaturedProductsSection.tsx   # Filter pills, responsive 2-to-4 col grid & empty states
│   │   ├── AboutSection.tsx              # Factual brand manifesto resolving #about anchor
│   │   └── StorefrontFooter.tsx          # Harmonious theme footer with verified links
│   └── Navbar.tsx                        # Header updated with two-tier mobile layout
```

---

## 7. Preservation Requirements & Non-Regression Constraints

> **CRITICAL REQUIREMENT:** These items represent mandatory non-regression constraints. Each constraint must be explicitly validated during implementation testing to ensure zero degradation of existing functionality.

| # | System / Feature | Non-Regression Requirement | Verification Criterion |
|---|---|---|---|
| **REQ-01** | **Authentication & JWT Sessions** | JWT stored in `sessionStorage` must restore user session on page load. Expiration events must trigger clean logout and toast. | Login as BUYER, SELLER, and ADMIN; refresh page; verify session persists; trigger 401 and verify graceful session expiration. |
| **REQ-02** | **Three-Role Access Control** | Strictly enforce BUYER, SELLER, and ADMIN role boundaries. | Verify BUYER cannot access `/admin` or `/seller`; SELLER cannot access `/admin`; ADMIN has full access. |
| **REQ-03** | **Seller Application & Approval Flow** | The multi-step seller application (`/become-a-seller`), draft save/resume, and background approval polling (`/api/seller/application-status`) must function without interruption. | Verify draft application can be saved, resumed, submitted, and approved seller transitions properly. |
| **REQ-04** | **Admin & Seller Dashboards** | No modifications or refactoring to `AdminDashboard.tsx`, `SellerDashboard.tsx`, or their respective child tabs. | Open `/admin` and `/seller`; confirm all tabs (Orders, Products, Inventory, Users, Applications) load and operate correctly. |
| **REQ-05** | **Search Autocomplete & Navigation** | Navbar search input must update suggestion preview dropdown independently of homepage catalog. Pressing Enter or clicking suggestion must navigate to dedicated `/search?q=...`. | Type query in Navbar; confirm homepage products do not filter; press Enter; confirm navigation to `/search?q=...`. |
| **REQ-06** | **Category Filtering & Smooth Scrolling** | Category cards must select category AND smoothly scroll to `#products`. Filter pills must filter in-place WITHOUT scrolling. | Click category card; verify smooth scroll to `#products`; click filter pill; verify in-place filtering without jumping. |
| **REQ-07** | **Existing API Integrations** | Public endpoints (`GET /api/products`, `GET /api/categories`, `POST /api/support/submit`) must remain untouched and connected. | Confirm catalog data, category derivation, and support query submission succeed. |

---

## 8. Section-by-Section Verification Checklists

### Section 1: Navbar
- [ ] Brand logo renders cleanly with refined typography in both Light and Dark mode.
- [ ] Desktop navigation links (`Categories`, `Featured`, `About`) scroll smoothly to respective sections.
- [ ] Search input expands on focus; suggestion dropdown renders matching product thumbnails and prices.
- [ ] Pressing Enter or clicking a suggestion navigates to `/search?q=...`.
- [ ] On mobile (< 640px), search bar moves to a full-width sub-row; search input width is ≥ 320px with zero text truncation.
- [ ] ThemeToggle toggles Light and Dark modes seamlessly.
- [ ] User profile button opens `AuthModal` for guests and profile dropdown menu for authenticated users.

### Section 2: Hero Section
- [ ] H1 headline, eyebrow badge, and subtitle render with clean editorial typography.
- [ ] "Shop Now" button smoothly scrolls to `#products`.
- [ ] "Explore Categories" button smoothly scrolls to `#categories`.
- [ ] Hero image maintains `4:3` aspect ratio with zero layout shift (CLS).
- [ ] On mobile, buttons stack vertically with full width; spacing is balanced.

### Section 3: Editorial / Curated Discovery Section
- [ ] Binds dynamically to `categories[0]` and `categories[1]` without hardcoded category IDs.
- [ ] If categories are empty or loading, handles state gracefully without errors.
- [ ] Clicking a tile calls `handleCategoryCardClick(category.id)` and scrolls to `#products`.
- [ ] Images maintain `16:9` ratio with subtle hover zoom.

### Section 4: Shop by Category Section
- [ ] Renders all dynamic categories returned by the backend.
- [ ] Displays live product count for each category using `calculateCategoryCounts()`.
- [ ] Clicking a category card sets active filter and scrolls to `#products`.
- [ ] Keyboard accessibility: pressing `Enter` or `Space` on a card triggers category selection.
- [ ] No orphaned category cards on tablet (768px); displays 5-column fluid or 3+2 grid.

### Section 5: Featured Products Section
- [ ] Category filter pills display `All Products` + each active category.
- [ ] Clicking filter pills updates displayed products in-place without page jumping.
- [ ] On mobile (< 640px), filter pills scroll horizontally without wrapping into multiple rows.
- [ ] Product grid renders 4 columns on desktop, 3 on tablet, and **2 columns on mobile**.
- [ ] Product cards show: 1:1 image, category name, product title (clamped to 2 lines), formatted price, and live availability badge.
- [ ] Clicking a product card opens `ProductQuickViewModal`.
- [ ] `ProductQuickViewModal` displays full image, title, price, description, and live stock count.
- [ ] Modal actions ("View in Search Results", "Browse Category", "Close") work correctly.
- [ ] Skeletons, error retry state, and empty catalog state render properly.

### Section 6: About MarketHub Section
- [ ] DOM element has `id="about"`, successfully resolving the `#about` anchor.
- [ ] Text contains strictly factual information about MarketHub's multi-vendor platform without unsupported claims.
- [ ] Clean editorial layout with balanced padding in both Light and Dark modes.

### Section 7: Storefront Footer
- [ ] Light mode footer integrates harmoniously with the page without a jarring black block.
- [ ] "About MarketHub" link smoothly scrolls to `#about`.
- [ ] "Contact Support" link opens `ContactSupportModal`.
- [ ] "Become a Seller" link navigates to `/become-a-seller`.
- [ ] Social media SVG links have valid `aria-label` attributes and hover states.
- [ ] Dynamic copyright year renders current year.

---

## 9. One-Section-at-a-Time Implementation Sequence

To minimize risk and ensure complete isolation, implementation will proceed **one homepage section at a time**. Each step will be verified against its respective checklist before moving to the next:

```mermaid
flowchart TD
    Step1["Step 1: ProductCard & QuickView Modal<br/>(Reusable card component for catalog)"] --> Step2["Step 2: Navbar & Mobile Two-Tier Search<br/>(Header responsiveness & squashing fix)"]
    Step2 --> Step3["Step 3: Hero Section Refinement<br/>(Editorial typography & button styling)"]
    Step3 --> Step4["Step 4: Dynamic Curated Discovery Section<br/>(Pinterest moodboard bound to categories)"]
    Step4 --> Step5["Step 5: Category Section & Live Item Counts<br/>(5-col responsive grid & count tally)"]
    Step5 --> Step6["Step 6: Featured Products Grid Integration<br/>(2-col mobile grid & pill horizontal scroll)"]
    Step6 --> Step7["Step 7: About Section & Footer Harmonization<br/>(Resolve #about & theme integration)"]
    Step7 --> Step8["Step 8: Full Regression Suite & Quality Audit<br/>(Lint, build, tests, 6 responsive viewports)"]
```

---

## 10. Planning Compliance Statement

- **Current Status:** Blueprint Planning & Specification Revision.
- **Code Modified:** **0 application files modified**.
- **Database/APIs Modified:** **0 changes**.
- **Next Step:** Awaiting user explicit approval before beginning Step 1 of the implementation sequence.
