"""Base entity of Snapshot Inbox."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .data import SnapshotInboxConfigEntry


class SnapshotInboxEntity(Entity):
    """An entity of one Snapshot Inbox camera."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: SnapshotInboxConfigEntry, key: str) -> None:
        """Initialize the entity."""
        self._entry = entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Snapshot Inbox",
            entry_type=DeviceEntryType.SERVICE,
        )
