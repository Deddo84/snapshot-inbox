"""File storage for Snapshot Inbox.

Pure, blocking file-system helpers. Call them from the executor
(hass.async_add_executor_job), never from the event loop.

Every event is a photo ``<stem>.jpg`` and, optionally, a video clip
``<stem>.mp4`` and a hidden ``.<stem>.json`` with its label next to it.
They always move and disappear together.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import secrets
import time

from .const import (
    CLIP_SUFFIX,
    FILENAME_RE,
    LABEL_MAX_LENGTH,
    META_SUFFIX,
    ORPHAN_GRACE_SECONDS,
    SAVED_SUBDIR,
)


@dataclass(frozen=True, slots=True)
class SnapshotFile:
    """A snapshot stored on disk."""

    name: str
    saved: bool
    taken_at: datetime  # naive local time parsed from the file name
    has_clip: bool = False
    label: str | None = None


def parse_taken_at(name: str) -> datetime:
    """Return the (naive, local) capture time encoded in a file name."""
    return datetime.strptime(name[:15], "%Y%m%d-%H%M%S")


def new_filename(now: datetime) -> str:
    """Build a unique, sortable file name for a capture taken at ``now``."""
    return f"{now:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}.jpg"


def is_valid_name(name: str) -> bool:
    """Return True if ``name`` is a photo file name this integration created."""
    return bool(FILENAME_RE.fullmatch(name))


def clip_name(name: str) -> str:
    """Return the clip file name that belongs to a photo."""
    return name[: -len(".jpg")] + CLIP_SUFFIX


def meta_name(name: str) -> str:
    """Return the hidden metadata file name that belongs to a photo."""
    return "." + name[: -len(".jpg")] + META_SUFFIX


def clean_label(value: object) -> str | None:
    """Normalize a label: trimmed, single spaces, at most LABEL_MAX_LENGTH.

    Empty or missing labels become None.
    """
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text[:LABEL_MAX_LENGTH].rstrip() or None


def _read_label(path: Path) -> str | None:
    """Read the label from a metadata file (None if missing or unreadable)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return clean_label(data.get("label")) if isinstance(data, dict) else None


