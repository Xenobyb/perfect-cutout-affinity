#!/usr/bin/env python3
"""place: put a cut-out on a background like a professional compositor (prototype).

Steps (each can be switched off):
  edge    : 0.4 px alpha soften + tiny choke, so edges are not razor-cut
  match   : tone/colour match the subject toward the background (LAB, partial strength)
  wrap    : light wrap, background light bleeding over the subject's edges (screen blend)
  shadow  : soft ambient shadow behind + contact shadow at the base
  grain   : match the background's noise/grain so the subject is not "too clean"
  blacks  : match black point, the subject's darkest tones take the background's shadow colour
  light   : light direction, the side facing the bright part of the background is brighter
  unify   : one final grade over the whole frame (contrast, vignette, shared grain)
"""
import argparse
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage


def to_lab(rgb):  # rgb 0..1 -> rough LAB via skimage
    from skimage.color import rgb2lab
    return rgb2lab(rgb)


def from_lab(lab):
    from skimage.color import lab2rgb
    return np.clip(lab2rgb(lab), 0, 1)


def blur(a, s):
    return ndimage.gaussian_filter(a, sigma=s) if a.ndim == 2 else np.dstack(
        [ndimage.gaussian_filter(a[..., c], sigma=s) for c in range(a.shape[2])])


