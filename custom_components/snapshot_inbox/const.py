"""Constants for Snapshot Inbox."""

from __future__ import annotations

import re
from typing import Final

DOMAIN: Final = "snapshot_inbox"
VERSION: Final = "0.5.0"

CONF_CAMERA: Final = "camera"
# Name of the media folder of an entry (follows the entry title).
# Entries created before 0.4 used the entry id until migrated.
CONF_FOLDER: Final = "folder"

# Cleanup
CONF_RETENTION: Final = "retention"  # duration dict: {"days", "hours", "minutes"}
CONF_RETENTION_DAYS: Final = "retention_days"  # legacy (0.1 / 0.2)
CONF_MAX_SNAPSHOTS: Final = "max_snapshots"
DEFAULT_RETENTION: Final = {"days": 7, "hours": 0, "minutes": 0}
DEFAULT_MAX_SNAPSHOTS: Final = 50
MIN_RETENTION_MINUTES: Final = 10

# Video clips
CONF_CLIP_SECTION: Final = "clip"
CONF_RECORD_CLIP: Final = "record_clip"
CONF_CLIP_DURATION: Final = "clip_duration"
CONF_CLIP_LOOKBACK: Final = "clip_lookback"
DEFAULT_RECORD_CLIP: Final = False
DEFAULT_CLIP_DURATION: Final = 10
DEFAULT_CLIP_LOOKBACK: Final = 0
MIN_CLIP_DURATION: Final = 3
MAX_CLIP_DURATION: Final = 60
MAX_CLIP_LOOKBACK: Final = 10

# Media layout: <local media dir>/snapshot_inbox/<folder>/<stem>.jpg (+ .mp4)
# <folder> is the slug of the entry title, e.g. "front_door". Saved snapshots
# live in <...>/<folder>/saved/ and are never cleaned up.
MEDIA_SUBDIR: Final = "snapshot_inbox"
SAVED_SUBDIR: Final = "saved"
MEDIA_URL_PREFIX: Final = "/media/local"

PANEL_URL_PATH: Final = "snapshot-inbox"
PANEL_COMPONENT: Final = "snapshot-inbox-panel"
PANEL_TITLE: Final = "Snapshot Inbox"
PANEL_ICON: Final = "mdi:image-multiple-outline"
STATIC_URL: Final = "/snapshot_inbox_static"

SERVICE_CAPTURE: Final = "capture"
SERVICE_DELETE: Final = "delete"
SERVICE_SET_LABEL: Final = "set_label"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
ATTR_FILE: Final = "file"
ATTR_CLIP: Final = "clip"
ATTR_LABEL: Final = "label"

# Optional label of a snapshot ("package", "person", "Ika"...), stored in a
# hidden ".<stem>.json" file next to the photo: the media browser does not
# list it and it moves and disappears with the photo.
LABEL_MAX_LENGTH: Final = 40
META_SUFFIX: Final = ".json"

# Dispatcher signal sent with the entry id when its snapshots change
# (gallery and dashboard card refresh live).
SIGNAL_CHANGED: Final = f"{DOMAIN}_changed"

# 20261202-203145-a1b2.jpg  (local time, random suffix avoids collisions)
FILENAME_RE: Final = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}\.jpg$")
CLIP_SUFFIX: Final = ".mp4"

CLEANUP_INTERVAL_MINUTES: Final = 60
# Leftovers (clips without photo, interrupted recordings) older than this go.
ORPHAN_GRACE_SECONDS: Final = 3600
