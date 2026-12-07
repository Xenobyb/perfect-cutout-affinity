#!/usr/bin/env python3
"""cutout-poster: "Meet the speaker" poster, style B (depth text), 1080x1350 (4:5).

The headline sits BEHIND the person and the head overlaps the second line, so the poster
reads as 3D. Lighting follows how professional speaker/movie posters are built:
  * Skin stays natural: no colour-matching the person to the brand background
    (that is for photo composites; on a brand poster it turns skin purple).
  * Backlight glow behind the person + a soft halo hugging the silhouette.
  * Warm rim light on the edges, thicker at the top where the light is strongest.
  * Gentle "pop" grade on the person only (contrast, a touch of warmth), shared fine grain.

Checks done for you:
  * Title auto-fits the width; the head overlaps only the lower part of line 2 (face stays clear).
  * WCAG AA contrast for every text line (large text >= 3:1, footer >= 4.5:1). If the accent colour on
    the background fails, the top of the poster is darkened until it passes; the accent colour stays.
  * Skin colour shift (CIE dE) between the cut-out and the poster, so skin never drifts purple.

Usage:
  python poster.py speaker_cutout.png poster.png --line1 "MEET THE" --line2 "SPEAKER" \
      --footer "Session 3  |  10 Dec 2026" --bg "#1B1464" --accent "#CC2127"
Tip: make the cut-out first with:  python cutout_plus.py photo.jpg
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from skimage.color import rgb2lab

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outio import open_file, save_webp  # noqa: E402

W, H = 1080, 1350
NAVY = np.array([27, 20, 100.]) / 255
RED = (204, 33, 39)
WHITE = (255, 255, 255)
FONTS = ["/System/Library/Fonts/Helvetica.ttc",                       # macOS
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",        # Linux
         "C:/Windows/Fonts/arialbd.ttf"]                                # Windows
FONT = next((f for f in FONTS if Path(f).exists()), FONTS[0])


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum(c):
    c = np.asarray(c, dtype=float)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast(fg, bg):
    a, b = lum(np.array(fg)), lum(np.array(bg))
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def font(size, path):
    try:
        return ImageFont.truetype(path, size, index=1)   # Helvetica Bold
    except OSError:
        return ImageFont.truetype(path, size)


def region(arr, bb):
    x0, y0, x1, y1 = (int(round(v)) for v in bb)
    return arr[max(0, y0):max(0, y1), max(0, x0):max(0, x1)].reshape(-1, 3)


def fit_size(draw, text, path, max_w, start):
    s = start
    while s > 20 and draw.textlength(text, font=font(s, path)) > max_w:
        s -= 4
    return s


def screen(base, light):
    return 1 - (1 - base) * (1 - np.clip(light, 0, 1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cutout", type=Path, help="RGBA PNG from `cutout`")
    p.add_argument("output", type=Path)
    p.add_argument("--line1", default="MEET THE")
    p.add_argument("--line2", default="SPEAKER")
    p.add_argument("--footer", default="")
    p.add_argument("--height", type=float, default=0.66, help="person height as fraction of poster")
    p.add_argument("--x", type=float, default=0.5, help="person centre x (fraction)")
    p.add_argument("--overlap", type=float, default=0.30, help="how much of line 2 the head covers (0-0.5)")
    p.add_argument("--glow", type=float, default=1.0, help="backlight glow strength (0 = off)")
    p.add_argument("--rim", type=float, default=1.0, help="rim light strength (0 = off)")
    p.add_argument("--font", default=FONT, help="TTF/TTC font file (bold)")
    p.add_argument("--bg", default="#1B1464", help="background colour (dark brand colour), hex")
    p.add_argument("--accent", default="#CC2127", help="line 2 colour (brand accent), hex")
    p.add_argument("--no-open", action="store_true")
    a = p.parse_args()
    NAVY = np.array(hex_rgb(a.bg), dtype=float) / 255
    RED = hex_rgb(a.accent)

    # ---- person ----
    cut = Image.open(a.cutout).convert("RGBA")
    s = a.height * H / cut.height
    cut = cut.resize((round(cut.width * s), round(cut.height * s)), Image.LANCZOS)
    fg = np.asarray(cut, dtype=np.float64) / 255
    x0 = max(0, min(W - cut.width, int(a.x * W - cut.width / 2)))
    y0 = H - cut.height
    rows = np.nonzero(fg[..., 3].max(1) > 0.5)[0]
    head_top = y0 + int(rows.min())
    cols = np.nonzero(fg[..., 3][rows.min():rows.min() + 40].max(0) > 0.5)[0]
    head_cx = x0 + int(cols.mean()) if len(cols) else W // 2
    al = np.zeros((H, W)); rgb = np.zeros((H, W, 3))
    al[y0:, x0:x0 + cut.width] = fg[..., 3]; rgb[y0:, x0:x0 + cut.width] = fg[..., :3]
    yy, xx = np.mgrid[0:H, 0:W]

    # ---- background: dark top, navy body, backlight glow behind the person ----
    top = np.clip(yy / (H * 0.55), 0, 1)[..., None]
    bg = NAVY * 0.45 * (1 - top) + NAVY * 0.85 * top
    gy = head_top + 0.30 * cut.height
    r = np.sqrt(((xx - head_cx) / (W * 0.55)) ** 2 + ((yy - gy) / (H * 0.42)) ** 2)
    glow = np.clip(1 - r, 0, 1) ** 2 * a.glow
    bg = screen(bg, np.array([0.30, 0.34, 0.95])[None, None] * 0.75 * glow[..., None])

    # ---- headline layout ----
    img = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    s2 = fit_size(d, a.line2, a.font, W * 0.9, 230)
    s1 = fit_size(d, a.line1, a.font, W * 0.9, int(s2 * 0.57))
    f1, f2 = font(s1, a.font), font(s2, a.font)
    b2 = d.textbbox((0, 0), a.line2, font=f2); h2 = b2[3] - b2[1]
    b1 = d.textbbox((0, 0), a.line1, font=f1); h1 = b1[3] - b1[1]
    ov = min(max(a.overlap, 0), 0.5)
    y2 = head_top - (1 - ov) * h2 - b2[1]
    y1 = y2 + b2[1] - h1 - 0.12 * h2 - b1[1]
    warn = []
    if y1 + b1[1] < 50:
        warn.append("title too close to the top: lower --height or shorten the title")
    lines = [(a.line1, f1, WHITE, ((W - d.textlength(a.line1, font=f1)) / 2, y1)),
             (a.line2, f2, RED, ((W - d.textlength(a.line2, font=f2)) / 2, y2))]

    # ---- WCAG: darken from the top down (to just below the title) until all lines pass 3:1 ----
    title_bottom = y2 + b2[3]
    band = np.clip(1 - (yy - (title_bottom + 10)) / 160.0, 0, 1) ** 1.5
    # halo hugging the silhouette (added before the contrast check, which then accounts for it)
    below = np.clip((yy - title_bottom) / 120.0, 0, 1)
    halo = ndimage.gaussian_filter(al, 38) * below * a.glow
    bg = screen(bg, np.array([0.45, 0.50, 1.0])[None, None] * 0.55 * halo[..., None])
    dark = 0.0
    for _ in range(18):
        test = bg * (1 - dark * band[..., None])
        if all(contrast(np.array(col) / 255, region(test, d.textbbox((tx, ty), txt, font=f))[
                np.argmax(lum(region(test, d.textbbox((tx, ty), txt, font=f))))]) >= 3.0
               for txt, f, col, (tx, ty) in lines):
            break
        dark += 0.05
    bg = bg * (1 - dark * band[..., None])

    img = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    ratios = {}
    for txt, f, col, (tx, ty) in lines:
        d.text((tx, ty), txt, font=f, fill=col)
        under = region(bg, d.textbbox((tx, ty), txt, font=f))
        ratios[txt] = round(float(contrast(np.array(col) / 255, under[np.argmax(lum(under))])), 2)
    bgt = np.asarray(img, dtype=np.float64) / 255

    # ---- person grade: natural skin, gentle pop (no colour match to the background) ----
    pr = np.clip(0.5 + (rgb - 0.5) * 1.06, 0, 1)
    pr = np.clip(pr * np.array([1.02, 1.0, 0.98]), 0, 1)                 # a touch of warmth
    a_soft = np.clip((ndimage.gaussian_filter(al, 0.4) - 0.04) / 0.96, 0, 1)

    # warm rim light: edge band, thicker toward the top (light comes from behind/above)
    core = ndimage.gaussian_filter(ndimage.grey_erosion(al, size=9), 2.0)
    edge = np.clip(al - core, 0, 1)
    topw = np.clip(1 - (yy - head_top) / (0.55 * cut.height), 0.25, 1)
    rim = ndimage.gaussian_filter(edge * topw, 2.0) * 0.42 * a.rim
    pr = screen(pr, np.array([1.0, 0.94, 0.86])[None, None] * rim[..., None])

    out = pr * a_soft[..., None] + bgt * (1 - a_soft[..., None])

    # shared fine grain over the whole frame
    rng = np.random.default_rng(11)
    gr = ndimage.gaussian_filter(rng.normal(0, 1, (H, W)), 0.6)
    out = np.clip(out + (gr / gr.std() * 0.004)[..., None], 0, 1)

    # ---- footer ----
    if a.footer:
        fade = np.clip((yy / H - 0.80) / 0.20, 0, 1) ** 1.2 * 0.88
        out = out * (1 - fade[..., None]) + (NAVY * 0.35) * fade[..., None]
    final = Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8))
    if a.footer:
        d = ImageDraw.Draw(final)
        ff = font(fit_size(d, a.footer, a.font, W * 0.85, 40), a.font)
        fx = (W - d.textlength(a.footer, font=ff)) / 2; fy = H - 85
        d.text((fx, fy), a.footer, font=ff, fill=WHITE)
        under = region(out, d.textbbox((fx, fy), a.footer, font=ff))
        ratios[a.footer] = round(float(contrast(np.array(WHITE) / 255, under[np.argmax(lum(under))])), 2)
        if ratios[a.footer] < 4.5:
            warn.append("footer contrast below 4.5:1")
    for t_, rr in ratios.items():
        if t_ != a.footer and rr < 3.0:
            warn.append(f"'{t_}' contrast {rr}:1 is below 3:1")

    # ---- skin check: colour shift between the cut-out and the poster ----
    fin = np.asarray(final, dtype=np.float64) / 255
    skin = (al > 0.97) & (rgb[..., 0] > 0.35) & (rgb[..., 0] > rgb[..., 1]) & (rgb[..., 1] > rgb[..., 2]) \
        & (rgb[..., 0] - rgb[..., 2] > 0.08) & (yy < y0 + 0.45 * cut.height)
    skin_de = None
    if skin.sum() > 50:
        l0 = rgb2lab(rgb[skin][None])[0].mean(0); l1 = rgb2lab(fin[skin][None])[0].mean(0)
        skin_de = round(float(np.linalg.norm(l1 - l0)), 1)
        if skin_de > 6:
            warn.append(f"skin colour shifted dE {skin_de} (over 6): check it does not look purple")

    a.output.parent.mkdir(parents=True, exist_ok=True)
    final.save(a.output)
    webp = a.output.with_suffix(".webp")
    save_webp(a.output, webp, 92, exact_alpha=False)
    report = {"output": str(a.output), "webp": str(webp), "size": [W, H],
              "top_darkened_pct": round(dark * 100), "contrast": ratios, "skin_shift_dE": skin_de,
              "verdict": "PASS" if not warn else "CHECK", "warnings": warn}
    print(json.dumps(report, indent=2))
    if not a.no_open:
        open_file(a.output)


if __name__ == "__main__":
    main()
