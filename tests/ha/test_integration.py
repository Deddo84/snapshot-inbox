"""Tests inside a real Home Assistant: AI labels, entities, diagnostics."""

from __future__ import annotations

import logging

import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er

from conftest import AI, CAMERA, DOMAIN, JPEG

IMAGE = "image.front_door_last_photo"
EVENT = "event.front_door_snapshot"
AI_ON = {"ai": {"ai_label": True, "ai_entity": AI, "ai_labels": ["person", "Package"]}}


async def capture(hass, entry, **data):
    """Take a photo and wait for everything that follows."""
    result = await hass.services.async_call(
        DOMAIN,
        "capture",
        {"config_entry_id": entry.entry_id, **data},
        blocking=True,
        return_response=True,
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


def label_of(entry, file):
    """Label stored on disk."""
    return entry.runtime_data.store.find(file).label


async def test_entities_follow_the_inbox(hass, inbox, hass_client) -> None:
    entry = await inbox()
    assert hass.states.get(IMAGE).state == "unknown"
    assert hass.states.get(EVENT).state == "unknown"

    snap = await capture(hass, entry, label="Anna")
    assert snap["ai_label"] is False
    image = hass.states.get(IMAGE)
    assert image.attributes["file"] == snap["file"]
    assert image.attributes["label"] == "Anna"
    assert image.attributes["url"] == snap["url"]
    event = hass.states.get(EVENT)
    assert event.attributes["event_type"] == "captured"
    assert event.attributes["file"] == snap["file"]
    assert event.attributes["image"] == snap["image"]

    client = await hass_client()
    response = await client.get(image.attributes["entity_picture"])
    assert response.status == 200
    assert await response.read() == JPEG

    await hass.services.async_call(
        DOMAIN,
        "set_label",
        {"config_entry_id": entry.entry_id, "file": snap["file"], "label": "package"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(EVENT).attributes["event_type"] == "labeled"
    assert hass.states.get(IMAGE).attributes["label"] == "package"

    await hass.services.async_call(
        DOMAIN,
        "delete",
        {"config_entry_id": entry.entry_id, "file": snap["file"]},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(IMAGE).state == "unknown"


async def test_last_photo_survives_a_reload(hass, inbox) -> None:
    entry = await inbox()
    snap = await capture(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(IMAGE).attributes["file"] == snap["file"]


async def test_rename_updates_device_and_keeps_entities(hass, inbox) -> None:
    entry = await inbox()
    await capture(hass, entry)
    hass.config_entries.async_update_entry(entry, title="Back door")
    await hass.async_block_till_done()
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.name == "Back door"
    assert hass.states.get(IMAGE).state != "unknown"
    assert entry.runtime_data.folder == "back_door"


async def test_removal_leaves_nothing(hass, inbox, tmp_path) -> None:
    entry = await inbox()
    await capture(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(IMAGE) is None
    assert not er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert not dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert not (tmp_path / DOMAIN).exists()


async def test_ai_label(hass, inbox, ai) -> None:
    entry = await inbox(**AI_ON)
    snap = await capture(hass, entry)
    assert snap["ai_label"] is True
    assert snap["label"] is None  # the notification does not wait
    assert label_of(entry, snap["file"]) == "Package"  # spelled as configured
    assert ai.images == [JPEG]
    assert "person, Package" in ai.tasks[0].instructions
    assert hass.states.get(EVENT).attributes["event_type"] == "labeled"
    assert hass.states.get(EVENT).attributes["label"] == "Package"
    assert hass.states.get(IMAGE).attributes["label"] == "Package"


@pytest.mark.parametrize("answer", [{"label": "none"}, {"label": "a cat"}, {}, "x"])
async def test_ai_no_label(hass, inbox, ai, answer) -> None:
    ai.answer = answer
    entry = await inbox(**AI_ON)
    snap = await capture(hass, entry)
    assert label_of(entry, snap["file"]) is None
    assert hass.states.get(EVENT).attributes["event_type"] == "captured"


async def test_ai_off_by_default_and_overrides(hass, inbox, ai) -> None:
    entry = await inbox()
    assert (await capture(hass, entry))["ai_label"] is False
    # Asking for it without an AI service configured is harmless.
    assert (await capture(hass, entry, ai_label=True))["ai_label"] is False
    assert not ai.tasks

    hass.config_entries.async_update_entry(entry, options=AI_ON)
    await hass.async_block_till_done()
    assert (await capture(hass, entry, ai_label=False))["ai_label"] is False
    named = await capture(hass, entry, label="Anna")
    assert named["ai_label"] is False
    assert label_of(entry, named["file"]) == "Anna"
    assert not ai.tasks

    off = {"ai": {**AI_ON["ai"], "ai_label": False}}
    hass.config_entries.async_update_entry(entry, options=off)
    await hass.async_block_till_done()
    assert (await capture(hass, entry, ai_label=True))["ai_label"] is True
    assert len(ai.tasks) == 1


async def test_ai_never_replaces_a_label_or_a_deleted_photo(hass, inbox, ai) -> None:
    entry = await inbox(**AI_ON)
    store = entry.runtime_data.store

    async def _by_hand(name):
        store.set_label(name, "Anna")

    ai.hook = _by_hand
    snap = await capture(hass, entry)
    assert label_of(entry, snap["file"]) == "Anna"

    async def _deleted(name):
        store.delete(name)

    ai.hook = _deleted
    snap = await capture(hass, entry)
    assert store.find(snap["file"]) is None
    assert not list(store.root.glob(f".{snap['file'][:-4]}*"))


async def test_ai_failure_warns_once(hass, inbox, ai, caplog) -> None:
    ai.error = "quota exceeded"
    entry = await inbox(**AI_ON)
    first = await capture(hass, entry)
    await capture(hass, entry)
    warnings = [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING and "automatic label" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert entry.runtime_data.store.find(first["file"]) is not None
    ai.error = None
    snap = await capture(hass, entry)
    assert label_of(entry, snap["file"]) == "Package"
    assert entry.runtime_data.ai_failed is False


async def test_options_flow(hass, inbox) -> None:
    entry = await inbox()
    base = {
        "retention": {"days": 7, "hours": 0, "minutes": 0},
        "max_snapshots": 50,
        "clip": {"record_clip": False, "clip_duration": 10, "clip_lookback": 0},
    }
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["type"] is FlowResultType.FORM

    async def submit(**ai_options):
        return await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "ai": ai_options}
        )

    result = await submit(ai_label=True, ai_labels=["person"])
    assert result["errors"] == {"base": "ai_entity_required"}
    result = await submit(ai_label=True, ai_entity=AI, ai_labels=[" "])
    assert result["errors"] == {"base": "ai_labels_required"}
    result = await submit(ai_label=True, ai_entity=AI, ai_labels=[" dog ", "Dog", "cat"])
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["ai"] == {
        "ai_label": True,
        "ai_entity": AI,
        "ai_labels": ["dog", "cat"],
    }
    # Opening the form again must work with the stored options.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["type"] is FlowResultType.FORM


async def test_options_from_an_older_version(hass, inbox) -> None:
    """Options saved by 0.5 have no AI section."""
    entry = await inbox(
        retention={"days": 3, "hours": 0, "minutes": 0},
        max_snapshots=20,
        clip={"record_clip": False, "clip_duration": 10, "clip_lookback": 0},
    )
    assert entry.state is ConfigEntryState.LOADED
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            "retention": {"days": 3, "hours": 0, "minutes": 0},
            "max_snapshots": 20,
            "clip": {"record_clip": False, "clip_duration": 10, "clip_lookback": 0},
            "ai": {"ai_label": False},
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["max_snapshots"] == 20


async def test_diagnostics_hold_nothing_personal(hass, inbox) -> None:
    from custom_components.snapshot_inbox.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    entry = await inbox(**AI_ON)
    snap = await capture(hass, entry, label="Anna")
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["snapshots"] == {
        "recent": 1,
        "saved": 0,
        "with_clip": 0,
        "labeled": 1,
        "recording_now": 0,
    }
    text = str(result)
    for private in ("Anna", snap["file"], CAMERA, "Front door", "front_door", AI):
        assert private not in text
