import { useState, useEffect, useCallback, useMemo, useRef, lazy, Suspense } from 'react'
import { Navbar } from './components/Navbar'
import { AuthModal } from './components/AuthModal'
import { SellerAuthModal } from './components/SellerAuthModal'
import { ProfileNotice } from './components/ProfileNotice'
import { ContactSupportModal } from './components/ContactSupportModal'
import { CartDrawer } from './components/cart/CartDrawer'
import { CheckoutModal } from './components/checkout/CheckoutModal'
import { BuyerOrdersModal } from './components/buyer/BuyerOrdersModal'
import { AddressManagementModal } from './components/buyer/AddressManagementModal'
import * as authService from './services/authService'
import * as sellerService from './services/sellerService'
import { cartService } from './services/cartService'
import { wishlistService } from './services/wishlistService'
import {
  fetchPublicProductsResponse,
  fetchPublicCategories,
  deriveStorefrontCategories,
} from './services/productService'
import type { AuthUser, ProfileNoticeState } from './types/auth'
import type { PublicProduct, StorefrontCategory } from './types/product'
import type { DirectBuyItem } from './types/order'
import { HeroSection } from './components/home/HeroSection'
import { CategoryShowcase } from './components/home/CategoryShowcase'
import { TrendingSection } from './components/home/TrendingSection'
import { DealsSection } from './components/home/DealsSection'
import { FeaturedProductsSection } from './components/home/FeaturedProductsSection'
import { NewArrivalsSection } from './components/home/NewArrivalsSection'
import { CollectionsSection } from './components/home/CollectionsSection'
import { PopularPicksSection } from './components/home/PopularPicksSection'
import { SellerDiscoverySection } from './components/home/SellerDiscoverySection'
import { NewsletterSection } from './components/home/NewsletterSection'
import { Footer } from './components/home/Footer'
import { getPublicHomepage } from './services/homepageService'
import type { HomepageConfig, HomepageSection } from './types/homepage'
import './styles/components/Homepage.css'

const AdminDashboard = lazy(() =>
  import('./pages/admin/AdminDashboardPage').then((module) => ({ default: module.AdminDashboardPage }))
)
const SellerDashboard = lazy(() =>
  import('./pages/seller/SellerDashboardPage').then((module) => ({ default: module.SellerDashboardPage }))
)
const SellerRegistrationPage = lazy(() =>
  import('./pages/seller/SellerRegistrationPage').then((module) => ({
    default: module.SellerRegistrationPage,
  }))
)
const SearchResultsPage = lazy(() =>
  import('./pages/buyer/SearchResultsPage').then((module) => ({ default: module.SearchResultsPage }))
)
const CategoryPage = lazy(() =>
  import('./pages/buyer/CategoryPage').then((module) => ({ default: module.CategoryPage }))
)
const ProductDetailPage = lazy(() =>
  import('./pages/buyer/ProductDetailPage').then((module) => ({ default: module.ProductDetailPage }))
)
const SellerStorePage = lazy(() =>
  import('./pages/store/SellerStorePage').then((module) => ({ default: module.SellerStorePage }))
)
const WishlistPage = lazy(() =>
  import('./pages/buyer/WishlistPage').then((module) => ({ default: module.WishlistPage }))
)

function RouteLoadingFallback() {
  return (
    <div role="status" style={{ minHeight: '50vh', display: 'grid', placeItems: 'center' }}>
      Loading MarketHub…
    </div>
  )
}

const SELLER_APPLICATION_STATUS_PATH = '/seller/application-status'
const RESTRICTED_SELLER_STATUSES = ['DRAFT', 'PENDING', 'REJECTED']

function hasRestrictedSellerApplication(user: AuthUser | null): boolean {
  const status = user?.seller_application_status?.toUpperCase()
  return (
    user?.role?.toUpperCase() === 'SELLER' &&
    Boolean(user?.has_seller_application) &&
    RESTRICTED_SELLER_STATUSES.includes(status || '')
  )
}

