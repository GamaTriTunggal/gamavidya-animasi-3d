# Pasca-render video latihan ebook "Catat yang dicari": judul kecil (masalahnya), gelembung ucapan «Nama - Peran» di
# ucapan pertama tiap tokoh, semboyan di halaman buku, efek suara, lalu sampul (out/latihan01-sampul.jpg). Tanpa kartu
# penutup (ini contoh untuk pembaca).
#   python3 scenes/post_latihan01.py   (butuh blender/out/latihan01-raw.mp4 + out/latihan01/voice-mix.wav; biasanya lewat render.py)
#   TEST=detik,detik → contoh bingkai (di atas render bila ada)
import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from PIL import Image
from overlay import win, HERE
from post_episode import ROOT, W, H, NAME, BUBBLE, chip, caption, caption_variants, place_bubbles, paste, Sfx, stream, cover

# warna gelembung: celemek kuning Bu Ratna, lengan biru tua kaus Dimas (teks tetap kontras)
BUBBLE['ratna'] = ((233, 184, 82), (92, 56, 8), (24, 18, 10))
BUBBLE['dimas'] = ((47, 75, 124), (198, 216, 244), (255, 255, 255))
NAME['ratna'], NAME['dimas'] = 'Ratna', 'Dimas'
TL = json.load(open(os.path.join(HERE, 'data', 'latihan01_timeline.json')))
FPS, END = TL['fps'], TL['end']
L = {x['n']: (x['start'], x['start'] + x['dur']) for x in TL['lines']}
SHOT_RATNA, SHOT_NOTE, STROKE = TL['shot_ratna'], TL['shot_note'], TL['stroke']
INK, GREEN = (18, 20, 26), (11, 127, 88)

TITLE = chip('Barang dicari, tapi habis', bg=INK, size=48)            # judul = masalahnya
# semboyan dua baris: satu baris (±980 px) masuk ke area tombol kanan aplikasi (zona aman sampai x 950). Letaknya di
# bagian halaman yang masih kosong, di bawah «Baterai jam»: di bagian atas, kamera yang pelan-pelan maju membuat semboyan
# menutupi tulisan «Dicari, tapi habis:» sejak detik ±14.
SLOGAN1, SLOGAN2 = chip('Catat yang dicari,', bg=GREEN, size=48), chip('bukan cuma yang terjual.', bg=GREEN, size=48)
SLOGAN_Y = 1130
ITEMS = [(TITLE, None, 250, -.3, SHOT_RATNA),
         (SLOGAN1, None, SLOGAN_Y, SHOT_NOTE + .35, END + 1),
         (SLOGAN2, None, SLOGAN_Y + 95, SHOT_NOTE + .55, END + 1)]
ROLE = dict(dimas='Pembeli', ratna='Pemilik warung')
LABEL, _seen = {}, set()
for x in TL['lines']:
    w = x['who']; LABEL[x['n']] = NAME[w] if w in _seen else f'{NAME[w]} - {ROLE[w]}'; _seen.add(w)
# gelembung tetap tampil 0,35 dtk sesudah ucapan selesai, tapi tidak ikut ke bidikan halaman buku: di sana ia menutupi
# tulisan «Dicari, tapi habis:»
CAPS = [(caption(x['who'], x['caption'], LABEL[x['n']]), x['n'], x['start'] - .05,
         min(x['start'] + x['dur'] + .35, SHOT_NOTE) if x['start'] < SHOT_NOTE else x['start'] + x['dur'] + .35)
        for x in TL['lines']]
OVER = [((W - img.width) // 2 if x is None else x, y, ((W - img.width) // 2 if x is None else x) + img.width, y + img.height, a, b)
        for img, x, y, a, b in ITEMS]
_var = {x['n']: caption_variants(x['who'], x['caption'], LABEL[x['n']]) for x in TL['lines']}
POS = place_bubbles([(n, _var[n], a, b) for img, n, a, b in CAPS], os.path.join(HERE, 'out', 'latihan01', 'boxes.json'), OVER,
                    props=('halaman_kanan_1',))


def frame(im, t):
    base = im.convert('RGBA')
    for img, x, y, a, b in ITEMS: paste(base, img, x, y, win(t, a, b, .25, .25))
    for img, n, a, b in CAPS:
        k = win(t, a, b, .12, .15)
        if k > 0:
            x, y, im_ = POS[n]; paste(base, im_, x, y, k)   # zona aman + tidak menutup wajah/tangan
    return base


RAW = os.path.join(HERE, 'out', 'latihan01-raw.mp4')


def raw_frame(sec):
    p = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', str(sec), '-i', RAW, '-frames:v', '1', '-vf', f'scale={W}:{H}',
                        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
    return Image.frombytes('RGB', (W, H), p.stdout)


if os.environ.get('TEST'):
    have = os.path.exists(RAW)
    for sec in [float(x) for x in os.environ['TEST'].split(',')]:
        src = raw_frame(sec) if have else Image.new('RGB', (W, H), (120, 110, 100))
        frame(src, sec).convert('RGB').save(os.path.join(HERE, 'out', f'latihan01-test-{sec:05.1f}.png'))
    sys.exit(0)
sfx = Sfx(END)
O = Sfx.ogg
for at in (.05, .58): sfx.mix(O('rpg-audio/Audio/footstep0%d.ogg' % (1 if at < .3 else 3)), at, .3)   # Dimas melangkah masuk
sfx.mix(O('interface-sounds/Audio/scratch_002.ogg'), STROKE - .08, .35)                           # garis hitungan ke-4
sfx.mix(O('rpg-audio/Audio/bookFlip2.ogg'), SHOT_NOTE, .35)
sfx.mix(O('interface-sounds/Audio/pluck_001.ogg'), SHOT_NOTE + .35, .4)                          # semboyan
SFX = os.path.join(HERE, 'out', 'latihan01-sfx.wav'); sfx.save(SFX)
stream(RAW, os.environ.get('OUT', os.path.join(ROOT, 'out', 'latihan01-catat-yang-dicari.mp4')),
       os.path.join(ROOT, 'out', 'latihan01', 'voice-mix.wav'), SFX, FPS, END, frame, (0, 0))
# sampul: satu bingkai render + judul besar di pita tengah-bawah (tetap terlihat saat grid profil memotongnya jadi 3:4)
cover(raw_frame(3.0), None, 'Barang dicari,\ntapi habis', os.path.join(ROOT, 'out', 'latihan01-sampul.jpg'), label='VIDEO LATIHAN')
