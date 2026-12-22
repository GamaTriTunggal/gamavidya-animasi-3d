# Periksa hasil suara tanpa mendengar: transkrip audio lewat Gemini, untuk memastikan yang diucapkan = naskah
# (arahan gaya tidak ikut terbaca, kata tidak hilang). python3 voice/check.py berkas.wav ...
import base64, json, sys, time, urllib.error, urllib.request
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from tts import _key

# model lama (2.5) sudah ditutup untuk pengguna baru; jatah gratis = 20 permintaan/hari PER MODEL → bergiliran
MODELS = ('gemini-3.8-flash', 'gemini-3.5-flash', 'gemini-flash-lite-latest', 'gemini-3.5-flash-lite', 'gemini-3.1-flash-lite')


def transcribe(path, strict=False):
    data = base64.b64encode(open(path, 'rb').read()).decode()
    ask = ('Tuliskan SEMUA kata yang terdengar di audio ini dari awal sampai akhir, persis, dalam satu paragraf. '
           'Jangan meringkas, jangan menghilangkan bagian mana pun, tanpa penanda waktu, tanpa komentar.')
    if not strict:
        ask += ' Setelah itu di baris baru tulis: NADA: <satu kalimat tentang nada/watak suara>.'
    body = {'contents': [{'parts': [{'inlineData': {'mimeType': 'audio/wav', 'data': data}}, {'text': ask}]}]}
    last = None
    for m in MODELS:
        req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',
                                     data=json.dumps(body).encode(), method='POST',
                                     headers={'x-goog-api-key': _key(), 'Content-Type': 'application/json'})
        for attempt in range(6):   # jatah gratis membatasi permintaan per menit → tunggu lalu ulang bila 429
            try:
                d = json.load(urllib.request.urlopen(req, timeout=180))
                return d['candidates'][0]['content']['parts'][0]['text'].strip()
            except urllib.error.HTTPError as e:
                last = e; body = e.read().decode(errors='replace')
                if 'PerDay' in body: break                     # jatah harian model ini habis → model berikutnya
                if e.code in (429, 500, 503): time.sleep(20 * (attempt + 1)); continue
                break
            except Exception as e:
                last = e; break
    raise RuntimeError(f'transkrip gagal: {last}')


if __name__ == '__main__':
    for p in sys.argv[1:]:
        print(p, '→', transcribe(p).replace('\n', ' | '))
