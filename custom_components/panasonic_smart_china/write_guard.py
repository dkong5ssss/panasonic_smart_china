"""Serialize a physical device's read/modify/write transactions, including retries."""
from __future__ import annotations

import asyncio
from functools import wraps


def serialized(method):
    """An auth retry or second boost step in the *same* task owns the lock."""
    @wraps(method)
    async def guarded(self, *args, **kwargs):
        task = asyncio.current_task()
        if task is not None and getattr(self, "_write_owner", None) is task:
            return await method(self, *args, **kwargs)
        if not hasattr(self, "_write_lock"):
            self._write_lock = asyncio.Lock()
        async with self._write_lock:
            self._write_owner = task
            try:
                return await method(self, *args, **kwargs)
            finally:
                self._write_owner = None

    return guarded
