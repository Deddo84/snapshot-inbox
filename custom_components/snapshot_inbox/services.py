"""Actions of Snapshot Inbox."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.components.camera import async_get_image
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .ai import async_label_snapshot
from .const import (
    ATTR_AI_LABEL,
    ATTR_CLIP,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_FILE,
    ATTR_LABEL,
    DOMAIN,
    EVENT_CAPTURED,
    EVENT_CLIP_READY,
    EVENT_LABELED,
    SERVICE_CAPTURE,
    SERVICE_DELETE,
    SERVICE_SET_LABEL,
)
from .data import (
    SnapshotInboxConfigEntry,
    async_cleanup,
    async_fire_event,
    async_relocate,
    async_signal_changed,
    get_loaded_entry,
    get_options,
    media_url,
    viewer_url,
)
from .storage import SnapshotFile, clean_label, new_filename

_LOGGER = logging.getLogger(__name__)

CAPTURE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CLIP): cv.boolean,
        # Longer labels are shortened rather than rejected: a notification
        # must never fail because of a label.
        vol.Optional(ATTR_LABEL): vol.Any(None, cv.string),
        vol.Optional(ATTR_AI_LABEL): cv.boolean,
    }
)
DELETE_SCHEMA = vol.Schema(
    {vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string, vol.Required(ATTR_FILE): cv.string}
)
SET_LABEL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_FILE): cv.string,
        vol.Optional(ATTR_LABEL): vol.Any(None, cv.string),
    }
)


async def _async_record_clip(
    hass: HomeAssistant,
    entry: SnapshotInboxConfigEntry,
    name: str,
    duration: int,
    lookback: int,
) -> None:
    """Record the clip of a snapshot in the background.

    Uses Home Assistant's own camera.record action, which returns once the
    MP4 file is complete. The photo is never affected if this fails.
    """
    data = entry.runtime_data
    path = data.store.recording_path(name)
    data.recording.add(name)
    has_clip = False
    try:
        await hass.services.async_call(
            "camera",
            "record",
            {
                "entity_id": data.camera,
                "filename": str(path),
                "duration": duration,
                "lookback": lookback,
            },
            blocking=True,
        )
    except HomeAssistantError as err:
        _LOGGER.warning(
            "Could not record a clip from %s for %s: %s", data.camera, name, err
        )
    finally:
        data.recording.discard(name)
        try:
            has_clip = await hass.async_add_executor_job(
                data.store.settle_clip, name
            )
        except OSError as err:
            _LOGGER.warning("Could not store the clip of %s: %s", name, err)
        async_signal_changed(hass, entry.entry_id)  # clip ready (or gone)
        if has_clip:
            snap = await hass.async_add_executor_job(data.store.find, name)
            if snap is not None:
                async_fire_event(hass, entry, EVENT_CLIP_READY, snap)
        if data.relocate_pending and not data.recording:
            await async_relocate(hass, entry)


async def _async_capture(call: ServiceCall) -> ServiceResponse:
    """Take a snapshot and return what a notification needs."""
    hass = call.hass
    entry = get_loaded_entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
    data = entry.runtime_data
    options = get_options(entry)

    try:
        image = await async_get_image(hass, data.camera)
    except HomeAssistantError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="capture_failed",
            translation_placeholders={"camera": data.camera, "error": str(err)},
        ) from err

    now = dt_util.now()
    name = new_filename(now.replace(tzinfo=None))
    label = clean_label(call.data.get(ATTR_LABEL))
    async with data.lock:
        await hass.async_add_executor_job(
            data.store.write, name, image.content, label
        )

    record_clip = call.data.get(ATTR_CLIP, options.record_clip)
    if record_clip:
        entry.async_create_background_task(
            hass,
            _async_record_clip(
                hass, entry, name, options.clip_duration, options.clip_lookback
            ),
            f"{DOMAIN} clip {name}",
        )

    # A label given by the automation always wins over the automatic one.
    ai_label = bool(
        label is None
        and call.data.get(ATTR_AI_LABEL, options.ai_label)
        and options.ai_entity
        and options.ai_labels
    )

    await async_cleanup(hass, entry)
    snap = SnapshotFile(name, False, now.replace(tzinfo=None), label=label)
    async_signal_changed(hass, entry.entry_id)
    async_fire_event(hass, entry, EVENT_CAPTURED, snap)
    if ai_label:  # after "captured", so the events come in order
        entry.async_create_background_task(
            hass, async_label_snapshot(hass, entry, name), f"{DOMAIN} label {name}"
        )

    return {
        "file": name,
        "image": media_url(entry, snap),
        "url": viewer_url(entry.entry_id, name),
        "clip": bool(record_clip),
        "camera": data.camera,
        # Android companion app: an action with this uri opens the camera's
        # live view (more-info dialog).
        "live": f"entityId:{data.camera}",
        "taken_at": now.isoformat(),
        "label": label,
        # True when the AI label will follow in a few seconds.
        "ai_label": ai_label,
    }


async def _async_delete(call: ServiceCall) -> None:
    """Delete a snapshot (and its clip), e.g. for a notification not sent."""
    hass = call.hass
    entry = get_loaded_entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
    name = call.data[ATTR_FILE]
    found = await hass.async_add_executor_job(entry.runtime_data.store.delete, name)
    if not found:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="snapshot_not_found",
            translation_placeholders={"file": name},
        )
    # A clip still being recorded is removed when it finishes (settle_clip).
    async_signal_changed(hass, entry.entry_id)


async def _async_set_label(call: ServiceCall) -> None:
    """Set or clear the label of a snapshot (e.g. once a detection is known)."""
    hass = call.hass
    entry = get_loaded_entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
    name = call.data[ATTR_FILE]
    snap = await hass.async_add_executor_job(
        entry.runtime_data.store.set_label, name, call.data.get(ATTR_LABEL)
    )
    if snap is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="snapshot_not_found",
            translation_placeholders={"file": name},
        )
    async_signal_changed(hass, entry.entry_id)
    if snap.label:
        async_fire_event(hass, entry, EVENT_LABELED, snap)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_CAPTURE,
        _async_capture,
        schema=CAPTURE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_DELETE, _async_delete, schema=DELETE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SET_LABEL, _async_set_label, schema=SET_LABEL_SCHEMA
    )
