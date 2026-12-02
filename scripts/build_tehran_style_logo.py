#!/usr/bin/env python3
"""Build Erfa logo: Tehran-style beaded ring, top curved motto, bottom عرفا."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from freetype import FT_LOAD_RENDER, Face
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-Oraffa/assets/"
    "6e9e7252-d464-4e26-8e88-58130ea3bec8.png"
)
FONT = Path("/tmp/fonts/vazir/fonts/ttf/Vazirmatn-Bold.ttf")
OUT_DIR = ROOT / "assets"
ARTIFACTS = Path("/opt/cursor/artifacts")

INSTITUTE = "موسسه آموزش عالی آزاد عالمان راه فرهنگ و اندیشه"
ARFA = "عرفا"
WING_CUT = 651

BEAD_R = 20.0
PATH_R = 460.0
MARGIN = 28
TOP_FONT = 44
ARFA_FONT = 88
# Keep top motto clearly inside the pearl ring (white gap).
TEXT_CLEARANCE = 34
BEAD_SHADOW_INSET = 8
TEXT_INWARD = 0.18  # extra radial pull so glyph tops clear the beads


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


def render_hb(text: str, font_size: int, color: tuple[int, int, int]) -> tuple[Image.Image, float]:
    face = Face(str(FONT))
    face.set_char_size(font_size * 64)
    fontdata = FONT.read_bytes()
    hb_font = hb.Font(hb.Face(fontdata))
    hb_font.scale = (font_size * 64, font_size * 64)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf)

    face_g = Face(str(FONT))
    face_g.set_char_size(font_size * 64)
    glyphs = []
    pen_x = 0.0
    box = None
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        face_g.load_glyph(info.codepoint, FT_LOAD_RENDER)
        bmp = face_g.glyph.bitmap
        bw, bh = bmp.width, bmp.rows
        gx = (pen_x + pos.x_offset) / 64 + face_g.glyph.bitmap_left
        gy = (pos.y_offset) / 64 - face_g.glyph.bitmap_top
        if bw and bh:
            arr = np.array(bmp.buffer, dtype=np.uint8).reshape(bh, bw)
            glyphs.append((gx, gy, arr))
            x0, y0, x1, y1 = gx, gy, gx + bw, gy + bh
            box = [x0, y0, x1, y1] if box is None else [
                min(box[0], x0),
                min(box[1], y0),
                max(box[2], x1),
                max(box[3], y1),
            ]
        pen_x += pos.x_advance

    pad = 10
    sw = int(math.ceil(box[2] - box[0] + 2 * pad))
    sh = int(math.ceil(box[3] - box[1] + 2 * pad))
    img = np.zeros((sh, sw, 4), dtype=np.uint8)
    col = np.array([*color, 255], dtype=np.uint8)
    for gx, gy, bmp in glyphs:
        x0 = int(round(gx - box[0] + pad))
        y0 = int(round(gy - box[1] + pad))
        bh, bw = bmp.shape
        x1, y1 = max(0, x0), max(0, y0)
        x2, y2 = min(sw, x0 + bw), min(sh, y0 + bh)
        if x1 >= x2 or y1 >= y2:
            continue
        a = bmp[y1 - y0 : y2 - y0, x1 - x0 : x2 - x0].astype(np.float32) / 255
        reg = img[y1:y2, x1:x2].astype(np.float32)
        for c in range(3):
            reg[:, :, c] = reg[:, :, c] * (1 - a) + col[c] * a
        reg[:, :, 3] = np.maximum(reg[:, :, 3], a * 255)
        img[y1:y2, x1:x2] = reg.astype(np.uint8)
    return Image.fromarray(img, "RGBA"), pen_x / 64.0


def make_pearl(radius: float) -> Image.Image:
    size = int(math.ceil(radius * 2)) + 6
    cx0 = cy0 = size / 2.0
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dx = (xx - cx0) / radius
    dy = (yy - cy0) / radius
    d = np.sqrt(dx * dx + dy * dy)
    mask = (d <= 1.02).astype(np.float32)

    lx, ly, lz = -0.42, -0.52, 0.74
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln
    nz = np.sqrt(np.clip(1 - np.minimum(d, 1) ** 2, 0, 1))
    ndotl = np.clip(dx * lx + dy * ly + nz * lz, 0, 1)

    base = np.array([0.04, 0.66, 0.72], dtype=np.float32)
    dark = np.array([0.00, 0.28, 0.34], dtype=np.float32)
    light = np.array([0.62, 0.95, 0.97], dtype=np.float32)
    rim_col = np.array([0.00, 0.34, 0.40], dtype=np.float32)

    col = dark[None, None, :] * (1 - ndotl[..., None]) + base[None, None, :] * ndotl[..., None]
    col = col * 0.5 + light[None, None, :] * (ndotl[..., None] ** 1.8) * 0.6

    rim = np.clip((d - 0.70) / 0.30, 0, 1) ** 1.35
    col = col * (1 - rim[..., None] * 0.58) + rim_col[None, None, :] * (rim[..., None] * 0.58)

    hx, hy = -0.32, -0.38
    spec = np.exp(-((dx - hx) ** 2 + (dy - hy) ** 2) / (2 * 0.085**2))
    col = col + spec[..., None] * np.array([0.98, 1.0, 1.0]) * 0.9
    fill = np.exp(-((dx + 0.2) ** 2 + (dy + 0.25) ** 2) / (2 * 0.32**2)) * (1 - np.minimum(d, 1))
    col = col + fill[..., None] * np.array([0.25, 0.5, 0.55]) * 0.4

    col = np.clip(col, 0, 1)
    alpha = mask * np.clip((1.02 - d) / 0.07, 0, 1)
    rgba = np.dstack([col, np.clip(alpha, 0, 1)])
    return Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")


def draw_beads(canvas: Image.Image, cx: float, cy: float, path_r: float, bead_r: float) -> None:
    n_beads = int(round(2 * math.pi * path_r / (bead_r * 2.03)))
    pearl = make_pearl(bead_r)
    shadow = Image.new("RGBA", pearl.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse([3, 4, pearl.size[0] - 2, pearl.size[1] - 1], fill=(0, 45, 55, 60))
    shadow = shadow.filter(ImageFilter.GaussianBlur(2.4))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    for i in range(n_beads):
        ang = 2 * math.pi * i / n_beads
        px = cx + path_r * math.cos(ang)
        py = cy + path_r * math.sin(ang)
        ix = int(round(px - pearl.size[0] / 2))
        iy = int(round(py - pearl.size[1] / 2))
        layer.alpha_composite(shadow, (ix + 1, iy + 2))
        layer.alpha_composite(pearl, (ix, iy))
    canvas.alpha_composite(layer)


def draw_top_motto(
    canvas: Image.Image,
    cx: float,
    cy: float,
    bead_inner: float,
    font_size: int,
) -> None:
    """Place motto on an arc that stays inside the beaded ring with clear margin."""
    words = INSTITUTE.split(" ")
    teal = (0, 140, 150)
    bead_visual_inner = bead_inner - BEAD_SHADOW_INSET
    text_r = bead_visual_inner - TEXT_CLEARANCE - font_size * 0.85

    while True:
        word_imgs = []
        for wd in words:
            im, adv = render_hb(wd, font_size, teal)
            word_imgs.append((im, max(adv, im.size[0] * 0.85)))
        gap = max(4, font_size // 6)
        total = sum(a for _, a in word_imgs) + gap * (len(word_imgs) - 1)
        if total <= text_r * math.radians(146) or font_size <= 22:
            break
        font_size -= 1
        text_r = bead_visual_inner - TEXT_CLEARANCE - font_size * 0.85

    half = total / (2 * text_r)
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    cursor = 0.0
    inward = TEXT_INWARD * font_size
    for im, adv in word_imgs:
        mid = cursor + adv / 2
        angle = (-math.pi / 2 + half) - mid / text_r
        rot = math.degrees(angle) + 90
        px = cx + text_r * math.cos(angle) - inward * math.cos(angle)
        py = cy + text_r * math.sin(angle) - inward * math.sin(angle)
        rot_im = im.rotate(-rot, expand=True, resample=Image.Resampling.BICUBIC)
        gw, gh = rot_im.size
        overlay.alpha_composite(rot_im, (int(px - gw / 2), int(py - gh / 2)))
        cursor += adv + gap
    canvas.alpha_composite(overlay)


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f"missing source logo: {SRC}")
    if not FONT.exists():
        raise SystemExit(f"missing font: {FONT}")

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
    draw_top_motto(canvas, cx, cy, bead_inner, TOP_FONT)

    arfa_im, _ = render_hb(ARFA, ARFA_FONT, (0, 55, 115))
    ax = int(cx - arfa_im.size[0] / 2)
    bead_visual_inner = bead_inner - BEAD_SHADOW_INSET
    ay = max(
        int(cy + bead_visual_inner - TEXT_CLEARANCE - arfa_im.size[1]),
        WING_CUT + oy + 14,
    )
    canvas.alpha_composite(arfa_im, (ax, ay))

    # Beads last so the ring always sits cleanly outside the text.
    draw_beads(canvas, cx, cy, PATH_R, BEAD_R)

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


if __name__ == "__main__":
    main()
