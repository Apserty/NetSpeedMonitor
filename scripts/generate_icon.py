"""Generate crisp, multi-resolution NetSpeed Monitor application icons."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def create_icon_image(size: int = 256) -> Image.Image:
    """Draw a modern rounded-square network speed icon with download/upload arrows."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = max(2, size // 16)
    radius = size // 4
    # Deep slate/navy gradient-like background
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(18, 24, 38, 255),
        outline=(56, 189, 248, 255),
        width=max(2, size // 32),
    )

    # Inner subtle ring
    inner_pad = pad + max(3, size // 24)
    draw.rounded_rectangle(
        [inner_pad, inner_pad, size - inner_pad, size - inner_pad],
        radius=max(4, radius - 6),
        outline=(30, 41, 59, 255),
        width=max(1, size // 64),
    )

    # Download arrow (left-center, bright green #22C55E)
    cx_down = int(size * 0.36)
    top_y = int(size * 0.24)
    bot_y = int(size * 0.76)
    shaft_w = max(2, int(size * 0.085))
    head_w = max(4, int(size * 0.16))
    head_h = max(4, int(size * 0.18))

    # Down shaft
    draw.rounded_rectangle(
        [cx_down - shaft_w // 2, top_y, cx_down + shaft_w // 2, bot_y - head_h + 2],
        radius=max(1, shaft_w // 3),
        fill=(34, 197, 94, 255),
    )
    # Down head
    draw.polygon(
        [
            (cx_down - head_w, bot_y - head_h),
            (cx_down + head_w, bot_y - head_h),
            (cx_down, bot_y),
        ],
        fill=(34, 197, 94, 255),
    )

    # Upload arrow (right-center, bright orange #F97316)
    cx_up = int(size * 0.64)
    draw.rounded_rectangle(
        [cx_up - shaft_w // 2, top_y + head_h - 2, cx_up + shaft_w // 2, bot_y],
        radius=max(1, shaft_w // 3),
        fill=(249, 115, 22, 255),
    )
    draw.polygon(
        [
            (cx_up - head_w, top_y + head_h),
            (cx_up + head_w, top_y + head_h),
            (cx_up, top_y),
        ],
        fill=(249, 115, 22, 255),
    )

    return img


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    base = create_icon_image(256)
    base.save(assets_dir / "icon.png", format="PNG")
    base.save(
        assets_dir / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Generated icons in {assets_dir}")


if __name__ == "__main__":
    main()