function App() {
  // Currently authenticated user object (or null if guest/logged out)
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null)

  // Cart & Checkout Modals State
  const [isCartDrawerOpen, setIsCartDrawerOpen] = useState(false)
  const [isCheckoutModalOpen, setIsCheckoutModalOpen] = useState(false)
  const [isOrdersModalOpen, setIsOrdersModalOpen] = useState(false)
  const [isAddressModalOpen, setIsAddressModalOpen] = useState(false)
  const [directBuyItem, setDirectBuyItem] = useState<DirectBuyItem | null>(null)

  // Top flash notification toast state
  const [profileNotice, setProfileNotice] = useState<ProfileNoticeState | null>(() => {
    if (typeof window !== 'undefined' && !authService.getToken()) {
      if (window.location.pathname === '/admin') {
        return {
          type: 'error',
          message: 'Admin access required. Please sign in with an administrator account.',
        }
      }
      if (
        window.location.pathname === '/seller' ||
        window.location.pathname === SELLER_APPLICATION_STATUS_PATH
      ) {
        return {
          type: 'error',
          message: 'Seller access required. Please sign in with an approved seller account.',
        }
      }
    }
    return null
  })

  // Current client-side route ('/' for Storefront, '/admin' for Admin Dashboard, '/seller' for Seller Dashboard).
  // Uses HTML5 History API to provide smooth single-page application navigation.
  const [currentPath, setCurrentPath] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      const path = window.location.pathname
      if (
        (path === '/admin' || path === '/seller' || path === SELLER_APPLICATION_STATUS_PATH) &&
        !authService.getToken()
      ) {
        window.history.replaceState(null, '', '/#home')
        return '/'
      }
      return path
    }
    return '/'
  })

  // True while validating an existing session token on initial page load
  const [isAuthChecking, setIsAuthChecking] = useState<boolean>(() => !!authService.getToken())

  // Controls visibility of Login / Signup modal - never auto-open on initial load
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false)
  const [isSellerAuthModalOpen, setIsSellerAuthModalOpen] = useState(false)

  const openAuthModal = useCallback(() => setIsAuthModalOpen(true), [])
  const openSellerAuthModal = useCallback(() => {
    setIsAuthModalOpen(false)
    setIsSellerAuthModalOpen(true)
  }, [])

  // Controls visibility of Contact Support help desk modal
  const [isContactSupportModalOpen, setIsContactSupportModalOpen] = useState(false)

  // Public Storefront Products State
  const STOREFRONT_PAGE_SIZE = 16
  const [storefrontProducts, setStorefrontProducts] = useState<PublicProduct[]>([])
  const [totalStorefrontProducts, setTotalStorefrontProducts] = useState<number>(0)
  const [storefrontPage, setStorefrontPage] = useState<number>(1)
  const [isLoadingProducts, setIsLoadingProducts] = useState<boolean>(true)
  const [isLoadingMoreProducts, setIsLoadingMoreProducts] = useState<boolean>(false)
  const [productsError, setProductsError] = useState<string | null>(null)
  const [selectedCategoryId, setSelectedCategoryId] = useState<number | 'ALL'>('ALL')
  const storefrontCacheRef = useRef<Map<number | 'ALL', { products: PublicProduct[]; total: number; page: number }>>(new Map())
  // Dynamic Admin-Controlled Homepage Configuration
  const [homepageConfig, setHomepageConfig] = useState<HomepageConfig | null>(null)
  // Dedicated search state separation:
  // 1. navbarSearchQuery: temporary input text in Navbar (controls input value and live suggestion preview)
  // 2. activeSearchQuery: committed query for SearchResultsPage (derived from URL ?q=...)
  // The homepage catalog (displayedProducts) remains completely independent of search input.
  const [navbarSearchQuery, setNavbarSearchQuery] = useState<string>(() => {
    if (typeof window !== 'undefined' && window.location.pathname === '/search') {
      const params = new URLSearchParams(window.location.search)
      return params.get('q') || ''
    }
    return ''
  })

  const [activeSearchQuery, setActiveSearchQuery] = useState<string>(() => {
    if (typeof window !== 'undefined' && window.location.pathname === '/search') {
      const params = new URLSearchParams(window.location.search)
      return params.get('q') || ''
    }
    return ''
  })

  // Public categories loaded from server database API
  const [serverCategories, setServerCategories] = useState<StorefrontCategory[]>([])

  // Dynamically merged categories from server-loaded categories + loaded products
  const categories = useMemo<StorefrontCategory[]>(
    () => deriveStorefrontCategories(storefrontProducts, serverCategories),
    [storefrontProducts, serverCategories]
  )

  // Primary product with a genuine database image for the Hero visual showcase
  const heroProduct = useMemo<PublicProduct | undefined>(
    () => storefrontProducts.find((p) => Boolean(p.image_url?.trim())) || storefrontProducts[0],
    [storefrontProducts]
  )

  // Dynamic catalog product count across all approved categories
  const totalCatalogCount = useMemo(() => {
    const sum = categories.reduce((acc, c) => acc + (c.product_count || 0), 0)
    return sum > 0 ? sum : totalStorefrontProducts
  }, [categories, totalStorefrontProducts])

  // Current active category metadata (if filtered on storefront)
  const activeCategory = useMemo<StorefrontCategory | null>(() => {
    if (selectedCategoryId === 'ALL') return null
    return categories.find((c) => c.id === selectedCategoryId) || null
  }, [categories, selectedCategoryId])

  // Dedicated Category Page route matching: /categories/:slug
  const categoryMatch = currentPath.match(/^\/categories\/([a-z0-9-]+)\/?$/i)
  const activeCategorySlug = categoryMatch ? categoryMatch[1].toLowerCase() : null
  const activeCategoryObject = useMemo(() => {
    if (!activeCategorySlug) return null
    return categories.find((c) => c.slug.toLowerCase() === activeCategorySlug) || null
  }, [categories, activeCategorySlug])

  // Dedicated Product Detail Page route matching: /products/:id
  const isProductRoute = currentPath.startsWith('/products/')
  const productMatch = currentPath.match(/^\/products\/(\d+)\/?$/i)
  const activeProductId = productMatch ? parseInt(productMatch[1], 10) : null

  // Dedicated Boutique Seller Store route matching: /store/:sellerIdOrSlug or /stores/:sellerIdOrSlug
  const storeMatch = currentPath.match(/^\/stores?\/([a-zA-Z0-9_-]+)\/?$/i)
  const activeStoreIdentifier = storeMatch
    ? storeMatch[1].match(/^\d+$/)
      ? parseInt(storeMatch[1], 10)
      : storeMatch[1]
    : null

  // Handler when user clicks a category card:
  // Navigates to dedicated Category Page (/categories/:slug) without scrolling down the homepage
  const handleCategoryClick = useCallback((category: StorefrontCategory) => {
    const path = `/categories/${category.slug}`
    window.history.pushState(null, '', path)
    setCurrentPath(path)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  // Dedicated loader for storefront products with pagination and category filtering
  const loadCategoryProducts = useCallback(
    async (catId: number | 'ALL', page: number, isLoadMore = false, signal?: AbortSignal) => {
      if (isLoadMore) {
        setIsLoadingMoreProducts(true)
      } else {
        setIsLoadingProducts(true)
        setProductsError(null)
      }

      try {
        const res = await fetchPublicProductsResponse(
          {
            categoryId: catId === 'ALL' ? undefined : catId,
            limit: STOREFRONT_PAGE_SIZE,
            page,
          },
          signal
        )

        setStorefrontProducts((prev) => {
          const updated = isLoadMore ? [...prev, ...res.products] : res.products
          storefrontCacheRef.current.set(catId, {
            products: updated,
            total: res.total,
            page,
          })
          return updated
        })
        setTotalStorefrontProducts(res.total)
        setStorefrontPage(page)
      } catch (err) {
        if (err instanceof Error && err.name === 'AbortError') return
        if (!isLoadMore) {
          setProductsError(err instanceof Error ? err.message : 'Unable to load products. Please check your connection.')
        } else {
          console.error('Failed to load more products:', err)
        }
      } finally {
        setIsLoadingProducts(false)
        setIsLoadingMoreProducts(false)
      }
    },
    []
  )

  // Handler for category filter pills in "Featured Products" section:
  // Selects category or resets to 'ALL' in-place WITHOUT scrolling, using cached or newly fetched products
  const handleFilterPillClick = useCallback(
    (categoryId: number | 'ALL') => {
      setSelectedCategoryId(categoryId)
      const cached = storefrontCacheRef.current.get(categoryId)
      if (cached && cached.products.length > 0) {
        setStorefrontProducts(cached.products)
        setTotalStorefrontProducts(cached.total)
        setStorefrontPage(cached.page)
        setIsLoadingProducts(false)
        setProductsError(null)
      } else {
        loadCategoryProducts(categoryId, 1, false)
      }
    },
    [loadCategoryProducts]
  )

  // Handler for "Load More" pagination in Featured Products section
  const handleLoadMore = useCallback(() => {
    if (isLoadingMoreProducts || storefrontProducts.length >= totalStorefrontProducts) return
    const nextPage = storefrontPage + 1
    loadCategoryProducts(selectedCategoryId, nextPage, true)
  }, [isLoadingMoreProducts, storefrontProducts.length, totalStorefrontProducts, storefrontPage, selectedCategoryId, loadCategoryProducts])

  // Handler to retry fetching products on network error
  const handleRetryProducts = useCallback(() => {
    loadCategoryProducts(selectedCategoryId, 1, false)
  }, [selectedCategoryId, loadCategoryProducts])

  // Handler when user submits search from Navbar (Enter key, search button, suggestion, or View all button)
  const handleSearchSubmit = useCallback((query: string) => {
    const trimmed = query.trim()
    if (!trimmed) return
    setNavbarSearchQuery(trimmed)
    setActiveSearchQuery(trimmed)
    window.history.pushState(null, '', `/search?q=${encodeURIComponent(trimmed)}`)
    setCurrentPath('/search')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  // Handler to clear search and return to Home Storefront
  const handleClearSearch = useCallback(() => {
    setNavbarSearchQuery('')
    setActiveSearchQuery('')
    window.history.pushState(null, '', '/')
    setCurrentPath('/')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  // Handler to smoothly navigate home or to specific home section anchors (#home, #categories, #products)
  const handleNavigateHome = useCallback((hash?: string) => {
    setNavbarSearchQuery('')
    setActiveSearchQuery('')
    if (currentPath !== '/') {
      window.history.pushState(null, '', '/' + (hash || ''))
      setCurrentPath('/')
    }
    if (hash) {
      const id = hash.replace(/^#/, '')
      setTimeout(() => {
        const el = document.getElementById(id)
        if (el) {
          el.scrollIntoView({ behavior: 'smooth' })
        } else {
          window.scrollTo({ top: 0, behavior: 'smooth' })
        }
      }, 50)
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' })
    }
  }, [currentPath])

  // Handler when user selects a product card or search suggestion:
  // Navigates directly to dedicated Product Detail Page (/products/:id)
  const handleSelectProduct = useCallback((product: PublicProduct) => {
    const path = `/products/${product.id}`
    window.history.pushState(null, '', path)
    setCurrentPath(path)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  const isFetchingProductsRef = useRef(false)

  const handleProductCardAddToCart = useCallback((product: PublicProduct, message: string) => {
    setProfileNotice({
      type: 'success',
      message: message || `${product.name} added to your shopping bag.`,
    })
  }, [])

  useEffect(() => {
    // Only load homepage products when actively on the storefront home route
    if (currentPath !== '/') return
    if (storefrontProducts.length > 0 || isFetchingProductsRef.current) return

    const controller = new AbortController()
    isFetchingProductsRef.current = true
    loadCategoryProducts('ALL', 1, false, controller.signal).finally(() => {
      isFetchingProductsRef.current = false
    })

    return () => {
      controller.abort()
      isFetchingProductsRef.current = false
    }
  }, [currentPath, storefrontProducts.length, loadCategoryProducts])

  // Fetch live published homepage layout and curation
  useEffect(() => {
    if (currentPath !== '/') return
    getPublicHomepage()
      .then((cfg) => {
        setHomepageConfig(cfg)
      })
      .catch((err) => {
        console.warn('Unable to load live published homepage configuration:', err)
      })
  }, [currentPath])

  // Derive active storefront sections ordered according to published configuration
  const homepageSections = useMemo<HomepageSection[]>(() => {
    if (homepageConfig && homepageConfig.sections.length > 0) {
      return homepageConfig.sections
    }
    return [
      { id: 1, section_key: 'categories', title: 'Shop by Category', is_enabled: true, display_order: 1, mode: 'MANUAL', max_items: 8, is_published: true, items: [], products: [], categories: [] },
      { id: 2, section_key: 'trending', title: 'Trending Now', is_enabled: true, display_order: 2, mode: 'MANUAL', max_items: 8, is_published: true, items: [], products: [], categories: [] },
      { id: 3, section_key: 'deals', title: 'Deals of the Day', is_enabled: true, display_order: 3, mode: 'MANUAL', max_items: 8, is_published: true, items: [], products: [], categories: [] },
      { id: 4, section_key: 'featured', title: 'Featured Products', is_enabled: true, display_order: 4, mode: 'MANUAL', max_items: 8, is_published: true, items: [], products: [], categories: [] },
      { id: 5, section_key: 'new_arrivals', title: 'New Arrivals', is_enabled: true, display_order: 5, mode: 'AUTOMATIC', max_items: 8, is_published: true, items: [], products: [], categories: [] },
    ]
  }, [homepageConfig])

  const loadCategories = useCallback((signal?: AbortSignal) => {
    fetchPublicCategories(signal)
      .then((items) => {
        if (items && items.length > 0) {
          setServerCategories(items)
        }
      })
      .catch((err) => {
        if (err instanceof Error && err.name === 'AbortError') return
        console.warn('Unable to load live categories from server:', err)
      })
  }, [])

  // Initial categories fetch and cross-tab/admin synchronization listener
  useEffect(() => {
    const controller = new AbortController()
    loadCategories(controller.signal)

    const handleCategoriesUpdated = () => {
      loadCategories()
    }
    window.addEventListener('markethub:categories-updated', handleCategoriesUpdated)

    return () => {
      controller.abort()
      window.removeEventListener('markethub:categories-updated', handleCategoriesUpdated)
    }
  }, [loadCategories])

  // Re-fetch categories whenever returning to the storefront route
  useEffect(() => {
    if (currentPath === '/') {
      loadCategories()
    }
  }, [currentPath, loadCategories])

  // Listen for centralized session expiration events from protected API calls
  useEffect(() => {
    const unsubscribe = authService.onSessionExpired((message) => {
      // 1. Explicitly close any open auth modal / dialog
      setIsAuthModalOpen(false)
      setIsSellerAuthModalOpen(false)

      // 2. Clear authenticated user state and auth checking flag
      setCurrentUser(null)
      cartService.setActiveUser(null)
      wishlistService.clearActiveUser()
      setIsAuthChecking(false)

      // 3. Clear stale route and navigate to public homepage (#home)
      window.history.replaceState(null, '', '/#home')
      setCurrentPath('/')

      // 4. Display one clear toast notification
      setProfileNotice({
        type: 'error',
        message: message || 'Your session has expired. Please sign in again.',
      })
    })

    return () => unsubscribe()
  }, [])

  useEffect(() => {
    const handleSyncError = (event: Event) => {
      const detail = (event as CustomEvent<{ message?: string }>).detail
      setProfileNotice({
        type: 'error',
        message: detail?.message || 'Changes could not be synchronized. Please try again.',
      })
    }
    window.addEventListener('markethub:cart-sync-error', handleSyncError)
    window.addEventListener('markethub:wishlist-sync-error', handleSyncError)
    return () => {
      window.removeEventListener('markethub:cart-sync-error', handleSyncError)
      window.removeEventListener('markethub:wishlist-sync-error', handleSyncError)
    }
  }, [])

  const [isViewingProfile, setIsViewingProfile] = useState(false)

  // Version counter incremented whenever an application is submitted in SellerModal to trigger re-check
  const [sellerAppCheckVersion, setSellerAppCheckVersion] = useState(0)

  /**
   * Listen to browser back/forward buttons (popstate events).
   * Ensures that if the user clicks back/forward in the browser:
   * 1. Unauthorized users cannot enter role-protected routes.
   * 2. Authenticated admins stay in /admin.
   * 3. Authenticated sellers stay in /seller.
   */
  useEffect(() => {
    const handlePopState = () => {
      const target = window.location.pathname
      const token = authService.getToken()
      const role = currentUser?.role?.toUpperCase()

      if (target === '/admin') {
        if (!token || !currentUser || role !== 'ADMIN') {
          window.history.replaceState(null, '', '/#home')
          setCurrentPath('/')
          setIsAuthModalOpen(false)
          setProfileNotice({
            type: 'error',
            message: 'Admin access required. Please sign in with an administrator account.',
          })
          return
        }
      } else if (target === '/seller') {
        if (token && currentUser && role === 'ADMIN') {
          window.history.replaceState(null, '', '/admin')
          setCurrentPath('/admin')
          return
        }
        if (token && currentUser && hasRestrictedSellerApplication(currentUser)) {
          window.history.replaceState(null, '', SELLER_APPLICATION_STATUS_PATH)
          setCurrentPath(SELLER_APPLICATION_STATUS_PATH)
          return
        }
        if (
          !token ||
          !currentUser ||
          role !== 'SELLER' ||
          currentUser.seller_application_status?.toUpperCase() !== 'APPROVED'
        ) {
          window.history.replaceState(null, '', '/#home')
          setCurrentPath('/')
          setIsAuthModalOpen(false)
          setProfileNotice({
            type: 'error',
            message: 'Seller access required. Please sign in with an approved seller account.',
          })
          return
        }
      } else if (target === SELLER_APPLICATION_STATUS_PATH) {
        if (!token || !currentUser || !hasRestrictedSellerApplication(currentUser)) {
          const redirectPath =
            role === 'ADMIN'
              ? '/admin'
              : role === 'SELLER' && currentUser?.seller_application_status?.toUpperCase() === 'APPROVED'
                ? '/seller'
                : '/'
          window.history.replaceState(null, '', redirectPath === '/' ? '/#home' : redirectPath)
          setCurrentPath(redirectPath)
          if (redirectPath === '/') {
            setProfileNotice({
              type: 'error',
              message: 'Seller application status is unavailable for this account.',
            })
          }
          return
        }
      } else if (target === '/become-a-seller' || target === '/seller/register') {
        const status = currentUser?.seller_application_status?.toUpperCase()
        if (role === 'SELLER' && status === 'APPROVED') {
          window.history.replaceState(null, '', '/seller')
          setCurrentPath('/seller')
          return
        }
        if (role === 'SELLER' && status === 'PENDING') {
          window.history.replaceState(null, '', SELLER_APPLICATION_STATUS_PATH)
          setCurrentPath(SELLER_APPLICATION_STATUS_PATH)
          return
        }
      } else if (target === '/search' || target === '/') {
        const params = new URLSearchParams(window.location.search)
        const q = params.get('q') || ''
        setActiveSearchQuery(q)
        setNavbarSearchQuery(q)
      } else if (target.startsWith('/categories/') || target.startsWith('/products/') || target.startsWith('/store')) {
        setNavbarSearchQuery('')
        setActiveSearchQuery('')
      }

      setCurrentPath(target)
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [currentUser, openAuthModal])

  /**
   * Programmatic navigation helper with role-based access checks.
   * Updates browser address bar using window.history.pushState.
   */
  const navigate = useCallback((path: string, userOverride?: AuthUser | null) => {
    const activeUser = userOverride !== undefined ? userOverride : currentUser
    const role = activeUser?.role?.toUpperCase()

    if (path === '/admin') {
      if (!activeUser) {
        openAuthModal()
        setProfileNotice({
          type: 'error',
          message: 'Admin access required. Please sign in with an administrator account.',
        })
        return
      }
      if (role !== 'ADMIN') {
        setProfileNotice({
          type: 'error',
          message: 'Access denied: Administrator privileges required to access the Admin Dashboard.',
        })
        return
      }
    }

    if (path === '/seller') {
      if (!activeUser) {
        openAuthModal()
        setProfileNotice({
          type: 'error',
          message: 'Seller access required. Please sign in with an approved seller account.',
        })
        return
      }
      if (role === 'ADMIN') {
        path = '/admin'
      } else if (role === 'SELLER' && activeUser.seller_application_status?.toUpperCase() === 'APPROVED') {
        // Approved sellers may enter the dashboard.
      } else if (hasRestrictedSellerApplication(activeUser)) {
        path = SELLER_APPLICATION_STATUS_PATH
      } else {
        setProfileNotice({
          type: 'error',
          message: 'Access denied: Approved seller privileges are required to access the Seller Dashboard.',
        })
        return
      }
    }

    if (path === SELLER_APPLICATION_STATUS_PATH) {
      if (!activeUser) {
        openAuthModal()
        setProfileNotice({
          type: 'error',
          message: 'Please sign in to view your seller application status.',
        })
        return
      }
      if (role === 'ADMIN') {
        path = '/admin'
      } else if (role === 'SELLER' && activeUser.seller_application_status?.toUpperCase() === 'APPROVED') {
        path = '/seller'
      } else if (!hasRestrictedSellerApplication(activeUser)) {
        setProfileNotice({
          type: 'error',
          message: 'Seller application status is unavailable for this account.',
        })
        path = '/'
      }
    }

    if (path === '/become-a-seller' || path === '/seller/register') {
      const status = activeUser?.seller_application_status?.toUpperCase()
      if (role === 'ADMIN') {
        path = '/admin'
      } else if (role === 'SELLER') {
        if (status === 'DRAFT' || status === 'REJECTED') {
          // Allow resuming draft application or reapplying
        } else if (status === 'APPROVED') {
          setProfileNotice({
            type: 'success',
            message: 'Your account is already an approved seller.',
          })
          path = '/seller'
        } else if (status === 'PENDING') {
          path = SELLER_APPLICATION_STATUS_PATH
        }
      }
    }

    if (window.location.pathname !== path) {
      window.history.pushState(null, '', path)
    }
    setCurrentPath(path)
  }, [currentUser, openAuthModal])

  /**
   * Initial Session Verification:
   * On component mount, check if a JWT is stored in sessionStorage.
   * If found, call /api/auth/me to restore user details and role.
   */
  useEffect(() => {
    const token = authService.getToken()
    if (!token) return

    let isMounted = true
    authService
      .getCurrentUser()
      .then((user) => {
        if (!isMounted) return
        setCurrentUser(user)
        void cartService.activateUser(user.id)
        void wishlistService.syncOnLogin(user.id)
        setIsAuthChecking(false)

        const role = user.role?.toUpperCase()
        const currentWindowPath = window.location.pathname

        // Enforce route protection based on the CURRENT tab's pathname:
        if (currentWindowPath === '/admin') {
          // If accessing /admin, require ADMIN role
          if (role !== 'ADMIN') {
            window.history.replaceState(null, '', '/')
            setCurrentPath('/')
            setProfileNotice({
              type: 'error',
              message: 'Access denied: Administrator privileges required to access the Admin Dashboard.',
            })
          }
        } else if (currentWindowPath === '/seller') {
          if (role === 'ADMIN') {
            window.history.replaceState(null, '', '/admin')
            setCurrentPath('/admin')
          } else if (role === 'SELLER' && user.seller_application_status?.toUpperCase() === 'APPROVED') {
            // Approved sellers may access the dashboard.
          } else if (hasRestrictedSellerApplication(user)) {
            window.history.replaceState(null, '', SELLER_APPLICATION_STATUS_PATH)
            setCurrentPath(SELLER_APPLICATION_STATUS_PATH)
          } else {
            window.history.replaceState(null, '', '/')
            setCurrentPath('/')
            setProfileNotice({
              type: 'error',
              message: 'Access denied: Approved seller privileges are required to access the Seller Dashboard.',
            })
          }
        } else if (currentWindowPath === SELLER_APPLICATION_STATUS_PATH) {
          if (role === 'ADMIN') {
            window.history.replaceState(null, '', '/admin')
            setCurrentPath('/admin')
          } else if (role === 'SELLER' && user.seller_application_status?.toUpperCase() === 'APPROVED') {
            window.history.replaceState(null, '', '/seller')
            setCurrentPath('/seller')
          } else if (!hasRestrictedSellerApplication(user)) {
            window.history.replaceState(null, '', '/')
            setCurrentPath('/')
            setProfileNotice({
              type: 'error',
              message: 'Seller application status is unavailable for this account.',
            })
          }
        } else if (currentWindowPath === '/become-a-seller' || currentWindowPath === '/seller/register') {
          const status = user.seller_application_status?.toUpperCase()
          if (role === 'ADMIN') {
            window.history.replaceState(null, '', '/admin')
            setCurrentPath('/admin')
          } else if (role === 'SELLER' && status === 'APPROVED') {
            window.history.replaceState(null, '', '/seller')
            setCurrentPath('/seller')
          } else if (role === 'SELLER' && status === 'PENDING') {
            window.history.replaceState(null, '', SELLER_APPLICATION_STATUS_PATH)
            setCurrentPath(SELLER_APPLICATION_STATUS_PATH)
          }
        }
        // If currentWindowPath is '/' (or any public route), retain the tab's location!
        // Never hijack a user away from the storefront Home Page.
      })
      .catch((err) => {
        if (!isMounted) return
        setIsAuthChecking(false)
        if (err instanceof authService.AuthError && (err.status === 401 || err.status === 403)) {
          authService.clearToken()
          setCurrentUser(null)
          setIsAuthModalOpen(false)
          window.history.replaceState(null, '', '/#home')
          setCurrentPath('/')
          setProfileNotice({
            type: 'error',
            message: 'Your session has expired. Please sign in again.',
          })
          return
        }
      })

    return () => {
      isMounted = false
    }
  }, [openAuthModal])


  // Auto-dismiss notification toast after 4 seconds
  useEffect(() => {
    if (profileNotice) {
      const timer = setTimeout(() => setProfileNotice(null), 4000)
      return () => clearTimeout(timer)
    }
  }, [profileNotice])

  /**
   * Background check to detect if an active BUYER with a PENDING seller application has been approved.
   *
   * Architectural Design:
   * 1. Normal BUYERs without a seller application do NOT trigger periodic approval checks.
   * 2. Only users with a PENDING seller application have their approval status periodically checked.
   * 3. Polling queries the dedicated /api/seller/application-status endpoint, NOT /api/auth/me.
   * 4. /api/auth/me is fetched only once when status transitions to 'APPROVED' to update the role and navigate.
   * 5. Polling pauses when the browser tab is hidden (document.visibilityState === 'hidden').
   * 6. Overlapping requests are prevented with an in-flight guard.
   * 7. Timers and event listeners are cleanly disposed on unmount or user change.
   */
  useEffect(() => {
    // 1. Only users with pending seller applications have status polled
    if (!currentUser || (currentUser.role?.toUpperCase() !== 'BUYER' && currentUser.role?.toUpperCase() !== 'SELLER')) return

    // 2. Check existing trustworthy state: Does this user have a known PENDING seller application?
    // Normal BUYERs who have never applied return false.
    // They will NOT trigger any initial application-status request or any periodic polling.
    if (!sellerService.getPendingSellerAppFlag(currentUser.id)) {
      return
    }

    let isMounted = true
    let isChecking = false
    let pollInterval: ReturnType<typeof setInterval> | null = null
    let lastCheckTime = Date.now()

    const checkApprovalStatus = async (force = false) => {
      // Prevent overlapping checks and do not poll while browser tab is hidden
      if (isChecking) return
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return

      const now = Date.now()
      // Throttle event-driven triggers (focus/visibility) to at most once per 15 seconds
      if (!force && now - lastCheckTime < 15000) return

      const token = authService.getToken()
      if (!token) return

      isChecking = true
      try {
        // Poll the dedicated application status endpoint, NOT /api/auth/me
        const statusData = await sellerService.getSellerApplicationStatus()
        lastCheckTime = Date.now()
        if (!isMounted) return

        // If the user has not applied or was rejected, stop polling and clear pending flag
        if (!statusData.has_applied || statusData.status === 'REJECTED') {
          sellerService.setPendingSellerAppFlag(currentUser.id, false)
          if (pollInterval) {
            clearInterval(pollInterval)
            pollInterval = null
          }
          return
        }

        // If approved by admin, refresh current user once to update role and redirect
        if (statusData.status === 'APPROVED') {
          sellerService.setPendingSellerAppFlag(currentUser.id, false)
          if (pollInterval) {
            clearInterval(pollInterval)
            pollInterval = null
          }

          const updatedUser = await authService.getCurrentUser()
          if (!isMounted) return

          setCurrentUser(updatedUser)
          setProfileNotice({
            type: 'success',
            message: 'Your seller application has been approved! Redirecting to Seller Dashboard...',
          })
          navigate('/seller', updatedUser)
        }
      } catch {
        // Silently ignore transient network or polling errors without clearing token
      } finally {
        isChecking = false
      }
    }

    // Initial check for known pending applicant
    checkApprovalStatus(true)

    // Poll periodically every 60 seconds while buyer session is active
    pollInterval = setInterval(() => {
      checkApprovalStatus(true)
    }, 60000)

    // Check on tab visibility or window focus
    const handleVisibilityChange = () => {
      if (typeof document !== 'undefined' && document.visibilityState === 'visible') {
        checkApprovalStatus(false)
      }
    }

    const handleFocus = () => {
      if (typeof document === 'undefined' || document.visibilityState === 'visible') {
        checkApprovalStatus(false)
      }
    }

    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', handleVisibilityChange)
    }
    window.addEventListener('focus', handleFocus)

    return () => {
      isMounted = false
      if (pollInterval) {
        clearInterval(pollInterval)
      }
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', handleVisibilityChange)
      }
      window.removeEventListener('focus', handleFocus)
    }
  }, [currentUser, navigate, sellerAppCheckVersion])

  const handleLogout = async () => {
    // 1. Immediately reset authenticated session and user-specific modal states synchronously
    setIsAuthModalOpen(false)
    setIsSellerAuthModalOpen(false)
    setCurrentUser(null)
    cartService.setActiveUser(null)
    wishlistService.clearActiveUser()
    window.history.replaceState(null, '', '/#home')
    setCurrentPath('/')
    setProfileNotice({
      type: 'success',
      message: 'You have been successfully logged out.',
    })

    // 2. Perform backend logout & clear token safely
    try {
      await authService.logout()
    } catch {
      // Backend offline; client-side token is already cleared safely
    }
  }

  const handleViewProfile = async () => {
    if (isViewingProfile) return
    if (!currentUser) return

    setIsViewingProfile(true)
    try {
      const user = await authService.getCurrentUser()
      setCurrentUser(user)
    } catch (err) {
      if (err instanceof authService.AuthError && (err.status === 401 || err.status === 403)) {
        // Handled centrally via onSessionExpired
        return
      }

      const message =
        err instanceof Error ? err.message : 'Could not connect to authentication server.'
      setProfileNotice({ type: 'error', message })
    } finally {
      setIsViewingProfile(false)
    }
  }

  const handleAuthSuccess = useCallback(
    (user: AuthUser, welcomeMessage: string) => {
      setCurrentUser(user)
      setIsAuthModalOpen(false)
      void cartService.activateUser(user.id)
      void wishlistService.syncOnLogin(user.id)
      if (user?.role?.toUpperCase() === 'ADMIN') {
        navigate('/admin', user)
        setProfileNotice({
          type: 'success',
          message: `Welcome to MarketHub Admin Portal, ${user.name}!`,
        })
      } else if (
        user?.role?.toUpperCase() === 'SELLER' &&
        user.seller_application_status?.toUpperCase() === 'APPROVED'
      ) {
        navigate('/seller', user)
        setProfileNotice({
          type: 'success',
          message: `Welcome to your Seller Dashboard, ${user.name}!`,
        })
      } else if (hasRestrictedSellerApplication(user)) {
        navigate(SELLER_APPLICATION_STATUS_PATH, user)
      } else {
        navigate('/', user)
        setProfileNotice({
          type: 'success',
          message: welcomeMessage,
        })
      }
    },
    [navigate]
  )

  // ---------------------------------------------------------------------------
  // View 1: Separate Admin Dashboard View (/admin)
  // ---------------------------------------------------------------------------
  if (currentPath === '/admin') {
    if (isAuthChecking) {
      return (
        <div
          style={{
            minHeight: '100vh',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: 'var(--bg-primary, #F8F9FA)',
            color: 'var(--text-primary, #1A1D1F)',
          }}
        >
          <div
            style={{
              width: '40px',
              height: '40px',
              border: '3px solid rgba(200, 241, 105, 0.2)',
              borderTopColor: '#C8F169',
              borderRadius: '50%',
              animation: 'spin 0.8s linear infinite',
            }}
          />
          <p style={{ marginTop: '1.25rem', fontSize: '0.92rem', color: 'var(--text-muted, #6C727A)' }}>
            Verifying admin authorization...
          </p>
        </div>
      )
    }

    if (currentUser?.role?.toUpperCase() === 'ADMIN') {
      return (
        <Suspense fallback={<RouteLoadingFallback />}>
          <>
          <AdminDashboard
            currentUser={currentUser}
            onLogout={handleLogout}
          />
          <ProfileNotice notice={profileNotice} onClose={() => setProfileNotice(null)} />
          </>
        </Suspense>
      )
    }

    // Safety fallback while redirecting
    return null
  }

  // ---------------------------------------------------------------------------
  // View 2: Separate Seller Dashboard View (/seller)
  // ---------------------------------------------------------------------------
  if (currentPath === '/seller') {
    if (isAuthChecking) {
      return (
        <div
          style={{
            minHeight: '100vh',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: 'var(--bg-primary, #F8F9FA)',
            color: 'var(--text-primary, #1A1D1F)',
          }}
        >
          <div
            style={{
              width: '40px',
              height: '40px',
              border: '3px solid rgba(200, 241, 105, 0.2)',
              borderTopColor: '#C8F169',
              borderRadius: '50%',
              animation: 'spin 0.8s linear infinite',
            }}
          />
          <p style={{ marginTop: '1.25rem', fontSize: '0.92rem', color: 'var(--text-muted, #6C727A)' }}>
            Verifying seller merchant authorization...
          </p>
        </div>
      )
    }

    const role = currentUser?.role?.toUpperCase()
    if (role === 'SELLER' && currentUser?.seller_application_status?.toUpperCase() === 'APPROVED') {
      return (
        <Suspense fallback={<RouteLoadingFallback />}>
          <>
          <SellerDashboard
            currentUser={currentUser!}
            onLogout={handleLogout}
            onResumeApplication={() => navigate('/become-a-seller')}
            onReapply={() => navigate('/become-a-seller')}
          />
          <ProfileNotice notice={profileNotice} onClose={() => setProfileNotice(null)} />
          </>
        </Suspense>
      )
    }

    // Safety fallback while redirecting
    return null
  }

  if (currentPath === SELLER_APPLICATION_STATUS_PATH) {
    if (isAuthChecking) {
      return <RouteLoadingFallback />
    }

    if (hasRestrictedSellerApplication(currentUser)) {
      return (
        <Suspense fallback={<RouteLoadingFallback />}>
          <>
          <SellerDashboard
            currentUser={currentUser!}
            applicationStatusOnly
            onApproved={() => navigate('/seller', currentUser!)}
            onLogout={handleLogout}
            onResumeApplication={() => navigate('/become-a-seller')}
            onReapply={() => navigate('/become-a-seller')}
          />
          <ProfileNotice notice={profileNotice} onClose={() => setProfileNotice(null)} />
          </>
        </Suspense>
      )
    }

    return null
  }

  // ---------------------------------------------------------------------------
  // View 2.5: Dedicated Seller Registration Page (/become-a-seller)
  // ---------------------------------------------------------------------------
  if (currentPath === '/become-a-seller' || currentPath === '/seller/register') {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <>
        <SellerRegistrationPage
          currentUser={currentUser}
          onNavigateHome={() => navigate('/')}
          onOpenLogin={openSellerAuthModal}
          onGoToDashboard={() => navigate('/seller', currentUser)}
          onSaveAndExit={(updatedUser) => {
            if (updatedUser) {
              setCurrentUser(updatedUser)
            }
            navigate('/seller', updatedUser || currentUser)
            setProfileNotice({
              type: 'success',
              message: 'Application draft saved! You can resume at any time.',
            })
          }}
          onApplicationSubmitted={(submittedUser) => {
            if (submittedUser) {
              setCurrentUser(submittedUser)
            }
            setSellerAppCheckVersion((v) => v + 1)
            navigate('/seller', submittedUser || currentUser)
          }}
        />
        <ProfileNotice notice={profileNotice} onClose={() => setProfileNotice(null)} />
        <AuthModal
          isOpen={isAuthModalOpen}
          onClose={() => setIsAuthModalOpen(false)}
          onSuccess={handleAuthSuccess}
        />
        <SellerAuthModal
          isOpen={isSellerAuthModalOpen}
          onClose={() => setIsSellerAuthModalOpen(false)}
          onSuccess={(user, message) => {
            setIsSellerAuthModalOpen(false)
            handleAuthSuccess(user, message)
          }}
        />
        </>
      </Suspense>
    )
  }

  // ---------------------------------------------------------------------------
  // View 3: Buyer & Merchant Marketplace Storefront (/)
  // ---------------------------------------------------------------------------
  return (
    <>
      {/* 1. Navigation Header */}
      <Navbar
        currentUser={currentUser}
        isAuthChecking={isAuthChecking}
        onOpenAuthModal={openAuthModal}
        onViewProfile={handleViewProfile}
        onLogout={handleLogout}
        onOpenSellerModal={() => navigate('/become-a-seller')}
        onNavigateToAdmin={() => navigate('/admin', currentUser)}
        onNavigateToSeller={() => navigate('/seller', currentUser)}
        searchQuery={navbarSearchQuery}
        onSearchChange={setNavbarSearchQuery}
        onSearchSubmit={handleSearchSubmit}
        onNavigateHome={handleNavigateHome}
        products={storefrontProducts}
        isLoadingProducts={isLoadingProducts}
        productsError={productsError}
        onSelectProduct={handleSelectProduct}
        onOpenCart={() => setIsCartDrawerOpen(true)}
        onOpenOrders={() => {
          if (!currentUser) openAuthModal()
          else setIsOrdersModalOpen(true)
        }}
        onOpenAddresses={() => {
          if (!currentUser) openAuthModal()
          else setIsAddressModalOpen(true)
        }}
        onNavigateWishlist={() => navigate('/wishlist')}
      />

      <Suspense fallback={<RouteLoadingFallback />}>
      {currentPath === '/wishlist' ? (
        <WishlistPage
          onSelectProduct={handleSelectProduct}
          onNavigateHome={handleNavigateHome}
          onOpenAuthModal={openAuthModal}
          currentUser={currentUser}
        />
      ) : currentPath === '/search' ? (
        <SearchResultsPage
          query={activeSearchQuery}
          categories={categories}
          onClearSearch={handleClearSearch}
          onSelectProduct={handleSelectProduct}
          onSearchSubmit={handleSearchSubmit}
        />
      ) : activeCategorySlug ? (
        <CategoryPage
          categorySlug={activeCategorySlug}
          category={activeCategoryObject}
          allCategories={categories}
          onNavigateHome={handleNavigateHome}
          onSelectCategory={handleCategoryClick}
          onSelectProduct={handleSelectProduct}
        />
      ) : activeStoreIdentifier ? (
        <SellerStorePage
          sellerId={activeStoreIdentifier}
          onSelectProduct={handleSelectProduct}
          onNavigateHome={() => navigate('/')}
        />
      ) : isProductRoute ? (
        <ProductDetailPage
          key={activeProductId ?? 'invalid-product'}
          productId={activeProductId ?? NaN}
          initialProduct={storefrontProducts.find((p) => p.id === activeProductId) || null}
          allProducts={storefrontProducts}
          categories={categories}
          currentUser={currentUser}
          onNavigateHome={handleNavigateHome}
          onSelectCategory={handleCategoryClick}
          onSelectProduct={handleSelectProduct}
          onOpenCheckout={(item) => {
            setDirectBuyItem(item || null)
            setIsCheckoutModalOpen(true)
          }}
          onNavigateToStore={(sellerId) => navigate(`/store/${sellerId}`)}
        />
      ) : (
        <main className="storefront-main">
          {/* 1. Hero Campaign Section */}
          <HeroSection
            categories={categories}
            heroProduct={heroProduct}
            onSelectCategory={handleCategoryClick}
            onNavigateSection={handleNavigateHome}
          />

          {/* Dynamic Admin-Controlled Homepage Sections (Ordered according to live database configuration) */}
          {homepageSections.map((sec) => {
            if (!sec.is_enabled) return null

            switch (sec.section_key) {
              case 'categories': {
                const catsToUse = sec.categories && sec.categories.length > 0 ? sec.categories : categories
                return (
                  <CategoryShowcase
                    key={sec.section_key}
                    categories={catsToUse}
                    products={storefrontProducts}
                    onSelectCategory={handleCategoryClick}
                    title={sec.title}
                    subtitle={sec.subtitle || undefined}
                  />
                )
              }
              case 'trending': {
                const prodsToUse = sec.products && sec.products.length > 0 ? sec.products : storefrontProducts
                return (
                  <TrendingSection
                    key={sec.section_key}
                    products={prodsToUse}
                    onSelectProduct={handleSelectProduct}
                    onAddToCart={handleProductCardAddToCart}
                    onViewAll={() => handleNavigateHome('#products')}
                    title={sec.title}
                    subtitle={sec.subtitle || undefined}
                  />
                )
              }
              case 'deals': {
                const prodsToUse = sec.products && sec.products.length > 0 ? sec.products : storefrontProducts
                return (
                  <DealsSection
                    key={sec.section_key}
                    products={prodsToUse}
                    onSelectProduct={handleSelectProduct}
                    onAddToCart={handleProductCardAddToCart}
                    title={sec.title}
                    subtitle={sec.subtitle || undefined}
                  />
                )
              }
              case 'featured': {
                return (
                  <FeaturedProductsSection
                    key={sec.section_key}
                    products={storefrontProducts}
                    categories={categories}
                    selectedCategoryId={selectedCategoryId}
                    totalMatchingCount={totalStorefrontProducts}
                    totalCatalogCount={totalCatalogCount}
                    isLoading={isLoadingProducts}
                    isLoadingMore={isLoadingMoreProducts}
                    hasMore={storefrontProducts.length < totalStorefrontProducts}
                    error={productsError}
                    activeCategory={activeCategory}
                    onFilterCategory={handleFilterPillClick}
                    onLoadMore={handleLoadMore}
                    onSelectProduct={handleSelectProduct}
                    onSelectCategory={handleCategoryClick}
                    onRetry={handleRetryProducts}
                    onAddToCart={handleProductCardAddToCart}
                    title={sec.title}
                    subtitle={sec.subtitle || undefined}
                  />
                )
              }
              case 'new_arrivals': {
                const prodsToUse = sec.products && sec.products.length > 0 ? sec.products : storefrontProducts
                return (
                  <NewArrivalsSection
                    key={sec.section_key}
                    products={prodsToUse}
                    onSelectProduct={handleSelectProduct}
                    onAddToCart={handleProductCardAddToCart}
                    title={sec.title}
                    subtitle={sec.subtitle || undefined}
                  />
                )
              }
              default:
                return null
            }
          })}

          {/* 7. Explore Collections Asymmetric Layout */}
          <CollectionsSection
            categories={categories}
            onSelectCategory={handleCategoryClick}
          />

          {/* 8. Popular Picks / Fast Selling */}
          <PopularPicksSection
            products={storefrontProducts}
            onSelectProduct={handleSelectProduct}
            onAddToCart={handleProductCardAddToCart}
          />

          {/* 9. Brand & Boutique Discovery */}
          <SellerDiscoverySection
            products={storefrontProducts}
            onNavigateToStore={(sellerId) => navigate(`/store/${sellerId}`)}
          />

          {/* 10. Newsletter & Community Collective */}
          <NewsletterSection />
        </main>
      )}
      </Suspense>

      {/* Reusable Comprehensive Editorial Footer */}
      <Footer
        categories={categories}
        onSelectCategory={handleCategoryClick}
        onOpenContactSupport={() => setIsContactSupportModalOpen(true)}
        onBecomeSeller={() => navigate('/become-a-seller')}
        onNavigateHome={handleNavigateHome}
      />

      {/* Status Toast Notification */}
      <ProfileNotice notice={profileNotice} onClose={() => setProfileNotice(null)} />

      {/* Authentication Modal */}
      <AuthModal
        isOpen={isAuthModalOpen}
        onClose={() => setIsAuthModalOpen(false)}
        onSuccess={handleAuthSuccess}
      />
      <SellerAuthModal
        isOpen={isSellerAuthModalOpen}
        onClose={() => setIsSellerAuthModalOpen(false)}
        onSuccess={(user, message) => {
          setIsSellerAuthModalOpen(false)
          handleAuthSuccess(user, message)
        }}
      />

      {/* Contact Support Modal */}
      <ContactSupportModal
        key={isContactSupportModalOpen ? 'contact-modal-open' : 'contact-modal-closed'}
        isOpen={isContactSupportModalOpen}
        onClose={() => setIsContactSupportModalOpen(false)}
        currentUser={currentUser}
      />

      {/* Shopping Bag Drawer */}
      <CartDrawer
        isOpen={isCartDrawerOpen}
        onClose={() => setIsCartDrawerOpen(false)}
        onOpenCheckout={() => {
          setDirectBuyItem(null)
          setIsCheckoutModalOpen(true)
        }}
        onNavigateHome={() => handleNavigateHome('#products')}
      />

      {/* Express Multi-Seller Checkout Modal */}
      <CheckoutModal
        isOpen={isCheckoutModalOpen}
        onClose={() => {
          setIsCheckoutModalOpen(false)
          setDirectBuyItem(null)
        }}
        directBuyItem={directBuyItem}
        currentUser={currentUser}
        onOpenAuthModal={openAuthModal}
        onOpenOrders={() => setIsOrdersModalOpen(true)}
      />

      {/* Buyer Purchase History & Orders Modal */}
      <BuyerOrdersModal
        isOpen={isOrdersModalOpen}
        onClose={() => setIsOrdersModalOpen(false)}
        currentUser={currentUser}
        onOpenAuthModal={openAuthModal}
        onNavigateProduct={(productId) => {
          setIsOrdersModalOpen(false)
          navigate(`/products/${productId}`)
        }}
        onAddToCartNotice={(message) => {
          setProfileNotice({
            type: 'success',
            message,
          })
        }}
      />

      {/* Buyer Delivery Address Management Modal */}
      <AddressManagementModal
        isOpen={isAddressModalOpen}
        onClose={() => setIsAddressModalOpen(false)}
      />
    </>
  )
}

export default App
