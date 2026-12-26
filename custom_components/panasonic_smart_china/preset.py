"""Register a climate entity action using HA's native permission checks."""
from homeassistant.helpers import config_validation as cv, entity_platform, service
import voluptuous as vol

from .const import DOMAIN
from .protocols.ac import AC_SPLIT_FAN_TO_WIRE, AC_SPLIT_HVAC_TO_WIRE

SCHEMA = {
    vol.Optional("hvac_mode"): vol.In(["off", *AC_SPLIT_HVAC_TO_WIRE]),
    vol.Optional("fan_mode"): vol.In(list(AC_SPLIT_FAN_TO_WIRE)),
    vol.Optional("temperature"): vol.All(vol.Coerce(float), vol.Range(min=16, max=30)),
    vol.Optional("vertical"): cv.string,
    vol.Optional("horizontal"): cv.string,
    vol.Optional("elec_heat"): cv.boolean,
}


def register(hass) -> None:
    """Newer HA registers integration actions in async_setup."""
    register_service = getattr(service, "async_register_platform_entity_service", None)
    if register_service is not None:
        register_service(hass, DOMAIN, "apply_preset", entity_domain="climate",
                         schema=SCHEMA, func="async_apply_preset")


def register_legacy() -> None:
    """On older cores the service is scoped to the active entity platform."""
    if not hasattr(service, "async_register_platform_entity_service"):
        platform = entity_platform.current_platform.get()
        if platform is not None:
            platform.async_register_entity_service("apply_preset", SCHEMA, "async_apply_preset")
