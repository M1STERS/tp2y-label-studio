"""Diagnostic helpers for unknown TP2-Y command variants."""

from __future__ import annotations

from collections.abc import Iterable

from .protocol import PacketBuilder


def parse_hex_bytes(value: str) -> bytes:
    compact = value.replace(" ", "").replace(":", "").replace("-", "")
    if len(compact) % 2:
        raise ValueError("hex string must contain an even number of digits")
    return bytes.fromhex(compact)


def command_sweep_packets(
    commands: Iterable[int],
    *,
    payload: bytes,
    builder: PacketBuilder | None = None,
) -> list[tuple[int, bytes]]:
    packet_builder = builder or PacketBuilder()
    return [(command, packet_builder.build(command, payload)) for command in commands]
