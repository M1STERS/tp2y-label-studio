"""Tiny dependency-free text rendering for TP2-Y test prints."""

from __future__ import annotations

import unicodedata


FONT_5X7: dict[str, tuple[str, ...]] = {
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "00000", "01100", "00100"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "/": ("00001", "00010", "00100", "01000", "10000", "00000", "00000"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "10000", "11110", "00001", "00001", "11110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
}


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return ascii_text.upper()


def wrap_text(text: str, max_chars: int) -> list[str]:
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")

    lines: list[str] = []
    for source_line in normalize_text(text).splitlines() or [""]:
        words = source_line.split(" ")
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if len(candidate) <= max_chars:
                current = candidate
                continue
            if current:
                lines.append(current)
            while len(word) > max_chars:
                lines.append(word[:max_chars])
                word = word[max_chars:]
            current = word
        lines.append(current)
    return lines


def render_text_rows(
    text: str,
    *,
    width: int,
    scale: int = 4,
    margin: int = 16,
    line_spacing: int = 8,
    align: str = "center",
) -> list[list[bool]]:
    """Render text to boolean rows. True means black."""

    if width <= 0 or scale <= 0 or margin < 0:
        raise ValueError("width and scale must be positive; margin must be non-negative")
    if align not in {"left", "center", "right"}:
        raise ValueError("align must be left, center or right")

    char_width = 5 * scale
    char_gap = scale
    max_chars = max(1, (width - margin * 2 + char_gap) // (char_width + char_gap))
    lines = wrap_text(text, max_chars)

    rows: list[list[bool]] = []
    rows.extend([[False] * width for _ in range(margin)])

    for line_number, line in enumerate(lines):
        rendered_width = max(0, len(line) * char_width + max(0, len(line) - 1) * char_gap)
        if align == "left":
            x_offset = margin
        elif align == "right":
            x_offset = max(0, width - margin - rendered_width)
        else:
            x_offset = max(0, (width - rendered_width) // 2)

        line_rows = [[False] * width for _ in range(7 * scale)]
        cursor = x_offset
        for char in line:
            glyph = FONT_5X7.get(char, FONT_5X7["?"])
            for glyph_y, pattern in enumerate(glyph):
                for glyph_x, value in enumerate(pattern):
                    if value != "1":
                        continue
                    for sy in range(scale):
                        y = glyph_y * scale + sy
                        for sx in range(scale):
                            x = cursor + glyph_x * scale + sx
                            if 0 <= x < width:
                                line_rows[y][x] = True
            cursor += char_width + char_gap
        rows.extend(line_rows)
        if line_number != len(lines) - 1:
            rows.extend([[False] * width for _ in range(line_spacing)])

    rows.extend([[False] * width for _ in range(margin)])
    return rows
