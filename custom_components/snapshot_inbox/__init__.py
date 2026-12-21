"""Snapshot Inbox: camera snapshots for notifications, with a viewer."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .const import (
    CLEANUP_INTERVAL_MINUTES,
    CONF_CAMERA,
    DOMAIN,
    PANEL_COMPONENT,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STATIC_URL,
    VERSION,
)
from .data import (
    SnapshotInboxConfigEntry,
    SnapshotInboxData,
    async_cleanup,
    async_relocate,
    current_folder,
    media_root,
)
from .services import async_setup_services
from .storage import SnapshotStore, remove_if_empty
from .websocket import async_setup_websocket

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

DATA_PANEL = f"{DOMAIN}_panel"

PLATFORMS = [Platform.EVENT, Platform.IMAGE]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the parts shared by all entries: viewer, card, API, actions."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                STATIC_URL, str(Path(__file__).parent / "frontend"), True
            )
        ]
    )
    # Dashboard card, available on every dashboard: no resource to add.
    add_extra_js_url(hass, f"{STATIC_URL}/snapshot-inbox-card.js?v={VERSION}")
    async_setup_websocket(hass)
    async_setup_services(hass)
    return True


async def _async_register_panel(hass: HomeAssistant) -> None:
    """Show the gallery in the sidebar while at least one camera is set up."""
    if hass.data.get(DATA_PANEL):
        return
    hass.data[DATA_PANEL] = True
    await async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        module_url=f"{STATIC_URL}/snapshot-inbox-panel.js?v={VERSION}",
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        require_admin=False,
        config={},
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> bool:
    """Set up one camera."""
    root = media_root(hass)
    if root is None:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="no_local_media"
        )
    store = SnapshotStore(root / current_folder(entry))
    entry.runtime_data = SnapshotInboxData(camera=entry.data[CONF_CAMERA], store=store)
    # Folder named after the entry title (moves pre-0.4 folders named by id).
    await async_relocate(hass, entry)
    await hass.async_add_executor_job(store.ensure_dirs)

    async def _periodic_cleanup(_now: datetime) -> None:
        await async_cleanup(hass, entry)

    entry.async_on_unload(
        async_track_time_interval(
            hass, _periodic_cleanup, timedelta(minutes=CLEANUP_INTERVAL_MINUTES)
        )
    )
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))
    await async_cleanup(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await _async_register_panel(hass)
    return True


async def _async_entry_updated(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> None:
    """Follow a rename of the entry and re-apply the cleanup rules."""
    if entry.state is not ConfigEntryState.LOADED:
        return
    entry.runtime_data.ai_failed = False  # new options: warn again if needed
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        devices.async_update_device(device.id, name=entry.title)
    await async_relocate(hass, entry)
    if entry.state is ConfigEntryState.LOADED:  # not unloaded meanwhile
        await async_cleanup(hass, entry)


async def async_unload_entry(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> bool:
    """Unload an entry; remove the gallery when no camera is left."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    others = [
        other
        for other in hass.config_entries.async_entries(DOMAIN)
        if other.entry_id != entry.entry_id
        and other.state is ConfigEntryState.LOADED
    ]
    if not others and hass.data.pop(DATA_PANEL, False):
        async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete unsaved snapshots when the entry is removed (saved ones stay)."""
    root = media_root(hass)
    if root is None:
        return
    store = SnapshotStore(root / current_folder(entry))

    def _remove() -> None:
        store.remove_unsaved()
        remove_if_empty(root)

    await hass.async_add_executor_job(_remove)
