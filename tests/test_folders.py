"""Tests for the readable folder names (Home Assistant replaced by stubs)."""

from __future__ import annotations

import asyncio
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import MappingProxyType

from test_storage import PKG_DIR, _load, storage


def _stub_homeassistant() -> None:
    """Minimal stand-ins for the Home Assistant names data.py imports."""
    if "homeassistant" in sys.modules:
        return
    ha = types.ModuleType("homeassistant")
    ce = types.ModuleType("homeassistant.config_entries")
    core = types.ModuleType("homeassistant.core")
    exc = types.ModuleType("homeassistant.exceptions")
    util = types.ModuleType("homeassistant.util")
    dt = types.ModuleType("homeassistant.util.dt")
    helpers = types.ModuleType("homeassistant.helpers")
    dispatcher = types.ModuleType("homeassistant.helpers.dispatcher")
    dispatcher.async_dispatcher_send = lambda hass, signal, *args: None

    class ConfigEntryState:
        LOADED = "loaded"

    class ConfigEntry:  # only used as a generic base in type hints
        def __class_getitem__(cls, _item):
            return cls

    ce.ConfigEntry = ConfigEntry
    ce.ConfigEntryState = ConfigEntryState
    core.HomeAssistant = object
    core.callback = lambda func: func
    exc.ServiceValidationError = Exception

    def slugify(text):
        slug = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
        return slug or ("unknown" if text else "")

    util.slugify = slugify
    util.dt = dt
    for name, module in {
        "homeassistant": ha,
        "homeassistant.config_entries": ce,
        "homeassistant.core": core,
        "homeassistant.exceptions": exc,
        "homeassistant.util": util,
        "homeassistant.util.dt": dt,
        "homeassistant.helpers": helpers,
        "homeassistant.helpers.dispatcher": dispatcher,
    }.items():
        sys.modules[name] = module


_stub_homeassistant()
data = _load("data")


class FakeEntry:
    def __init__(self, entry_id: str, title: str, folder: str | None = None) -> None:
        self.entry_id = entry_id
        self.title = title
        self.domain = "snapshot_inbox"
        self.data = MappingProxyType({"camera": "camera.x", **({"folder": folder} if folder else {})})
        self.runtime_data = None


class FakeConfigEntries:
    def __init__(self, entries: list[FakeEntry]) -> None:
        self.entries = entries

    def async_entries(self, domain: str) -> list[FakeEntry]:
        return list(self.entries)

    def async_update_entry(self, entry: FakeEntry, data=None, **_kw) -> bool:
        entry.data = MappingProxyType(data)
        return True


class FakeHass:
    def __init__(self, media: Path, entries: list[FakeEntry]) -> None:
        self.config = types.SimpleNamespace(media_dirs={"local": str(media)})
        self.config_entries = FakeConfigEntries(entries)

    async def async_add_executor_job(self, func, *args):
        return func(*args)


class FolderTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.media = Path(self._tmp.name)
        self.base = self.media / "snapshot_inbox"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _setup(self, hass: FakeHass, entry: FakeEntry) -> None:
        store = storage.SnapshotStore(self.base / data.current_folder(entry))
        entry.runtime_data = data.SnapshotInboxData(camera="camera.x", store=store)

    def test_wanted_folder_unique(self) -> None:
        a = FakeEntry("A", "Campanello Casa WiFi", "campanello_casa_wifi")
        b = FakeEntry("B", "Campanello Casa WiFi")
        c = FakeEntry("C", "!!!")
        hass = FakeHass(self.media, [a, b, c])
        self.assertEqual(data.wanted_folder(hass, a), "campanello_casa_wifi")
        self.assertEqual(data.wanted_folder(hass, b), "campanello_casa_wifi_2")
        self.assertEqual(data.wanted_folder(hass, c), "camera")

    def test_migration_from_entry_id(self) -> None:
        entry = FakeEntry("01M8W5V6FAK0YYFWCR4MF8TG1Q", "Campanello Casa WiFi")
        old = self.base / entry.entry_id
        (old / "saved").mkdir(parents=True)
        (old / "20261203-102000-aaaa.jpg").write_bytes(b"x")
        (old / "saved" / "20261202-221331-eeee.jpg").write_bytes(b"y")
        hass = FakeHass(self.media, [entry])
        self._setup(hass, entry)
        asyncio.run(data.async_relocate(hass, entry))
        new = self.base / "campanello_casa_wifi"
        self.assertFalse(old.exists())
        self.assertTrue((new / "20261203-102000-aaaa.jpg").is_file())
        self.assertTrue((new / "saved" / "20261202-221331-eeee.jpg").is_file())
        self.assertEqual(entry.data["folder"], "campanello_casa_wifi")
        self.assertEqual(entry.runtime_data.folder, "campanello_casa_wifi")
        snap = storage.SnapshotFile("20261203-102000-aaaa.jpg", False, None)
        self.assertEqual(
            data.media_url(entry, snap),
            "/media/local/snapshot_inbox/campanello_casa_wifi/20261203-102000-aaaa.jpg",
        )

    def test_rename_follows_title_and_waits_for_recording(self) -> None:
        entry = FakeEntry("E", "Campanello", "campanello")
        (self.base / "campanello").mkdir(parents=True)
        hass = FakeHass(self.media, [entry])
        self._setup(hass, entry)
        entry.title = "Porta di casa"
        entry.runtime_data.recording.add("20261203-102000-aaaa.jpg")
        asyncio.run(data.async_relocate(hass, entry))
        self.assertTrue((self.base / "campanello").exists())  # not while recording
        self.assertTrue(entry.runtime_data.relocate_pending)
        entry.runtime_data.recording.clear()
        asyncio.run(data.async_relocate(hass, entry))
        self.assertFalse((self.base / "campanello").exists())
        self.assertTrue((self.base / "porta_di_casa").is_dir())
        self.assertEqual(entry.data["folder"], "porta_di_casa")
        self.assertFalse(entry.runtime_data.relocate_pending)

    def test_no_change_no_update(self) -> None:
        entry = FakeEntry("E", "Campanello", "campanello")
        hass = FakeHass(self.media, [entry])
        self._setup(hass, entry)
        before = entry.data
        asyncio.run(data.async_relocate(hass, entry))
        self.assertIs(entry.data, before)


if __name__ == "__main__":
    unittest.main()
