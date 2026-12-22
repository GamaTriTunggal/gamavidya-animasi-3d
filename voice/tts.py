# Suara tokoh lewat Gemini TTS (Google). Kunci API dibaca dari .local/gemini-key.txt (tidak pernah di-commit).
#   python3 voice/tts.py "teks" --voice Achird --style "ucapkan dengan ramah" -o out/x.wav
# Hasil disimpan di cache (out/voice-cache/) berdasarkan isi permintaan → naskah yang sama tidak dibayar dua kali.
import argparse, base64, hashlib, json, os, sys, time, urllib.error, urllib.request, wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
CACHE = os.path.join(ROOT, 'out', 'voice-cache')
MODELS = ('gemini-3.8-flash-tts', 'gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts')
RATE = 24000   # keluaran Gemini TTS: PCM 16-bit mono 24 kHz


def _key():
    path = os.path.join(ROOT, '.local', 'gemini-key.txt')
    key = open(path).read().strip() if os.path.exists(path) else ''
    if not key:
        sys.exit('Kunci Gemini belum ada. Simpan kunci dari aistudio.google.com di .local/gemini-key.txt (ebook bab 9).')
    return key


def _post(model, body):
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                                 data=json.dumps(body).encode(), method='POST',
                                 headers={'x-goog-api-key': _key(), 'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=120))


def pcm_from(data):
    """Isi inlineData → (PCM 16-bit mono, laju). Model bisa mengirim WAV utuh yang di ujungnya membawa
    potongan C2PA (sertifikat asal-usul AI, ±6 KB biner). Bila seluruhnya dianggap PCM, sertifikat itu terputar sebagai
    bunyi "zzzz" ±0,13 dtk di akhir tiap kalimat. Karena itu hanya potongan 'data' yang diambil."""
    if data[:4] != b'RIFF' or data[8:12] != b'WAVE':
        return data, RATE   # PCM mentah
    import struct
    i, rate, pcm = 12, RATE, None
    while i + 8 <= len(data):
        cid, size = data[i:i + 4], struct.unpack('<I', data[i + 4:i + 8])[0]
        body = data[i + 8:i + 8 + size]
        if cid == b'fmt ':
            ch, rate, bits = struct.unpack('<H', body[2:4])[0], struct.unpack('<I', body[4:8])[0], struct.unpack('<H', body[14:16])[0]
            if ch != 1 or bits != 16: raise RuntimeError(f'format suara tak terduga: {ch} kanal, {bits} bit')
        elif cid == b'data':
            pcm = body
        i += 8 + size + (size & 1)
    if pcm is None: raise RuntimeError('WAV tanpa potongan data')
    return pcm, rate


def repair_cache():
    """Bersihkan rekaman tersimpan yang terlanjur berisi WAV-di-dalam-WAV + C2PA (tanpa membuat ulang/membayar ulang)."""
    import glob
    fixed = 0
    for p in glob.glob(os.path.join(CACHE, '*.wav')):
        with wave.open(p) as w: frames = w.readframes(w.getnframes())
        if frames[:4] != b'RIFF': continue
        pcm, rate = pcm_from(frames)
        with wave.open(p, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
        fixed += 1
    return fixed


def prompt_for(text, style):
    # Arahan gaya dipisah dari naskah dengan format lengkap panduan Google (AUDIO PROFILE → THE SCENE → DIRECTOR'S NOTES →
    # TRANSCRIPT, label Inggris). Tanpa pemisah, atau dengan format yang lebih pendek, model kadang ikut MEMBACA arahannya
    # ("Director's notes, gaya bicara, ..."). check.py menangkapnya lewat transkrip.
    if not style:
        return text
    return (f'# AUDIO PROFILE: Pembicara\n## THE SCENE: Video pendek berbahasa Indonesia\n'
            f'### DIRECTOR\'S NOTES\nStyle: {style}.\nLanguage: Indonesian.\n#### TRANSCRIPT\n{text}')


_NUM = ['nol', 'satu', 'dua', 'tiga', 'empat', 'lima', 'enam', 'tujuh', 'delapan', 'sembilan', 'sepuluh', 'sebelas']


def _words(n):
    n = int(n)
    if n < 12: return _NUM[n]
    if n < 20: return _words(n - 10) + ' belas'
    if n < 100: return _words(n // 10) + ' puluh' + ('' if n % 10 == 0 else ' ' + _words(n % 10))
    if n < 200: return 'seratus' + ('' if n == 100 else ' ' + _words(n - 100))
    if n < 1000: return _words(n // 100) + ' ratus' + ('' if n % 100 == 0 else ' ' + _words(n % 100))
    if n < 2000: return 'seribu' + ('' if n == 1000 else ' ' + _words(n - 1000))
    return _words(n // 1000) + ' ribu' + ('' if n % 1000 == 0 else ' ' + _words(n % 1000))


def _norm(t):
    import re
    t = re.sub(r'\d+', lambda m: ' ' + _words(m.group()) + ' ', t.lower())
    t = re.sub(r'[^a-z ]', ' ', t).replace('rame', 'ramai')
    return ' '.join(t.split())


def matches(said, text):
    """Yang terucap = naskah? (kemiripan huruf ≥ 0,85 dan tidak ada tambahan panjang, mis. arahan ikut terbaca)"""
    import difflib
    a, b = _norm(said), _norm(text)
    return difflib.SequenceMatcher(None, a, b).ratio() >= .85 and len(a.split()) <= len(b.split()) * 1.25 + 1


def synth(text, voice, style='', out=None, model=None, verify=True, tries=4):
    """Kembalikan jalur berkas WAV. style = arahan cara bicara (bahasa biasa). verify: transkrip hasilnya dicek
    sama dengan naskah; bila tidak (arahan ikut terbaca, kata hilang), dibuat ulang — hanya hasil lulus yang disimpan."""
    prompt = prompt_for(text, style)
    body = {'contents': [{'parts': [{'text': prompt}]}],
            'generationConfig': {'responseModalities': ['AUDIO'],
                                 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': voice}}}}}
    os.makedirs(CACHE, exist_ok=True)
    h = hashlib.sha1(json.dumps([model or MODELS[0], body], sort_keys=True).encode()).hexdigest()[:16]
    cached = os.path.join(CACHE, f'{voice}-{h}.wav')
    tmp = cached + '.tmp.wav'
    for _try in range(tries if verify else 1):
        if os.path.exists(cached): break
        last = None
        for m in ([model] if model else MODELS):
            for attempt in range(5):
                try:
                    d = _post(m, body)
                    part = d['candidates'][0]['content']['parts'][0]['inlineData']
                    pcm, rate = pcm_from(base64.b64decode(part['data']))
                    with wave.open(tmp, 'wb') as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
                    break
                except urllib.error.HTTPError as e:
                    body_ = e.read().decode(errors='replace')
                    last = f'{m}: HTTP {e.code} {body_[:200]!r}'
                    if 'PerDay' in body_:
                        raise RuntimeError(f'jatah harian gratis {m} habis (20 permintaan/hari) — tunggu besok atau aktifkan penagihan')
                    if e.code in (429, 500, 503):
                        time.sleep(20 * (attempt + 1)); continue
                    break
                except (KeyError, IndexError) as e:
                    last = f'{m}: jawaban tanpa audio ({e})'; break
            if os.path.exists(tmp): break
        if not os.path.exists(tmp):
            raise RuntimeError(last)
        if verify:
            from check import transcribe
            said = transcribe(tmp, strict=True)
            if not matches(said, text):
                print(f'  ulang ({voice}): terucap "{said[:90]}"', file=sys.stderr, flush=True)
                os.remove(tmp); continue
        os.replace(tmp, cached)
    if not os.path.exists(cached):
        raise RuntimeError(f'{voice}: {tries}x hasil tidak sesuai naskah')
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(cached, 'rb') as a, open(out, 'wb') as b: b.write(a.read())
        return out
    return cached


if __name__ == '__main__':
    if sys.argv[1:] == ['--repair-cache']:
        print('dibersihkan:', repair_cache()); sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument('text'); ap.add_argument('--voice', required=True); ap.add_argument('--style', default='')
    ap.add_argument('-o', '--out'); ap.add_argument('--model')
    a = ap.parse_args()
    print(synth(a.text, a.voice, a.style, a.out, a.model))
