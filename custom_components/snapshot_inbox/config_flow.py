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
    CONF_AI_ENTITY,
    CONF_AI_LABEL,
    CONF_AI_LABELS,
    CONF_AI_SECTION,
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
from .data import clean_ai_labels, default_ai_labels, get_options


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


def _options_schema(entry: ConfigEntry | None, language: str) -> vol.Schema:
    ai_label, ai_entity, ai_labels = False, None, []
    if entry is not None:
        opts = get_options(entry)
        retention = _timedelta_to_duration(opts.retention)
        max_snapshots = opts.max_snapshots
        record_clip = opts.record_clip
        clip_duration = opts.clip_duration
        clip_lookback = opts.clip_lookback
        ai_label = opts.ai_label
        ai_entity = opts.ai_entity
        ai_labels = opts.ai_labels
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
            vol.Required(CONF_AI_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_AI_LABEL, default=ai_label
                        ): selector.BooleanSelector(),
                        vol.Optional(
                            CONF_AI_ENTITY,
                            description={"suggested_value": ai_entity},
                        ): selector.EntitySelector(
                            selector.EntitySelectorConfig(
                                filter=selector.EntityFilterSelectorConfig(
                                    domain="ai_task",
                                    supported_features=[
                                        "ai_task.AITaskEntityFeature.SUPPORT_ATTACHMENTS"
                                    ],
                                )
                            )
                        ),
                        vol.Optional(
                            CONF_AI_LABELS,
                            default=ai_labels or default_ai_labels(language),
                        ): selector.TextSelector(
                            selector.TextSelectorConfig(multiple=True)
                        ),
                    }
                ),
                {"collapsed": not ai_label},
            ),
        }
    )


def _clean_options(user_input: dict[str, Any]) -> dict[str, Any]:
    clip = user_input.get(CONF_CLIP_SECTION) or {}
    ai = user_input.get(CONF_AI_SECTION) or {}
    return {
        CONF_RETENTION: user_input[CONF_RETENTION],
        CONF_MAX_SNAPSHOTS: int(user_input[CONF_MAX_SNAPSHOTS]),
        CONF_CLIP_SECTION: {
            CONF_RECORD_CLIP: bool(clip.get(CONF_RECORD_CLIP, DEFAULT_RECORD_CLIP)),
            CONF_CLIP_DURATION: int(clip.get(CONF_CLIP_DURATION, DEFAULT_CLIP_DURATION)),
            CONF_CLIP_LOOKBACK: int(clip.get(CONF_CLIP_LOOKBACK, DEFAULT_CLIP_LOOKBACK)),
        },
        CONF_AI_SECTION: {
            CONF_AI_LABEL: bool(ai.get(CONF_AI_LABEL, False)),
            CONF_AI_ENTITY: ai.get(CONF_AI_ENTITY) or None,
            CONF_AI_LABELS: clean_ai_labels(ai.get(CONF_AI_LABELS)),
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
    """Cleanup rules, video clips and automatic labels."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the options."""
        errors: dict[str, str] = {}
        schema = _options_schema(self.config_entry, self.hass.config.language)
        if user_input is not None:
            options = _clean_options(user_input)
            ai = options[CONF_AI_SECTION]
            if ai[CONF_AI_LABEL] and not ai[CONF_AI_ENTITY]:
                errors["base"] = "ai_entity_required"
            elif ai[CONF_AI_LABEL] and not ai[CONF_AI_LABELS]:
                errors["base"] = "ai_labels_required"
            else:
                return self.async_create_entry(data=options)
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(
            step_id="init", data_schema=schema, errors=errors
        )
