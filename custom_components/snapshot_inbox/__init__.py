"""Snapshot Inbox: camera snapshots for notifications, with a viewer."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .const import (
    CLEANUP_INTERVAL_MINUTES,
    CONF_CAMERA,
    DOMAIN,
    PANEL_COMPONENT,
    PANEL_URL_PATH,
    STATIC_URL,
    VERSION,
)
from .data import (
    SnapshotInboxConfigEntry,
    SnapshotInboxData,
    async_cleanup,
    media_root,
)
from .services import async_setup_services
from .storage import SnapshotStore
from .websocket import async_setup_websocket

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the parts shared by all entries: viewer, API, action."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                STATIC_URL, str(Path(__file__).parent / "frontend"), True
            )
        ]
    )
    await async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        module_url=f"{STATIC_URL}/snapshot-inbox-panel.js?v={VERSION}",
        sidebar_title=None,  # hidden: opened from notifications only
        sidebar_icon=None,
        require_admin=False,
        config={},
    )
    async_setup_websocket(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> bool:
    """Set up one camera."""
    root = media_root(hass)
    if root is None:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="no_local_media"
        )
    store = SnapshotStore(root / entry.entry_id)
    await hass.async_add_executor_job(store.ensure_dirs)
    entry.runtime_data = SnapshotInboxData(camera=entry.data[CONF_CAMERA], store=store)

    async def _periodic_cleanup(_now: datetime) -> None:
        await async_cleanup(hass, entry)

    entry.async_on_unload(
        async_track_time_interval(
            hass, _periodic_cleanup, timedelta(minutes=CLEANUP_INTERVAL_MINUTES)
        )
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await async_cleanup(hass, entry)
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> None:
    """Re-apply cleanup when the options change."""
    await async_cleanup(hass, entry)


async def async_unload_entry(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> bool:
    """Unload an entry (nothing to tear down besides the listeners)."""
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete unsaved snapshots when the entry is removed (saved ones stay)."""
    root = media_root(hass)
    if root is None:
        return
    store = SnapshotStore(root / entry.entry_id)
    await hass.async_add_executor_job(store.remove_unsaved)
