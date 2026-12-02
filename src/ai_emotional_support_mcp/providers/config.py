"""Environment-based provider configuration (no hardcoded secrets)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderEnvironmentConfig:
    """Non-secret configuration loaded from AI_PROVIDER_* environment variables."""

    default_priority_order: tuple[str, ...]
    request_timeout_seconds: float
    cooldown_seconds: float
    max_fallback_attempts: int
    privacy_strict_mode: bool
    configured_providers: dict[str, bool]


@dataclass(frozen=True)
class GeminiProviderConfig:
    """Configuration for the Google Gemini provider loaded from environment variables."""

    enabled: bool
    model_id: str
    api_key_env_var: str
    timeout_seconds: float
    temperature: float
    max_output_tokens: int
    api_key_configured: bool


def load_gemini_config_from_env() -> GeminiProviderConfig:
    """Load Gemini provider configuration from environment variables."""
    api_key_env_var = "GEMINI_API_KEY"
    return GeminiProviderConfig(
        enabled=os.getenv("GEMINI_ENABLED", "true").lower() == "true",
        model_id=os.getenv("GEMINI_MODEL_ID", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        api_key_env_var=api_key_env_var,
        timeout_seconds=float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30.0")),
        temperature=float(os.getenv("GEMINI_TEMPERATURE", "0.7")),
        max_output_tokens=int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "1024")),
        api_key_configured=bool(os.getenv(api_key_env_var)),
    )


@dataclass(frozen=True)
class GroqProviderConfig:
    """Configuration for the Groq provider loaded from environment variables."""

    enabled: bool
    model_id: str
    api_key_env_var: str
    timeout_seconds: float
    temperature: float
    max_output_tokens: int
    api_key_configured: bool


def load_groq_config_from_env() -> GroqProviderConfig:
    """Load Groq provider configuration from environment variables."""
    api_key_env_var = "GROQ_API_KEY"
    return GroqProviderConfig(
        enabled=os.getenv("GROQ_ENABLED", "true").lower() == "true",
        model_id=os.getenv("GROQ_MODEL_ID", "openai/gpt-oss-120b").strip()
        or "openai/gpt-oss-120b",
        api_key_env_var=api_key_env_var,
        timeout_seconds=float(os.getenv("GROQ_TIMEOUT_SECONDS", "30.0")),
        temperature=float(os.getenv("GROQ_TEMPERATURE", "0.7")),
        max_output_tokens=int(os.getenv("GROQ_MAX_OUTPUT_TOKENS", "1024")),
        api_key_configured=bool(os.getenv(api_key_env_var)),
    )


@dataclass(frozen=True)
class OpenRouterProviderConfig:
    """Configuration for the OpenRouter provider loaded from environment variables."""

    enabled: bool
    model_id: str
    api_key_env_var: str
    base_url: str
    timeout_seconds: float
    temperature: float
    max_output_tokens: int
    require_zdr: bool
    data_collection: str
    api_key_configured: bool


def load_openrouter_config_from_env() -> OpenRouterProviderConfig:
    """Load OpenRouter provider configuration from environment variables."""
    api_key_env_var = "OPENROUTER_API_KEY"
    return OpenRouterProviderConfig(
        enabled=os.getenv("OPENROUTER_ENABLED", "true").lower() == "true",
        model_id=os.getenv("OPENROUTER_MODEL_ID", "google/gemini-3.5-flash-lite").strip()
        or "google/gemini-3.5-flash-lite",
        api_key_env_var=api_key_env_var,
        base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()
        or "https://openrouter.ai/api/v1",
        timeout_seconds=float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "30.0")),
        temperature=float(os.getenv("OPENROUTER_TEMPERATURE", "0.7")),
        max_output_tokens=int(os.getenv("OPENROUTER_MAX_OUTPUT_TOKENS", "1024")),
        require_zdr=os.getenv("OPENROUTER_REQUIRE_ZDR", "true").lower() == "true",
        data_collection=os.getenv("OPENROUTER_DATA_COLLECTION", "deny").strip().lower() or "deny",
        api_key_configured=bool(os.getenv(api_key_env_var)),
    )


def load_provider_config_from_env() -> ProviderEnvironmentConfig:
    """Load provider configuration from AI_PROVIDER_* environment variables."""
    order_raw = os.getenv("AI_PROVIDER_ORDER", "gemini,groq,openrouter,cloudflare")
    order = tuple(p.strip().lower() for p in order_raw.split(",") if p.strip())

    timeout = float(os.getenv("AI_PROVIDER_TIMEOUT_SECONDS", "30.0"))
    cooldown = float(os.getenv("AI_PROVIDER_COOLDOWN_SECONDS", "60.0"))
    max_attempts = int(os.getenv("AI_PROVIDER_MAX_FALLBACK_ATTEMPTS", "3"))
    privacy_strict = os.getenv("AI_PROVIDER_PRIVACY_STRICT_MODE", "true").lower() == "true"

    # Only record whether a key env var is present; never store or log secret values.
    configured = {
        "gemini": bool(os.getenv("GEMINI_API_KEY") or os.getenv("AI_PROVIDER_GEMINI_API_KEY")),
        "groq": bool(os.getenv("GROQ_API_KEY") or os.getenv("AI_PROVIDER_GROQ_API_KEY")),
        "openrouter": bool(os.getenv("OPENROUTER_API_KEY") or os.getenv("AI_PROVIDER_OPENROUTER_API_KEY")),
        "cloudflare": bool(os.getenv("AI_PROVIDER_CLOUDFLARE_API_KEY")),
    }

    return ProviderEnvironmentConfig(
        default_priority_order=order,
        request_timeout_seconds=timeout,
        cooldown_seconds=cooldown,
        max_fallback_attempts=max_attempts,
        privacy_strict_mode=privacy_strict,
        configured_providers=configured,
    )
