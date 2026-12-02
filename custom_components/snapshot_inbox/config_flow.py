"""Config flow for Snapshot Inbox."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .const import (
    CONF_CAMERA,
    CONF_CLIP_DURATION,
    CONF_CLIP_LOOKBACK,
    CONF_CLIP_SECTION,
    CONF_MAX_SNAPSHOTS,
    CONF_RECORD_CLIP,
    CONF_RETENTION,
    DEFAULT_CLIP_DURATION,
    DEFAULT_CLIP_LOOKBACK,
    DEFAULT_MAX_SNAPSHOTS,
    DEFAULT_RECORD_CLIP,
    DEFAULT_RETENTION,
    DOMAIN,
    MAX_CLIP_DURATION,
    MAX_CLIP_LOOKBACK,
    MIN_CLIP_DURATION,
)
from .data import get_options


def _timedelta_to_duration(delta: timedelta) -> dict[str, int]:
    minutes = int(delta.total_seconds() // 60)
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    return {"days": days, "hours": hours, "minutes": minutes}


def _number(min_value: int, max_value: int, unit: str | None = None) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(
        min=min_value, max=max_value, step=1, mode=selector.NumberSelectorMode.BOX
    )
    if unit is not None:  # the selector rejects an empty unit
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _options_schema(entry: ConfigEntry | None) -> vol.Schema:
    if entry is not None:
        opts = get_options(entry)
        retention = _timedelta_to_duration(opts.retention)
        max_snapshots = opts.max_snapshots
        record_clip = opts.record_clip
        clip_duration = opts.clip_duration
        clip_lookback = opts.clip_lookback
    else:
        retention = DEFAULT_RETENTION
        max_snapshots = DEFAULT_MAX_SNAPSHOTS
        record_clip = DEFAULT_RECORD_CLIP
        clip_duration = DEFAULT_CLIP_DURATION
        clip_lookback = DEFAULT_CLIP_LOOKBACK

    return vol.Schema(
        {
            vol.Required(CONF_RETENTION, default=retention): selector.DurationSelector(
                selector.DurationSelectorConfig(enable_day=True, enable_second=False)
            ),
            vol.Required(CONF_MAX_SNAPSHOTS, default=max_snapshots): _number(1, 1000),
            vol.Required(CONF_CLIP_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_RECORD_CLIP, default=record_clip
                        ): selector.BooleanSelector(),
                        vol.Required(
                            CONF_CLIP_DURATION, default=clip_duration
                        ): _number(MIN_CLIP_DURATION, MAX_CLIP_DURATION, "s"),
                        vol.Required(
                            CONF_CLIP_LOOKBACK, default=clip_lookback
                        ): _number(0, MAX_CLIP_LOOKBACK, "s"),
                    }
                ),
                {"collapsed": not record_clip},
            ),
        }
    )


def _clean_options(user_input: dict[str, Any]) -> dict[str, Any]:
    clip = user_input.get(CONF_CLIP_SECTION) or {}
    return {
        CONF_RETENTION: user_input[CONF_RETENTION],
        CONF_MAX_SNAPSHOTS: int(user_input[CONF_MAX_SNAPSHOTS]),
        CONF_CLIP_SECTION: {
            CONF_RECORD_CLIP: bool(clip.get(CONF_RECORD_CLIP, DEFAULT_RECORD_CLIP)),
            CONF_CLIP_DURATION: int(clip.get(CONF_CLIP_DURATION, DEFAULT_CLIP_DURATION)),
            CONF_CLIP_LOOKBACK: int(clip.get(CONF_CLIP_LOOKBACK, DEFAULT_CLIP_LOOKBACK)),
        },
    }


class SnapshotInboxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a camera to Snapshot Inbox."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the camera."""
        if user_input is not None:
            camera = user_input[CONF_CAMERA]
            await self.async_set_unique_id(camera)
            self._abort_if_unique_id_configured()
            state = self.hass.states.get(camera)
            title = state.name if state else camera
            return self.async_create_entry(
                title=title,
                data={CONF_CAMERA: camera},
                options=_clean_options(
                    {
                        CONF_RETENTION: DEFAULT_RETENTION,
                        CONF_MAX_SNAPSHOTS: DEFAULT_MAX_SNAPSHOTS,
                    }
                ),
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CAMERA): selector.EntitySelector(
                        selector.EntitySelectorConfig(domain="camera")
                    )
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return SnapshotInboxOptionsFlow()


class SnapshotInboxOptionsFlow(OptionsFlow):
    """Cleanup rules and video clips."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the options."""
        if user_input is not None:
            return self.async_create_entry(data=_clean_options(user_input))
        return self.async_show_form(
            step_id="init", data_schema=_options_schema(self.config_entry)
        )