class SnapshotStore:
    """Snapshots of one camera, stored in a dedicated folder."""

    def __init__(self, root: Path) -> None:
        """Initialize the store rooted at ``root``."""
        self.root = root
        self.saved_dir = root / SAVED_SUBDIR

    def move_to(self, new_root: Path) -> None:
        """Move the whole folder (photos, clips, saved) to ``new_root``.

        Used when the entry is renamed. If ``new_root`` already exists (for
        example a folder left by a removed entry), the files are merged into
        it. Must not run while a clip is being recorded.
        """
        if new_root == self.root:
            return
        old = self.root
        if old.is_dir():
            if new_root.exists():
                _merge_dir(old, new_root)
            else:
                new_root.parent.mkdir(parents=True, exist_ok=True)
                old.rename(new_root)
        self.root = new_root
        self.saved_dir = new_root / SAVED_SUBDIR

    # ----- paths -------------------------------------------------------

    def folder(self, saved: bool) -> Path:
        """Folder of saved or unsaved snapshots."""
        return self.saved_dir if saved else self.root

    def path_of(self, snap: SnapshotFile) -> Path:
        """Return the on-disk path of a snapshot's photo."""
        return self.folder(snap.saved) / snap.name

    def clip_path_of(self, snap: SnapshotFile) -> Path:
        """Return the on-disk path of a snapshot's clip (may not exist)."""
        return self.folder(snap.saved) / clip_name(snap.name)

    def meta_path_of(self, snap: SnapshotFile) -> Path:
        """Return the on-disk path of a snapshot's metadata (may not exist)."""
        return self.folder(snap.saved) / meta_name(snap.name)

    def recording_path(self, name: str) -> Path:
        """Where a new clip for ``name`` is recorded."""
        return self.root / clip_name(name)

    # ----- basic operations -------------------------------------------

    def ensure_dirs(self) -> None:
        """Create the folders if they do not exist."""
        self.saved_dir.mkdir(parents=True, exist_ok=True)

    def write(self, name: str, content: bytes, label: str | None = None) -> None:
        """Write a new photo (and its label) atomically."""
        self.ensure_dirs()
        if label := clean_label(label):
            self._write_meta(self.root, name, label)
        tmp = self.root / f".{name}.tmp"
        tmp.write_bytes(content)
        os.replace(tmp, self.root / name)

    @staticmethod
    def _write_meta(folder: Path, name: str, label: str) -> None:
        target = folder / meta_name(name)
        tmp = folder / f"{target.name}.tmp"
        tmp.write_text(json.dumps({"label": label}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, target)

    def set_label(self, name: str, label: str | None) -> SnapshotFile | None:
        """Set (or remove, with an empty label) the label of a snapshot."""
        snap = self.find(name)
        if snap is None:
            return None
        label = clean_label(label)
        folder = self.folder(snap.saved)
        if label:
            self._write_meta(folder, name, label)
        else:
            (folder / meta_name(name)).unlink(missing_ok=True)
        return SnapshotFile(name, snap.saved, snap.taken_at, snap.has_clip, label)

    def set_label_if_empty(self, name: str, label: str) -> SnapshotFile | None:
        """Label a snapshot unless it is gone or somebody labelled it already."""
        snap = self.find(name)
        if snap is None or snap.label:
            return None
        return self.set_label(name, label)

    def _scan(self, saved: bool) -> list[SnapshotFile]:
        folder = self.folder(saved)
        if not folder.is_dir():
            return []
        names = {entry.name for entry in folder.iterdir() if entry.is_file()}
        return [
            SnapshotFile(
                name,
                saved,
                parse_taken_at(name),
                clip_name(name) in names,
                _read_label(folder / meta_name(name))
                if meta_name(name) in names
                else None,
            )
            for name in names
            if is_valid_name(name)
        ]

    def list(self) -> list[SnapshotFile]:
        """Return all snapshots, newest first."""
        files = self._scan(False) + self._scan(True)
        return sorted(files, key=lambda f: f.name, reverse=True)

    def latest(self) -> SnapshotFile | None:
        """Return the newest snapshot, saved or not."""
        paths = [
            path
            for folder in (self.root, self.saved_dir)
            if folder.is_dir()
            for path in folder.iterdir()
            if is_valid_name(path.name)
        ]
        if not paths:
            return None
        second = max(path.name[:15] for path in paths)
        same = [path for path in paths if path.name[:15] == second]
        if len(same) > 1:  # taken in the same second: the last one written
            same.sort(key=_mtime)
        return self.find(same[-1].name)

    def usage(self) -> dict[str, int]:
        """Return the disk space used, in bytes, by recent and saved files.

        Every file in the folders counts (photos, clips, a clip still being
        recorded), so the figure is the real space taken on disk.
        """
        result = {}
        for key, folder in (("recent", self.root), ("saved", self.saved_dir)):
            total = 0
            if folder.is_dir():
                for entry in os.scandir(folder):
                    try:
                        if entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except FileNotFoundError:
                        continue  # removed while scanning
            result[key] = total
        return result

    def list_with_usage(self) -> tuple[list[SnapshotFile], dict[str, int]]:
        """Return :meth:`list` and :meth:`usage` in one executor job."""
        return self.list(), self.usage()

    def find(self, name: str) -> SnapshotFile | None:
        """Return the snapshot called ``name``, if it exists."""
        if not is_valid_name(name):
            return None
        for saved in (False, True):
            folder = self.folder(saved)
            if (folder / name).is_file():
                has_clip = (folder / clip_name(name)).is_file()
                label = _read_label(folder / meta_name(name))
                return SnapshotFile(name, saved, parse_taken_at(name), has_clip, label)
        return None

    def _unlink_pair(self, snap: SnapshotFile) -> None:
        self.path_of(snap).unlink(missing_ok=True)
        self.clip_path_of(snap).unlink(missing_ok=True)
        self.meta_path_of(snap).unlink(missing_ok=True)

    def delete(self, name: str) -> bool:
        """Delete a snapshot and its clip. Return True if it existed."""
        snap = self.find(name)
        if snap is None:
            return False
        self._unlink_pair(snap)
        return True

    def delete_unsaved(self) -> int:
        """Delete every snapshot that is not saved (and its clip).

        A clip still being recorded is removed when it ends (settle_clip).
        Returns the number of snapshots removed.
        """
        unsaved = self._scan(False)
        for snap in unsaved:
            self._unlink_pair(snap)
        return len(unsaved)

    def set_saved(self, name: str, saved: bool) -> SnapshotFile | None:
        """Move a snapshot (and its clip) in or out of the saved folder."""
        snap = self.find(name)
        if snap is None:
            return None
        if snap.saved == saved:
            return snap
        self.ensure_dirs()
        target = SnapshotFile(name, saved, snap.taken_at, snap.has_clip, snap.label)
        # Label first: the photo is what makes the snapshot exist.
        if self.meta_path_of(snap).is_file():
            os.replace(self.meta_path_of(snap), self.meta_path_of(target))
        os.replace(self.path_of(snap), self.path_of(target))
        if snap.has_clip:
            os.replace(self.clip_path_of(snap), self.clip_path_of(target))
        return target

    def settle_clip(self, name: str) -> bool:
        """Put a just-recorded clip next to its photo.

        Called when a recording ends. If the photo was deleted meanwhile,
        the clip is removed; if it was saved meanwhile, the clip follows it.
        Returns True if the clip is now available.
        """
        recorded = self.recording_path(name)
        if not recorded.is_file():
            return False
        snap = self.find(name)
        if snap is None:
            recorded.unlink(missing_ok=True)
            return False
        if snap.saved:
            os.replace(recorded, self.saved_dir / clip_name(name))
        return True

    # ----- cleanup -----------------------------------------------------

    def cleanup(
        self,
        now: datetime,
        retention: timedelta,
        max_snapshots: int,
        busy: frozenset[str] = frozenset(),
    ) -> int:
        """Delete unsaved snapshots that are too old or over the limit.

        ``now`` must be naive local time, like the names. Saved snapshots
        are never deleted. Clips are deleted with their photo. Leftover
        files (clips without a photo, interrupted recordings) older than an
        hour are removed too. Names in ``busy`` (recording right now) are
        never touched. Returns the number of snapshots removed.
        """
        unsaved = [f for f in self._scan(False)]
        unsaved.sort(key=lambda f: f.name, reverse=True)  # newest first
        cutoff = now - retention
        removed = 0
        for index, snap in enumerate(unsaved):
            if snap.name in busy:
                continue
            if index >= max_snapshots or snap.taken_at < cutoff:
                self._unlink_pair(snap)
                removed += 1
        self._remove_leftovers(busy)
        return removed

    def _remove_leftovers(self, busy: frozenset[str]) -> None:
        limit = time.time() - ORPHAN_GRACE_SECONDS
        busy_clips = {clip_name(n) for n in busy}
        for folder in (self.root, self.saved_dir):
            if not folder.is_dir():
                continue
            names = {e.name for e in folder.iterdir() if e.is_file()}
            for name in names:
                path = folder / name
                stale = path.stat().st_mtime < limit
                if name.startswith(".") and name.endswith(".tmp"):
                    # Interrupted photo or label write (takes milliseconds).
                    if stale:
                        path.unlink(missing_ok=True)
                elif name.startswith(".") and name.endswith(META_SUFFIX):
                    # Label of a photo that is gone.
                    photo = name[1 : -len(META_SUFFIX)] + ".jpg"
                    if photo not in names and stale:
                        path.unlink(missing_ok=True)
                elif name.endswith(CLIP_SUFFIX + ".tmp"):
                    # Interrupted recording.
                    if stale and name[: -len(".tmp")] not in busy_clips:
                        path.unlink(missing_ok=True)
                elif name.endswith(CLIP_SUFFIX):
                    photo = name[: -len(CLIP_SUFFIX)] + ".jpg"
                    if photo not in names and name not in busy_clips and stale:
                        path.unlink(missing_ok=True)

    def remove_unsaved(self) -> None:
        """Delete unsaved snapshots (used when the entry is removed).

        Saved snapshots are kept: the user chose to keep them. Empty
        folders are removed.
        """
        for snap in self._scan(False):
            self._unlink_pair(snap)
        for path in list(self.root.iterdir()) if self.root.is_dir() else []:
            if path.is_file() and (
                path.name.endswith(".tmp")
                or path.name.endswith(CLIP_SUFFIX)
                or (path.name.startswith(".") and path.name.endswith(META_SUFFIX))
            ):
                path.unlink(missing_ok=True)
        for folder in (self.saved_dir, self.root):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()


def _mtime(path: Path) -> int:
    """Modification time of a file; 0 if it was deleted this very moment."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def remove_if_empty(folder: Path) -> None:
    """Remove ``folder`` if it exists and is empty."""
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def _merge_dir(source: Path, target: Path) -> None:
    """Move every file of ``source`` (recursively) into ``target``.

    A file whose name already exists in ``target`` is left where it is,
    so nothing is ever overwritten. Emptied folders are removed.
    """
    target.mkdir(parents=True, exist_ok=True)
    for item in list(source.iterdir()):
        dest = target / item.name
        if item.is_dir():
            _merge_dir(item, dest)
        elif not dest.exists():
            os.replace(item, dest)
    remove_if_empty(source)
