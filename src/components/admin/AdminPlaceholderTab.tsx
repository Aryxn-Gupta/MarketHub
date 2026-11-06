/**
 * Props for the AdminPlaceholderTab component.
 */
interface AdminPlaceholderTabProps {
  title: string
  description: string
  moduleBadge?: string
}

/**
 * Reusable placeholder card for commerce modules pending backend implementation
 * (e.g., Products, Orders, Categories, Platform Settings).
 */
export function AdminPlaceholderTab({
  title,
  description,
  moduleBadge = 'Module Pending',
}: AdminPlaceholderTabProps) {
  return (
    <div className="admin-card">
      <div className="admin-placeholder-box">
        <div className="admin-placeholder-icon">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect width="18" height="18" x="3" y="3" rx="2" />
            <path d="M3 9h18" />
            <path d="M9 21V9" />
          </svg>
        </div>
        <h2 className="admin-placeholder-title">{title}</h2>
        <p className="admin-placeholder-text">{description}</p>
        <span className="admin-placeholder-badge">{moduleBadge}</span>
      </div>
    </div>
  )
}
