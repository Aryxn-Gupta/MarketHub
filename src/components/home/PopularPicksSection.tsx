import { useMemo } from 'react'
import type { PublicProduct } from '../../types/product'
import { ProductCard } from '../ProductCard'

interface PopularPicksSectionProps {
  products: PublicProduct[]
  onSelectProduct: (product: PublicProduct) => void
  onAddToCart?: (product: PublicProduct, message: string) => void
}

export function PopularPicksSection({
  products,
  onSelectProduct,
  onAddToCart,
}: PopularPicksSectionProps) {
  // Highlight items with fast inventory turnover (in stock, with limited remaining pieces or high catalog interest)
  const popularProducts = useMemo(() => {
    // Pick products that are in stock
    const inStock = products.filter((p) => p.is_in_stock && p.stock_quantity > 0)
    // Prioritize fast moving (stock <= 20) or slice
    const urgentStock = inStock.filter((p) => p.stock_quantity <= 20)
    if (urgentStock.length >= 4) {
      return urgentStock.slice(0, 8)
    }
    return inStock.slice(0, 8)
  }, [products])

  if (popularProducts.length === 0) return null

  return (
    <section id="popular" className="homepage-section section-popular">
      <div className="container">
        <div className="homepage-section-header">
          <div className="section-eyebrow-wrapper">
            <span className="section-eyebrow-pill section-eyebrow-coral">COMMUNITY FAVORITES</span>
          </div>
          <div className="section-header-row">
            <div>
              <h2 className="homepage-section-title">
                Popular <span className="title-highlight-coral">Picks</span>
              </h2>
              <p className="homepage-section-subtitle">
                High-demand essentials moving quickly — grab yours before the current batch sells out
              </p>
            </div>
            <span className="section-meta-count">Fast Selling Batches</span>
          </div>
        </div>

        <div className="popular-products-grid" role="region" aria-label="Popular picks">
          {popularProducts.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              onSelectProduct={onSelectProduct}
              onAddToCart={onAddToCart}
              badgeText={product.stock_quantity <= 10 ? 'Selling Fast' : 'Top Pick'}
              showQuickAdd={true}
            />
          ))}
        </div>
      </div>
    </section>
  )
}

