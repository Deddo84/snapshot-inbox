"""Diagnostics of Snapshot Inbox, safe to attach to an issue.

Only options and counts: no photos, file names, camera names or labels.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION
from .data import SnapshotInboxConfigEntry, get_options


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SnapshotInboxConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics of one camera."""
    data = entry.runtime_data
    options = get_options(entry)
    files, usage = await hass.async_add_executor_job(data.store.list_with_usage)
    camera = hass.states.get(data.camera)
    ai_state = hass.states.get(options.ai_entity) if options.ai_entity else None
    return {
        "version": VERSION,
        "options": {
            "retention_minutes": int(options.retention.total_seconds() // 60),
            "max_snapshots": options.max_snapshots,
            "record_clip": options.record_clip,
            "clip_duration": options.clip_duration,
            "clip_lookback": options.clip_lookback,
            "ai_label": options.ai_label,
            "ai_labels": len(options.ai_labels),
        },
        "camera": {
            "found": camera is not None,
            "state": camera.state if camera else None,
            "supported_features": camera.attributes.get("supported_features")
            if camera
            else None,
        },
        "ai": {
            "entity_set": options.ai_entity is not None,
            "entity_found": ai_state is not None,
            "last_request_failed": data.ai_failed,
        },
        "snapshots": {
            "recent": sum(not f.saved for f in files),
            "saved": sum(f.saved for f in files),
            "with_clip": sum(f.has_clip for f in files),
            "labeled": sum(f.label is not None for f in files),
            "recording_now": len(data.recording),
        },
        "usage_bytes": usage,
    }
