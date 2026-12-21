"""Event entity: what happens to the photos of a camera."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_CAPTURED, EVENT_CLIP_READY, EVENT_LABELED, SIGNAL_EVENT
from .data import SnapshotInboxConfigEntry
from .entity import SnapshotInboxEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SnapshotInboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entity of a camera."""
    async_add_entities([SnapshotEvent(entry)])


class SnapshotEvent(SnapshotInboxEntity, EventEntity):
    """Fires when a photo is taken or labelled and when its clip is ready."""

    _attr_event_types = [EVENT_CAPTURED, EVENT_LABELED, EVENT_CLIP_READY]

    def __init__(self, entry: SnapshotInboxConfigEntry) -> None:
        """Initialize the entity."""
        super().__init__(entry, "snapshot")

    async def async_added_to_hass(self) -> None:
        """Listen for the events of this camera."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_EVENT.format(self._entry.entry_id),
                self._handle_event,
            )
        )

    @callback
    def _handle_event(self, event_type: str, attributes: dict[str, Any]) -> None:
        self._trigger_event(event_type, attributes)
        self.async_write_ha_state()
