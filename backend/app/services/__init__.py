"""MarketHub business logic services."""

from app.services.product_service import (
    detect_image_type,
    cleanup_orphaned_product_image,
    _sync_parent_stock_from_variants,
    _sync_parent_price_from_variants,
)
from app.services.order_service import (
    _restore_order_item_inventory,
    _refresh_order_status,
    format_order_response,
)
from app.services.cart_service import (
    get_or_create_cart,
    build_cart_response,
)
from app.services.wishlist_service import (
    get_or_create_wishlist,
)
from app.services.seller_service import (
    _record_return_event,
    _return_payload,
    _serialize_return,
    _change_replacement_stock,
    ACTIVE_RETURN_STATUSES,
    PICKUP_STATUS_TRANSITIONS,
)
from app.services.homepage_service import (
    AUTOMATIC_HOMEPAGE_SECTIONS_SPEC,
    serialize_public_product_model,
    serialize_category_model,
    serialize_deal_to_public_product,
    get_automatic_homepage_sections,
)
from app.services.google_auth_service import (
    verify_google_id_token,
    GoogleAuthVerificationError,
)
from app.services.trend_intelligence_service import (
    trend_intelligence_service,
    TrendIntelligenceService,
    ContextType,
    ContextPhase,
    TrendContext,
    TrendTheme,
    ActiveContextEvaluation,
    MatchedProduct,
    AggregatedMatchedProduct,
)
from app.services.trend_ai_service import (
    trend_ai_service,
    TrendAIService,
    AITrendAnalysis,
    AITrendMatchedProduct,
    OllamaTrendClassifier,
    AITrendClassifier,
    normalize_cosine_similarity,
)
from app.services.llm_provider import (
    LLMProviderManager,
    GroqLLMProvider,
    OllamaLLMProvider,
    BaseLLMProvider,
    get_llm_manager,
    reset_llm_manager,
    LLMProviderError,
    LLMConfigurationError,
    LLMAuthenticationError,
    LLMTransientError,
    LLMResponseValidationError,
    sanitize_llm_error,
)
from app.services.demand_telemetry_service import (
    demand_telemetry_service,
    DemandTelemetryService,
    ProductEventCreate,
    SearchEventCreate,
    sanitize_search_query,
    verify_product_public_visibility,
)
