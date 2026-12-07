#!/usr/bin/env python3
"""cutout: clean subject cut-out with WebP export and an automatic QC sheet.

Builds on cutout.py in this folder without changing it.

Pipeline: birefnet-portrait mask -> matting refine + colour decontamination -> optional erase
polygons/rectangles -> keep the subject's connected part -> optional bottom fade and upscale ->
PNG (master) + WebP (web) + on-white / on-black previews + QC sheet.

QC ("nothing extra, nothing missing"):
  * A second model (isnet-general-use) cuts the same photo. Where the two models disagree the QC
    sheet paints RED = possibly missing (second model says subject, final cut-out dropped it) and
    BLUE = possibly extra (final cut-out kept it, second model says background).
  * Edge check: warns when the subject touches the left, right or top border (possible clipping).
  * Fragments: how many loose parts were dropped.
  * WebP fidelity: PSNR of the WebP against the PNG master.

Examples (python cutout_plus.py ...):
  cutout photo.jpg
  cutout photo.jpg --keep-point 420,180 --bottom-fade 0.2 --upscale 2
  cutout photo.jpg --erase-poly "0,150 120,140 130,300 0,320"   # remove an attached person
  cutout photo.jpg --erase-rect 0,430,300,495                     # remove a laptop at the bottom
  cutout photo.jpg --refine-brush 247,93,10                        # background showing through a hair gap
  cutout photo.jpg --model isnet-general-use --no-check           # products / objects, fast
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutout as base  # noqa: E402  (the skill's own script, unchanged)
from outio import open_file, save_webp  # noqa: E402

NAVY = (27, 20, 100)
RED = (204, 33, 39)



def parse_ints(text, n):
    vals = [int(float(v)) for v in text.replace(" ", "").split(",")]
    if len(vals) != n:
        raise argparse.ArgumentTypeError(f"expected {n} comma-separated numbers")
    return vals


def parse_poly(text):
    pts = []
    for pair in text.split():
        x, y = parse_ints(pair, 2)
        pts.append((x, y))
    if len(pts) < 3:
        raise argparse.ArgumentTypeError("a polygon needs at least 3 points: \"x,y x,y x,y\"")
    return pts


def erase_mask(size, polys, rects):
    """1.0 where pixels must be removed, soft edge (1.2 px blur) as the skill recommends."""
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon(p, fill=255)
    for x0, y0, x1, y1 in rects:
        d.rectangle([x0, y0, x1, y1], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(1.2))
    return np.asarray(m, dtype=np.float64) / 255.0


VISION = Path(__file__).with_name("vision_mask")


def get_mask(img, path, model):
    """Mask from rembg, or from Apple Vision subject lifting when model == 'vision'."""
    if model != "vision":
        return base.hard_mask(img, model)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([str(VISION), str(path), f"{d}/m"], check=True, capture_output=True)
        m = Image.open(f"{d}/m_all.png").convert("L").resize(img.size, Image.BILINEAR)
        return np.asarray(m, dtype=np.float64) / 255.0


def find_bleed(orig, alpha):
    """Pockets inside the subject's edge zone that are really background seen through a gap
    (e.g. sky or leaves between hair strands). A pixel is flagged when its colour matches a
    nearby background colour much better than any nearby subject colour."""
    from scipy.spatial import cKDTree
    h, w = alpha.shape
    inside = alpha > 0.5
    depth = max(8, round(0.025 * min(h, w)))          # how far in from the edge to look
    radius = depth * 2                                 # where to sample local colours
    d_in = ndimage.distance_transform_edt(inside)
    d_out = ndimage.distance_transform_edt(~inside)
    cand = inside & (d_in <= depth)
    bg_s = (alpha < 0.02) & (d_out <= radius)
    fg_s = (alpha > 0.98) & (d_in > depth) & (d_in <= depth + radius)
    if not cand.any() or not bg_s.any() or not fg_s.any():
        return np.zeros_like(inside)
    # quick pre-filter: keep candidates that look unlike the local subject colour
    wsum = ndimage.uniform_filter(fg_s.astype(float), radius)
    local_fg = np.dstack([ndimage.uniform_filter(orig[..., c] * fg_s, radius) for c in range(3)]) / (wsum[..., None] + 1e-6)
    cand &= np.linalg.norm(orig - local_fg, axis=2) > 0.15
    ys, xs = np.nonzero(cand)
    if len(ys) == 0:
        return np.zeros_like(inside)
    by, bx = np.nonzero(bg_s); fy, fx = np.nonzero(fg_s)
    tb, tf = cKDTree(np.c_[by, bx]), cKDTree(np.c_[fy, fx])
    bcol, fcol = orig[by, bx], orig[fy, fx]
    flag = np.zeros_like(inside)
    pts = np.c_[ys, xs]
    for (y, x), nb, nf in zip(pts, tb.query_ball_point(pts, radius), tf.query_ball_point(pts, radius)):
        if not nb or not nf:
            continue
        c = orig[y, x]
        db = np.min(np.linalg.norm(bcol[nb] - c, axis=1))
        df = np.min(np.linalg.norm(fcol[nf] - c, axis=1))
        if db < 0.08 and db < 0.4 * df:
            flag[y, x] = True
    lab, n = ndimage.label(flag)
    if n:
        sizes = ndimage.sum(flag, lab, range(1, n + 1))
        flag = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])
    return flag


def rematte(orig, alpha, fg, flag):
    """Re-solve the matte locally so flagged pockets turn transparent with soft, natural edges."""
    from pymatting import estimate_alpha_cf, estimate_foreground_ml
    ys, xs = np.nonzero(flag)
    m = 30
    y0, y1 = max(0, ys.min() - m), min(alpha.shape[0], ys.max() + m + 1)
    x0, x1 = max(0, xs.min() - m), min(alpha.shape[1], xs.max() + m + 1)
    a = alpha[y0:y1, x0:x1]; f = flag[y0:y1, x0:x1]; img = orig[y0:y1, x0:x1]
    tri = np.where(a > 0.98, 1.0, np.where(a < 0.02, 0.0, 0.5))
    tri[ndimage.binary_dilation(f, iterations=2)] = 0.5
    tri[f] = 0.0
    na = np.clip(estimate_alpha_cf(img, tri), 0, 1)
    na = np.minimum(na, a)                     # only ever removes, never adds
    nf = estimate_foreground_ml(img, na)
    alpha = alpha.copy(); fg = fg.copy()
    alpha[y0:y1, x0:x1] = na
    zone = ndimage.binary_dilation(f, iterations=4)
    fg[y0:y1, x0:x1][zone] = np.clip(nf, 0, 1)[zone]
    return alpha, fg


def hybrid_edge(orig, mask, alpha):
    """Soft matte only where the subject is textured (hair); crisp 0.7 px edge on smooth skin and
    clothing. A wide soft band on skin lets the new background bleed in and the cheek looks bruised."""
    solid = mask > 0.5
    core = ndimage.binary_erosion(solid, iterations=3)
    if not core.any():
        return alpha
    l = orig.mean(2)
    k = 5
    wsum = ndimage.uniform_filter(core.astype(float), k) + 1e-6
    m1 = ndimage.uniform_filter(l * core, k) / wsum
    m2 = ndimage.uniform_filter(l * l * core, k) / wsum
    tex = np.sqrt(np.clip(m2 - m1 * m1, 0, None))
    tex[~core] = 0
    # carry each interior texture value out to the edge (nearest interior pixel)
    _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
    tex = tex[iy, ix]
    w = ndimage.gaussian_filter(np.clip((tex - 0.025) / 0.03, 0, 1), 2)
    # Select-and-Mask style on the model's own soft mask: Smooth 0.8 px, Contrast x2, Shift Edge -4%.
    # (Blurring a binary mask instead leaves stair-step jaggies on diagonal edges.)
    crisp = np.clip((ndimage.gaussian_filter(mask, 0.8) - 0.5) * 2.0 + 0.5 - 0.04, 0, 1)
    return w * alpha + (1 - w) * crisp, w


def count_parts(alpha):
    return int(ndimage.label(alpha > 0.3)[1])


def label(img, text, colour=NAVY):
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", max(14, img.width // 22))
    except OSError:
        f = ImageFont.load_default()
    d.rectangle([0, 0, img.width, f.size + 10], fill=colour)
    d.text((6, 4), text, fill="white", font=f)
    return img


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--out-dir", type=Path, help="output folder (default: <input folder>/cutout)")
    p.add_argument("--model", default="birefnet-portrait",
                   help="birefnet-portrait (people, default), vision (Apple, finest hair), isnet-general-use (objects)")
    p.add_argument("--no-refine", action="store_true", help="skip matting refine + decontamination")
    p.add_argument("--band", type=int, default=6, help="trimap unknown band in px (default 6)")
    p.add_argument("--keep-point", type=lambda t: tuple(parse_ints(t, 2)), help="X,Y on the subject (face)")
    p.add_argument("--no-keep", action="store_true", help="keep every detected part")
    p.add_argument("--erase-poly", type=parse_poly, action="append", default=[],
                   help='remove a polygon, "x,y x,y x,y ..." (repeatable)')
    p.add_argument("--erase-rect", type=lambda t: parse_ints(t, 4), action="append", default=[],
                   help="remove a rectangle x0,y0,x1,y1 (repeatable)")
    p.add_argument("--bottom-fade", type=float, default=0.0, help="fade last fraction of height, e.g. 0.2")
    p.add_argument("--upscale", type=float, default=1.0, help="LANCZOS upscale, e.g. 2")
    p.add_argument("--webp-quality", type=int, default=92, help="WebP colour quality (default 92)")
    p.add_argument("--lossless", action="store_true", help="lossless WebP (bigger file, exact pixels)")
    p.add_argument("--refine-brush", type=lambda t: parse_ints(t, 3), action="append", default=[],
                   help="refine brush X,Y,R: inside the circle, pixels coloured like the old background turn "
                        "transparent with a soft matte (background seen through hair gaps). Cyan in QC")
    p.add_argument("--soft-all", action="store_true",
                   help="soft matte on every edge (old behaviour). Default: soft on hair, crisp on skin/clothes")
    p.add_argument("--fix-fringe", action="store_true",
                   help="experimental: make background-coloured edge pixels transparent (may drop fine strands)")
    p.add_argument("--no-check", action="store_true", help="skip the second-model QC (faster)")
    p.add_argument("--no-open", action="store_true", help="do not open the QC sheet")
    a = p.parse_args()

    t0 = time.time()
    src = Image.open(a.input)
    src = src.convert("RGB")
    out_dir = a.out_dir or a.input.parent / "cutout"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = a.input.stem

    rgb = np.asarray(src, dtype=np.float64) / 255.0
    orig = rgb.copy()
    mask = get_mask(src, a.input, a.model)
    if a.no_refine:
        alpha = mask
    else:
        alpha, rgb = base.refine(rgb, mask, a.band)
        if not a.soft_all:
            alpha, hair_w = hybrid_edge(orig, mask, alpha)

    erased = 0.0
    if a.erase_poly or a.erase_rect:
        em = erase_mask(src.size, a.erase_poly, a.erase_rect)
        erased = float((alpha * em).sum())
        alpha = alpha * (1 - em)

    parts_before = count_parts(alpha)
    if not a.no_keep:
        alpha = base.keep_subject(alpha, a.keep_point)
    dropped = max(0, parts_before - count_parts(alpha))
    bleed = np.zeros(alpha.shape, bool)
    if a.fix_fringe:                         # opt-in: tested 7 Dec 2026, can remove fine flyaway strands
        bleed = find_bleed(orig, alpha)
        if bleed.any():
            alpha, rgb = rematte(orig, alpha, rgb, bleed)
    brushed = np.zeros(alpha.shape, bool)
    if a.refine_brush:                       # like Affinity's Refine brush: re-solve the matte here
        from scipy.spatial import cKDTree
        yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
        for bx_, by_, br in a.refine_brush:
            disc = (xx - bx_) ** 2 + (yy - by_) ** 2 <= br ** 2
            near = (xx - bx_) ** 2 + (yy - by_) ** 2 <= (br * 5) ** 2
            bgs = near & (alpha < 0.02)
            fgs = near & (alpha > 0.98) & ~ndimage.binary_dilation(disc, iterations=2)
            if not bgs.any() or not fgs.any():
                continue
            bc, fc = orig[bgs], orig[fgs]
            pts = orig[disc]
            db = cKDTree(bc).query(pts)[0]; df = cKDTree(fc).query(pts)[0]
            sel = np.zeros_like(disc); sel[disc] = db < 0.7 * df   # colours that belong to the old background
            brushed |= sel
        if brushed.any():
            alpha, rgb = rematte(orig, alpha, rgb, brushed)
    if a.bottom_fade > 0:
        alpha = base.bottom_fade(alpha, a.bottom_fade)

    # ---- QC measures on the final alpha (before upscale) ----
    solid = alpha > 0.5
    area = max(int(solid.sum()), 1)
    edges = {"top": solid[0, :], "bottom": solid[-1, :], "left": solid[:, 0], "right": solid[:, -1]}
    touch = {k: round(100 * float(v.mean()), 1) for k, v in edges.items()}
    warnings = []
    for k in ("top", "left", "right"):
        if touch[k] > 2:
            warnings.append(f"subject touches the {k} edge ({touch[k]}% of it): check for clipping, "
                            "or crop the source with more margin")

    missing = extra = None
    overlay = None
    if not a.no_check:
        other_model = "isnet-general-use" if a.model != "isnet-general-use" else "birefnet-portrait"
        other = get_mask(src, a.input, other_model)
        near = ndimage.binary_dilation(solid, iterations=25)
        miss = (other > 0.5) & (alpha < 0.1) & near
        if a.erase_poly or a.erase_rect:
            miss &= em < 0.5  # deliberately erased: not "missing"
        ext = solid & (other < 0.1)
        # ignore 1-2 px slivers along the edge: they are matting differences, not real parts
        miss = ndimage.binary_opening(miss, iterations=2)
        ext = ndimage.binary_opening(ext, iterations=2)
        missing = round(100 * miss.sum() / area, 2)
        extra = round(100 * ext.sum() / area, 2)
        if missing > 0.5:
            warnings.append(f"possibly MISSING {missing}% of the subject (red in QC): hands, hair, held objects?")
        if extra > 0.5:
            warnings.append(f"possibly EXTRA {extra}% (blue in QC): other people, furniture, background?")
        ov = np.asarray(src, dtype=np.float64).copy()
        ov[~solid] = ov[~solid] * 0.3 + 255 * 0.7  # faded background
        ov[miss] = (230, 30, 30)
        ov[ext] = (30, 90, 230)
        ov[ndimage.binary_dilation(bleed, iterations=1)] = (255, 140, 0)
        hg = brushed
        if hg.any():
            ov[ndimage.binary_dilation(hg, iterations=2) & ~hg] = (0, 220, 230)
        if a.erase_poly or a.erase_rect:
            # yellow outline = what was erased on purpose, so a too-big polygon is easy to spot
            e = em > 0.5
            ov[e & ~ndimage.binary_erosion(e, iterations=2)] = (250, 200, 0)
        overlay = Image.fromarray(ov.astype(np.uint8))

    # ---- write outputs ----
    rgba = np.dstack([rgb, alpha])
    out = Image.fromarray((rgba * 255).round().astype(np.uint8), mode="RGBA")
    if a.upscale != 1.0:
        out = out.resize((round(out.width * a.upscale), round(out.height * a.upscale)), Image.LANCZOS)
    png = out_dir / f"{stem}_cutout.png"
    out.save(png)

    webp = out_dir / f"{stem}_cutout.webp"
    save_webp(png, webp, a.webp_quality, a.lossless)
    w = np.asarray(Image.open(webp).convert("RGBA"), dtype=np.float64)
    o = np.asarray(out, dtype=np.float64)
    vis = o[..., 3] > 0
    mse_rgb = float(((w[..., :3] - o[..., :3]) ** 2)[vis].mean()) if vis.any() else 0.0
    psnr = 99.0 if mse_rgb == 0 else round(10 * np.log10(255 ** 2 / mse_rgb), 1)
    alpha_exact = bool(np.array_equal(w[..., 3], o[..., 3]))
    if not alpha_exact:
        warnings.append("WebP alpha differs from the PNG: use --lossless")
    if psnr < 38:
        warnings.append(f"WebP colour PSNR {psnr} dB is low: raise --webp-quality or use --lossless")

    previews = {}
    for name, colour in (("white", (255, 255, 255, 255)), ("black", (0, 0, 0, 255))):
        pth = out_dir / f"{stem}_on_{name}.png"
        base.composite(out, colour).save(pth)
        previews[name] = pth

    # ---- QC sheet: original | on white | on black | model disagreement ----
    h = 520
    def fit(im):
        return im.convert("RGB").resize((round(im.width * h / im.height), h), Image.LANCZOS)
    tiles = [label(fit(src), "Original"),
             label(fit(Image.open(previews["white"])), "On white"),
             label(fit(Image.open(previews["black"])), "On black")]
    if overlay is not None:
        tiles.append(label(fit(overlay), "Red missing? Blue extra? Yellow erased Cyan brushed", RED if warnings else NAVY))
    gap = 12
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + gap * (len(tiles) + 1), h + 2 * gap + 150), "white")
    x = gap
    for t in tiles:
        sheet.paste(t, (x, gap))
        x += t.width + gap
    d = ImageDraw.Draw(sheet)
    try:
        f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 18)
    except OSError:
        f = ImageFont.load_default()
    verdict = "PASS: no automatic flags (still eyeball hands, hair, edges)" if not warnings else "CHECK: " + str(len(warnings)) + " flag(s)"
    lines = [verdict] + [f"- {w_}" for w_ in warnings[:4]]
    lines.append(f"Model {a.model} | dropped fragments {dropped} | refine brush {int(brushed.sum())} px | WebP {webp.stat().st_size // 1024} KB, "
                 f"PSNR {psnr} dB, alpha exact {alpha_exact} | {out.width}x{out.height}")
    y = h + gap + 10
    for i, ln in enumerate(lines):
        d.text((gap, y), ln, fill=(RED if (i == 0 and warnings) else NAVY), font=f)
        y += 24
    qc = out_dir / f"{stem}_QC.png"
    sheet.save(qc)

    report = {
        "input": str(a.input), "model": a.model, "refine": not a.no_refine,
        "size": [out.width, out.height], "dropped_fragments": dropped, "edge_fringe_removed_px": int(bleed.sum()), "refine_brush_px": int(brushed.sum()),
        "erased_alpha_px": round(erased), "edge_touch_pct": touch,
        "possibly_missing_pct": missing, "possibly_extra_pct": extra,
        "webp_kb": webp.stat().st_size // 1024, "png_kb": png.stat().st_size // 1024,
        "webp_psnr_db": psnr, "webp_alpha_exact": alpha_exact,
        "warnings": warnings, "verdict": "PASS" if not warnings else "CHECK",
        "seconds": round(time.time() - t0, 1),
    }
    (out_dir / f"{stem}_QC.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if not a.no_open:
        open_file(qc)


if __name__ == "__main__":
    main()
