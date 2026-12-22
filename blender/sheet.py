# Penyusun lembar tinjauan (python sistem + PIL): satu bidikan utama, dua bidikan di kanan, satu baris di bawah.
import os
from PIL import Image, ImageDraw, ImageFont
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'PlusJakartaSans.ttf')


def font(sz, w=700):
    f = ImageFont.truetype(FONT, sz)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f


def compose(src, out, title, hero, side, bottom, W=2400, TOP=96, HB=600):
    sheet = Image.new('RGB', (W, TOP + 900 + HB), (246, 243, 238)); d = ImageDraw.Draw(sheet)
    d.text((32, 22), title, font=font(46, 800), fill=(30, 33, 37))

    def put(name, box, label):
        im = Image.open(os.path.join(src, name + '.png')).convert('RGB')
        # isi kotak tanpa mengubah perbandingan sisi (dipotong di tengah, tidak diregangkan)
        k = max(box[2] / im.width, box[3] / im.height); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x0, y0 = (im.width - box[2]) // 2, (im.height - box[3]) // 2; im = im.crop((x0, y0, x0 + box[2], y0 + box[3]))
        sheet.paste(im, box[:2]); f = font(30); w = d.textlength(label, font=f)
        d.rounded_rectangle((box[0] + 18, box[1] + 18, box[0] + 50 + w, box[1] + 68), 14, fill=(255, 255, 255))
        d.text((box[0] + 34, box[1] + 25), label, font=f, fill=(30, 33, 37))
    put(hero[0], (0, TOP, 1600, 900), hero[1])
    for i, (n, lab) in enumerate(side):
        put(n, (1600, TOP + i * 450, W - 1600, 450), lab)
    bw = W // len(bottom)
    for i, (n, lab) in enumerate(bottom):
        put(n, (i * bw, TOP + 900, bw, HB), lab)
    sheet.save(out, quality=90); print('ok', os.path.abspath(out))
