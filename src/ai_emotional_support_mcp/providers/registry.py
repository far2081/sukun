"""Dynamic provider registry with priority ordering and health state tracking."""

import time
from dataclasses import dataclass

from ai_emotional_support_mcp.providers.base import AIProvider
from ai_emotional_support_mcp.providers.errors import ProviderErrorCode
from ai_emotional_support_mcp.providers.models import (
    ProviderCapability,
    ProviderHealthStatus,
)


@dataclass
class ProviderEntry:
    """Registry record for a provider instance."""

    provider: AIProvider
    priority: int = 100
    enabled: bool = True
    health_status: ProviderHealthStatus = ProviderHealthStatus.HEALTHY
    cooldown_until: float = 0.0
    last_error_code: ProviderErrorCode | None = None


class ProviderRegistry:
    """Manages registered AI providers, priorities, capabilities, and health."""

    def __init__(self) -> None:
        self._entries: dict[str, ProviderEntry] = {}

    def register_provider(
        self,
        provider: AIProvider,
        priority: int = 100,
        enabled: bool = True,
    ) -> None:
        """Register or update a provider with a numeric priority (lower = tried first)."""
        self._entries[provider.provider_id] = ProviderEntry(
            provider=provider,
            priority=priority,
            enabled=enabled,
            health_status=(
                ProviderHealthStatus.HEALTHY if enabled else ProviderHealthStatus.DISABLED
            ),
        )

    def remove_provider(self, provider_id: str) -> bool:
        """Remove a provider from the registry."""
        return self._entries.pop(provider_id, None) is not None

    def list_providers(self) -> list[ProviderEntry]:
        """Return all registered provider entries sorted by priority."""
        return sorted(self._entries.values(), key=lambda e: e.priority)

    def enable_provider(self, provider_id: str) -> None:
        """Enable a registered provider and reset disabled status."""
        if provider_id in self._entries:
            entry = self._entries[provider_id]
            entry.enabled = True
            if entry.health_status == ProviderHealthStatus.DISABLED:
                entry.health_status = ProviderHealthStatus.HEALTHY

    def disable_provider(self, provider_id: str) -> None:
        """Disable a registered provider."""
        if provider_id in self._entries:
            entry = self._entries[provider_id]
            entry.enabled = False
            entry.health_status = ProviderHealthStatus.DISABLED

    def mark_health(
        self,
        provider_id: str,
        status: ProviderHealthStatus,
        cooldown_seconds: float = 0.0,
        error_code: ProviderErrorCode | None = None,
    ) -> None:
        """Update the health state and optional cooldown of a provider."""
        if provider_id not in self._entries:
            return
        entry = self._entries[provider_id]
        entry.health_status = status
        entry.last_error_code = error_code
        entry.cooldown_until = time.monotonic() + cooldown_seconds if cooldown_seconds > 0 else 0.0

    def get_health_state(self, provider_id: str) -> ProviderHealthStatus | None:
        """Return the current health status of a provider."""
        entry = self._entries.get(provider_id)
        return entry.health_status if entry else None

    def get_compatible_providers(
        self,
        required_capabilities: tuple[ProviderCapability, ...] = (),
    ) -> list[AIProvider]:
        """Return enabled, healthy, capability-compatible providers sorted by priority."""
        now = time.monotonic()
        required = set(required_capabilities)
        compatible: list[ProviderEntry] = []

        for entry in self.list_providers():
            if not entry.enabled or not entry.provider.availability:
                continue
            if entry.health_status in {
                ProviderHealthStatus.CONFIGURATION_INVALID,
                ProviderHealthStatus.DISABLED,
                ProviderHealthStatus.UNHEALTHY,
            }:
                continue
            if entry.health_status == ProviderHealthStatus.COOLDOWN:
                if now < entry.cooldown_until:
                    continue
                entry.health_status = ProviderHealthStatus.HEALTHY
                entry.cooldown_until = 0.0
            if not required.issubset(entry.provider.capabilities):
                continue
            compatible.append(entry)

        return [entry.provider for entry in compatible]
