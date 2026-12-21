"""Shared runtime data, options and URL helpers for Snapshot Inbox."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import timedelta
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util, slugify

from .const import (
    CONF_AI_ENTITY,
    CONF_AI_LABEL,
    CONF_AI_LABELS,
    CONF_AI_SECTION,
    CONF_CLIP_DURATION,
    CONF_CLIP_LOOKBACK,
    CONF_CLIP_SECTION,
    CONF_FOLDER,
    CONF_MAX_SNAPSHOTS,
    CONF_RECORD_CLIP,
    CONF_RETENTION,
    CONF_RETENTION_DAYS,
    DEFAULT_AI_LABEL,
    DEFAULT_AI_LABELS,
    DEFAULT_CLIP_DURATION,
    DEFAULT_CLIP_LOOKBACK,
    DEFAULT_MAX_SNAPSHOTS,
    DEFAULT_RECORD_CLIP,
    DEFAULT_RETENTION,
    DOMAIN,
    MAX_AI_LABELS,
    MEDIA_SUBDIR,
    MEDIA_URL_PREFIX,
    MIN_RETENTION_MINUTES,
    PANEL_URL_PATH,
    SAVED_SUBDIR,
    SIGNAL_CHANGED,
    SIGNAL_EVENT,
)
from .storage import SnapshotFile, SnapshotStore, clean_label, clip_name

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SnapshotInboxData:
    """Runtime data of one configured camera."""

    camera: str
    store: SnapshotStore
    # Photo names whose clip is being recorded right now.
    recording: set[str] = field(default_factory=set)
    # A rename arrived while recording: move the folder when it finishes.
    relocate_pending: bool = False
    # The last automatic label failed: warn once, not at every photo.
    ai_failed: bool = False
    # Serializes writes with folder moves.
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def folder(self) -> str:
        """Name of this camera's folder inside the Snapshot Inbox folder."""
        return self.store.root.name


type SnapshotInboxConfigEntry = ConfigEntry[SnapshotInboxData]


@dataclass(frozen=True, slots=True)
class InboxOptions:
    """Parsed options of an entry."""

    retention: timedelta
    max_snapshots: int
    record_clip: bool
    clip_duration: int
    clip_lookback: int
    ai_label: bool
    ai_entity: str | None
    ai_labels: list[str]


def clean_ai_labels(values: Any) -> list[str]:
    """Normalize the labels the AI may use: trimmed, unique, not too many."""
    result: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        label = clean_label(value)
        if label is None or label.casefold() in seen:
            continue
        seen.add(label.casefold())
        result.append(label)
    return result[:MAX_AI_LABELS]


def default_ai_labels(language: str) -> list[str]:
    """Suggested labels in the language of Home Assistant."""
    key = (language or "en").split("-")[0]
    return list(DEFAULT_AI_LABELS.get(key, DEFAULT_AI_LABELS["en"]))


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
    ai = opts.get(CONF_AI_SECTION) or {}
    return InboxOptions(
        retention=retention,
        max_snapshots=int(opts.get(CONF_MAX_SNAPSHOTS, DEFAULT_MAX_SNAPSHOTS)),
        record_clip=bool(clip.get(CONF_RECORD_CLIP, DEFAULT_RECORD_CLIP)),
        clip_duration=int(clip.get(CONF_CLIP_DURATION, DEFAULT_CLIP_DURATION)),
        clip_lookback=int(clip.get(CONF_CLIP_LOOKBACK, DEFAULT_CLIP_LOOKBACK)),
        ai_label=bool(ai.get(CONF_AI_LABEL, DEFAULT_AI_LABEL)),
        ai_entity=ai.get(CONF_AI_ENTITY) or None,
        ai_labels=clean_ai_labels(ai.get(CONF_AI_LABELS)),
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


def _media_url(folder: str, saved: bool, file_name: str) -> str:
    path = f"{folder}/{SAVED_SUBDIR}" if saved else folder
    return f"{MEDIA_URL_PREFIX}/{MEDIA_SUBDIR}/{path}/{file_name}"


def media_url(entry: SnapshotInboxConfigEntry, snap: SnapshotFile) -> str:
    """Authenticated relative URL of a snapshot's photo."""
    return _media_url(entry.runtime_data.folder, snap.saved, snap.name)


def clip_url(entry: SnapshotInboxConfigEntry, snap: SnapshotFile) -> str:
    """Authenticated relative URL of a snapshot's clip."""
    return _media_url(entry.runtime_data.folder, snap.saved, clip_name(snap.name))


def media_source_id(entry: SnapshotInboxConfigEntry, snap: SnapshotFile) -> str:
    """Media source ID of a snapshot's photo."""
    path = media_url(entry, snap).removeprefix(f"{MEDIA_URL_PREFIX}/")
    return f"media-source://media_source/local/{path}"


def current_folder(entry: ConfigEntry) -> str:
    """Folder an entry uses on disk now (entries before 0.4: the entry id)."""
    return entry.data.get(CONF_FOLDER) or entry.entry_id


def wanted_folder(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Readable folder name for an entry: the slug of its title, made unique."""
    base = slugify(entry.title) or "camera"
    if base == "unknown":
        base = "camera"
    taken = {
        current_folder(other)
        for other in hass.config_entries.async_entries(DOMAIN)
        if other.entry_id != entry.entry_id
    }
    name, number = base, 2
    while name in taken:
        name = f"{base}_{number}"
        number += 1
    return name


async def async_relocate(hass: HomeAssistant, entry: SnapshotInboxConfigEntry) -> None:
    """Rename the camera folder after its entry title, if needed.

    Waits for running recordings: the move happens when they finish.
    """
    data = entry.runtime_data
    root = media_root(hass)
    if root is None:
        return
    target = wanted_folder(hass, entry)
    if target == data.folder:
        data.relocate_pending = False
        return
    if data.recording:
        data.relocate_pending = True
        return
    data.relocate_pending = False
    try:
        async with data.lock:
            await hass.async_add_executor_job(data.store.move_to, root / target)
    except OSError as err:
        _LOGGER.warning(
            "Could not rename the folder of %s to %s: %s", entry.title, target, err
        )
        return
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_FOLDER: target}
    )
    async_signal_changed(hass, entry.entry_id)  # media paths changed


@callback
def async_signal_changed(hass: HomeAssistant, entry_id: str) -> None:
    """Tell open galleries and dashboard cards that a camera changed."""
    async_dispatcher_send(hass, SIGNAL_CHANGED, entry_id)


@callback
def async_fire_event(
    hass: HomeAssistant,
    entry: SnapshotInboxConfigEntry,
    event_type: str,
    snap: SnapshotFile,
) -> None:
    """Report something that happened to a snapshot on the event entity."""
    async_dispatcher_send(
        hass,
        SIGNAL_EVENT.format(entry.entry_id),
        event_type,
        {
            "file": snap.name,
            "image": media_url(entry, snap),
            "url": viewer_url(entry.entry_id, snap.name),
            "label": snap.label,
        },
    )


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
        async_signal_changed(hass, entry.entry_id)
