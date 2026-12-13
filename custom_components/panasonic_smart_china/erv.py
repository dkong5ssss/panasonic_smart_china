"""Compatibility shim preserving historical ``erv`` module exports.

New code should import ``PanasonicDeviceCoordinator`` from ``.coordinator``.
Existing tests and imports referencing ``erv.PanasonicERVCoordinator`` or
patching ``erv.async_get_clientsession`` / ``erv.asyncio`` remain fully
supported.
"""
from __future__ import annotations

import asyncio  # noqa: F401
from homeassistant.helpers.aiohttp_client import async_get_clientsession  # noqa: F401

from .coordinator import (  # noqa: F401
    COMMAND_REFRESH_DELAY,
    POLLING_INTERVAL,
    URL_GET_DEV,
    PanasonicDeviceCoordinator,
)
from .tls import psmartcloud_fingerprint  # noqa: F401

PanasonicERVCoordinator = PanasonicDeviceCoordinator
