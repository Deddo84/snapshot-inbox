"""Fixtures for the tests that run inside a real Home Assistant."""

from __future__ import annotations

from pathlib import Path
import sys
import types
from unittest.mock import patch

import pytest

from homeassistant.components.ai_task import (
    AITaskEntity,
    AITaskEntityFeature,
    GenDataTaskResult,
)
from homeassistant.components.ai_task.const import DATA_COMPONENT
from homeassistant.components.camera import Image
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

ROOT = Path(__file__).resolve().parents[2]
# The test helpers ship their own custom_components package: use ours.
_package = types.ModuleType("custom_components")
_package.__path__ = [str(ROOT / "custom_components")]
sys.modules["custom_components"] = _package

DOMAIN = "snapshot_inbox"
CAMERA = "camera.front_door"
AI = "ai_task.fake"
JPEG = b"\xff\xd8\xff\xe0fake-jpeg"


class FakeAI(AITaskEntity):
    """An AI service that answers what the test tells it to."""

    _attr_name = "fake"
    entity_id = AI
    _attr_supported_features = (
        AITaskEntityFeature.GENERATE_DATA | AITaskEntityFeature.SUPPORT_ATTACHMENTS
    )

    def __init__(self) -> None:
        self.answer = {"label": "package"}
        self.error: str | None = None
        self.tasks: list = []
        self.images: list[bytes] = []
        self.hook = None

    async def _async_generate_data(self, task, chat_log):
        self.tasks.append(task)
        self.images.append(task.attachments[0].path.read_bytes())
        if self.hook:
            await self.hook(task.attachments[0].path.name)
        if self.error:
            raise HomeAssistantError(self.error)
        return GenDataTaskResult(chat_log.conversation_id, self.answer)


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


@pytest.fixture
async def ai(hass, tmp_path):
    """Set up the AI Task integration with a fake entity."""
    hass.config.media_dirs = {"local": str(tmp_path)}  # before media_source
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "ai_task", {})
    entity = FakeAI()
    await hass.data[DATA_COMPONENT].async_add_entities([entity])
    await hass.async_block_till_done()
    return entity


@pytest.fixture
async def inbox(hass, ai):
    """Return a function that sets up a camera with the given AI options."""
    for component in ("http", "frontend", "media_source", "camera"):
        assert await async_setup_component(hass, component, {})
    hass.states.async_set(CAMERA, "idle", {"friendly_name": "Front door"})

    async def _make(**options) -> MockConfigEntry:
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Front door",
            data={"camera": CAMERA},
            options=options,
            unique_id=CAMERA,
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        return entry

    with patch(
        "custom_components.snapshot_inbox.services.async_get_image",
        return_value=Image("image/jpeg", JPEG),
    ):
        yield _make
