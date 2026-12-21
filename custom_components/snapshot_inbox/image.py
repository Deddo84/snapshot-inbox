"""Image entity: the latest photo of a camera."""

from __future__ import annotations

import logging

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import SIGNAL_CHANGED
from .data import SnapshotInboxConfigEntry, viewer_url
from .entity import SnapshotInboxEntity
from .storage import SnapshotFile

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SnapshotInboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the latest photo of a camera."""
    async_add_entities([LastPhotoImage(hass, entry)])


class LastPhotoImage(SnapshotInboxEntity, ImageEntity):
    """The newest photo in the inbox, kept after a restart."""

    _attr_content_type = "image/jpeg"

    def __init__(self, hass: HomeAssistant, entry: SnapshotInboxConfigEntry) -> None:
        """Initialize the entity."""
        SnapshotInboxEntity.__init__(self, entry, "last_photo")
        ImageEntity.__init__(self, hass)
        self._store = entry.runtime_data.store
        self._snap: SnapshotFile | None = None
        self._stale = False
        self._refreshing = False

    async def async_added_to_hass(self) -> None:
        """Show the newest photo and follow the changes of the inbox."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_CHANGED, self._changed)
        )
        await self._async_refresh()

    @callback
    def _changed(self, entry_id: str) -> None:
        if entry_id == self._entry.entry_id:
            self._stale = True
            if not self._refreshing:
                self._refreshing = True
                self.hass.async_create_task(self._async_follow(), eager_start=True)

    async def _async_follow(self) -> None:
        """Refresh until up to date.

        Changes can arrive while the folder is being read (a photo and its
        label, for example): none may be missed.
        """
        try:
            while self._stale:
                self._stale = False
                await self._async_refresh()
                self.async_write_ha_state()
        finally:
            self._refreshing = False

    async def _async_refresh(self) -> None:
        try:
            snap = await self.hass.async_add_executor_job(self._store.latest)
        except OSError as err:  # the folder is being renamed: a change follows
            _LOGGER.debug("Could not read the inbox: %s", err)
            return
        self._snap = snap
        self._attr_image_last_updated = (
            snap.taken_at.replace(tzinfo=dt_util.get_default_time_zone())
            if snap
            else None
        )
        self._attr_extra_state_attributes = {
            "file": snap.name if snap else None,
            "label": snap.label if snap else None,
            "saved": snap.saved if snap else None,
            "url": viewer_url(self._entry.entry_id, snap.name) if snap else None,
        }

    def image(self) -> bytes | None:
        """Return the photo."""
        if self._snap is None:
            return None
        try:
            return self._store.path_of(self._snap).read_bytes()
        except OSError as err:  # moved or deleted in this very moment
            _LOGGER.debug("Could not read %s: %s", self._snap.name, err)
            return None
