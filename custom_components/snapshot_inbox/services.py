"""Actions of Snapshot Inbox."""

from __future__ import annotations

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
    ATTR_CONFIG_ENTRY_ID,
    ATTR_FILE,
    DOMAIN,
    SERVICE_CAPTURE,
    SERVICE_DELETE,
)
from .data import async_cleanup, get_loaded_entry, media_url, viewer_url
from .storage import SnapshotFile, new_filename

CAPTURE_SCHEMA = vol.Schema({vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string})
DELETE_SCHEMA = vol.Schema(
    {vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string, vol.Required(ATTR_FILE): cv.string}
)


async def _async_capture(call: ServiceCall) -> ServiceResponse:
    """Take a snapshot and return what a notification needs."""
    hass = call.hass
    entry = get_loaded_entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
    data = entry.runtime_data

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
    await hass.async_add_executor_job(data.store.write, name, image.content)

    await async_cleanup(hass, entry)

    snap = SnapshotFile(name, False, now.replace(tzinfo=None))
    return {
        "file": name,
        "image": media_url(entry.entry_id, snap),
        "url": viewer_url(entry.entry_id, name),
        "camera": data.camera,
        "taken_at": now.isoformat(),
    }


async def _async_delete(call: ServiceCall) -> None:
    """Delete a snapshot, e.g. one taken for a notification that was not sent."""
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