def place(fg_rgba, bg, x, y, steps, strength=1.0):
    bg = bg.astype(np.float64)
    H, W = bg.shape[:2]
    fg = np.zeros((H, W, 3)); al = np.zeros((H, W))
    h, w = fg_rgba.shape[:2]
    fg[y:y + h, x:x + w] = fg_rgba[..., :3]; al[y:y + h, x:x + w] = fg_rgba[..., 3]
    sub_h = h

    if "edge" in steps:
        al = np.clip((blur(al, 0.4) - 0.04) / 0.96, 0, 1)

    # graphic background (flat brand colour / gradient) vs photo background
    # colour spread: a brand gradient is ~0.05, a real photo (even blurred) is well above 0.1
    spread = float(bg.reshape(-1, 3).std(0).mean())
    graphic = spread < 0.09
    k_l, k_ab, k_wrap = (0.10, 0.06, 0.30) if graphic else (0.30, 0.35, 0.55)

    if "match" in steps:
        m = al > 0.5
        lf, lb = to_lab(fg), to_lab(bg)
        out = lf.copy()
        # luminance: move mean toward background, keep contrast; colour cast: shift a/b.
        # On a graphic background only a whisper, so skin keeps its true colour.
        out[..., 0] = lf[..., 0] + k_l * strength * (lb[..., 0].mean() - lf[..., 0][m].mean())
        for c in (1, 2):
            out[..., c] = lf[..., c] + k_ab * strength * (lb[..., c].mean() - lf[..., c][m].mean())
        fg = from_lab(out)

    m = al > 0.5
    if "blacks" in steps and m.any():
        # match black point: the subject's darkest tones take on the background's shadow colour
        lum_bg = bg.mean(2)
        bg_dark = bg[lum_bg <= np.percentile(lum_bg, 2)].mean(0)
        fg_dark = np.percentile(fg[m], 2, axis=0)
        kb = 0.35 if graphic else 0.5
        t = np.clip(kb * strength * bg_dark - fg_dark, 0, 0.2)
        fg = t + fg * (1 - t)

    if "light" in steps and m.any():
        # light direction: brighter side of the background lights that side of the subject
        lum_bg = bg.mean(2)
        wts = np.clip(lum_bg - np.percentile(lum_bg, 60), 0, None)
        yy, xx = np.mgrid[0:H, 0:W]
        if wts.sum() > 0:
            ly, lx = (wts * yy).sum() / wts.sum(), (wts * xx).sum() / wts.sum()
            sy, sx = ndimage.center_of_mass(m)
            v = np.array([ly - sy, lx - sx]); n = np.linalg.norm(v)
            if n > 1:
                v /= n
                ys, xs = np.nonzero(m)
                proj = ((yy - sy) * v[0] + (xx - sx) * v[1])
                span = max(np.abs(proj[m]).max(), 1)
                g = np.clip(proj / span, -1, 1)
                k = (0.07 if graphic else 0.10) * strength
                fg = np.clip(fg * (1 + k * g)[..., None], 0, 1)

    comp_bg = bg.copy()
    if "shadow" in steps:
        # ambient shadow: blurred silhouette, offset down-right, low opacity
        sh = blur(np.roll(np.roll(al, int(sub_h * .015), 0), int(sub_h * .01), 1), sub_h * .03)
        # contact shadow: silhouette base squashed, darker, tight
        base_rows = np.where(al.max(1) > .5)[0]
        cs = np.zeros_like(al)
        if len(base_rows):
            yb = base_rows.max()
            band = al[max(0, yb - int(sub_h * .04)):yb + 1].max(0)
            cs[min(H - 1, yb):min(H, yb + int(sub_h * .02))] = band
            cs = blur(cs, sub_h * .008)
        dark = np.clip(0.28 * strength * sh + 0.45 * strength * cs, 0, 0.6)
        comp_bg = comp_bg * (1 - dark[..., None])

    if "wrap" in steps:
        r = max(2.0, sub_h * .012)
        bgb = blur(bg, r * 2)
        inner = al * (1 - blur(al, r))       # band just inside the edge
        inner = inner / (inner.max() + 1e-6)
        wrap_amt = k_wrap * strength * inner[..., None]
        fg = 1 - (1 - fg) * (1 - bgb * wrap_amt)   # screen blend

    if "grain" in steps:
        g = bg.mean(2)
        noise_bg = (g - ndimage.gaussian_filter(g, 1.2)).std()
        f = fg.mean(2)
        noise_fg = (f - ndimage.gaussian_filter(f, 1.2))[al > .5].std() if (al > .5).any() else 0
        add = np.sqrt(max(noise_bg ** 2 - noise_fg ** 2, 0))
        if add > 0:
            rng = np.random.default_rng(7)
            fg = np.clip(fg + rng.normal(0, add, fg.shape[:2])[..., None], 0, 1)

    out = np.clip(fg * al[..., None] + comp_bg * (1 - al[..., None]), 0, 1)

    if "unify" in steps:
        # one grade over the whole frame, so subject and background share the same "film"
        out = np.clip(0.5 + (out - 0.5) * 1.04, 0, 1)                      # gentle contrast
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        out = out * (1 - 0.12 * strength * np.clip(r - 0.55, 0, 1) ** 1.5)[..., None]   # vignette
        rng = np.random.default_rng(11)
        grain = ndimage.gaussian_filter(rng.normal(0, 1, (H, W)), 0.6)
        grain = grain / (grain.std() + 1e-6) * 0.005 * strength
        out = np.clip(out + grain[..., None], 0, 1)                        # shared fine grain
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cutout"); p.add_argument("background"); p.add_argument("output")
    p.add_argument("--height", type=float, default=0.85, help="subject height as fraction of background")
    p.add_argument("--x", type=float, default=0.5, help="subject centre x (fraction)")
    p.add_argument("--bottom", type=float, default=1.0, help="subject bottom y (fraction)")
    p.add_argument("--steps", default="edge,match,blacks,light,wrap,shadow,grain,unify")
    p.add_argument("--strength", type=float, default=1.0)
    a = p.parse_args()
    bg = np.asarray(Image.open(a.background).convert("RGB"), dtype=np.float64) / 255
    im = Image.open(a.cutout).convert("RGBA")
    H, W = bg.shape[:2]
    s = min(a.height * H / im.height, W / im.width)   # never wider than the background
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    fg = np.asarray(im, dtype=np.float64) / 255
    x = int(a.x * W - im.width / 2); y = int(a.bottom * H - im.height)
    x = max(0, min(W - im.width, x)); y = max(0, min(H - im.height, y))
    steps = set(s for s in a.steps.split(",") if s)
    out = place(fg, bg, x, y, steps, a.strength)
    Image.fromarray((out * 255).round().astype(np.uint8)).save(a.output)


if __name__ == "__main__":
    main()
