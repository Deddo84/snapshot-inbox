"""File storage for Snapshot Inbox.

Pure, blocking file-system helpers. Call them from the executor
(hass.async_add_executor_job), never from the event loop.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import os
from pathlib import Path
import secrets

from .const import FILENAME_RE, SAVED_SUBDIR


@dataclass(frozen=True, slots=True)
class SnapshotFile:
    """A snapshot stored on disk."""

    name: str
    saved: bool
    taken_at: datetime  # naive local time parsed from the file name


def parse_taken_at(name: str) -> datetime:
    """Return the (naive, local) capture time encoded in a file name."""
    return datetime.strptime(name[:15], "%Y%m%d-%H%M%S")


def new_filename(now: datetime) -> str:
    """Build a unique, sortable file name for a capture taken at ``now``."""
    return f"{now:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}.jpg"


def is_valid_name(name: str) -> bool:
    """Return True if ``name`` is a file name this integration created."""
    return bool(FILENAME_RE.fullmatch(name))


class SnapshotStore:
    """Snapshots of one camera, stored in a dedicated folder."""

    def __init__(self, root: Path) -> None:
        """Initialize the store rooted at ``root``."""
        self.root = root
        self.saved_dir = root / SAVED_SUBDIR

    def ensure_dirs(self) -> None:
        """Create the folders if they do not exist."""
        self.saved_dir.mkdir(parents=True, exist_ok=True)

    def write(self, name: str, content: bytes) -> None:
        """Write a new snapshot atomically."""
        self.ensure_dirs()
        tmp = self.root / f".{name}.tmp"
        tmp.write_bytes(content)
        os.replace(tmp, self.root / name)

    def _scan(self, folder: Path, saved: bool) -> list[SnapshotFile]:
        if not folder.is_dir():
            return []
        return [
            SnapshotFile(entry.name, saved, parse_taken_at(entry.name))
            for entry in folder.iterdir()
            if entry.is_file() and is_valid_name(entry.name)
        ]

    def list(self) -> list[SnapshotFile]:
        """Return all snapshots, newest first."""
        files = self._scan(self.root, False) + self._scan(self.saved_dir, True)
        return sorted(files, key=lambda f: f.name, reverse=True)

    def find(self, name: str) -> SnapshotFile | None:
        """Return the snapshot called ``name``, if it exists."""
        if not is_valid_name(name):
            return None
        if (self.root / name).is_file():
            return SnapshotFile(name, False, parse_taken_at(name))
        if (self.saved_dir / name).is_file():
            return SnapshotFile(name, True, parse_taken_at(name))
        return None

    def path_of(self, snap: SnapshotFile) -> Path:
        """Return the on-disk path of a snapshot."""
        return (self.saved_dir if snap.saved else self.root) / snap.name

    def delete(self, name: str) -> bool:
        """Delete a snapshot (saved or not). Return True if it existed."""
        snap = self.find(name)
        if snap is None:
            return False
        self.path_of(snap).unlink(missing_ok=True)
        return True

    def set_saved(self, name: str, saved: bool) -> SnapshotFile | None:
        """Move a snapshot in or out of the saved folder."""
        snap = self.find(name)
        if snap is None:
            return None
        if snap.saved == saved:
            return snap
        self.ensure_dirs()
        target = SnapshotFile(name, saved, snap.taken_at)
        os.replace(self.path_of(snap), self.path_of(target))
        return target

    def cleanup(self, now: datetime, retention_days: int, max_snapshots: int) -> int:
        """Delete unsaved snapshots that are too old or over the limit.

        ``now`` must be naive local time, like the names. Saved snapshots
        are never deleted. Returns the number of files removed.
        """
        unsaved = [f for f in self.list() if not f.saved]  # newest first
        cutoff = now - timedelta(days=retention_days)
        removed = 0
        for index, snap in enumerate(unsaved):
            if index >= max_snapshots or snap.taken_at < cutoff:
                (self.root / snap.name).unlink(missing_ok=True)
                removed += 1
        # Leftover temp files from an interrupted write.
        for tmp in self.root.glob(".*.tmp"):
            tmp.unlink(missing_ok=True)
        return removed

    def remove_unsaved(self) -> None:
        """Delete unsaved snapshots (used when the entry is removed).

        Saved snapshots are kept: the user chose to keep them. Empty
        folders are removed.
        """
        for snap in self.list():
            if not snap.saved:
                self.path_of(snap).unlink(missing_ok=True)
        for tmp in self.root.glob(".*.tmp"):
            tmp.unlink(missing_ok=True)
        for folder in (self.saved_dir, self.root):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
