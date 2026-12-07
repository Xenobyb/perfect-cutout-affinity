"""Small output helpers shared by cutout_plus.py and poster.py."""
import subprocess

from PIL import Image


def open_file(path):
    """Open a file in the default viewer (best effort, any OS)."""
    import os, platform
    try:
        if platform.system() == "Darwin":
            subprocess.run(["open", str(path)])
        elif platform.system() == "Windows":
            os.startfile(str(path))  # noqa: S606
        else:
            subprocess.run(["xdg-open", str(path)])
    except Exception:
        pass


def save_webp(png, webp, quality=92, lossless=False, exact_alpha=True):
    """WebP via cwebp when installed (sharper colour), else Pillow."""
    import shutil
    if shutil.which("cwebp"):
        cmd = ["cwebp", "-quiet", "-mt", "-m", "6"]
        if exact_alpha:
            cmd += ["-alpha_q", "100", "-exact"]
        cmd += ["-lossless"] if lossless else ["-q", str(quality), "-sharp_yuv"]
        subprocess.run(cmd + [str(png), "-o", str(webp)], check=True)
    else:
        Image.open(png).save(webp, "WEBP", quality=quality, lossless=lossless, exact=exact_alpha, method=6)
