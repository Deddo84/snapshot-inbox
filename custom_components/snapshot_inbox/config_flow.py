"""Config flow for Snapshot Inbox."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_CAMERA,
    CONF_MAX_SNAPSHOTS,
    CONF_RETENTION_DAYS,
    DEFAULT_MAX_SNAPSHOTS,
    DEFAULT_RETENTION_DAYS,
    DOMAIN,
)


def _options_schema(retention_days: int, max_snapshots: int) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_RETENTION_DAYS, default=retention_days): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=365,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="d",
                )
            ),
            vol.Required(CONF_MAX_SNAPSHOTS, default=max_snapshots): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=1000, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
        }
    )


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
                options={
                    CONF_RETENTION_DAYS: DEFAULT_RETENTION_DAYS,
                    CONF_MAX_SNAPSHOTS: DEFAULT_MAX_SNAPSHOTS,
                },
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
    """Cleanup rules."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the cleanup rules."""
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_RETENTION_DAYS: int(user_input[CONF_RETENTION_DAYS]),
                    CONF_MAX_SNAPSHOTS: int(user_input[CONF_MAX_SNAPSHOTS]),
                }
            )
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(
                options.get(CONF_RETENTION_DAYS, DEFAULT_RETENTION_DAYS),
                options.get(CONF_MAX_SNAPSHOTS, DEFAULT_MAX_SNAPSHOTS),
            ),
        )
