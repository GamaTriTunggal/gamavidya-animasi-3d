# Alat bersama pasca-render: gelembung ucapan, keping label, putar mundur ala kaset, sampul, efek suara, dan pengaliran
# bingkai lewat pipa ffmpeg (tanpa ribuan PNG).
import array, math, os, random, subprocess, wave
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
from overlay import font, _shadow, HERE

ROOT = os.path.join(HERE, '..')
W, H, RATE = 1080, 1920, 48000
NAME = {}   # nama di gelembung per tokoh, diisi skrip pasca tiap video: NAME['ratna'] = 'Ratna'
KEN = os.path.join(ROOT, 'assets', 'sfx-kenney')


def chip(text, bg=(18, 20, 26), fg=(255, 255, 255), size=40):
    f = font(size, 800); w = int(f.getlength(text)) + 56; h = size + 34
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=bg + (235,)); d.text((28, 14), text, font=f, fill=fg)
    return _shadow(im, r=12, alpha=70, dy=8)


# Warna gelembung ucapan per tokoh: (latar, warna nama, warna teks). Diisi skrip pasca tiap video, sewarna dengan baju
# tokohnya; tokoh yang tidak diisi memakai NEUTRAL. Teks gelap di latar terang supaya tetap terbaca.
BUBBLE = {}
NEUTRAL = ((246, 244, 240), (96, 102, 110), (18, 20, 26))               # putih gading


# Zona aman Reels/TikTok di bingkai 1080×1920. Di luar zona ini aplikasi menimpa video: atas = judul "Reels"/kamera, bawah ±480 px = nama akun,
# caption, audio; kanan ±120 px = tombol suka/komentar/kirim/simpan. Gelembung ucapan WAJIB lewat cap_pos().
SAFE_TOP, SAFE_BOTTOM, SAFE_LEFT, SAFE_RIGHT = 230, 1420, 60, 950


