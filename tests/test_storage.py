"""Tests for the file storage (no Home Assistant needed)."""

from __future__ import annotations

from datetime import datetime, timedelta
import importlib.util
from pathlib import Path
import sys
import tempfile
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


class StorageTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "entry"
        self.store = storage.SnapshotStore(self.root)
        self.now = datetime(2026, 12, 2, 20, 0, 0)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _add(self, when: datetime) -> str:
        name = storage.new_filename(when)
        self.store.write(name, b"jpeg")
        return name

    def test_names(self) -> None:
        name = storage.new_filename(self.now)
        self.assertTrue(storage.is_valid_name(name))
        self.assertEqual(storage.parse_taken_at(name), self.now)
        for bad in ("../x.jpg", "a.jpg", "20261202-200000.jpg", "20261202-200000-zzzz.jpg"):
            self.assertFalse(storage.is_valid_name(bad), bad)

    def test_list_newest_first_and_saved(self) -> None:
        old = self._add(self.now - timedelta(hours=2))
        new = self._add(self.now)
        self.store.set_saved(old, True)
        files = self.store.list()
        self.assertEqual([f.name for f in files], [new, old])
        self.assertEqual([f.saved for f in files], [False, True])
        self.assertTrue((self.root / "saved" / old).is_file())

    def test_cleanup_age_and_count_keep_saved(self) -> None:
        keep_saved = self._add(self.now - timedelta(days=30))
        self.store.set_saved(keep_saved, True)
        too_old = self._add(self.now - timedelta(days=8))
        recent = [self._add(self.now - timedelta(minutes=m)) for m in range(5)]
        removed = self.store.cleanup(self.now, retention_days=7, max_snapshots=3)
        names = {f.name for f in self.store.list()}
        self.assertEqual(removed, 3)  # too_old + 2 over the limit
        self.assertNotIn(too_old, names)
        self.assertIn(keep_saved, names)
        self.assertEqual(names - {keep_saved}, set(recent[:3]))

    def test_delete_and_traversal(self) -> None:
        name = self._add(self.now)
        self.assertFalse(self.store.delete("../../etc/passwd"))
        self.assertTrue(self.store.delete(name))
        self.assertFalse(self.store.delete(name))

    def test_set_saved_roundtrip(self) -> None:
        name = self._add(self.now)
        self.assertTrue(self.store.set_saved(name, True).saved)
        self.assertFalse(self.store.set_saved(name, False).saved)
        self.assertTrue((self.root / name).is_file())
        self.assertIsNone(self.store.set_saved("20261202-200000-ffff.jpg", True))

    def test_remove_unsaved_keeps_saved(self) -> None:
        a = self._add(self.now)
        b = self._add(self.now - timedelta(minutes=1))
        self.store.set_saved(b, True)
        self.store.remove_unsaved()
        self.assertFalse((self.root / a).exists())
        self.assertTrue((self.root / "saved" / b).is_file())

    def test_remove_unsaved_removes_empty_dirs(self) -> None:
        self._add(self.now)
        self.store.remove_unsaved()
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
