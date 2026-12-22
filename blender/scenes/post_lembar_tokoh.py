# Gabungkan gambar lembar tokoh jadi satu gambar berlabel → out/lembar-tokoh.jpg (dipanggil render.py).
import glob, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
from sheet import compose
D = os.path.join(HERE, '..', 'out', 'lembar_tokoh')
OUT = os.path.join(HERE, '..', '..', 'out', 'lembar-tokoh.jpg')
LABELS = {}
with open(os.path.join(HERE, '..', 'example_cast.py'), encoding='utf-8') as f:   # tanpa bpy: label dibaca dari teksnya
    for line in f:
        if line.startswith('LABELS = '):
            LABELS = eval(line.split('=', 1)[1])
names = [os.path.basename(p)[5:-4] for p in sorted(glob.glob(os.path.join(D, 'face_*.png')), key=os.path.getmtime)]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
compose(D, OUT, 'Lembar tokoh', ('hero', ' · '.join(LABELS.get(n, n).split(' - ')[0] for n in names)),
        [('three', 'Tampak 3/4'), ('back', 'Tampak belakang')], [('face_' + n, LABELS.get(n, n)) for n in names])