def cap_pos(img, y=None):
    """Letak gelembung ucapan di zona aman: rata tengah di antara SAFE_LEFT..SAFE_RIGHT (menjauhi tombol kanan),
    alas gelembung tidak pernah lewat SAFE_BOTTOM. y = keinginan adegan (dipakai bila masih aman), None = alas di batas."""
    x = max(SAFE_LEFT, (SAFE_LEFT + SAFE_RIGHT - img.width) // 2)
    top = SAFE_BOTTOM - img.height
    return x, top if y is None else max(SAFE_TOP, min(y, top))


def place_bubbles(lines, boxes_path, overlays=(), fixed=None, props=()):
    """Letak tiap gelembung ucapan supaya tidak menutup wajah. lines = [(kunci, gambar, t0, t1)].
    boxes_path = JSON export_screen_boxes (kotak kepala & benda per bingkai). Untuk tiap baris dicoba semua letak di zona
    aman (kiri/tengah/kanan × tinggi tiap 10 px) dan dipilih yang paling sedikit menutup: wajah (dahi ke dagu, bobot 6),
    rambut (bobot 1), benda penting `props` (bobot 3), tulisan lain `overlays` = [(x0, y0, x1, y1, t0, t1)] (bobot 4).
    Seri skor → yang lebih bawah. lines boleh berisi beberapa gambar per baris (caption_variants), dipilih yang terbaik.
    fixed = {kunci: (x, y)} untuk baris di atas kartu (adegan kabur). → {kunci: (x, y, gambar)}"""
    import json
    d = json.load(open(boxes_path)); fps, B = d['fps'], {int(k): v for k, v in d['boxes'].items()}
    frames = sorted(B)
    def area(a, b):
        w = min(a[2], b[2]) - max(a[0], b[0]); h = min(a[3], b[3]) - max(a[1], b[1])
        return w * h if w > 0 and h > 0 else 0
    out = {}
    for key, imgs, t0, t1 in lines:
        imgs = imgs if isinstance(imgs, (list, tuple)) else [imgs]
        if fixed and key in fixed: out[key] = fixed[key] + (imgs[0],); continue
        fs = [f for f in frames if t0 <= (f - 1) / fps <= t1] or [min(frames, key=lambda f: abs((f - 1) / fps - t0))]
        obst = []
        for f in fs:
            for k, (x0, y0, x1, y1) in B[f].items():
                x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
                if x1 <= x0 or y1 <= y0: continue
                if k in props or '.hand' in k: obst.append(((x0 - 16, y0 - 16, x1 + 16, y1 + 16), 3)); continue   # benda & tangan
                cut = y0 + (y1 - y0) * .3                       # atas 30% kotak kepala = rambut
                obst.append(((x0 - 20, cut, x1 + 20, y1 + 24), 6)); obst.append(((x0, y0, x1, cut), 1))
        ov = [((a, b, c, e), 4) for a, b, c, e, s0, s1 in overlays if s0 < t1 and s1 > t0]
        best = None
        for vi, img in enumerate(imgs):
            w, h = img.size
            for x in (SAFE_LEFT, max(SAFE_LEFT, (SAFE_LEFT + SAFE_RIGHT - w) // 2), max(SAFE_LEFT, SAFE_RIGHT - w)):
                for y in range(SAFE_TOP, SAFE_BOTTOM - h + 1, 10):
                    r = (x, y, x + w, y + h)
                    sc = sum(area(r, o) * wt for o, wt in obst) / max(1, len(fs)) + sum(area(r, o) * wt for o, wt in ov)
                    sc += (SAFE_BOTTOM - h - y) * .5 + vi * 2000     # sedikit lebih suka posisi bawah & gelembung lebar
                    if best is None or sc < best[0]: best = (sc, (x, y, img))
        out[key] = best[1]
    return out


def caption(who, text, label=None, maxw=760):
    """Teks ucapan (banyak penonton tanpa suara): nama + kalimat di gelembung berwarna tokoh. Letakkan dengan cap_pos() atau
    place_bubbles(). label = ganti nama di gelembung, mis. «Dimas - Pembeli» di ucapan pertamanya."""
    bg, name_c, text_c = BUBBLE.get(who, NEUTRAL)
    fn, ft = font(38, 800), font(54, 700)
    rows, cur = [], ''
    for w_ in text.split():
        t = (cur + ' ' + w_).strip()
        if ft.getlength(t) > maxw: rows.append(cur); cur = w_   # maxw 760 = gelembung ≤ ±830 px: muat di antara SAFE_LEFT..SAFE_RIGHT
        else: cur = t
    rows.append(cur)
    name = label or NAME[who]
    w = int(max(max(ft.getlength(r) for r in rows), fn.getlength(name))) + 72
    h = 30 + 50 + len(rows) * 70 + 22
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 34, fill=bg + (238,))
    d.text((36, 26), name, font=fn, fill=name_c)
    for i, r in enumerate(rows): d.text((36, 80 + i * 70), r, font=ft, fill=text_c)
    return _shadow(im, r=12, alpha=60, dy=6)


def caption_variants(who, text, label=None):
    """Beberapa lebar gelembung untuk satu ucapan (lebar → 1 baris, sempit → lebih banyak baris); place_bubbles memilih
    yang paling sedikit menutup wajah, tangan, dan benda penting."""
    out = []
    for mw in (760, 600, 470):
        im = caption(who, text, label, mw)
        if not out or im.size != out[-1].size: out.append(im)
    return out


def thought(text, size=64):
    """Gelembung pikiran (teks + tiga bulatan kecil ke bawah)."""
    f = font(size, 800); w = int(f.getlength(text)) + 90; h = size + 60
    im = Image.new('RGBA', (w, h + 70), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=(255, 255, 255, 250)); d.text((45, 26), text, font=f, fill=(18, 20, 26))
    for i, r in enumerate((16, 11, 7)): d.ellipse((60 + i * 22 - r, h + 8 + i * 20 - r, 60 + i * 22 + r, h + 8 + i * 20 + r), fill=(255, 255, 255, 250))
    return _shadow(im, r=14, alpha=90, dy=10)


def paste(base, img, x, y, k, rise=30):
    if k <= .001: return
    s = .94 + .06 * k
    im = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
    im.putalpha(im.split()[-1].point(lambda v: int(v * k)))
    x = (W - img.width) // 2 if x is None else x
    base.alpha_composite(im, (int(x + (img.width - im.width) / 2), int(y + (1 - k) * rise)))


def card(im, box, width):
    """Potongan layar (kotak CSS ×2 pada potretan 2×) → kartu bersudut bulat berbayang, lebar `width`."""
    x, y, w, h = box
    crop = im.crop((2 * x, 2 * y, 2 * (x + w), 2 * (y + h)))
    crop = crop.resize((width, int(width * h / w)), Image.LANCZOS)
    c = Image.new('RGBA', (crop.width + 16, crop.height + 16), (255, 255, 255, 255)); c.paste(crop, (8, 8))
    m = Image.new('L', c.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 26, fill=255); c.putalpha(m)
    return _shadow(c, r=22, alpha=120, dy=16), width / w


def blur_bg(im, k):
    bg = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(22))).enhance(.45).convert('RGBA')
    return bg if k >= 1 else Image.blend(im.convert('RGBA'), bg, k)


