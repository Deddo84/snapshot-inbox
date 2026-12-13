"""WebSocket API used by the viewer page."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, SIGNAL_CHANGED
from .data import (
    SnapshotInboxConfigEntry,
    async_signal_changed,
    clip_url,
    get_loaded_entry,
    media_url,
)
from .storage import SnapshotFile


def _serialize(entry: SnapshotInboxConfigEntry, snap: SnapshotFile) -> dict[str, Any]:
    recording = snap.name in entry.runtime_data.recording
    return {
        "file": snap.name,
        "saved": snap.saved,
        "taken_at": snap.taken_at.isoformat(),
        "path": media_url(entry, snap),
        # A clip is offered only once it is complete.
        "clip_path": clip_url(entry, snap)
        if snap.has_clip and not recording
        else None,
        "clip_pending": recording,
        "label": snap.label,
    }


def _entry_or_error(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> SnapshotInboxConfigEntry | None:
    try:
        return get_loaded_entry(hass, msg["entry_id"])
    except ServiceValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, str(err))
        return None


@websocket_api.websocket_command({vol.Required("type"): "snapshot_inbox/entries"})
@callback
def ws_entries(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """List the configured cameras, for the gallery."""
    entries = [
        {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "camera": entry.runtime_data.camera,
        }
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    entries.sort(key=lambda e: e["title"].casefold())
    connection.send_result(msg["id"], {"entries": entries})


@websocket_api.websocket_command(
    {vol.Required("type"): "snapshot_inbox/list", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_list(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """List the snapshots of one camera, newest first."""
    if (entry := _entry_or_error(hass, connection, msg)) is None:
        return
    files, usage = await hass.async_add_executor_job(
        entry.runtime_data.store.list_with_usage
    )
    connection.send_result(
        msg["id"],
        {
            "title": entry.title,
            "camera": entry.runtime_data.camera,
            "snapshots": [_serialize(entry, f) for f in files],
            # Disk space in bytes: {"recent": int, "saved": int}.
            "usage": usage,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "snapshot_inbox/delete",
        vol.Required("entry_id"): str,
        vol.Required("file"): str,
    }
)
@websocket_api.async_response
async def ws_delete(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Delete one snapshot and its clip."""
    if (entry := _entry_or_error(hass, connection, msg)) is None:
        return
    found = await hass.async_add_executor_job(
        entry.runtime_data.store.delete, msg["file"]
    )
    if not found:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Snapshot not found")
        return
    async_signal_changed(hass, entry.entry_id)
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): "snapshot_inbox/delete_recent", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_delete_recent(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Delete all the recent (not saved) snapshots of one camera."""
    if (entry := _entry_or_error(hass, connection, msg)) is None:
        return
    removed = await hass.async_add_executor_job(
        entry.runtime_data.store.delete_unsaved
    )
    async_signal_changed(hass, entry.entry_id)
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "snapshot_inbox/set_saved",
        vol.Required("entry_id"): str,
        vol.Required("file"): str,
        vol.Required("saved"): bool,
    }
)
@websocket_api.async_response
async def ws_set_saved(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Keep a snapshot forever (or release it back to automatic cleanup)."""
    if (entry := _entry_or_error(hass, connection, msg)) is None:
        return
    snap = await hass.async_add_executor_job(
        entry.runtime_data.store.set_saved, msg["file"], msg["saved"]
    )
    if snap is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Snapshot not found")
        return
    async_signal_changed(hass, entry.entry_id)
    connection.send_result(msg["id"], _serialize(entry, snap))


@websocket_api.websocket_command({vol.Required("type"): "snapshot_inbox/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Send {"entry_id": ...} each time the snapshots of a camera change.

    Used by the gallery and the dashboard card to refresh live. Carries no
    file names or images: the client asks for the list again.
    """

    @callback
    def _changed(entry_id: str) -> None:
        connection.send_message(
            websocket_api.event_message(msg["id"], {"entry_id": entry_id})
        )

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_CHANGED, _changed
    )
    connection.send_result(msg["id"])


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the WebSocket commands."""
    websocket_api.async_register_command(hass, ws_entries)
    websocket_api.async_register_command(hass, ws_list)
    websocket_api.async_register_command(hass, ws_delete)
    websocket_api.async_register_command(hass, ws_delete_recent)
    websocket_api.async_register_command(hass, ws_set_saved)
    websocket_api.async_register_command(hass, ws_subscribe)
