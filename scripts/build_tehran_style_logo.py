#!/usr/bin/env python3
"""Build Erfa logo with University-of-Tehran–style white pearl ring.

Typography:
  - Top motto: Noto Nastaliq Urdu Bold (fluid لی — avoids thin rigid لام)
  - Brand عرفا: IranNastaliq
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from freetype import FT_LOAD_RENDER, Face
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-Oraffa/assets/"
    "6e9e7252-d464-4e26-8e88-58130ea3bec8.png"
)
FONTS = ROOT / "assets" / "fonts"
# Top motto: Noto Nastaliq Urdu Bold — لی ligature is fluid (IranNastaliq's
# لام stem looked thin/rigid). Brand: IranNastaliq for عرفا.
FONT_MOTTO = FONTS / "NotoNastaliqUrdu-Bold.ttf"
FONT_BRAND = FONTS / "IranNastaliq.ttf"
OUT_DIR = ROOT / "assets"
ARTIFACTS = Path("/opt/cursor/artifacts")

INSTITUTE = "موسسه آموزش عالی آزاد عالمان راه فرهنگ و اندیشه"
ARFA = "عرفا"
WING_CUT = 651

CYAN = (0, 181, 226)  # Tehran cyan #00B5E2
BEAD_R = 19.0
# Larger pearl path → longer text arc so motto/brand can grow.
PATH_R = 510.0
MARGIN = 40
TOP_FONT = 60
ARFA_FONT = 158
TEXT_CLEARANCE = 26
TEXT_INWARD = 0.18
ARC_SPAN_DEG = 170
BEAD_SPACING = 0.80
RENDER_SS = 3  # supersample FreeType bitmaps for cleaner stems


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


def render_hb(
    text: str,
    font_size: int,
    color: tuple[int, int, int],
    font_path: Path,
    *,
    language: str = "fa",
    ss: int = RENDER_SS,
) -> tuple[Image.Image, float]:
    """Shape with HarfBuzz, rasterize via FreeType, max-coverage + supersample."""
    fs = font_size * ss
    fontdata = font_path.read_bytes()
    hb_font = hb.Font(hb.Face(fontdata))
    hb_font.scale = (fs * 64, fs * 64)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = "rtl"
    buf.script = "Arab"
    buf.language = language
    hb.shape(hb_font, buf)

    face_g = Face(str(font_path))
    face_g.set_char_size(fs * 64)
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

    pad = 8 * ss
    sw = int(math.ceil(box[2] - box[0] + 2 * pad))
    sh = int(math.ceil(box[3] - box[1] + 2 * pad))
    cover = np.zeros((sh, sw), dtype=np.float32)
    for gx, gy, bmp in glyphs:
        x0 = int(round(gx - box[0] + pad))
        y0 = int(round(gy - box[1] + pad))
        bh, bw = bmp.shape
        x1, y1 = max(0, x0), max(0, y0)
        x2, y2 = min(sw, x0 + bw), min(sh, y0 + bh)
        if x1 >= x2 or y1 >= y2:
            continue
        a = bmp[y1 - y0 : y2 - y0, x1 - x0 : x2 - x0].astype(np.float32) / 255
        cover[y1:y2, x1:x2] = np.maximum(cover[y1:y2, x1:x2], a)

    img = np.zeros((sh, sw, 4), dtype=np.uint8)
    col = np.array(color, dtype=np.float32)
    for c in range(3):
        img[:, :, c] = (col[c] * cover).astype(np.uint8)
    img[:, :, 3] = (np.clip(cover, 0, 1) * 255).astype(np.uint8)
    out = Image.fromarray(img, "RGBA")
    if ss > 1:
        out = out.resize(
            (max(1, out.size[0] // ss), max(1, out.size[1] // ss)),
            Image.Resampling.LANCZOS,
        )
    return out, (pen_x / 64.0) / ss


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
    words = INSTITUTE.split(" ")
    teal = (0, 110, 130)
    # Extra inset: Nastaliq glyph boxes are taller than the optical size.
    # Nastaliq glyph boxes are taller than the optical size — inset from pearls.
    text_r = bead_inner - TEXT_CLEARANCE - font_size * 1.20
    span = math.radians(ARC_SPAN_DEG)

    while True:
        word_imgs = []
        for wd in words:
            # HarfBuzz advance only — glyph boxes overhang and must not
            # inflate spacing or the fit loop shrinks the size.
            im, adv = render_hb(wd, font_size, teal, FONT_MOTTO, language="urd")
            word_imgs.append((im, max(adv, 1.0)))
        gap = max(6, font_size // 4)
        total = sum(a for _, a in word_imgs) + gap * (len(word_imgs) - 1)
        if total <= text_r * span or font_size <= 22:
            break
        font_size -= 1
        text_r = bead_inner - TEXT_CLEARANCE - font_size * 1.20

    half = total / (2 * text_r)
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    cursor = 0.0
    inward = TEXT_INWARD * font_size
    for im, adv in word_imgs:
        mid = cursor + adv / 2
        angle = (-math.pi / 2 + half) - mid / text_r
        rot = math.degrees(angle) + 90
        px = cx + (text_r - inward) * math.cos(angle)
        py = cy + (text_r - inward) * math.sin(angle)
        rot_im = im.rotate(-rot, expand=True, resample=Image.Resampling.BICUBIC)
        gw, gh = rot_im.size
        overlay.alpha_composite(rot_im, (int(px - gw / 2), int(py - gh / 2)))
        cursor += adv + gap
    canvas.alpha_composite(overlay)
    print(f"top motto final size={font_size} arc={ARC_SPAN_DEG}deg")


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
    draw_top_motto(canvas, cx, cy, bead_inner, TOP_FONT)

    arfa_im, _ = render_hb(ARFA, ARFA_FONT, (0, 40, 95), FONT_BRAND)
    ax = int(cx - arfa_im.size[0] / 2)
    # Nastaliq has deep descenders — leave extra room above the bead ring.
    ay = max(
        int(cy + bead_inner - TEXT_CLEARANCE - arfa_im.size[1] - 8),
        WING_CUT + oy + 8,
    )
    canvas.alpha_composite(arfa_im, (ax, ay))

    canvas.alpha_composite(cyan_annulus(canvas_size, cx, cy, PATH_R, BEAD_R))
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
    print(f"motto font: {FONT_MOTTO.name}")
    print(f"brand font: {FONT_BRAND.name}")


if __name__ == "__main__":
    main()
