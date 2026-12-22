# Gabungkan gambar lembar tempat jadi satu gambar berlabel → out/lembar-tempat.jpg (dipanggil render.py).
import json, os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
from sheet import font
D = os.path.join(HERE, '..', 'out', 'lembar_tempat')
OUT = os.path.join(HERE, '..', '..', 'out', 'lembar-tempat.jpg')
PANELS = json.load(open(os.path.join(D, 'panels.json'), encoding='utf-8'))
PW, PH, GAP, TOP = 720, 1280, 24, 96
sheet = Image.new('RGB', (len(PANELS) * PW + (len(PANELS) + 1) * GAP, TOP + PH + GAP), (246, 243, 238)); d = ImageDraw.Draw(sheet)
d.text((32, 22), 'Lembar tempat (bentuk video tegak 9:16)', font=font(46, 800), fill=(30, 33, 37))
for i, (name, label) in enumerate(PANELS):
    im = Image.open(os.path.join(D, name + '.png')).convert('RGB').resize((PW, PH), Image.LANCZOS)
    x = GAP + i * (PW + GAP); sheet.paste(im, (x, TOP))
    f = font(30); w = d.textlength(label, font=f)
    d.rounded_rectangle((x + 18, TOP + 18, x + 50 + w, TOP + 68), 14, fill=(255, 255, 255))
    d.text((x + 34, TOP + 25), label, font=f, fill=(30, 33, 37))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sheet.save(OUT, quality=90); print('ok', os.path.abspath(OUT))