# Tulisan di layar putar mundur dan letaknya (di bawah batas atas zona aman); skrip pasca tiap video boleh menggantinya,
# mis. PE.REWIND_LABEL = '◀◀  Coba diulang'.
REWIND_LABEL, REWIND_XY = '◀◀  PUTAR ULANG', (70, 250)


def vhs(im, t):
    rnd = random.Random(int(t * 1000))
    im = ImageEnhance.Color(im).enhance(.55)
    r, g, b = im.split()
    r = r.transform(r.size, Image.AFFINE, (1, 0, 7, 0, 1, 0)); b = b.transform(b.size, Image.AFFINE, (1, 0, -7, 0, 1, 0))
    im = Image.merge('RGB', (r, g, b))
    for _ in range(5):
        y = rnd.randint(0, H - 60); hgt = rnd.randint(8, 50); dx = rnd.randint(-40, 40)
        band = im.crop((0, y, W, y + hgt)); im.paste(band, (dx, y))
    sl = Image.new('L', (W, H), 0); d = ImageDraw.Draw(sl)
    for y in range(0, H, 6): d.line((0, y, W, y), fill=60)
    im = Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), im, sl)
    ImageDraw.Draw(im).text(REWIND_XY, REWIND_LABEL, font=font(84, 800), fill=(255, 255, 255))
    return im


def cover(im, episode, title, out, sub=None, size=150, label=None):
    """Sampul Reels 1080×1920 dari satu bingkai render; title boleh berisi \\n. Teks di pita y 1000–1600: aman dari
    potongan 3:4 grid profil (y 240–1680) dan 4:5 beranda (y 285–1635)."""
    base = im.convert('RGBA')
    grad = Image.new('L', (1, H)); grad.putdata([int(215 * min(1, max(0, (y - 820) / 380))) for y in range(H)])
    base.alpha_composite(Image.merge('RGBA', [Image.new('L', (W, H), 0)] * 3 + [grad.resize((W, H))]))
    d = ImageDraw.Draw(base); green = (11, 127, 88)
    f = font(46, 800); txt = label or f'EPISODE {episode}'; w = f.getlength(txt) + 70
    d.rounded_rectangle(((W - w) / 2, 1010, (W + w) / 2, 1092), 41, fill=green)
    d.text(((W - f.getlength(txt)) / 2, 1024), txt, font=f, fill=(255, 255, 255))
    ft = font(size, 800); lh = int(size * 1.13)
    for i, row in enumerate(title.split('\n')):
        d.text(((W - ft.getlength(row)) / 2, 1120 + lh * i), row, font=ft, fill=(255, 255, 255))
    if sub:
        fs = font(56, 700); d.text(((W - fs.getlength(sub)) / 2, 1140 + lh * (title.count('\n') + 1)), sub, font=fs, fill=(235, 238, 236))
    base.convert('RGB').save(out, quality=94)
    print('ok', os.path.abspath(out))


