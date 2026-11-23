import type { StorefrontCategory } from '../../types/product'
import { resolveProductImageUrl } from '../../services/productService'

interface CollectionsSectionProps {
  categories: StorefrontCategory[]
  onSelectCategory: (category: StorefrontCategory) => void
}

function getCategoryImg(c?: StorefrontCategory | null): string {
  if (!c) return ''
  return c.image || resolveProductImageUrl((c as unknown as { image_url?: string }).image_url)
}

export function CollectionsSection({ categories, onSelectCategory }: CollectionsSectionProps) {
  if (categories.length === 0) return null

  const mainCategory = categories[0]
  const sideCategory1 = categories[1]
  const sideCategory2 = categories[2]

  const mainImg = getCategoryImg(mainCategory)
  const side1Img = getCategoryImg(sideCategory1)
  const side2Img = getCategoryImg(sideCategory2)

  return (
    <section id="collections" className="homepage-section section-collections">
      <div className="container">
        <div className="homepage-section-header">
          <div className="section-eyebrow-wrapper">
            <span className="section-eyebrow-pill section-eyebrow-purple">CURATED EDITS</span>
          </div>
          <div className="section-header-row">
            <div>
              <h2 className="homepage-section-title">
                Explore <span className="title-highlight-purple">Collections</span>
              </h2>
              <p className="homepage-section-subtitle">
                Editorial edits styled around your modern workspace, wardrobe, and daily living
              </p>
            </div>
          </div>
        </div>

        {/* Asymmetric Editorial Grid */}
        <div className="collections-asymmetric-grid">
          {/* Main Hero Card (Large Span) */}
          <div
            role="button"
            tabIndex={0}
            className="collection-card collection-card-large"
            onClick={() => onSelectCategory(mainCategory)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                onSelectCategory(mainCategory)
              }
            }}
            aria-label={`View ${mainCategory.name} collection`}
          >
            <div className="collection-media">
              {mainImg ? (
                <img
                  src={mainImg}
                  alt={mainCategory.name}
                  loading="lazy"
                  decoding="async"
                />
              ) : (
                <div className="collection-fallback-cover" />
              )}
              <div className="collection-gradient-overlay" />
            </div>
            <div className="collection-content">
              <span className="collection-tag">EDITORIAL EDIT 01</span>
              <h3 className="collection-title">{mainCategory.name}</h3>
              <p className="collection-desc">
                {mainCategory.description || `Explore authenticated ${mainCategory.name} from approved independent creators.`}
              </p>
              <span className="collection-cta">
                <span>Shop {mainCategory.name}</span>
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="5" y1="12" x2="19" y2="12" />
                  <polyline points="12 5 19 12 12 19" />
                </svg>
              </span>
            </div>
          </div>

          {/* Side Card 1 */}
          {sideCategory1 && (
            <div
              role="button"
              tabIndex={0}
              className="collection-card collection-card-stacked"
              onClick={() => onSelectCategory(sideCategory1)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onSelectCategory(sideCategory1)
                }
              }}
              aria-label={`View ${sideCategory1.name} collection`}
            >
              <div className="collection-media">
                {side1Img ? (
                  <img
                    src={side1Img}
                    alt={sideCategory1.name}
                    loading="lazy"
                    decoding="async"
                  />
                ) : (
                  <div className="collection-fallback-cover" />
                )}
                <div className="collection-gradient-overlay" />
              </div>
              <div className="collection-content">
                <span className="collection-tag">EDITORIAL EDIT 02</span>
                <h3 className="collection-title">{sideCategory1.name}</h3>
                <p className="collection-desc">
                  {sideCategory1.description || `Handcrafted ${sideCategory1.name} by independent artisans.`}
                </p>
                <span className="collection-cta">
                  <span>Shop {sideCategory1.name}</span>
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </span>
              </div>
            </div>
          )}

          {/* Side Card 2 */}
          {sideCategory2 && (
            <div
              role="button"
              tabIndex={0}
              className="collection-card collection-card-stacked"
              onClick={() => onSelectCategory(sideCategory2)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onSelectCategory(sideCategory2)
                }
              }}
              aria-label={`View ${sideCategory2.name} collection`}
            >
              <div className="collection-media">
                {side2Img ? (
                  <img
                    src={sideCategory2.image}
                    alt={sideCategory2.name}
                    loading="lazy"
                    decoding="async"
                  />
                ) : (
                  <div className="collection-fallback-cover" />
                )}
                <div className="collection-gradient-overlay" />
              </div>
              <div className="collection-content">
                <span className="collection-tag">EDITORIAL EDIT 03</span>
                <h3 className="collection-title">{sideCategory2.name}</h3>
                <p className="collection-desc">
                  {sideCategory2.description || `Curated ${sideCategory2.name} essentials for modern living.`}
                </p>
                <span className="collection-cta">
                  <span>Shop {sideCategory2.name}</span>
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}

