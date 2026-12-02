"""Constants for Snapshot Inbox."""

from __future__ import annotations

import re
from typing import Final

DOMAIN: Final = "snapshot_inbox"
VERSION: Final = "0.2.0"

CONF_CAMERA: Final = "camera"
CONF_RETENTION_DAYS: Final = "retention_days"
CONF_MAX_SNAPSHOTS: Final = "max_snapshots"

DEFAULT_RETENTION_DAYS: Final = 7
DEFAULT_MAX_SNAPSHOTS: Final = 50

# Media layout: <local media dir>/snapshot_inbox/<entry_id>/<file>.jpg
# Saved snapshots live in <...>/<entry_id>/saved/ and are never cleaned up.
MEDIA_SUBDIR: Final = "snapshot_inbox"
SAVED_SUBDIR: Final = "saved"
MEDIA_URL_PREFIX: Final = "/media/local"

PANEL_URL_PATH: Final = "snapshot-inbox"
PANEL_COMPONENT: Final = "snapshot-inbox-panel"
STATIC_URL: Final = "/snapshot_inbox_static"

SERVICE_CAPTURE: Final = "capture"
SERVICE_DELETE: Final = "delete"
ATTR_FILE: Final = "file"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"

# 20261202-203145-a1b2.jpg  (local time, random suffix avoids collisions)
FILENAME_RE: Final = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}\.jpg$")

CLEANUP_INTERVAL_MINUTES: Final = 60
