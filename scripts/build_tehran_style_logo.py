#!/usr/bin/env python3
"""Build Erfa logo with University-of-Tehran–style white pearl ring.

Typography:
  - Institute motto: IranNastaliq via Pillow/libraqm
  - عرفا: IranNastaliq Fixed (previous Nastaliq wordmark)
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-Oraffa/assets/"
    "6e9e7252-d464-4e26-8e88-58130ea3bec8.png"
)
FONTS = ROOT / "assets" / "fonts"
# Motto: classical Persian IranNastaliq, shaped with libraqm.
FONT_MOTTO = FONTS / "IranNastaliq.ttf"
# Brand عرفا: previous Nastaliq wordmark.
FONT_BRAND = FONTS / "IranNastaliq-Fixed.ttf"
OUT_DIR = ROOT / "assets"
ARTIFACTS = Path("/opt/cursor/artifacts")

INSTITUTE = "موسسه آموزش عالی آزاد عالمان راه فرهنگ و اندیشه"
ARFA = "عرفا"
WING_CUT = 651

CYAN = (0, 181, 226)  # Tehran cyan #00B5E2
BEAD_R = 28.0
PATH_R = 720.0  # wide white band between emblem and pearls
MARGIN = 56
TOP_FONT = 88
ARFA_FONT = 168
# Keep motto clear of both the pearl ring and the central emblem.
TEXT_CLEARANCE = 58
ICON_CLEARANCE = 36
TEXT_INWARD = 0.04
ARC_SPAN_DEG = 172
BEAD_SPACING = 0.76
RENDER_SS = 4  # render Nastaliq oversized then downscale
EMBLEM_SAFE_R = 352.0  # keep curved text outside the icon/wings


def fit_circle(arr: np.ndarray) -> tuple[float, float]:
    left_pts, right_pts = [], []
    for y in range(80, 800):
        nw = np.any(arr[y, :, :3] < 250, axis=1)
        xs = np.where(nw)[0]
        if len(xs) < 20:
            continue
        left_pts.append((float(xs[0]), float(y)))
        right_pts.append((float(xs[-1]), float(y)))
    pts = np.array(left_pts + right_pts)
    x, y = pts[:, 0], pts[:, 1]
    a = np.column_stack([x, y, np.ones_like(x)])
    d, e, _f = np.linalg.lstsq(a, -(x * x + y * y), rcond=None)[0]
    return -d / 2, -e / 2


def clean_emblem(arr0: np.ndarray, cx: float, cy: float) -> np.ndarray:
    rgb = arr0[:, :, :3].astype(np.int16)
    h, w = rgb.shape[:2]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)

    out = arr0.copy()
    out[(dist >= 300) | (yy >= 850) | (yy >= WING_CUT)] = [255, 255, 255, 255]

    keep = (yy < WING_CUT) & (dist < 300)
    is_ringish = (
        ((r < 55) & (g > 35) & (g < 120) & (b > 90) & (b < 175) & (b > g + 12) & (dist > 295))
        | ((r < 60) & (g > 115) & (b > 115) & (np.abs(g.astype(int) - b.astype(int)) < 50) & (dist > 295))
        | ((r > 145) & (g > 170) & (b > 170) & ((b > r + 2) | (g > r + 2)) & (dist > 295))
    )
    out[keep & (~is_ringish)] = arr0[keep & (~is_ringish)]
    out[yy >= WING_CUT] = [255, 255, 255, 255]
    return out


def render_raqm(
    text: str,
    font_size: int,
    color: tuple[int, int, int],
    font_path: Path,
    *,
    language: str = "fa",
    ss: int = RENDER_SS,
) -> tuple[Image.Image, float]:
    """Shape Persian text with Pillow+libraqm and return RGBA + advance width."""
    fs = max(1, font_size * ss)
    font = ImageFont.truetype(str(font_path), fs)
    # Advance from the layout engine (correct for RTL Nastaliq).
    try:
        advance = float(font.getlength(text, language=language))
    except TypeError:
        advance = float(font.getlength(text))

    try:
        bbox = font.getbbox(text, language=language)
    except TypeError:
        bbox = font.getbbox(text)
    if bbox is None:
        raise RuntimeError(f"empty glyph for {text!r}")
    x0, y0, x1, y1 = bbox
    # IranNastaliq terminals (esp. final ه in اندیشه) need generous padding.
    pad = max(28 * ss, int(round(font_size * 0.55 * ss)))
    sw = int(math.ceil(x1 - x0 + 2 * pad))
    sh = int(math.ceil(y1 - y0 + 2 * pad))
    img = Image.new("RGBA", (max(1, sw), max(1, sh)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        draw.text(
            (pad - x0, pad - y0),
            text,
            font=font,
            fill=(*color, 255),
            language=language,
        )
    except TypeError:
        draw.text((pad - x0, pad - y0), text, font=font, fill=(*color, 255))

    if ss > 1:
        img = img.resize(
            (max(1, img.size[0] // ss), max(1, img.size[1] // ss)),
            Image.Resampling.LANCZOS,
        )
        advance /= ss
    return img, advance


def make_tehran_pearl(radius: float) -> Image.Image:
    """White pearl with cyan rim + inner crescent (University of Tehran style)."""
    size = int(math.ceil(radius * 2)) + 2
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    c = size / 2.0
    rim = max(2.5, radius * 0.17)
    draw.ellipse([c - radius, c - radius, c + radius, c + radius], fill=(*CYAN, 255))
    ir = radius - rim
    draw.ellipse([c - ir, c - ir, c + ir, c + ir], fill=(255, 255, 255, 255))
    cres_r = ir * 0.68
    oy = -ir * 0.20
    bbox = [c - cres_r, c + oy - cres_r, c + cres_r, c + oy + cres_r]
    draw.arc(bbox, start=210, end=330, fill=(*CYAN, 255), width=max(2, int(round(radius * 0.12))))
    return img


def cyan_annulus(canvas_size: int, cx: float, cy: float, path_r: float, bead_r: float) -> Image.Image:
    yy, xx = np.mgrid[0:canvas_size, 0:canvas_size].astype(np.float32)
    dd = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ann = (dd <= path_r + bead_r * 0.95) & (dd >= path_r - bead_r * 0.95)
    under = np.zeros((canvas_size, canvas_size, 4), dtype=np.uint8)
    under[ann] = [*CYAN, 255]
    return Image.fromarray(under, "RGBA")


def draw_beads(canvas: Image.Image, cx: float, cy: float, path_r: float, bead_r: float) -> None:
    n_beads = int(round(2 * math.pi * path_r / (bead_r * 2 * BEAD_SPACING)))
    pearl = make_tehran_pearl(bead_r)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    for i in range(n_beads):
        ang = 2 * math.pi * i / n_beads
        px = cx + path_r * math.cos(ang)
        py = cy + path_r * math.sin(ang)
        rot = math.degrees(ang) + 270
        pearl_r = pearl.rotate(-rot, expand=False, resample=Image.Resampling.BICUBIC)
        ix = int(round(px - pearl_r.size[0] / 2))
        iy = int(round(py - pearl_r.size[1] / 2))
        layer.alpha_composite(pearl_r, (ix, iy))
    canvas.alpha_composite(layer)


def draw_top_motto(canvas: Image.Image, cx: float, cy: float, bead_inner: float, font_size: int) -> None:
    """Curved institute motto as ONE IranNastaliq+raqm run, polar-warped onto the arc.

    Full-phrase shaping keeps correct joins and natural word spacing; the warp
    only bends the finished calligraphy onto the top arc (~half circle).
    """
    teal = (0, 88, 108)
    span_cap = math.radians(ARC_SPAN_DEG)
    ring_limit = bead_inner - TEXT_CLEARANCE
    icon_limit = EMBLEM_SAFE_R + ICON_CLEARANCE
    corridor = max(40.0, ring_limit - icon_limit)

    text_r = 0.0
    while True:
        strip, advance = render_raqm(INSTITUTE, font_size, teal, FONT_MOTTO, language="fa")
        # Trim loosely — keep terminals of اندیشه intact.
        alpha_full = np.array(strip.split()[-1])
        ys, xs = np.where(alpha_full > 4)
        if len(xs):
            pad = max(14, font_size // 6)
            left = max(0, int(xs.min()) - pad)
            right = min(strip.size[0], int(xs.max()) + pad + 1)
            top = max(0, int(ys.min()) - pad)
            bottom = min(strip.size[1], int(ys.max()) + pad + 1)
            strip = strip.crop((left, top, right, bottom))
        height = float(strip.size[1])
        # Prefer a slightly inward seat so ascenders clear the pearls.
        text_r = icon_limit + 0.40 * corridor
        fits = height <= corridor * 0.74
        if fits or font_size <= 22:
            break
        font_size -= 1

    # Upscale strip before warp so thin Nastaliq of اندیشه stays solid.
    strip = strip.resize(
        (strip.size[0] * 2, strip.size[1] * 2),
        Image.Resampling.LANCZOS,
    )
    arr = np.array(strip, dtype=np.float32)
    sh, sw = arr.shape[0], arr.shape[1]
    alpha0 = arr[:, :, 3].copy()
    row_mass = alpha0.sum(axis=1)
    # Center-of-mass baseline (argmax can sit on the top pad and clip اندیشه).
    if row_mass.max() > 0:
        ys = np.arange(sh, dtype=np.float64)
        base_row = int(round(float(np.average(ys, weights=row_mass + 1e-6))))
        base_row = int(np.clip(base_row, int(sh * 0.30), int(sh * 0.70)))
    else:
        base_row = sh // 2

    # Extra stroke support on the left third (اندیشه side of the RTL strip).
    left_w = max(1, sw // 3)
    support = alpha0.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            support[:, :left_w] = np.maximum(
                support[:, :left_w],
                np.roll(np.roll(alpha0, dy, axis=0), dx, axis=1)[:, :left_w],
            )
    arr[:, :, 3] = np.clip(np.maximum(alpha0, support * 0.88), 0, 255)
    ink = arr[:, :, 3] > 12
    for c in range(3):
        arr[:, :, c] = np.where(ink, teal[c], arr[:, :, c])

    inward = TEXT_INWARD * font_size
    base_r = text_r - inward
    height = float(sh)

    # Only mild stretch past the natural arc length — keeps اندیشه solid.
    natural = (sw / 2.0) / max(text_r, 1.0)  # strip was 2x upscaled
    span = min(span_cap, natural * 1.05)
    half = span / 2

    out_ss = 2
    oh, ow = canvas.size[1] * out_ss, canvas.size[0] * out_ss
    out = np.zeros((oh, ow, 4), dtype=np.float32)
    band = max(height * 0.55, font_size * 2.05) * out_ss
    yy, xx = np.mgrid[0:oh, 0:ow].astype(np.float32)
    dx = xx - cx * out_ss
    dy = yy - cy * out_ss
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    # Map the full shaped strip across the arc (order/joins unchanged).
    x_src = (ang - (-math.pi / 2 - half)) / span * (sw - 1)
    # larger radius (toward pearls) = above baseline in the strip
    y_src = base_row - (rr / out_ss - base_r) * 2.0  # strip is 2x

    # Soft corridor guards — placed so full glyph height of اندیشه fits.
    max_r = (ring_limit - 8) * out_ss
    min_r = (icon_limit + 8) * out_ss
    mask = (
        (ang >= (-math.pi / 2 - half - 0.01))
        & (ang <= (-math.pi / 2 + half + 0.01))
        & (rr >= max(base_r * out_ss - band, min_r))
        & (rr <= min(base_r * out_ss + band, max_r))
        & (x_src >= 0)
        & (x_src < sw - 1)
        & (y_src >= 0)
        & (y_src < sh - 1)
    )
    if mask.any():
        xs = x_src[mask]
        ys = y_src[mask]
        x0 = np.clip(np.floor(xs).astype(np.int32), 0, sw - 1)
        y0 = np.clip(np.floor(ys).astype(np.int32), 0, sh - 1)
        x1 = np.clip(x0 + 1, 0, sw - 1)
        y1 = np.clip(y0 + 1, 0, sh - 1)
        fx = (xs - x0)[:, None]
        fy = (ys - y0)[:, None]
        c00 = arr[y0, x0]
        c10 = arr[y0, x1]
        c01 = arr[y1, x0]
        c11 = arr[y1, x1]
        out[mask] = (
            c00 * (1 - fx) * (1 - fy)
            + c10 * fx * (1 - fy)
            + c01 * (1 - fx) * fy
            + c11 * fx * fy
        )

    layer = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
    if out_ss > 1:
        layer = layer.resize(canvas.size, Image.Resampling.LANCZOS)
    canvas.alpha_composite(layer)
    print(
        f"top motto final size={font_size} arc={math.degrees(span):.1f}deg "
        f"font={FONT_MOTTO.name} strip={sw}x{sh} adv={advance:.0f} "
        f"text_r={text_r:.1f} base_row={base_row}"
    )


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f"missing source logo: {SRC}")
    for path in (FONT_MOTTO, FONT_BRAND):
        if not path.exists():
            raise SystemExit(f"missing font: {path}")

    arr0 = np.array(Image.open(SRC).convert("RGBA"))
    cx0, cy0 = fit_circle(arr0)
    cleaned = clean_emblem(arr0, cx0, cy0)

    canvas_size = int(math.ceil(2 * (PATH_R + BEAD_R + MARGIN)))
    cx = cy = canvas_size / 2
    ox = int(round(cx - cx0))
    oy = int(round(cy - cy0))

    canvas = Image.new("RGBA", (canvas_size, canvas_size), (255, 255, 255, 255))
    canvas.alpha_composite(Image.fromarray(cleaned), (ox, oy))

    bead_inner = PATH_R - BEAD_R
    # Ring first, then text on top so اندیشه cannot be covered by pearls.
    canvas.alpha_composite(cyan_annulus(canvas_size, cx, cy, PATH_R, BEAD_R))
    draw_beads(canvas, cx, cy, PATH_R, BEAD_R)
    draw_top_motto(canvas, cx, cy, bead_inner, TOP_FONT)

    arfa_im, _ = render_raqm(ARFA, ARFA_FONT, (0, 40, 95), FONT_BRAND, language="fa", ss=2)
    ax = int(cx - arfa_im.size[0] / 2)
    ay = max(
        int(cy + bead_inner - TEXT_CLEARANCE - arfa_im.size[1] - 8),
        WING_CUT + oy + 8,
    )
    canvas.alpha_composite(arfa_im, (ax, ay))

    final = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
    final.paste(canvas, mask=canvas.split()[-1])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    for path in (
        OUT_DIR / "oraffa-logo-tehran-style.png",
        OUT_DIR / "oraffa-logo-ringed.png",
        ARTIFACTS / "oraffa-logo-tehran-style.png",
    ):
        final.save(path)
    final.save(ARTIFACTS / "oraffa-logo-tehran-style.jpg", quality=95)
    print(f"wrote {OUT_DIR / 'oraffa-logo-tehran-style.png'} size={canvas_size}")
    print(f"motto font: {FONT_MOTTO.name}")
    print(f"brand font: {FONT_BRAND.name}")


if __name__ == "__main__":
    main()
