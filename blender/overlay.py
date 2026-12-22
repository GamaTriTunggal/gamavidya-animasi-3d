# Dasar tempelan 2D di atas bingkai render: huruf, bayangan, dan muncul-hilang halus.
# Dipakai post_episode.py dan skrip pasca-render tiap video (python sistem, bukan Blender).
import os
from PIL import Image, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, '..', 'engine', 'PlusJakartaSans.ttf')


def font(size, weight=800):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def _shadow(img, r=18, alpha=90, dy=14):
    sh = Image.new('RGBA', (img.width + 80, img.height + 80), (0, 0, 0, 0))
    a = img.split()[-1].point(lambda v: v * alpha // 255)
    blk = Image.new('RGBA', img.size, (0, 0, 0, 255)); blk.putalpha(a)
    sh.paste(blk, (40, 40 + dy), blk)
    sh = sh.filter(ImageFilter.GaussianBlur(r))
    sh.alpha_composite(img, (40, 40))
    return sh


def ease_out(p): return 1 - (1 - p) ** 3


def win(t, a, b, fi=.2, fo=.2):
    up = ease_out(min(1, max(0, (t - a) / fi)))
    down = 1 - min(1, max(0, (t - (b - fo)) / fo)) ** 3
    return max(0, min(up, down))
