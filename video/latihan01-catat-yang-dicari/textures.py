# Tekstur video latihan ebook → blender/tex/latihan01_<kunci>.png: dua halaman buku catatan warung yang terbuka.
# Halaman kanan = daftar «Dicari, tapi habis» dengan garis hitungan; dua versi (baterai jam 3 garis / 4 garis) ditukar
# saat Bu Ratna menulis. Tulisan biru tinta, tiap baris sedikit miring supaya terbaca tulisan tangan.
#   python3 video/latihan01-catat-yang-dicari/textures.py
import os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, '..', '..', 'blender', 'tex')
FONT = os.path.join(HERE, '..', '..', 'engine', 'PlusJakartaSans.ttf')
W, H = 880, 1200                                               # satu halaman 22 × 30 cm
PAPER, RULE, MARGIN, INK = (250, 247, 238), (176, 202, 226), (232, 150, 150), (38, 62, 150)


def f(size, weight=600):
    ft = ImageFont.truetype(FONT, size)
    try: ft.set_variation_by_axes([weight])
    except Exception: pass
    return ft


def paper():
    im = Image.new('RGB', (W, H), PAPER); d = ImageDraw.Draw(im)
    for y in range(170, H - 40, 92): d.line((40, y, W - 40, y), fill=RULE, width=4)
    d.line((120, 40, 120, H - 40), fill=MARGIN, width=4)
    return im


def handwrite(im, xy, text, size, angle):
    """Tulisan di lapisan sendiri lalu diputar sedikit (tulisan tangan tidak pernah lurus sempurna)."""
    f_ = f(size); w = int(f_.getlength(text)) + 40
    lay = Image.new('RGBA', (w, size + 40), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((20, 10), text, font=f_, fill=INK + (255,))
    lay = lay.rotate(angle, resample=Image.BICUBIC, expand=True)
    im.paste(lay, xy, lay)


def tally(d, x, y, n):
    """Garis hitungan: garis tegak berjarak lebar (bukan titik/bulatan rapat), sedikit condong."""
    for i in range(n):
        d.line((x + i * 34, y, x + i * 34 + 8, y + 64), fill=INK, width=9)


def right_page(n):
    im = paper(); d = ImageDraw.Draw(im)
    handwrite(im, (140, 78), 'Dicari, tapi habis:', 62, 1.2)
    rows = [('Korek gas', 2), ('Gula aren', 1), ('Baterai jam', n)]
    for i, (name, k) in enumerate(rows):
        y = 168 + i * 184                                     # garis dasar tulisan tepat di garis buku
        handwrite(im, (140, y), name, 66, (-1.0, .8, -.6)[i])
        tally(d, 600, y + 24, k)
    return im


def left_page():
    im = paper()
    handwrite(im, (140, 78), 'Sabtu', 62, -1.0)
    return im


os.makedirs(TEX, exist_ok=True)
for n in (3, 4):
    right_page(n).save(os.path.join(TEX, f'latihan01_kanan{n}.png'))
left_page().save(os.path.join(TEX, 'latihan01_kiri.png'))
print('ok')