class Sfx:
    def __init__(self, end):
        self.buf = array.array('h', bytes(2 * RATE * int(end + 1)))

    def mix(self, samples, at, gain=1.0):
        o = int(at * RATE)
        for i, v in enumerate(samples):
            j = o + i
            if j < len(self.buf): self.buf[j] = max(-32768, min(32767, self.buf[j] + int(v * gain)))

    @staticmethod
    def ogg(rel):
        p = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', os.path.join(KEN, rel), '-f', 's16le', '-ac', '1', '-ar', str(RATE), '-'],
                           capture_output=True, check=True)
        return array.array('h', p.stdout)

    @staticmethod
    def rewind(dur):   # kaset diputar mundur: desis + nada menurun
        rnd = random.Random(3); n = int(dur * RATE); out = []
        for i in range(n):
            p = i / n; fr = 900 - 600 * p
            out.append(int(3500 * math.sin(2 * math.pi * fr * i / RATE * (1 + 3 * p)) + rnd.uniform(-2500, 2500) * (1 - .4 * p)))
        return out

    def save(self, path):
        with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(self.buf.tobytes())


def stream(raw, out, voice, sfx, fps, end, frame_fn, rewind, cuts=()):
    """Bingkai render → frame_fn(gambar, t, ambil_bingkai_lama) → MP4 bersuara. Putar mundur memakai bingkai yang sudah lewat:
    rewind = (mulai, selesai) mundur sampai detik 0, atau (mulai, selesai, detik tujuan).
    cuts = detik potongan bidikan pada render lama (rana di tengah bingkai): bingkai pertama tiap bidikan berbayang campuran
    dua bidikan, diganti bingkai sesudahnya. Render sejak kit.setup_render memakai rana START tidak membutuhkannya."""
    N = int(fps * end); R0, R1 = rewind[:2]; RT = rewind[2] if len(rewind) > 2 else 0.0
    src_of = lambda t: max(0, int(fps * (R0 - (R0 - RT) * (t - R0) / (R1 - R0))))   # bingkai lama yang tampil pada detik t
    cut_frames = {math.ceil(c * fps - 1e-6) for c in cuts}
    if os.environ.get('STILLS'):   # STILLS=1.0,52.8 → PNG bingkai jadi pada detik itu saja (contoh sebelum proses penuh)
        want = {int(float(x) * fps): x for x in os.environ['STILLS'].split(',')}
        dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-i', raw, '-vf', f'scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
        fb, last = W * H * 3, None
        for i in range(max(want) + 1):
            buf = dec.stdout.read(fb)
            im = Image.frombytes('RGB', (W, H), buf) if len(buf) == fb else last; last = im
            if i in want:
                p = os.path.join(os.path.dirname(os.path.abspath(out)), f'{os.path.splitext(os.path.basename(out))[0]}-still-{want[i]}.png')
                frame_fn(im, i / fps).convert('RGB').save(p); print('ok', p)
        dec.kill(); return
    dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-i', raw, '-vf', f'scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
                            '-i', voice, '-i', sfx, '-filter_complex', '[1:a]volume=1.0[v];[2:a]volume=0.55[s];[v][s]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
                            '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-preset', 'slow', '-crf', '19', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', '-b:a', '160k', '-t', str(end), '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    # bingkai lama yang akan dipakai: dihitung dari detik yang sama persis dengan putaran di bawah (beda pembulatan = satu
    # bingkai terlewat, terlihat sebagai kedipan). (0, 0) = tanpa putar ulang
    need = {src_of(i / fps): None for i in range(N) if R0 <= i / fps < R1}
    fb, last, ahead = W * H * 3, None, None
    for i in range(N):
        t = i / fps
        buf, ahead = (ahead, None) if ahead is not None else (dec.stdout.read(fb), None)
        if i in cut_frames:
            nxt = dec.stdout.read(fb)
            if len(nxt) == fb: buf = ahead = nxt
        if len(buf) < fb: buf = last.tobytes() if last else bytes(fb)
        im = Image.frombytes('RGB', (W, H), buf); last = im
        if i in need: need[i] = im.copy()
        if R0 <= t < R1:
            src = src_of(t)
            base = vhs(need.get(src) or im, t).convert('RGBA')
        else:
            base = frame_fn(im, t)
        enc.stdin.write(base.convert('RGB').tobytes())
        if i % 150 == 0: print(f'{t:5.1f} dtk', flush=True)
    enc.stdin.close(); enc.wait(); dec.kill()
    print('ok', os.path.abspath(out))
