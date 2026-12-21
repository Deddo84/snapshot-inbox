"""Tests for the file storage (no Home Assistant needed)."""

from __future__ import annotations

from datetime import datetime, timedelta
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import time
import types
import unittest

PKG_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "snapshot_inbox"


def _load(name: str):
    """Load a module of the integration without running its __init__."""
    if "snapshot_inbox" not in sys.modules:
        pkg = types.ModuleType("snapshot_inbox")
        pkg.__path__ = [str(PKG_DIR)]
        sys.modules["snapshot_inbox"] = pkg
    spec = importlib.util.spec_from_file_location(
        f"snapshot_inbox.{name}", PKG_DIR / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_load("const")
storage = _load("storage")

WEEK = timedelta(days=7)


class StorageTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "entry"
        self.store = storage.SnapshotStore(self.root)
        self.now = datetime(2026, 12, 2, 20, 0, 0)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _add(self, when: datetime, clip: bool = False) -> str:
        name = storage.new_filename(when)
        self.store.write(name, b"jpeg")
        if clip:
            self.store.recording_path(name).write_bytes(b"mp4")
        return name

    @staticmethod
    def _age(path: Path, seconds: int) -> None:
        t = time.time() - seconds
        os.utime(path, (t, t))

    # ----- names -------------------------------------------------------

    def test_names(self) -> None:
        name = storage.new_filename(self.now)
        self.assertTrue(storage.is_valid_name(name))
        self.assertEqual(storage.parse_taken_at(name), self.now)
        self.assertEqual(storage.clip_name(name), name[:-4] + ".mp4")
        for bad in (
            "../x.jpg",
            "a.jpg",
            "20261202-200000.jpg",
            "20261202-200000-zzzz.jpg",
            "20261202-200000-abcd.mp4",
        ):
            self.assertFalse(storage.is_valid_name(bad), bad)

    # ----- listing and saving -----------------------------------------

    def test_list_newest_first_saved_and_clip(self) -> None:
        old = self._add(self.now - timedelta(hours=2), clip=True)
        new = self._add(self.now)
        self.store.set_saved(old, True)
        files = self.store.list()
        self.assertEqual([f.name for f in files], [new, old])
        self.assertEqual([f.saved for f in files], [False, True])
        self.assertEqual([f.has_clip for f in files], [False, True])
        self.assertTrue((self.root / "saved" / old).is_file())
        self.assertTrue((self.root / "saved" / storage.clip_name(old)).is_file())

    def test_set_saved_roundtrip_moves_clip(self) -> None:
        name = self._add(self.now, clip=True)
        self.assertTrue(self.store.set_saved(name, True).saved)
        back = self.store.set_saved(name, False)
        self.assertFalse(back.saved)
        self.assertTrue(back.has_clip)
        self.assertTrue((self.root / name).is_file())
        self.assertTrue((self.root / storage.clip_name(name)).is_file())
        self.assertIsNone(self.store.set_saved("20261202-200000-ffff.jpg", True))

    def test_latest(self) -> None:
        self.assertIsNone(self.store.latest())
        old = self._add(self.now - timedelta(minutes=1))
        self.assertEqual(self.store.latest().name, old)
        first, last = self._add(self.now), self._add(self.now)
        self._age(self.root / first, 5)
        self.assertEqual(self.store.latest().name, last)
        self.store.set_saved(last, True)
        self.assertEqual(self.store.latest().name, last)  # saved ones count too

    def test_set_label_if_empty(self) -> None:
        name = self._add(self.now)
        self.assertEqual(self.store.set_label_if_empty(name, "package").label, "package")
        self.assertIsNone(self.store.set_label_if_empty(name, "person"))
        self.assertEqual(self.store.find(name).label, "package")
        self.store.delete(name)
        self.assertIsNone(self.store.set_label_if_empty(name, "person"))

    # ----- deleting ----------------------------------------------------

    def test_delete_removes_clip_and_blocks_traversal(self) -> None:
        name = self._add(self.now, clip=True)
        self.assertFalse(self.store.delete("../../etc/passwd"))
        self.assertTrue(self.store.delete(name))
        self.assertFalse((self.root / storage.clip_name(name)).exists())
        self.assertFalse(self.store.delete(name))

    # ----- clips finishing after the photo changed ---------------------

    def test_settle_clip_normal(self) -> None:
        name = self._add(self.now, clip=True)
        self.assertTrue(self.store.settle_clip(name))
        self.assertTrue(self.store.find(name).has_clip)

    def test_settle_clip_photo_deleted_meanwhile(self) -> None:
        name = self._add(self.now)
        self.store.delete(name)
        self.store.recording_path(name).write_bytes(b"mp4")  # recording ends
        self.assertFalse(self.store.settle_clip(name))
        self.assertFalse(self.store.recording_path(name).exists())

    def test_settle_clip_photo_saved_meanwhile(self) -> None:
        name = self._add(self.now)
        self.store.set_saved(name, True)
        self.store.recording_path(name).write_bytes(b"mp4")  # recording ends
        self.assertTrue(self.store.settle_clip(name))
        self.assertTrue((self.root / "saved" / storage.clip_name(name)).is_file())
        self.assertTrue(self.store.find(name).has_clip)

    def test_settle_clip_nothing_recorded(self) -> None:
        name = self._add(self.now)
        self.assertFalse(self.store.settle_clip(name))

    # ----- cleanup -----------------------------------------------------

    def test_cleanup_age_and_count_keep_saved(self) -> None:
        keep_saved = self._add(self.now - timedelta(days=30), clip=True)
        self.store.set_saved(keep_saved, True)
        too_old = self._add(self.now - timedelta(days=8), clip=True)
        recent = [self._add(self.now - timedelta(minutes=m)) for m in range(5)]
        removed = self.store.cleanup(self.now, WEEK, 3)
        names = {f.name for f in self.store.list()}
        self.assertEqual(removed, 3)  # too_old + 2 over the limit
        self.assertNotIn(too_old, names)
        self.assertFalse((self.root / storage.clip_name(too_old)).exists())
        self.assertIn(keep_saved, names)
        self.assertEqual(names - {keep_saved}, set(recent[:3]))

    def test_cleanup_in_hours(self) -> None:
        fresh = self._add(self.now - timedelta(hours=5))
        old = self._add(self.now - timedelta(hours=7))
        self.store.cleanup(self.now, timedelta(hours=6), 50)
        names = {f.name for f in self.store.list()}
        self.assertEqual(names, {fresh})
        self.assertNotIn(old, names)

    def test_cleanup_skips_busy(self) -> None:
        busy = self._add(self.now - timedelta(days=30))
        self.store.cleanup(self.now, WEEK, 50, frozenset({busy}))
        self.assertIsNotNone(self.store.find(busy))

    def test_cleanup_leftovers(self) -> None:
        self.store.ensure_dirs()
        # A clip whose photo is gone, old enough -> removed.
        orphan = self.root / "20261201-100000-aaaa.mp4"
        orphan.write_bytes(b"mp4")
        self._age(orphan, 7200)
        # A recent orphan (maybe still being placed) -> kept.
        young = self.root / "20261201-100001-bbbb.mp4"
        young.write_bytes(b"mp4")
        # An interrupted recording, old -> removed.
        tmp = self.root / "20261201-100002-cccc.mp4.tmp"
        tmp.write_bytes(b"x")
        self._age(tmp, 7200)
        # A recording in progress (busy) -> kept even if old.
        busy_name = "20261201-100003-dddd.jpg"
        busy_tmp = self.root / "20261201-100003-dddd.mp4.tmp"
        busy_tmp.write_bytes(b"x")
        self._age(busy_tmp, 7200)
        self.store.cleanup(self.now, WEEK, 50, frozenset({busy_name}))
        self.assertFalse(orphan.exists())
        self.assertTrue(young.exists())
        self.assertFalse(tmp.exists())
        self.assertTrue(busy_tmp.exists())

    def test_photo_tmp_only_removed_when_stale(self) -> None:
        self.store.ensure_dirs()
        writing = self.root / ".20261201-100004-eeee.jpg.tmp"
        writing.write_bytes(b"x")  # a write happening right now
        stale = self.root / ".20261201-100005-ffff.jpg.tmp"
        stale.write_bytes(b"x")
        self._age(stale, 7200)
        self.store.cleanup(self.now, WEEK, 50)
        self.assertTrue(writing.exists())
        self.assertFalse(stale.exists())

    def test_delete_unsaved_keeps_saved(self) -> None:
        a = self._add(self.now, clip=True)
        b = self._add(self.now - timedelta(minutes=1), clip=True)
        c = self._add(self.now - timedelta(minutes=2))
        self.store.set_saved(b, True)
        self.assertEqual(self.store.delete_unsaved(), 2)
        self.assertEqual([f.name for f in self.store.list()], [b])
        self.assertFalse((self.root / storage.clip_name(a)).exists())
        self.assertFalse((self.root / c).exists())
        self.assertTrue((self.root / "saved" / storage.clip_name(b)).is_file())

    # ----- rename of the camera folder ---------------------------------

    def test_move_to_renames_everything(self) -> None:
        a = self._add(self.now, clip=True)
        b = self._add(self.now - timedelta(minutes=1), clip=True)
        self.store.set_saved(b, True)
        target = self.root.parent / "front_door"
        self.store.move_to(target)
        self.assertFalse(self.root.exists())
        self.assertEqual(self.store.root, target)
        self.assertEqual(self.store.saved_dir, target / "saved")
        names = [(f.name, f.saved, f.has_clip) for f in self.store.list()]
        self.assertEqual(names, [(a, False, True), (b, True, True)])
        # The store keeps working in the new place.
        c = self._add(self.now + timedelta(minutes=1))
        self.assertTrue((target / c).is_file())

    def test_move_to_merges_into_existing_folder(self) -> None:
        a = self._add(self.now)
        target = self.root.parent / "front_door"
        (target / "saved").mkdir(parents=True)
        left = "20261101-080000-1111.jpg"  # saved by a removed entry
        (target / "saved" / left).write_bytes(b"old")
        self.store.move_to(target)
        self.assertFalse(self.root.exists())
        self.assertEqual({f.name for f in self.store.list()}, {a, left})

    def test_move_to_never_overwrites(self) -> None:
        a = self._add(self.now)
        target = self.root.parent / "front_door"
        target.mkdir()
        (target / a).write_bytes(b"other")
        self.store.move_to(target)
        self.assertEqual((target / a).read_bytes(), b"other")
        self.assertTrue((self.root / a).is_file())  # left in place, not lost

    def test_move_to_without_folder_yet(self) -> None:
        target = self.root.parent / "front_door"
        self.store.move_to(target)
        self.assertFalse(target.exists())
        self.store.ensure_dirs()
        self.assertTrue((target / "saved").is_dir())

    def test_remove_if_empty(self) -> None:
        base = self.root.parent / "snapshot_inbox"
        base.mkdir()
        storage.remove_if_empty(base)
        self.assertFalse(base.exists())
        base.mkdir()
        (base / "kept").mkdir()
        storage.remove_if_empty(base)
        self.assertTrue(base.exists())
        storage.remove_if_empty(base / "missing")  # no error

    # ----- disk usage --------------------------------------------------

    def test_usage_empty(self) -> None:
        self.assertEqual(self.store.usage(), {"recent": 0, "saved": 0})

    def test_usage_counts_photos_clips_and_saved(self) -> None:
        a = self._add(self.now, clip=True)  # 4 + 3 bytes
        b = self._add(self.now - timedelta(minutes=1), clip=True)  # 4 + 3
        self._add(self.now - timedelta(minutes=2))  # 4
        self.store.set_saved(b, True)
        self.assertEqual(self.store.usage(), {"recent": 11, "saved": 7})
        self.store.delete(a)
        self.assertEqual(self.store.usage(), {"recent": 4, "saved": 7})

    def test_list_with_usage(self) -> None:
        self._add(self.now, clip=True)
        files, usage = self.store.list_with_usage()
        self.assertEqual(len(files), 1)
        self.assertEqual(usage, {"recent": 7, "saved": 0})

    # ----- removal of the whole camera ---------------------------------

    def test_remove_unsaved_keeps_saved(self) -> None:
        a = self._add(self.now, clip=True)
        b = self._add(self.now - timedelta(minutes=1), clip=True)
        self.store.set_saved(b, True)
        self.store.remove_unsaved()
        self.assertFalse((self.root / a).exists())
        self.assertFalse((self.root / storage.clip_name(a)).exists())
        self.assertTrue((self.root / "saved" / b).is_file())
        self.assertTrue((self.root / "saved" / storage.clip_name(b)).is_file())

    def test_remove_unsaved_removes_empty_dirs(self) -> None:
        self._add(self.now, clip=True)
        self.store.remove_unsaved()
        self.assertFalse(self.root.exists())

    # ----- labels --------------------------------------------------------

    def test_clean_label(self) -> None:
        self.assertIsNone(storage.clean_label(None))
        self.assertIsNone(storage.clean_label("   "))
        self.assertEqual(storage.clean_label("  pacco   grande "), "pacco grande")
        long = "x" * 100
        self.assertEqual(len(storage.clean_label(long)), 40)

    def test_label_written_with_photo(self) -> None:
        name = storage.new_filename(self.now)
        self.store.write(name, b"jpeg", " Pacco ")
        meta = self.root / storage.meta_name(name)
        self.assertTrue(meta.is_file())
        self.assertTrue(meta.name.startswith("."))  # hidden from the media browser
        [snap] = self.store.list()
        self.assertEqual(snap.label, "Pacco")
        self.assertEqual(self.store.find(name).label, "Pacco")

    def test_no_label_no_file(self) -> None:
        name = storage.new_filename(self.now)
        self.store.write(name, b"jpeg", "  ")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [name, "saved"])
        self.assertIsNone(self.store.list()[0].label)

    def test_set_label_and_remove(self) -> None:
        name = self._add(self.now)
        snap = self.store.set_label(name, "persona")
        self.assertEqual(snap.label, "persona")
        self.assertEqual(self.store.find(name).label, "persona")
        snap = self.store.set_label(name, "")
        self.assertIsNone(snap.label)
        self.assertFalse((self.root / storage.meta_name(name)).exists())
        self.assertIsNone(self.store.set_label("20261202-200000-ffff.jpg", "x"))

    def test_label_follows_save_and_delete(self) -> None:
        name = storage.new_filename(self.now)
        self.store.write(name, b"jpeg", "Ika")
        self.store.set_saved(name, True)
        self.assertFalse((self.root / storage.meta_name(name)).exists())
        self.assertTrue((self.root / "saved" / storage.meta_name(name)).is_file())
        self.assertEqual(self.store.find(name).label, "Ika")
        self.store.set_label(name, "Adi")  # relabel a saved snapshot
        self.assertEqual(self.store.list()[0].label, "Adi")
        self.store.set_saved(name, False)
        self.assertEqual(self.store.find(name).label, "Adi")
        self.store.delete(name)
        self.assertEqual([p.name for p in self.root.iterdir()], ["saved"])

    def test_label_removed_by_cleanup_and_delete_unsaved(self) -> None:
        old = storage.new_filename(self.now - timedelta(days=8))
        self.store.write(old, b"jpeg", "pacco")
        new = storage.new_filename(self.now)
        self.store.write(new, b"jpeg", "persona")
        self.store.cleanup(self.now, WEEK, 50)
        self.assertFalse((self.root / storage.meta_name(old)).exists())
        self.assertTrue((self.root / storage.meta_name(new)).exists())
        self.store.delete_unsaved()
        self.assertFalse((self.root / storage.meta_name(new)).exists())

    def test_orphan_label_removed_after_grace(self) -> None:
        self.store.ensure_dirs()
        orphan = self.root / ".20261202-190000-abcd.json"
        orphan.write_text('{"label": "x"}')
        fresh = self.root / ".20261202-195959-abcd.json"
        fresh.write_text('{"label": "y"}')
        self._age(orphan, 7200)
        self.store.cleanup(self.now, WEEK, 50)
        self.assertFalse(orphan.exists())
        self.assertTrue(fresh.exists())  # its photo may be being written

    def test_broken_label_file_ignored(self) -> None:
        name = self._add(self.now)
        (self.root / storage.meta_name(name)).write_text("not json")
        self.assertIsNone(self.store.list()[0].label)

    def test_remove_unsaved_removes_labels(self) -> None:
        name = storage.new_filename(self.now)
        self.store.write(name, b"jpeg", "pacco")
        self.store.remove_unsaved()
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
