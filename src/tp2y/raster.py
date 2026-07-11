"""Small raster helpers for the first TP2-Y print test."""

from __future__ import annotations

DEFAULT_WIDTH_DOTS = 576
DEFAULT_SLICE_HEIGHT = 4


def pack_rows(rows: list[list[bool]], width: int) -> bytes:
    """Pack black/white rows into MSB-first bytes. True means black."""
    output = bytearray()

    for row in rows:
        if len(row) != width:
            raise ValueError("all rows must match the configured width")

        current = 0
        bit = 7
        for is_black in row:
            if is_black:
                current |= 1 << bit
            bit -= 1
            if bit < 0:
                output.append(current)
                current = 0
                bit = 7

        if bit != 7:
            output.append(current)

    return bytes(output)


def test_pattern_slices(
    *,
    width: int = DEFAULT_WIDTH_DOTS,
    height: int = 96,
    slice_height: int = DEFAULT_SLICE_HEIGHT,
    pattern: str = "test",
) -> list[bytes]:
    """Create a conservative visible test pattern without image dependencies."""
    if width <= 0 or height <= 0 or slice_height <= 0:
        raise ValueError("width, height and slice_height must be positive")

    rows: list[list[bool]] = []
    for y in range(height):
        row: list[bool] = []
        for x in range(width):
            if pattern == "black":
                is_black = True
            elif pattern == "white":
                is_black = False
            elif pattern == "horizontal":
                is_black = y % 8 < 4
            elif pattern == "vertical":
                is_black = x % 16 < 8
            elif pattern == "checker":
                is_black = ((x // 8) + (y // 4)) % 2 == 0
            elif pattern == "test":
                border = y < 4 or y >= height - 4 or x < 4 or x >= width - 4
                center_line = abs(y - height // 2) < 2
                vertical_ticks = x % 48 < 3 and 12 <= y < height - 12
                diagonal = (x + y * 3) % 96 < 3 and 20 <= y < height - 20
                is_black = border or center_line or vertical_ticks or diagonal
            else:
                raise ValueError(f"unknown pattern: {pattern}")
            row.append(is_black)
        rows.append(row)

    slices: list[bytes] = []
    for top in range(0, height, slice_height):
        block = rows[top : top + slice_height]
        slices.append(pack_rows(block, width))

    return slices
