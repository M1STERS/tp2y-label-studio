"""Bluetooth Classic print stream generation for TP2-Y."""

from __future__ import annotations

from tp2y.protocol import PacketBuilder
from tp2y.raster import pack_rows

CLASSIC_WIDTH_DOTS = 384
CLASSIC_CHUNK_BYTES = 288
CLASSIC_START_0A = 0x19
CLASSIC_START_09 = 0x09
CLASSIC_FEED = 0x0075


def classic_stream_from_rows(
    rows: list[list[bool]],
    *,
    width: int = CLASSIC_WIDTH_DOTS,
    chunk_bytes: int = CLASSIC_CHUNK_BYTES,
    start_0a: int = CLASSIC_START_0A,
    start_09: int = CLASSIC_START_09,
    feed: int = CLASSIC_FEED,
    sequence: int = 0,
) -> bytes:
    """Build the classic/RFCOMM stream captured from XLife Pro.

    The confirmed stream is:

    - command 0x0A, one-byte payload 0x19
    - command 0x09, one-byte payload 0x09
    - command 0x00, packed raster chunks up to 288 bytes
    - command 0x02, two-byte little-endian feed/end payload
    """

    raster = pack_rows(rows, width)
    return classic_stream_from_raster(
        raster,
        width=width,
        chunk_bytes=chunk_bytes,
        start_0a=start_0a,
        start_09=start_09,
        feed=feed,
        sequence=sequence,
    )


def classic_stream_from_raster(
    raster: bytes,
    *,
    width: int = CLASSIC_WIDTH_DOTS,
    chunk_bytes: int = CLASSIC_CHUNK_BYTES,
    start_0a: int = CLASSIC_START_0A,
    start_09: int = CLASSIC_START_09,
    feed: int = CLASSIC_FEED,
    sequence: int = 0,
) -> bytes:
    """Build a classic/RFCOMM stream from already-packed MSB-first raster bytes."""

    if width <= 0:
        raise ValueError("width must be positive")
    if not raster:
        raise ValueError("raster cannot be empty")
    if chunk_bytes <= 0:
        raise ValueError("chunk_bytes must be positive")
    row_bytes = (width + 7) // 8
    if len(raster) % row_bytes != 0:
        raise ValueError("raster length must be an exact number of rows")
    if not 0 <= start_0a <= 0xFF or not 0 <= start_09 <= 0xFF:
        raise ValueError("start payload values must fit in one byte")
    if not 0 <= feed <= 0xFFFF:
        raise ValueError("feed must fit in two bytes")

    builder = PacketBuilder(sequence=sequence)

    packets = [
        builder.build(0x0A, bytes((start_0a,))),
        builder.build(0x09, bytes((start_09,))),
    ]
    packets.extend(
        builder.build(0x00, raster[offset : offset + chunk_bytes])
        for offset in range(0, len(raster), chunk_bytes)
    )
    packets.append(builder.build(0x02, feed.to_bytes(2, "little")))
    return b"".join(packets)
