import './App.css'

// -----------------------------------------------------------------------------
// Types & Mock Data (Local only - no external dependencies or backend required)
// -----------------------------------------------------------------------------
interface Category {
  id: string
  name: string
  icon: string
  itemCount: string
}

interface Product {
  id: string
  name: string
  price: string
  category: string
  image: string
}

const CATEGORIES: Category[] = [
  {
    id: 'cat-1',
    name: 'Electronics',
    icon: '🎧',
    itemCount: '120+ Items',
  },
  {
    id: 'cat-2',
    name: 'Fashion',
    icon: '👕',
    itemCount: '250+ Items',
  },
  {
    id: 'cat-3',
    name: 'Home & Living',
    icon: '🪴',
    itemCount: '85+ Items',
  },
  {
    id: 'cat-4',
    name: 'Books & Stationery',
    icon: '📚',
    itemCount: '95+ Items',
  },
]

const SAMPLE_PRODUCTS: Product[] = [
  {
    id: 'prod-1',
    name: 'Wireless Over-Ear Headphones',
    price: '$79.99',
    category: 'Electronics',
    image:
      'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=600&q=80',
  },
  {
    id: 'prod-2',
    name: 'Classic Everyday Cotton T-Shirt',
    price: '$24.99',
    category: 'Fashion',
    image:
      'https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=600&q=80',
  },
  {
    id: 'prod-3',
    name: 'Minimalist Ceramic Coffee Mug',
    price: '$16.50',
    category: 'Home & Living',
    image:
      'https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?auto=format&fit=crop&w=600&q=80',
  },
  {
    id: 'prod-4',
    name: 'Hardcover Ruled Notebook',
    price: '$14.00',
    category: 'Books & Stationery',
    image:
      'https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?auto=format&fit=crop&w=600&q=80',
  },
]

// -----------------------------------------------------------------------------
// Main Application Component
// -----------------------------------------------------------------------------
function App() {
  return (
    <>
      {/* 1. Simple Navbar */}
      <header className="navbar">
        <div className="container navbar-inner">
          <div className="navbar-brand-row">
            <a href="#home" className="logo">
              <span>MarketHub</span>
            </a>
          </div>

          <nav className="nav-menu">
            <ul className="nav-links">
              <li>
                <a href="#home" className="active">
                  Home
                </a>
              </li>
              <li>
                <a href="#categories">Categories</a>
              </li>
              <li>
                <a href="#products">Products</a>
              </li>
              <li>
                <a
                  href="#cart"
                  className="cart-button"
                  aria-label="Shopping Cart with 0 items"
                >
                  <span aria-hidden="true">🛒</span> <span>Cart (0)</span>
                </a>
              </li>
            </ul>
          </nav>
        </div>
      </header>

      <main>
        {/* 2. Hero Section */}
        <section id="home" className="hero">
          <div className="container hero-content">
            <h1 className="hero-title">Welcome to MarketHub</h1>
            <p className="hero-description">
              Discover quality products from trusted independent sellers and
              vendors, all in one simple and reliable marketplace.
            </p>
            <a href="#products" className="btn-primary">
              Shop Now
            </a>
          </div>
        </section>

        {/* 3. Product Categories Section */}
        <section id="categories" className="section">
          <div className="container">
            <div className="section-header">
              <h2 className="section-title">Shop by Category</h2>
              <p className="section-subtitle">
                Browse through our popular multi-vendor collections
              </p>
            </div>

            <div className="categories-grid">
              {CATEGORIES.map((category) => (
                <div key={category.id} className="category-card">
                  <div className="category-icon-wrapper">
                    <span className="category-icon" aria-hidden="true">
                      {category.icon}
                    </span>
                  </div>
                  <h3 className="category-name">{category.name}</h3>
                  <p className="category-items">{category.itemCount}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 4. Featured Products Section */}
        <section id="products" className="section section-alt">
          <div className="container">
            <div className="section-header">
              <h2 className="section-title">Featured Products</h2>
              <p className="section-subtitle">
                Handpicked items available directly from our community sellers
              </p>
            </div>

            <div className="products-grid">
              {SAMPLE_PRODUCTS.map((product) => (
                <article key={product.id} className="product-card">
                  <div className="product-image-container">
                    <img
                      src={product.image}
                      alt={product.name}
                      className="product-image"
                      loading="lazy"
                      decoding="async"
                    />
                  </div>

                  <div className="product-body">
                    <span className="product-category-tag">
                      {product.category}
                    </span>
                    <h3 className="product-name">{product.name}</h3>

                    <div className="product-footer">
                      <span className="product-price">{product.price}</span>
                      <span className="product-badge">In Stock</span>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* 5. Simple Footer */}
      <footer className="footer">
        <div className="container">
          <div className="footer-top">
            <div>
              <div className="footer-brand">MarketHub</div>
              <p className="footer-description">
                A simple multi-vendor marketplace platform.
              </p>
            </div>

            <ul className="footer-links">
              <li>
                <a href="#about">About</a>
              </li>
              <li>
                <a href="#contact">Contact</a>
              </li>
            </ul>
          </div>

          <div className="footer-bottom">
            <p>© {new Date().getFullYear()} MarketHub. All rights reserved.</p>
          </div>
        </div>
      </footer>
    </>
  )
}

export default App
