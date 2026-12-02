"""AI provider abstraction, registry, and failover router package."""

from ai_emotional_support_mcp.providers.base import (
    AIProvider,
    CloudflareProvider,
)
from ai_emotional_support_mcp.providers.config import (
    GeminiProviderConfig,
    GroqProviderConfig,
    OpenRouterProviderConfig,
    ProviderEnvironmentConfig,
    load_gemini_config_from_env,
    load_groq_config_from_env,
    load_openrouter_config_from_env,
    load_provider_config_from_env,
)
from ai_emotional_support_mcp.providers.errors import (
    FALLBACK_ALLOWED_CODES,
    ProviderError,
    ProviderErrorCode,
)
from ai_emotional_support_mcp.providers.gemini import (
    GEMINI_PRIVACY_NOTE,
    GeminiProvider,
)
from ai_emotional_support_mcp.providers.groq import (
    GROQ_PRIVACY_NOTE,
    GroqProvider,
)
from ai_emotional_support_mcp.providers.openrouter import (
    OPENROUTER_PRIVACY_NOTE,
    OpenRouterProvider,
)
from ai_emotional_support_mcp.providers.mock import MockAIProvider
from ai_emotional_support_mcp.providers.models import (
    PRIVACY_BOUNDARY_NOTES,
    AIRequest,
    AIResponse,
    AIUsage,
    ProviderCapability,
    ProviderHealthStatus,
)
from ai_emotional_support_mcp.providers.registry import ProviderEntry, ProviderRegistry
from ai_emotional_support_mcp.providers.router import (
    AIProviderRouter,
    build_provider_request,
    create_default_router,
)

__all__ = [
    "AIProvider",
    "AIProviderRouter",
    "AIRequest",
    "AIResponse",
    "AIUsage",
    "CloudflareProvider",
    "FALLBACK_ALLOWED_CODES",
    "GEMINI_PRIVACY_NOTE",
    "GROQ_PRIVACY_NOTE",
    "OPENROUTER_PRIVACY_NOTE",
    "GeminiProvider",
    "GeminiProviderConfig",
    "GroqProvider",
    "GroqProviderConfig",
    "MockAIProvider",
    "OpenRouterProvider",
    "OpenRouterProviderConfig",
    "PRIVACY_BOUNDARY_NOTES",
    "ProviderCapability",
    "ProviderEntry",
    "ProviderEnvironmentConfig",
    "ProviderError",
    "ProviderErrorCode",
    "ProviderHealthStatus",
    "ProviderRegistry",
    "build_provider_request",
    "create_default_router",
    "load_gemini_config_from_env",
    "load_groq_config_from_env",
    "load_openrouter_config_from_env",
    "load_provider_config_from_env",
]
