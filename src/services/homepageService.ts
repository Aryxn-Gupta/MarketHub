/**
 * Homepage API Service for MarketHub.
 * Interacts with FastAPI backend for public storefront consumption.
 */

import { HOMEPAGE_ENDPOINTS } from '../constants/auth'
import type { HomepageConfig } from '../types/homepage'

export class HomepageApiError extends Error {
  status?: number
  isNetworkError: boolean

  constructor(message: string, status?: number, isNetworkError = false) {
    super(message)
    this.name = 'HomepageApiError'
    this.status = status
    this.isNetworkError = isNetworkError
  }
}

/**
 * Fetch the public live published homepage configuration and curated items.
 */
export async function getPublicHomepage(): Promise<HomepageConfig> {
  try {
    const res = await fetch(HOMEPAGE_ENDPOINTS.PUBLIC)
    if (!res.ok) {
      throw new Error(`Failed to load homepage (Status: ${res.status})`)
    }
    return (await res.json()) as HomepageConfig
  } catch (err) {
    if (err instanceof HomepageApiError) throw err
    throw new HomepageApiError(
      err instanceof Error ? err.message : 'Failed to fetch public homepage',
      undefined,
      true
    )
  }
}
