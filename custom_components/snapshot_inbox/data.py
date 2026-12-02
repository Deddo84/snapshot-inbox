"""Shared runtime data and URL helpers for Snapshot Inbox."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
from urllib.parse import urlencode

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MAX_SNAPSHOTS,
    CONF_RETENTION_DAYS,
    DEFAULT_MAX_SNAPSHOTS,
    DEFAULT_RETENTION_DAYS,
    DOMAIN,
    MEDIA_SUBDIR,
    MEDIA_URL_PREFIX,
    PANEL_URL_PATH,
    SAVED_SUBDIR,
)
from .storage import SnapshotFile, SnapshotStore

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SnapshotInboxData:
    """Runtime data of one configured camera."""

    camera: str
    store: SnapshotStore


type SnapshotInboxConfigEntry = ConfigEntry[SnapshotInboxData]


def media_root(hass: HomeAssistant) -> Path | None:
    """Return the base folder for snapshots inside the 'local' media dir."""
    local = hass.config.media_dirs.get("local")
    if local is None:
        return None
    return Path(local) / MEDIA_SUBDIR


def get_loaded_entry(hass: HomeAssistant, entry_id: str) -> SnapshotInboxConfigEntry:
    """Return a loaded entry of this integration, or raise a clear error."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_found",
            translation_placeholders={"entry_id": entry_id},
        )
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_loaded",
            translation_placeholders={"title": entry.title},
        )
    return entry


def media_url(entry_id: str, snap: SnapshotFile) -> str:
    """Authenticated relative URL of a snapshot (served by Home Assistant)."""
    folder = f"{entry_id}/{SAVED_SUBDIR}" if snap.saved else entry_id
    return f"{MEDIA_URL_PREFIX}/{MEDIA_SUBDIR}/{folder}/{snap.name}"


def viewer_url(entry_id: str, name: str) -> str:
    """Relative URL of the viewer page showing one snapshot."""
    return f"/{PANEL_URL_PATH}?{urlencode({'entry': entry_id, 'file': name})}"


def get_options(entry: ConfigEntry) -> tuple[int, int]:
    """Return (retention_days, max_snapshots) for an entry."""
    return (
        int(entry.options.get(CONF_RETENTION_DAYS, DEFAULT_RETENTION_DAYS)),
        int(entry.options.get(CONF_MAX_SNAPSHOTS, DEFAULT_MAX_SNAPSHOTS)),
    )


async def async_cleanup(hass: HomeAssistant, entry: SnapshotInboxConfigEntry) -> None:
    """Apply the cleanup rules of an entry."""
    retention_days, max_snapshots = get_options(entry)
    removed = await hass.async_add_executor_job(
        entry.runtime_data.store.cleanup,
        dt_util.now().replace(tzinfo=None),
        retention_days,
        max_snapshots,
    )
    if removed:
        _LOGGER.debug("Removed %s old snapshots for %s", removed, entry.title)
