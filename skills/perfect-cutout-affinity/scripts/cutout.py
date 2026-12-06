#!/usr/bin/env python3
"""Cut a subject out of a photo with clean, decontaminated edges.

Pipeline: rembg (isnet-general-use) hard mask -> optional closed-form matting
refine + foreground colour decontamination (pymatting) -> keep the subject's
connected component -> optional bottom fade and upscale -> RGBA PNG.

Usage:
    python cutout.py photo.jpg cutout.png --refine --preview
    python cutout.py photo.jpg cutout.png --refine --keep-point 420,180 --bottom-fade 0.2 --upscale 2
"""

import argparse
import contextlib
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


def parse_point(text):
    try:
        x, y = (int(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("expected X,Y in pixels, e.g. 420,180")
    return x, y


def hard_mask(img, model):
    """Binary-ish subject mask (float 0..1) from rembg."""
    from rembg import new_session, remove

    # Model download prints a progress bar on first run; keep stdout quiet.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        session = new_session(model)
        mask = remove(img, session=session, only_mask=True)
    return np.asarray(mask.convert("L"), dtype=np.float64) / 255.0


def refine(rgb, mask, band):
    """Closed-form matting in a trimap band, then foreground decontamination."""
    from pymatting import estimate_alpha_cf, estimate_foreground_ml

    solid = mask > 0.5
    fg = ndimage.binary_erosion(solid, iterations=band)
    bg = ~ndimage.binary_dilation(solid, iterations=band)
    trimap = np.full(mask.shape, 0.5)
    trimap[fg] = 1.0
    trimap[bg] = 0.0

    h, w = mask.shape
    if h * w > 1_500_000:
        # Matting is slow and memory-hungry; solve alpha at half resolution.
        small = (w // 2, h // 2)
        rgb_s = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize(small, Image.BILINEAR)) / 255.0
        tri_s = np.asarray(Image.fromarray((trimap * 255).astype(np.uint8)).resize(small, Image.NEAREST)) / 255.0
        alpha_s = estimate_alpha_cf(rgb_s, tri_s)
        alpha = np.asarray(Image.fromarray(alpha_s.astype(np.float32), mode="F").resize((w, h), Image.BILINEAR))
        alpha = np.clip(alpha, 0, 1).astype(np.float64)
        alpha[fg] = 1.0
        alpha[bg] = 0.0
    else:
        alpha = estimate_alpha_cf(rgb, trimap)

    foreground = estimate_foreground_ml(rgb, alpha)
    return np.clip(alpha, 0, 1), np.clip(foreground, 0, 1)


def keep_subject(alpha, point):
    """Drop everything not connected to the subject (strays, background people)."""
    labels, count = ndimage.label(alpha > 0.3)
    if count <= 1:
        return alpha
    if point is not None:
        x, y = point
        keep = labels[y, x]
        if keep == 0:
            print("warning: --keep-point is outside the subject; keeping the largest part", file=sys.stderr)
    if point is None or keep == 0:
        sizes = ndimage.sum(np.ones_like(alpha), labels, range(1, count + 1))
        keep = int(np.argmax(sizes)) + 1
    region = ndimage.binary_dilation(labels == keep, iterations=3)
    return alpha * region


def bottom_fade(alpha, fraction):
    h = alpha.shape[0]
    start = int(h * (1 - fraction))
    ramp = np.ones(h)
    ramp[start:] = np.linspace(1, 0, h - start)
    return alpha * ramp[:, None]


def composite(rgba, colour):
    base = Image.new("RGBA", rgba.size, colour)
    return Image.alpha_composite(base, rgba).convert("RGB")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path, help="RGBA PNG to write")
    p.add_argument("--model", default="isnet-general-use", help="rembg model (default: isnet-general-use)")
    p.add_argument("--refine", action="store_true", help="matting refine + colour decontamination")
    p.add_argument("--band", type=int, default=6, help="trimap unknown band in px each side (default 6)")
    p.add_argument("--keep-point", type=parse_point, help="X,Y on the subject (e.g. the face) to keep")
    p.add_argument("--no-keep", action="store_true", help="keep every detected part, not just the subject")
    p.add_argument("--bottom-fade", type=float, default=0.0, help="fade the last fraction of height, e.g. 0.2")
    p.add_argument("--upscale", type=float, default=1.0, help="LANCZOS upscale factor, e.g. 2")
    p.add_argument("--preview", action="store_true", help="also write _on_white and _on_black previews")
    args = p.parse_args()

    img = Image.open(args.input).convert("RGB")
    rgb = np.asarray(img, dtype=np.float64) / 255.0
    mask = hard_mask(img, args.model)

    if args.refine:
        alpha, rgb = refine(rgb, mask, args.band)
    else:
        alpha = mask

    if not args.no_keep:
        alpha = keep_subject(alpha, args.keep_point)
    if args.bottom_fade > 0:
        alpha = bottom_fade(alpha, args.bottom_fade)

    rgba = np.dstack([rgb, alpha])
    out = Image.fromarray((rgba * 255).round().astype(np.uint8), mode="RGBA")
    if args.upscale != 1.0:
        out = out.resize((round(out.width * args.upscale), round(out.height * args.upscale)), Image.LANCZOS)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.save(args.output)
    print(f"wrote {args.output} ({out.width}x{out.height})")

    if args.preview:
        stem = args.output.with_suffix("")
        for name, colour in (("white", (255, 255, 255, 255)), ("black", (0, 0, 0, 255))):
            path = Path(f"{stem}_on_{name}.png")
            composite(out, colour).save(path)
            print(f"wrote {path}")


if __name__ == "__main__":
    main()
