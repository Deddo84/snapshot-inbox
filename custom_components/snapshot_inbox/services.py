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

from .const import (
    ATTR_CLIP,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_FILE,
    DOMAIN,
    SERVICE_CAPTURE,
    SERVICE_DELETE,
)
from .data import (
    SnapshotInboxConfigEntry,
    async_cleanup,
    async_relocate,
    get_loaded_entry,
    get_options,
    media_url,
    viewer_url,
)
from .storage import SnapshotFile, new_filename

_LOGGER = logging.getLogger(__name__)

CAPTURE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CLIP): cv.boolean,
    }
)
DELETE_SCHEMA = vol.Schema(
    {vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string, vol.Required(ATTR_FILE): cv.string}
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
            await hass.async_add_executor_job(data.store.settle_clip, name)
        except OSError as err:
            _LOGGER.warning("Could not store the clip of %s: %s", name, err)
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
    async with data.lock:
        await hass.async_add_executor_job(data.store.write, name, image.content)

    record_clip = call.data.get(ATTR_CLIP, options.record_clip)
    if record_clip:
        entry.async_create_background_task(
            hass,
            _async_record_clip(
                hass, entry, name, options.clip_duration, options.clip_lookback
            ),
            f"{DOMAIN} clip {name}",
        )

    await async_cleanup(hass, entry)

    snap = SnapshotFile(name, False, now.replace(tzinfo=None))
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
