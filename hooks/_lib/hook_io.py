#!/usr/bin/env python3
"""Shared bounded stdin reader for Claude hooks.

Centralizes the 16 MiB input cap so oversized payloads fail predictably
without echoing raw input or buffering unbounded memory.
"""
from __future__ import annotations

import sys

MAX_HOOK_STDIN_BYTES = 16 * 1024 * 1024


class HookInputTooLargeError(Exception):
    """Raised when hook stdin exceeds MAX_HOOK_STDIN_BYTES."""


def read_hook_stdin(max_bytes: int = MAX_HOOK_STDIN_BYTES) -> str:
    """Read stdin up to max_bytes (UTF-8 decoded); raise HookInputTooLargeError if exceeded."""
    stream = getattr(sys.stdin, "buffer", None)
    if stream is not None:
        raw = stream.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise HookInputTooLargeError("hook stdin exceeded byte limit")
        return raw.decode("utf-8", errors="replace")

    chunks: list[str] = []
    total_bytes = 0
    while True:
        chunk = sys.stdin.read(65536)
        if not chunk:
            break
        total_bytes += len(chunk.encode("utf-8"))
        if total_bytes > max_bytes:
            raise HookInputTooLargeError("hook stdin exceeded byte limit")
        chunks.append(chunk)
    return "".join(chunks)
