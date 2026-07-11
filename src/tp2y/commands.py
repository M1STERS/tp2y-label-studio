"""High-level TP2-Y protocol commands."""

from __future__ import annotations

from collections.abc import Iterable

from .protocol import PacketBuilder, u8, u16

CMD_STATUS = 0x00
CMD_IMAGE = 0x03
CMD_END_TASK = 0x0E
CMD_PRINT_DENSITY = 0x41
CMD_PRINT_SPEED = 0x42
CMD_PRINT_REGION = 0x43
CMD_BLE_TOKEN = 0x80


def app_region_for_width(width: int) -> tuple[int, int, int]:
    """Return region_start, region_width and image_offset like cusV2PkgBtPrint.

    The native code uses a 2592-unit print area. For a 576-dot image this yields
    region_start=1008, region_width=576, image_offset=0.
    """
    base_width = 0xA20
    delta = base_width - width if width < 0xA21 else 0xA2F - width
    region_start = (delta >> 4) << 3
    region_width = base_width - (region_start * 2)
    image_offset = ((base_width - width) // 2) - region_start
    return region_start, region_width, image_offset


class TP2YCommands:
    def __init__(self, *, tail: bytes = b"\x00\x00\x00\x00") -> None:
        self.builder = PacketBuilder(tail=tail)

    def reset_sequence(self) -> None:
        self.builder.reset()

    def ble_token(self) -> bytes:
        return self.builder.build(CMD_BLE_TOKEN, b"\x01")

    def set_density(self, level: int) -> bytes:
        if not 0 <= level <= 15:
            raise ValueError("density must be between 0 and 15")
        return self.builder.build(CMD_PRINT_DENSITY, u8(level))

    def set_speed(self, level: int) -> bytes:
        if not 0 <= level <= 15:
            raise ValueError("speed must be between 0 and 15")
        return self.builder.build(CMD_PRINT_SPEED, u8(level))

    def set_region(self, start: int, width: int) -> bytes:
        if start < 0 or width <= 0:
            raise ValueError("region start must be >= 0 and width must be > 0")
        return self.builder.build(CMD_PRINT_REGION, u16(start) + u16(width))

    def image_slice(self, packed_rows: bytes, *, mode: str = "plain", width: int = 576, height: int = 4) -> bytes:
        if not packed_rows:
            raise ValueError("image slice cannot be empty")
        if mode in ("plain", "normal-only"):
            payload = packed_rows
        elif mode == "height-prefixed":
            payload = u16(height) + packed_rows
        elif mode == "size-prefixed":
            payload = u16(width) + u16(height) + packed_rows
        else:
            raise ValueError(f"unknown image mode: {mode}")
        return self.builder.build(CMD_IMAGE, payload)

    def status(self, feed: int = 0) -> bytes:
        if feed < 0:
            raise ValueError("feed must be >= 0")
        return self.builder.build(CMD_STATUS, u8(0) + u16(feed))

    def end_task(self) -> bytes:
        return self.builder.build(CMD_END_TASK, b"\x01")

    def print_job(
        self,
        slices: Iterable[bytes],
        *,
        region_start: int,
        region_width: int,
        density: int,
        speed: int,
        feed: int,
        token_first: bool,
        image_mode: str = "plain",
        slice_height: int = 4,
    ) -> list[bytes]:
        packets: list[bytes] = []
        if token_first:
            packets.append(self.ble_token())
        packets.extend(
            (
                self.set_region(region_start, region_width),
                self.set_speed(speed),
                self.set_density(density),
            )
        )
        packets.extend(
            self.image_slice(
                image_slice,
                mode=image_mode,
                width=region_width,
                height=slice_height,
            )
            for image_slice in slices
        )
        packets.extend((self.status(feed), self.end_task()))
        return packets
