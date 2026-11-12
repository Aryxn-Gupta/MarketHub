/**
 * MarketHub Admin Homepage Management Tab
 * Fully functional administrative storefront controller.
 * Enables zero-code manipulation of sections, visibility toggling, reordering,
 * genuine catalog curation, deals pricing, and atomic publish/discard architecture.
 */

import { useState, useEffect, useCallback, useMemo } from 'react'
import type {
  HomepageConfig,
  HomepageSection,
  HomepageItem,
  HomepageSectionMode,
} from '../../types/homepage'
import type { PublicProduct, StorefrontCategory } from '../../types/product'
import {
  getAdminHomepageDraft,
  updateAdminHomepageSection,
  reorderAdminHomepageSections,
  addAdminHomepageItem,
  updateAdminHomepageItem,
  deleteAdminHomepageItem,
  reorderAdminHomepageItems,
  publishAdminHomepage,
  discardAdminHomepageDraft,
  getAdminCatalogProducts,
  getAdminCatalogCategories,
} from '../../services/homepageService'
import { AdminNotification, type AdminNotificationType } from './AdminNotification'
import { formatPrice } from '../../utils/currency'
import '../../styles/components/AdminHomepage.css'

export function AdminHomepageTab() {
  const [config, setConfig] = useState<HomepageConfig | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedSectionKey, setSelectedSectionKey] = useState<string>('categories')

  // Notification state
  const [notification, setNotification] = useState<{
    message: string
    type: AdminNotificationType
  } | null>(null)

  // Modals state
  const [isPublishModalOpen, setIsPublishModalOpen] = useState(false)
  const [isDiscardModalOpen, setIsDiscardModalOpen] = useState(false)
  const [isAddProductModalOpen, setIsAddProductModalOpen] = useState(false)
  const [isAddCategoryModalOpen, setIsAddCategoryModalOpen] = useState(false)
  const [isEditItemModalOpen, setIsEditItemModalOpen] = useState(false)
  const [editingItem, setEditingItem] = useState<HomepageItem | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Catalog Picker state
  const [catalogSearch, setCatalogSearch] = useState('')
  const [catalogCategoryId, setCatalogCategoryId] = useState<number | undefined>(undefined)
  const [catalogProducts, setCatalogProducts] = useState<PublicProduct[]>([])
  const [isCatalogLoading, setIsCatalogLoading] = useState(false)
  const [allCategories, setAllCategories] = useState<StorefrontCategory[]>([])

  // Section inline editing form state
  const [sectionTitle, setSectionTitle] = useState('')
  const [sectionSubtitle, setSectionSubtitle] = useState('')
  const [sectionMode, setSectionMode] = useState<HomepageSectionMode>('MANUAL')
  const [sectionMaxItems, setSectionMaxItems] = useState<number>(8)
  const [isSavingSectionSettings, setIsSavingSectionSettings] = useState(false)

  // Item edit form state
  const [itemBadgeText, setItemBadgeText] = useState('')
  const [itemOriginalPrice, setItemOriginalPrice] = useState<string>('')
  const [itemDealPrice, setItemDealPrice] = useState<string>('')
  const [itemDiscountPercent, setItemDiscountPercent] = useState<string>('')
  const [itemIsActive, setItemIsActive] = useState(true)

  // Fetch initial draft configuration
  const loadDraftConfig = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const data = await getAdminHomepageDraft()
      setConfig(data)
      if (data.sections.length > 0) {
        setSelectedSectionKey((prev) => {
          const match = data.sections.find((s) => s.section_key === prev)
          const target = match || data.sections[0]
          setSectionTitle(target.title)
          setSectionSubtitle(target.subtitle || '')
          setSectionMode(target.mode)
          setSectionMaxItems(target.max_items || 8)
          return target.section_key
        })
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to retrieve homepage draft configuration.')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    let isSubscribed = true
    getAdminHomepageDraft()
      .then((data) => {
        if (!isSubscribed) return
        setConfig(data)
        if (data.sections.length > 0) {
          const first = data.sections[0]
          setSelectedSectionKey(first.section_key)
          setSectionTitle(first.title)
          setSectionSubtitle(first.subtitle || '')
          setSectionMode(first.mode)
          setSectionMaxItems(first.max_items || 8)
        }
        setIsLoading(false)
      })
      .catch((err) => {
        if (!isSubscribed) return
        setError(err instanceof Error ? err.message : 'Failed to retrieve homepage draft configuration.')
        setIsLoading(false)
      })

    getAdminCatalogCategories()
      .then((cats) => {
        if (isSubscribed) setAllCategories(cats)
      })
      .catch(() => {})

    return () => {
      isSubscribed = false
    }
  }, [])

  // Select a section and populate inline form fields
  const handleSelectSection = (sec: HomepageSection) => {
    setSelectedSectionKey(sec.section_key)
    setSectionTitle(sec.title)
    setSectionSubtitle(sec.subtitle || '')
    setSectionMode(sec.mode)
    setSectionMaxItems(sec.max_items || 8)
  }

  // Get active selected section
  const activeSection = useMemo<HomepageSection | undefined>(() => {
    return config?.sections.find((s) => s.section_key === selectedSectionKey)
  }, [config, selectedSectionKey])

  // Section Reordering (Move Up / Down)
  const handleMoveSection = async (index: number, direction: 'up' | 'down') => {
    if (!config) return
    const targetIndex = direction === 'up' ? index - 1 : index + 1
    if (targetIndex < 0 || targetIndex >= config.sections.length) return

    const newSections = [...config.sections]
    const temp = newSections[index]
    newSections[index] = newSections[targetIndex]
    newSections[targetIndex] = temp

    // Update display orders
    const updatedSections = newSections.map((sec, idx) => ({
      ...sec,
      display_order: idx + 1,
    }))

    setConfig({
      ...config,
      sections: updatedSections,
      has_unpublished_changes: true,
    })

    try {
      await reorderAdminHomepageSections(
        updatedSections.map((s) => ({ section_key: s.section_key, display_order: s.display_order }))
      )
      setNotification({
        message: 'Section order updated in draft.',
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to reorder sections.',
        type: 'error',
      })
      loadDraftConfig()
    }
  }

  // Section Visibility Toggle
  const handleToggleSectionEnabled = async (section: HomepageSection, e: React.MouseEvent) => {
    e.stopPropagation()
    const newStatus = !section.is_enabled
    if (!config) return

    // Optimistic update
    setConfig({
      ...config,
      sections: config.sections.map((s) =>
        s.section_key === section.section_key ? { ...s, is_enabled: newStatus } : s
      ),
      has_unpublished_changes: true,
    })

    try {
      await updateAdminHomepageSection(section.section_key, { is_enabled: newStatus })
      setNotification({
        message: `Section "${section.title}" ${newStatus ? 'enabled' : 'hidden'} in draft.`,
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to update section visibility.',
        type: 'error',
      })
      loadDraftConfig()
    }
  }

  // Save Section Settings (Title, Subtitle, Mode, Max Items)
  const handleSaveSectionSettings = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!activeSection || !config) return

    setIsSavingSectionSettings(true)
    try {
      const updated = await updateAdminHomepageSection(activeSection.section_key, {
        title: sectionTitle.trim(),
        subtitle: sectionSubtitle.trim() || undefined,
        mode: sectionMode,
        max_items: Number(sectionMaxItems),
      })

      setConfig({
        ...config,
        sections: config.sections.map((s) =>
          s.section_key === activeSection.section_key ? updated : s
        ),
        has_unpublished_changes: true,
      })

      setNotification({
        message: `Settings for "${updated.title}" saved to draft.`,
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to save section settings.',
        type: 'error',
      })
    } finally {
      setIsSavingSectionSettings(false)
    }
  }

  // Item Reordering within active section
  const handleMoveItem = async (index: number, direction: 'prev' | 'next') => {
    if (!activeSection || !config) return
    const targetIndex = direction === 'prev' ? index - 1 : index + 1
    if (targetIndex < 0 || targetIndex >= activeSection.items.length) return

    const newItems = [...activeSection.items]
    const temp = newItems[index]
    newItems[index] = newItems[targetIndex]
    newItems[targetIndex] = temp

    const reordered = newItems.map((it, idx) => ({
      ...it,
      display_order: idx + 1,
    }))

    setConfig({
      ...config,
      sections: config.sections.map((s) =>
        s.section_key === activeSection.section_key ? { ...s, items: reordered } : s
      ),
      has_unpublished_changes: true,
    })

    try {
      await reorderAdminHomepageItems(
        activeSection.section_key,
        reordered.map((i) => ({ id: i.id, display_order: i.display_order }))
      )
      setNotification({
        message: 'Item order updated in draft.',
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to reorder items.',
        type: 'error',
      })
      loadDraftConfig()
    }
  }

  // Delete Item from section
  const handleDeleteItem = async (itemId: number) => {
    if (!activeSection || !config) return
    if (!window.confirm('Remove this curated item from the section draft?')) return

    try {
      await deleteAdminHomepageItem(activeSection.section_key, itemId)
      setConfig({
        ...config,
        sections: config.sections.map((s) =>
          s.section_key === activeSection.section_key
            ? { ...s, items: s.items.filter((i) => i.id !== itemId) }
            : s
        ),
        has_unpublished_changes: true,
      })
      setNotification({
        message: 'Item removed from draft section.',
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to delete item.',
        type: 'error',
      })
    }
  }

  // Open Edit Item Modal
  const openEditItemModal = (item: HomepageItem) => {
    setEditingItem(item)
    setItemBadgeText(item.badge_text || '')
    setItemOriginalPrice(item.original_price != null ? String(item.original_price) : '')
    setItemDealPrice(item.deal_price != null ? String(item.deal_price) : '')
    setItemDiscountPercent(item.discount_percentage != null ? String(item.discount_percentage) : '')
    setItemIsActive(item.is_active)
    setIsEditItemModalOpen(true)
  }

  // Save Item Edits
  const handleSaveItemEdit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editingItem || !activeSection || !config) return

    setIsSubmitting(true)
    try {
      const origP = itemOriginalPrice ? parseFloat(itemOriginalPrice) : null
      const dealP = itemDealPrice ? parseFloat(itemDealPrice) : null
      const discP = itemDiscountPercent ? parseInt(itemDiscountPercent, 10) : null

      const updated = await updateAdminHomepageItem(activeSection.section_key, editingItem.id, {
        badge_text: itemBadgeText.trim() || null,
        original_price: origP,
        deal_price: dealP,
        discount_percentage: discP,
        is_active: itemIsActive,
      })

      setConfig({
        ...config,
        sections: config.sections.map((s) =>
          s.section_key === activeSection.section_key
            ? { ...s, items: s.items.map((i) => (i.id === updated.id ? updated : i)) }
            : s
        ),
        has_unpublished_changes: true,
      })

      setIsEditItemModalOpen(false)
      setNotification({
        message: 'Item configuration saved in draft.',
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to update item.',
        type: 'error',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  // Open Product Picker Modal
  const openCatalogPicker = async () => {
    setIsAddProductModalOpen(true)
    setIsCatalogLoading(true)
    try {
      const res = await getAdminCatalogProducts(catalogSearch, catalogCategoryId, 24, 0)
      setCatalogProducts(res.items)
    } catch {
      setCatalogProducts([])
    } finally {
      setIsCatalogLoading(false)
    }
  }

  // Search catalog products
  const handleCatalogSearchSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsCatalogLoading(true)
    try {
      const res = await getAdminCatalogProducts(catalogSearch, catalogCategoryId, 24, 0)
      setCatalogProducts(res.items)
    } catch {
      setCatalogProducts([])
    } finally {
      setIsCatalogLoading(false)
    }
  }

  // Add Product to Section
  const handleAddProductToSection = async (product: PublicProduct) => {
    if (!activeSection || !config) return

    setIsSubmitting(true)
    try {
      const defaultBadge =
        activeSection.section_key === 'deals'
          ? 'FLASH DEAL'
          : activeSection.section_key === 'trending'
          ? 'TRENDING'
          : activeSection.section_key === 'featured'
          ? 'FEATURED'
          : 'CURATED'

      const origPrice = activeSection.section_key === 'deals' ? Math.round(product.price * 1.25) : undefined
      const dealPrice = activeSection.section_key === 'deals' ? product.price : undefined
      const discount = activeSection.section_key === 'deals' ? 20 : undefined

      const newItem = await addAdminHomepageItem(activeSection.section_key, {
        product_id: product.id,
        badge_text: defaultBadge,
        original_price: origPrice,
        deal_price: dealPrice,
        discount_percentage: discount,
        is_active: true,
      })

      setConfig({
        ...config,
        sections: config.sections.map((s) =>
          s.section_key === activeSection.section_key
            ? { ...s, items: [...s.items, newItem] }
            : s
        ),
        has_unpublished_changes: true,
      })

      setNotification({
        message: `Added "${product.name}" to "${activeSection.title}" (Draft).`,
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to add product to section.',
        type: 'error',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  // Add Category to Section
  const handleAddCategoryToSection = async (category: StorefrontCategory) => {
    if (!activeSection || !config) return

    setIsSubmitting(true)
    try {
      const newItem = await addAdminHomepageItem(activeSection.section_key, {
        category_id: category.id,
        is_active: true,
      })

      setConfig({
        ...config,
        sections: config.sections.map((s) =>
          s.section_key === activeSection.section_key
            ? { ...s, items: [...s.items, newItem] }
            : s
        ),
        has_unpublished_changes: true,
      })

      setIsAddCategoryModalOpen(false)
      setNotification({
        message: `Added category "${category.name}" to section (Draft).`,
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to add category to section.',
        type: 'error',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  // Publish to Storefront
  const handleConfirmPublish = async () => {
    setIsSubmitting(true)
    try {
      const publishedConfig = await publishAdminHomepage()
      setConfig(publishedConfig)
      setIsPublishModalOpen(false)
      setNotification({
        message: 'Homepage configuration successfully published to live storefront!',
        type: 'success',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to publish homepage.',
        type: 'error',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  // Discard Draft Changes
  const handleConfirmDiscard = async () => {
    setIsSubmitting(true)
    try {
      const liveConfig = await discardAdminHomepageDraft()
      setConfig(liveConfig)
      setIsDiscardModalOpen(false)
      setNotification({
        message: 'Unpublished draft changes discarded. Reverted to live storefront.',
        type: 'info',
      })
    } catch (err) {
      setNotification({
        message: err instanceof Error ? err.message : 'Failed to discard draft changes.',
        type: 'error',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  // Auto calculate discount percent when deal/original price changes
  const handlePriceChange = (dealVal: string, origVal: string) => {
    setItemDealPrice(dealVal)
    setItemOriginalPrice(origVal)
    const d = parseFloat(dealVal)
    const o = parseFloat(origVal)
    if (!isNaN(d) && !isNaN(o) && o > d && o > 0) {
      const pct = Math.round(((o - d) / o) * 100)
      setItemDiscountPercent(String(pct))
    }
  }

  if (isLoading) {
    return (
      <div className="admin-loading-state" style={{ padding: '3rem', textAlign: 'center' }}>
        <div className="admin-spinner" />
        <p style={{ marginTop: '1rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>Loading Homepage Management System...</p>
      </div>
    )
  }

  if (error || !config) {
    return (
      <div className="admin-error-state" style={{ padding: '2rem', textAlign: 'center' }}>
        <p style={{ color: 'var(--status-danger-text, #EF4444)', fontWeight: 600 }}>{error || 'Failed to load configuration'}</p>
        <button
          type="button"
          className="admin-homepage-btn admin-homepage-btn-primary"
          onClick={loadDraftConfig}
          style={{ marginTop: '1rem' }}
        >
          Retry Connection
        </button>
      </div>
    )
  }

  return (
    <div className="admin-homepage-container">
      {/* Auto-dismissing Notification Toast */}
      {notification && (
        <AdminNotification
          message={notification.message}
          type={notification.type}
          onClose={() => setNotification(null)}
          duration={3500}
        />
      )}

      {/* TOP HEADER & STATUS BAR */}
      <div className="admin-homepage-header">
        <div className="admin-homepage-header-info">
          <h2>
            Storefront Homepage Controller
            {config.has_unpublished_changes ? (
              <span className="admin-homepage-status-pill is-draft">
                ● Unpublished Draft Changes
              </span>
            ) : (
              <span className="admin-homepage-status-pill is-live">
                ✓ Storefront is Live
              </span>
            )}
          </h2>
          <p>
            Dynamically configure sections, adjust storefront visibility, rearrange section order,
            and curate genuine products/deals without modifying frontend code.
          </p>
        </div>

        <div className="admin-homepage-actions">
          <button
            type="button"
            className="admin-homepage-btn admin-homepage-btn-danger-outline"
            disabled={!config.has_unpublished_changes || isSubmitting}
            onClick={() => setIsDiscardModalOpen(true)}
            title="Discard all unpublished draft edits"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
            </svg>
            Discard Draft
          </button>

          <button
            type="button"
            className="admin-homepage-btn admin-homepage-btn-success"
            disabled={!config.has_unpublished_changes || isSubmitting}
            onClick={() => setIsPublishModalOpen(true)}
            title="Publish all draft changes to the live storefront"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M5 12h14M12 5l7 7-7 7" />
            </svg>
            Publish Changes
          </button>
        </div>
      </div>

      {/* MAIN TWO-COLUMN WORKSPACE */}
      <div className="admin-homepage-grid">
        {/* LEFT COLUMN: Section Order & Visibility List */}
        <div className="admin-homepage-sections-panel">
          <div className="admin-panel-title">
            <span>Storefront Sections ({config.sections.length})</span>
            <small style={{ fontSize: '0.75rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))', fontWeight: 500 }}>
              Drag or use arrows to reorder
            </small>
          </div>

          {config.sections.map((sec, index) => {
            const isSelected = sec.section_key === selectedSectionKey
            return (
              <div
                key={sec.section_key}
                className={`admin-section-card ${isSelected ? 'is-active-selection' : ''}`}
                onClick={() => handleSelectSection(sec)}
              >
                <div className="admin-section-card-top">
                  <span className="admin-section-order-badge">#{sec.display_order}</span>
                  <h4 className="admin-section-card-title">{sec.title}</h4>
                  <span className={`admin-mode-pill ${sec.mode.toLowerCase()}`}>
                    {sec.mode}
                  </span>
                </div>

                <div className="admin-section-card-meta">
                  <span>Key: <code>{sec.section_key}</code></span>
                  <span>•</span>
                  <span>
                    {sec.mode === 'MANUAL'
                      ? `${sec.items.length} curated item${sec.items.length === 1 ? '' : 's'}`
                      : `Algorithm (${sec.max_items || 8} items)`}
                  </span>
                </div>

                <div className="admin-section-card-controls">
                  {/* Reorder Buttons */}
                  <div className="admin-reorder-btns" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      className="admin-icon-btn"
                      disabled={index === 0}
                      onClick={() => handleMoveSection(index, 'up')}
                      title="Move Section Up"
                    >
                      ▲
                    </button>
                    <button
                      type="button"
                      className="admin-icon-btn"
                      disabled={index === config.sections.length - 1}
                      onClick={() => handleMoveSection(index, 'down')}
                      title="Move Section Down"
                    >
                      ▼
                    </button>
                  </div>

                  {/* Enable / Disable Switch */}
                  <label
                    className="admin-toggle-label"
                    title={sec.is_enabled ? 'Section is visible to buyers' : 'Section is hidden'}
                    onClick={(e) => e.stopPropagation()}
                  >
                    <input
                      type="checkbox"
                      className="admin-toggle-input"
                      checked={sec.is_enabled}
                      onChange={(e) => handleToggleSectionEnabled(sec, e as unknown as React.MouseEvent)}
                    />
                    <span className="admin-toggle-slider" />
                    <span style={{ fontSize: '0.75rem', fontWeight: 600 }}>
                      {sec.is_enabled ? 'Visible' : 'Hidden'}
                    </span>
                  </label>
                </div>
              </div>
            )
          })}
        </div>

        {/* RIGHT COLUMN: Active Section Curator & Catalog Management */}
        <div className="admin-homepage-curator-panel">
          {activeSection ? (
            <>
              {/* Curator Header */}
              <div className="admin-curator-header">
                <div className="admin-curator-title-area">
                  <h3>Curating: {activeSection.title}</h3>
                  <p>
                    {activeSection.subtitle || `Configure products, badges, and layout for ${activeSection.title}`}
                  </p>
                </div>

                <div className="admin-homepage-actions">
                  {activeSection.mode === 'MANUAL' && (
                    <>
                      {activeSection.section_key === 'categories' ? (
                        <button
                          type="button"
                          className="admin-homepage-btn admin-homepage-btn-primary"
                          onClick={() => setIsAddCategoryModalOpen(true)}
                        >
                          + Add Category
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="admin-homepage-btn admin-homepage-btn-primary"
                          onClick={openCatalogPicker}
                        >
                          + Add Product
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>

              {/* Section Settings Inline Form */}
              <form onSubmit={handleSaveSectionSettings} className="admin-section-settings-bar">
                <div className="admin-setting-field" style={{ flex: 2 }}>
                  <label htmlFor="sec-title">Section Display Title</label>
                  <input
                    id="sec-title"
                    type="text"
                    className="admin-setting-input"
                    value={sectionTitle}
                    onChange={(e) => setSectionTitle(e.target.value)}
                    required
                  />
                </div>

                <div className="admin-setting-field" style={{ flex: 3 }}>
                  <label htmlFor="sec-subtitle">Subtitle / Tagline</label>
                  <input
                    id="sec-subtitle"
                    type="text"
                    className="admin-setting-input"
                    value={sectionSubtitle}
                    onChange={(e) => setSectionSubtitle(e.target.value)}
                    placeholder="Short description displayed beneath title"
                  />
                </div>

                <div className="admin-setting-field" style={{ flex: 1.2 }}>
                  <label htmlFor="sec-mode">Section Mode</label>
                  <select
                    id="sec-mode"
                    className="admin-setting-select"
                    value={sectionMode}
                    onChange={(e) => setSectionMode(e.target.value as HomepageSectionMode)}
                  >
                    <option value="MANUAL">Manual Curated</option>
                    <option value="AUTOMATIC">Automatic Algorithm</option>
                  </select>
                </div>

                <div className="admin-setting-field" style={{ flex: 1 }}>
                  <label htmlFor="sec-limit">Max Display Limit</label>
                  <select
                    id="sec-limit"
                    className="admin-setting-select"
                    value={sectionMaxItems}
                    onChange={(e) => setSectionMaxItems(Number(e.target.value))}
                  >
                    <option value={4}>4 items</option>
                    <option value={6}>6 items</option>
                    <option value={8}>8 items</option>
                    <option value={10}>10 items</option>
                    <option value={12}>12 items</option>
                    <option value={16}>16 items</option>
                  </select>
                </div>

                <button
                  type="submit"
                  className="admin-homepage-btn admin-homepage-btn-secondary"
                  disabled={isSavingSectionSettings}
                  style={{ alignSelf: 'flex-end', height: '38px' }}
                >
                  {isSavingSectionSettings ? 'Saving...' : 'Save Settings'}
                </button>
              </form>

              {/* Mode Specific Body */}
              {activeSection.mode === 'AUTOMATIC' ? (
                <div
                  style={{
                    padding: '2.5rem',
                    textAlign: 'center',
                    background: 'var(--admin-table-hover, #F8FAFC)',
                    borderRadius: '10px',
                    border: '1px dashed var(--admin-card-border, #CBD5E1)',
                  }}
                >
                  <h4 style={{ margin: '0 0 0.5rem 0', color: 'var(--admin-text-primary, #0F172A)' }}>
                    Automatic Algorithm Mode Active
                  </h4>
                  <p style={{ margin: 0, fontSize: '0.875rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))', maxWidth: '520px', marginInline: 'auto' }}>
                    This section automatically selects the top {activeSection.max_items || 8} approved catalog items
                    based on live database sorting (e.g. latest additions or trending sales).
                    Switch to <strong>Manual Curated</strong> mode above if you prefer to handpick individual items.
                  </p>
                </div>
              ) : (
                <>
                  {/* Curated Items Grid */}
                  {activeSection.items.length === 0 ? (
                    <div
                      style={{
                        padding: '3rem 1.5rem',
                        textAlign: 'center',
                        background: 'var(--admin-table-hover, #F8FAFC)',
                        borderRadius: '10px',
                        border: '1px dashed var(--admin-card-border, #CBD5E1)',
                      }}
                    >
                      <p style={{ margin: '0 0 1rem 0', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))', fontWeight: 500 }}>
                        No items curated in this section yet.
                      </p>
                      {activeSection.section_key === 'categories' ? (
                        <button
                          type="button"
                          className="admin-homepage-btn admin-homepage-btn-primary"
                          onClick={() => setIsAddCategoryModalOpen(true)}
                        >
                          + Select Category
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="admin-homepage-btn admin-homepage-btn-primary"
                          onClick={openCatalogPicker}
                        >
                          + Select Product from Catalog
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="admin-items-grid">
                      {activeSection.items.map((item, idx) => {
                        const product = item.product
                        const category = item.category
                        const title = product?.name || category?.name || `Item #${item.id}`
                        const img = product?.image_url || category?.image || '/placeholder-image.png'
                        const price = item.deal_price ?? product?.price
                        const origPrice = item.original_price

                        return (
                          <div key={item.id} className="admin-item-card">
                            <div className="admin-item-img-wrap">
                              <img
                                src={img}
                                alt={title}
                                className="admin-item-img"
                                onError={(e) => {
                                  ;(e.target as HTMLImageElement).src = 'https://placehold.co/400x300/1e293b/white?text=Product'
                                }}
                              />
                              <span className="admin-item-order-tag">#{item.display_order}</span>
                              {item.badge_text && (
                                <span className="admin-item-badge-pill">{item.badge_text}</span>
                              )}
                            </div>

                            <div className="admin-item-body">
                              <h5 className="admin-item-title" title={title}>
                                {title}
                              </h5>

                              <div className="admin-item-meta">
                                <span>{product?.category_name || (category ? 'Category' : '')}</span>
                                {product && <span>Stock: {product.stock_quantity}</span>}
                              </div>

                              {price != null && (
                                <div className="admin-item-pricing">
                                  <span className="admin-item-price">{formatPrice(price)}</span>
                                  {origPrice != null && origPrice > price && (
                                    <span className="admin-item-original-price">
                                      {formatPrice(origPrice)}
                                    </span>
                                  )}
                                  {item.discount_percentage && (
                                    <span style={{ fontSize: '0.75rem', color: 'var(--status-danger-text, #EF4444)', fontWeight: 700 }}>
                                      ({item.discount_percentage}% OFF)
                                    </span>
                                  )}
                                </div>
                              )}
                            </div>

                            <div className="admin-item-footer">
                              <div className="admin-reorder-btns">
                                <button
                                  type="button"
                                  className="admin-icon-btn"
                                  disabled={idx === 0}
                                  onClick={() => handleMoveItem(idx, 'prev')}
                                  title="Move Left / Earlier"
                                >
                                  ◀
                                </button>
                                <button
                                  type="button"
                                  className="admin-icon-btn"
                                  disabled={idx === activeSection.items.length - 1}
                                  onClick={() => handleMoveItem(idx, 'next')}
                                  title="Move Right / Later"
                                >
                                  ▶
                                </button>
                              </div>

                              <div style={{ display: 'flex', gap: '0.35rem' }}>
                                <button
                                  type="button"
                                  className="admin-icon-btn"
                                  onClick={() => openEditItemModal(item)}
                                  title="Edit Badges &amp; Deal Pricing"
                                >
                                  ✎
                                </button>
                                <button
                                  type="button"
                                  className="admin-icon-btn"
                                  onClick={() => handleDeleteItem(item.id)}
                                  style={{ color: 'var(--status-danger-text, #EF4444)' }}
                                  title="Remove from Section"
                                >
                                  ✕
                                </button>
                              </div>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  )}
                </>
              )}
            </>
          ) : (
            <p>Select a section from the left panel to configure its contents.</p>
          )}
        </div>
      </div>

      {/* MODAL 1: Product Catalog Picker */}
      {isAddProductModalOpen && (
        <div className="admin-modal-overlay" onClick={() => setIsAddProductModalOpen(false)}>
          <div className="admin-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="admin-modal-header">
              <h3>Select Product from Genuine Database Catalog</h3>
              <button
                type="button"
                className="admin-icon-btn"
                onClick={() => setIsAddProductModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className="admin-modal-body">
              <form onSubmit={handleCatalogSearchSubmit} style={{ display: 'flex', gap: '0.75rem' }}>
                <input
                  type="text"
                  className="admin-setting-input"
                  style={{ flex: 1 }}
                  placeholder="Search products by keyword..."
                  value={catalogSearch}
                  onChange={(e) => setCatalogSearch(e.target.value)}
                />
                <select
                  className="admin-setting-select"
                  value={catalogCategoryId ?? ''}
                  onChange={(e) =>
                    setCatalogCategoryId(e.target.value ? Number(e.target.value) : undefined)
                  }
                >
                  <option value="">All Categories</option>
                  {allCategories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <button type="submit" className="admin-homepage-btn admin-homepage-btn-secondary">
                  Search
                </button>
              </form>

              {isCatalogLoading ? (
                <div style={{ padding: '2rem', textAlign: 'center' }}>
                  <div className="admin-spinner" />
                  <p style={{ marginTop: '0.5rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>Searching PostgreSQL catalog...</p>
                </div>
              ) : catalogProducts.length === 0 ? (
                <p style={{ padding: '2rem', textAlign: 'center', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>
                  No approved catalog products matched your query.
                </p>
              ) : (
                <div className="admin-catalog-grid">
                  {catalogProducts.map((p) => {
                    const isAlreadyAdded = activeSection?.items.some((i) => i.product_id === p.id)
                    return (
                      <div key={p.id} className="admin-catalog-item-card">
                        <img
                          src={p.image_url || '/placeholder-image.png'}
                          alt={p.name}
                          className="admin-catalog-item-img"
                          onError={(e) => {
                            ;(e.target as HTMLImageElement).src = 'https://placehold.co/300x200/1e293b/white?text=Product'
                          }}
                        />
                        <div style={{ fontSize: '0.85rem', fontWeight: 600, lineClamp: 2 }}>
                          {p.name}
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>
                          {formatPrice(p.price)} • {p.store_name || 'MarketHub'}
                        </div>
                        <button
                          type="button"
                          className="admin-homepage-btn admin-homepage-btn-primary"
                          disabled={isAlreadyAdded || isSubmitting}
                          style={{ marginTop: 'auto', fontSize: '0.75rem', padding: '0.35rem 0.65rem' }}
                          onClick={() => handleAddProductToSection(p)}
                        >
                          {isAlreadyAdded ? '✓ Already Curated' : '+ Add to Section'}
                        </button>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>

            <div className="admin-modal-footer">
              <button
                type="button"
                className="admin-homepage-btn admin-homepage-btn-secondary"
                onClick={() => setIsAddProductModalOpen(false)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 2: Category Picker */}
      {isAddCategoryModalOpen && (
        <div className="admin-modal-overlay" onClick={() => setIsAddCategoryModalOpen(false)}>
          <div className="admin-modal-card" style={{ maxWidth: '600px' }} onClick={(e) => e.stopPropagation()}>
            <div className="admin-modal-header">
              <h3>Select Category to Feature</h3>
              <button
                type="button"
                className="admin-icon-btn"
                onClick={() => setIsAddCategoryModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className="admin-modal-body">
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: '1rem' }}>
                {allCategories.map((cat) => {
                  const isAlreadyAdded = activeSection?.items.some((i) => i.category_id === cat.id)
                  return (
                    <div key={cat.id} className="admin-catalog-item-card">
                      <img
                        src={cat.image || '/placeholder-category.png'}
                        alt={cat.name}
                        className="admin-catalog-item-img"
                        onError={(e) => {
                          ;(e.target as HTMLImageElement).src = 'https://placehold.co/300x200/1e293b/white?text=Category'
                        }}
                      />
                      <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>{cat.name}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>
                        {cat.product_count ?? 0} Products
                      </div>
                      <button
                        type="button"
                        className="admin-homepage-btn admin-homepage-btn-primary"
                        disabled={isAlreadyAdded || isSubmitting}
                        style={{ marginTop: 'auto', fontSize: '0.75rem', padding: '0.35rem 0.65rem' }}
                        onClick={() => handleAddCategoryToSection(cat)}
                      >
                        {isAlreadyAdded ? '✓ Added' : '+ Add'}
                      </button>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="admin-modal-footer">
              <button
                type="button"
                className="admin-homepage-btn admin-homepage-btn-secondary"
                onClick={() => setIsAddCategoryModalOpen(false)}
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 3: Edit Item Modal (Badges & Deal Pricing) */}
      {isEditItemModalOpen && editingItem && (
        <div className="admin-modal-overlay" onClick={() => setIsEditItemModalOpen(false)}>
          <div className="admin-modal-card" style={{ maxWidth: '500px' }} onClick={(e) => e.stopPropagation()}>
            <div className="admin-modal-header">
              <h3>Configure Curated Item</h3>
              <button
                type="button"
                className="admin-icon-btn"
                onClick={() => setIsEditItemModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSaveItemEdit}>
              <div className="admin-modal-body">
                <div className="admin-setting-field">
                  <label htmlFor="badge-input">Badge / Promo Tag (Optional)</label>
                  <input
                    id="badge-input"
                    type="text"
                    className="admin-setting-input"
                    placeholder="e.g. FLASH DEAL, TRENDING, 20% OFF"
                    value={itemBadgeText}
                    onChange={(e) => setItemBadgeText(e.target.value)}
                    maxLength={50}
                  />
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                  <div className="admin-setting-field">
                    <label htmlFor="orig-price">Original Price ($)</label>
                    <input
                      id="orig-price"
                      type="number"
                      step="0.01"
                      className="admin-setting-input"
                      placeholder="e.g. 99.99"
                      value={itemOriginalPrice}
                      onChange={(e) => handlePriceChange(itemDealPrice, e.target.value)}
                    />
                  </div>

                  <div className="admin-setting-field">
                    <label htmlFor="deal-price">Deal / Discount Price ($)</label>
                    <input
                      id="deal-price"
                      type="number"
                      step="0.01"
                      className="admin-setting-input"
                      placeholder="e.g. 79.99"
                      value={itemDealPrice}
                      onChange={(e) => handlePriceChange(e.target.value, itemOriginalPrice)}
                    />
                  </div>
                </div>

                <div className="admin-setting-field">
                  <label htmlFor="disc-pct">Discount Percentage (%)</label>
                  <input
                    id="disc-pct"
                    type="number"
                    min="1"
                    max="99"
                    className="admin-setting-input"
                    placeholder="Calculated or manual %"
                    value={itemDiscountPercent}
                    onChange={(e) => setItemDiscountPercent(e.target.value)}
                  />
                </div>

                <label className="admin-toggle-label" style={{ marginTop: '0.5rem' }}>
                  <input
                    type="checkbox"
                    className="admin-toggle-input"
                    checked={itemIsActive}
                    onChange={(e) => setItemIsActive(e.target.checked)}
                  />
                  <span className="admin-toggle-slider" />
                  <span>Item is Active and visible in section</span>
                </label>
              </div>

              <div className="admin-modal-footer">
                <button
                  type="button"
                  className="admin-homepage-btn admin-homepage-btn-secondary"
                  onClick={() => setIsEditItemModalOpen(false)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="admin-homepage-btn admin-homepage-btn-primary"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? 'Saving...' : 'Save Item Edits'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 4: Publish Confirmation Dialog */}
      {isPublishModalOpen && (
        <div className="admin-modal-overlay" onClick={() => setIsPublishModalOpen(false)}>
          <div className="admin-modal-card" style={{ maxWidth: '520px' }} onClick={(e) => e.stopPropagation()}>
            <div className="admin-modal-header">
              <h3 style={{ color: 'var(--status-success-text, #10B981)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                  <polyline points="22 4 12 14.01 9 11.01" />
                </svg>
                Publish Homepage to Live Storefront
              </h3>
              <button
                type="button"
                className="admin-icon-btn"
                onClick={() => setIsPublishModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className="admin-modal-body">
              <p style={{ margin: 0, fontSize: '0.95rem', color: 'var(--admin-text-primary, #0F172A)' }}>
                You are about to publish all working draft changes atomically to the live buyer storefront.
              </p>
              <div
                style={{
                  background: 'var(--admin-table-hover, #F8FAFC)',
                  borderRadius: '8px',
                  padding: '1rem',
                  fontSize: '0.85rem',
                }}
              >
                <strong style={{ display: 'block', marginBottom: '0.5rem' }}>Live Layout Summary:</strong>
                <ul style={{ margin: 0, paddingLeft: '1.25rem' }}>
                  {config.sections
                    .filter((s) => s.is_enabled)
                    .map((s) => (
                      <li key={s.section_key} style={{ margin: '0.25rem 0' }}>
                        <strong>{s.title}</strong> — {s.mode === 'MANUAL' ? `${s.items.length} items` : `Automatic (${s.max_items || 8} items)`}
                      </li>
                    ))}
                </ul>
              </div>
              <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>
                This operation is recorded in the administrative audit logs. All buyers will see the updated homepage immediately upon refresh.
              </p>
            </div>

            <div className="admin-modal-footer">
              <button
                type="button"
                className="admin-homepage-btn admin-homepage-btn-secondary"
                onClick={() => setIsPublishModalOpen(false)}
                disabled={isSubmitting}
              >
                Cancel
              </button>
              <button
                type="button"
                className="admin-homepage-btn admin-homepage-btn-success"
                onClick={handleConfirmPublish}
                disabled={isSubmitting}
              >
                {isSubmitting ? 'Publishing Live...' : 'Confirm & Publish Live'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 5: Discard Draft Confirmation Dialog */}
      {isDiscardModalOpen && (
        <div className="admin-modal-overlay" onClick={() => setIsDiscardModalOpen(false)}>
          <div className="admin-modal-card" style={{ maxWidth: '480px' }} onClick={(e) => e.stopPropagation()}>
            <div className="admin-modal-header">
              <h3 style={{ color: 'var(--status-danger-text, #EF4444)' }}>Discard Draft Changes?</h3>
              <button
                type="button"
                className="admin-icon-btn"
                onClick={() => setIsDiscardModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className="admin-modal-body">
              <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--admin-text-primary, #0F172A)' }}>
                Are you sure you want to discard your unpublished changes?
              </p>
              <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--admin-text-secondary, var(--text-muted, #64748B))' }}>
                All alterations made to section titles, visibility toggles, section order, and curated items
                will be permanently reverted back to the currently published live storefront configuration.
              </p>
            </div>

            <div className="admin-modal-footer">
              <button
                type="button"
                className="admin-homepage-btn admin-homepage-btn-secondary"
                onClick={() => setIsDiscardModalOpen(false)}
                disabled={isSubmitting}
              >
                Keep Editing Draft
              </button>
              <button
                type="button"
                className="admin-homepage-btn admin-homepage-btn-danger-outline"
                onClick={handleConfirmDiscard}
                disabled={isSubmitting}
              >
                {isSubmitting ? 'Discarding...' : 'Yes, Revert to Live'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
