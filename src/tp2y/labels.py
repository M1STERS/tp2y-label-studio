"""Label composition helpers for TP2-Y classic prints."""

from __future__ import annotations

from tp2y.text import render_text_rows

LabelShape = str


def _blank(width: int, height: int) -> list[list[bool]]:
    return [[False] * width for _ in range(height)]


def _paste_center(canvas: list[list[bool]], content: list[list[bool]], *, x: int, y: int) -> None:
    height = len(canvas)
    width = len(canvas[0]) if canvas else 0
    for cy, row in enumerate(content):
        target_y = y + cy
        if not 0 <= target_y < height:
            continue
        for cx, value in enumerate(row):
            target_x = x + cx
            if value and 0 <= target_x < width:
                canvas[target_y][target_x] = True


def _inside_rounded_rect(x: int, y: int, width: int, height: int, radius: int) -> bool:
    if radius <= 0:
        return 0 <= x < width and 0 <= y < height

    radius = min(radius, width // 2, height // 2)
    if radius <= x < width - radius:
        return 0 <= y < height
    if radius <= y < height - radius:
        return 0 <= x < width

    cx = radius - 1 if x < radius else width - radius
    cy = radius - 1 if y < radius else height - radius
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius**2


def _draw_rect_border(rows: list[list[bool]], thickness: int) -> None:
    height = len(rows)
    width = len(rows[0]) if rows else 0
    for y in range(height):
        for x in range(width):
            if x < thickness or x >= width - thickness or y < thickness or y >= height - thickness:
                rows[y][x] = True


def _draw_rounded_border(rows: list[list[bool]], thickness: int, radius: int) -> None:
    height = len(rows)
    width = len(rows[0]) if rows else 0
    inner_width = max(0, width - thickness * 2)
    inner_height = max(0, height - thickness * 2)
    inner_radius = max(0, radius - thickness)

    for y in range(height):
        for x in range(width):
            outer = _inside_rounded_rect(x, y, width, height, radius)
            inner = (
                thickness <= x < width - thickness
                and thickness <= y < height - thickness
                and _inside_rounded_rect(
                    x - thickness,
                    y - thickness,
                    inner_width,
                    inner_height,
                    inner_radius,
                )
            )
            if outer and not inner:
                rows[y][x] = True


def _draw_ellipse_border(rows: list[list[bool]], thickness: int) -> None:
    height = len(rows)
    width = len(rows[0]) if rows else 0
    if width <= 1 or height <= 1:
        return

    cx = (width - 1) / 2
    cy = (height - 1) / 2
    rx = max(1.0, (width - 1) / 2)
    ry = max(1.0, (height - 1) / 2)
    inner_rx = max(0.1, rx - thickness)
    inner_ry = max(0.1, ry - thickness)

    for y in range(height):
        for x in range(width):
            outer = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            inner = ((x - cx) / inner_rx) ** 2 + ((y - cy) / inner_ry) ** 2
            if outer <= 1.02 and inner >= 1.0:
                rows[y][x] = True


def render_label_rows(
    text: str,
    *,
    width: int,
    height: int | None = None,
    shape: LabelShape = "rect",
    scale: int = 4,
    padding: int = 18,
    border_thickness: int = 3,
    corner_radius: int = 24,
    line_spacing: int = 8,
    align: str = "center",
) -> list[list[bool]]:
    """Render text inside a label border.

    Shape values:
    - `rect`: square/rectangular border
    - `rounded`: rounded rectangle border
    - `ellipse`: circle/ellipse border
    """

    if width <= 0:
        raise ValueError("width must be positive")
    if padding < 0 or border_thickness < 0:
        raise ValueError("padding and border_thickness must be non-negative")
    if shape not in {"rect", "rounded", "ellipse"}:
        raise ValueError("shape must be rect, rounded or ellipse")

    inner_width = max(1, width - (padding + border_thickness) * 2)
    content = render_text_rows(
        text,
        width=inner_width,
        scale=scale,
        margin=0,
        line_spacing=line_spacing,
        align=align,
    )
    content_height = len(content)
    effective_height = height or (content_height + (padding + border_thickness) * 2)
    effective_height = max(effective_height, content_height + (padding + border_thickness) * 2)

    rows = _blank(width, effective_height)
    if shape == "rect":
        _draw_rect_border(rows, border_thickness)
    elif shape == "rounded":
        _draw_rounded_border(rows, border_thickness, corner_radius)
    elif shape == "ellipse":
        _draw_ellipse_border(rows, border_thickness)

    x = padding + border_thickness
    y = max(padding + border_thickness, (effective_height - content_height) // 2)
    _paste_center(rows, content, x=x, y=y)
    return rows
