"""Shared runtime data, options and URL helpers for Snapshot Inbox."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CLIP_DURATION,
    CONF_CLIP_LOOKBACK,
    CONF_CLIP_SECTION,
    CONF_MAX_SNAPSHOTS,
    CONF_RECORD_CLIP,
    CONF_RETENTION,
    CONF_RETENTION_DAYS,
    DEFAULT_CLIP_DURATION,
    DEFAULT_CLIP_LOOKBACK,
    DEFAULT_MAX_SNAPSHOTS,
    DEFAULT_RECORD_CLIP,
    DEFAULT_RETENTION,
    DOMAIN,
    MEDIA_SUBDIR,
    MEDIA_URL_PREFIX,
    MIN_RETENTION_MINUTES,
    PANEL_URL_PATH,
    SAVED_SUBDIR,
)
from .storage import SnapshotFile, SnapshotStore, clip_name

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SnapshotInboxData:
    """Runtime data of one configured camera."""

    camera: str
    store: SnapshotStore
    # Photo names whose clip is being recorded right now.
    recording: set[str] = field(default_factory=set)


type SnapshotInboxConfigEntry = ConfigEntry[SnapshotInboxData]


@dataclass(frozen=True, slots=True)
class InboxOptions:
    """Parsed options of an entry."""

    retention: timedelta
    max_snapshots: int
    record_clip: bool
    clip_duration: int
    clip_lookback: int


def duration_to_timedelta(value: Any) -> timedelta:
    """Convert a duration selector value (dict) to a timedelta."""
    if isinstance(value, dict):
        delta = timedelta(
            days=float(value.get("days", 0) or 0),
            hours=float(value.get("hours", 0) or 0),
            minutes=float(value.get("minutes", 0) or 0),
            seconds=float(value.get("seconds", 0) or 0),
        )
    else:
        delta = timedelta(days=7)
    return max(delta, timedelta(minutes=MIN_RETENTION_MINUTES))


def get_options(entry: ConfigEntry) -> InboxOptions:
    """Return the options of an entry, accepting the 0.1/0.2 format too."""
    opts = entry.options
    if CONF_RETENTION in opts:
        retention = duration_to_timedelta(opts[CONF_RETENTION])
    elif CONF_RETENTION_DAYS in opts:
        retention = duration_to_timedelta({"days": opts[CONF_RETENTION_DAYS]})
    else:
        retention = duration_to_timedelta(DEFAULT_RETENTION)
    clip = opts.get(CONF_CLIP_SECTION) or {}
    return InboxOptions(
        retention=retention,
        max_snapshots=int(opts.get(CONF_MAX_SNAPSHOTS, DEFAULT_MAX_SNAPSHOTS)),
        record_clip=bool(clip.get(CONF_RECORD_CLIP, DEFAULT_RECORD_CLIP)),
        clip_duration=int(clip.get(CONF_CLIP_DURATION, DEFAULT_CLIP_DURATION)),
        clip_lookback=int(clip.get(CONF_CLIP_LOOKBACK, DEFAULT_CLIP_LOOKBACK)),
    )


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


def _media_url(entry_id: str, saved: bool, file_name: str) -> str:
    folder = f"{entry_id}/{SAVED_SUBDIR}" if saved else entry_id
    return f"{MEDIA_URL_PREFIX}/{MEDIA_SUBDIR}/{folder}/{file_name}"


def media_url(entry_id: str, snap: SnapshotFile) -> str:
    """Authenticated relative URL of a snapshot's photo."""
    return _media_url(entry_id, snap.saved, snap.name)


def clip_url(entry_id: str, snap: SnapshotFile) -> str:
    """Authenticated relative URL of a snapshot's clip."""
    return _media_url(entry_id, snap.saved, clip_name(snap.name))


def viewer_url(entry_id: str, name: str) -> str:
    """Relative URL of the viewer page showing one snapshot."""
    return f"/{PANEL_URL_PATH}?{urlencode({'entry': entry_id, 'file': name})}"


async def async_cleanup(hass: HomeAssistant, entry: SnapshotInboxConfigEntry) -> None:
    """Apply the cleanup rules of an entry."""
    options = get_options(entry)
    data = entry.runtime_data
    removed = await hass.async_add_executor_job(
        data.store.cleanup,
        dt_util.now().replace(tzinfo=None),
        options.retention,
        options.max_snapshots,
        frozenset(data.recording),
    )
    if removed:
        _LOGGER.debug("Removed %s old snapshots for %s", removed, entry.title)
