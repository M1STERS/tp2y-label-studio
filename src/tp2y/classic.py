"""Bluetooth Classic/RFCOMM helpers for TP2-Y captures."""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from pathlib import Path


DEFAULT_RFCOMM_CHANNEL = 1


@dataclass(frozen=True)
class ReplayStats:
    bytes_sent: int
    chunks_sent: int


def replay_capture(
    path: Path,
    *,
    address: str,
    channel: int = DEFAULT_RFCOMM_CHANNEL,
    chunk_size: int = 1024,
    chunk_delay: float = 0.0,
    timeout: float = 15.0,
    debug: bool = False,
) -> ReplayStats:
    """Send a captured app print stream to an RFCOMM socket."""

    return send_bytes(
        path.read_bytes(),
        address=address,
        channel=channel,
        chunk_size=chunk_size,
        chunk_delay=chunk_delay,
        timeout=timeout,
        debug=debug,
    )


def send_bytes(
    data: bytes,
    *,
    address: str,
    channel: int = DEFAULT_RFCOMM_CHANNEL,
    chunk_size: int = 1024,
    chunk_delay: float = 0.0,
    timeout: float = 15.0,
    debug: bool = False,
) -> ReplayStats:
    """Send bytes to an RFCOMM socket."""

    family = getattr(socket, "AF_BLUETOOTH", None)
    protocol = getattr(socket, "BTPROTO_RFCOMM", None)
    if family is None or protocol is None:
        raise RuntimeError("This Python build does not expose Bluetooth RFCOMM sockets.")

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    chunks = 0
    sent = 0
    with socket.socket(family, socket.SOCK_STREAM, protocol) as sock:
        sock.settimeout(timeout)
        if debug:
            print(f"[rfcomm] connecting to {address} channel={channel}")
        sock.connect((address, channel))
        if debug:
            print(f"[rfcomm] connected; sending {len(data)} bytes")

        for offset in range(0, len(data), chunk_size):
            chunk = data[offset : offset + chunk_size]
            sock.sendall(chunk)
            sent += len(chunk)
            chunks += 1
            if debug:
                print(f"[rfcomm] sent offset={offset} len={len(chunk)}")
            if chunk_delay:
                time.sleep(chunk_delay)

        if debug:
            print("[rfcomm] done")

    return ReplayStats(bytes_sent=sent, chunks_sent=chunks)
