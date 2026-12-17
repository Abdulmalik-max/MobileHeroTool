"""Fault-isolated manufacturer plugin registry with enable/disable support."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence

from mobileherotool.domain.models import DeviceIdentity, PluginDescriptor
from mobileherotool.plugins.groups import BUILTIN_PLUGIN_CLASSES
from mobileherotool.plugins.interfaces import ManufacturerPlugin


class DefaultPluginRegistry:
    """Manages loading, enabling/disabling, and resolving manufacturer plugins."""

    def __init__(
        self,
        *,
        plugin_factories: Sequence[Callable[[], ManufacturerPlugin]] | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._factories = list(plugin_factories) if plugin_factories is not None else list(BUILTIN_PLUGIN_CLASSES)
        self._logger = logger or logging.getLogger("mobileherotool.plugins")
        self._plugins: dict[str, ManufacturerPlugin] = {}
        self._enabled: dict[str, bool] = {}
        self._load_errors: list[str] = []

    @property
    def load_errors(self) -> list[str]:
        """Return non-fatal errors encountered while loading individual plugins."""
        return list(self._load_errors)

    def register_plugin(self, plugin: ManufacturerPlugin, *, enabled: bool = True) -> None:
        """Register an already-instantiated plugin."""
        pid = plugin.descriptor.plugin_id
        self._plugins[pid] = plugin
        self._enabled[pid] = enabled

    def load_plugins(self) -> list[PluginDescriptor]:
        """Instantiate and register plugins, isolating individual failures."""
        self._plugins.clear()
        self._enabled.clear()
        self._load_errors.clear()

        for factory in self._factories:
            try:
                plugin = factory()
                self.register_plugin(plugin, enabled=True)
            except Exception as exc:
                msg = f"Failed to load plugin '{getattr(factory, '__name__', factory)}': {exc}"
                self._load_errors.append(msg)
                self._logger.error(msg)

        return self.list_descriptors(include_disabled=True)

    def enable_plugin(self, plugin_id: str) -> None:
        """Enable a registered plugin by ID."""
        if plugin_id not in self._plugins:
            raise KeyError(f"Plugin '{plugin_id}' is not registered.")
        self._enabled[plugin_id] = True

    def disable_plugin(self, plugin_id: str) -> None:
        """Disable a registered plugin by ID."""
        if plugin_id not in self._plugins:
            raise KeyError(f"Plugin '{plugin_id}' is not registered.")
        self._enabled[plugin_id] = False

    def is_enabled(self, plugin_id: str) -> bool:
        """Return True if plugin_id is registered and enabled."""
        return self._enabled.get(plugin_id, False)

    def resolve_for_device(self, device: DeviceIdentity) -> ManufacturerPlugin | None:
        """Return the first matching enabled plugin, isolating individual plugin errors."""
        for pid, plugin in self._plugins.items():
            if not self._enabled.get(pid, False):
                continue
            try:
                if plugin.supports_device(device):
                    return plugin
            except Exception as exc:
                self._logger.error("Plugin '%s' failed during supports_device: %s", pid, exc)
                continue
        return None

    def list_descriptors(self, *, include_disabled: bool = True) -> list[PluginDescriptor]:
        """Return descriptors for loaded plugins."""
        return [
            plugin.descriptor
            for pid, plugin in self._plugins.items()
            if include_disabled or self._enabled.get(pid, False)
        ]
