# Alat bersama per video: suara tiap baris naskah (Gemini TTS, dicek transkrip) dan jadwal waktu + gerak mulut.
#   synth_lines('latihan01', LINES)                         → out/latihan01/voice/NN-tokoh.wav, out/latihan01/lines.json
#   build_timeline('latihan01', START, END, REWIND, INSERTS) → out/latihan01/voice-mix.wav, blender/data/latihan01_timeline.json
import array, json, os, subprocess, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
sys.path.insert(0, HERE)
from voices import VOICES

FPS, RATE = 30, 48000
TEMPO = {}             # tempo khusus per tokoh, mis. {'ratna': 1.04}
DEFAULT_TEMPO = 1.08   # TTS bahasa Indonesia cenderung lambat untuk video pendek


def synth_lines(ep, lines):
    """lines: [(tokoh, naskah ucapan, suasana, teks layar opsional)] — teks layar boleh berangka (naskah ucapan berhuruf)."""
    from tts import synth
    out = os.path.join(ROOT, 'out', ep, 'voice'); os.makedirs(out, exist_ok=True)
    meta = []
    only = {int(x) for x in os.environ.get('ONLY', '').split(',') if x}   # ONLY=8,14: buat ulang baris itu saja; ONLY=0: teks layar saja
    old = {m['n']: m for m in json.load(open(os.path.join(ROOT, 'out', ep, 'lines.json')))} if only else {}
    for i, L in enumerate(lines, 1):
        who, text, mood = L[:3]; cap = L[3] if len(L) > 3 else text
        if only and i not in only:
            meta.append(dict(old[i], caption=cap)); continue
        voice, style, fx = VOICES[who]
        raw = synth(text, voice, f'{style}; {mood}')
        wav = os.path.join(out, f'{i:02d}-{who}.wav')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', raw, '-af',
                        'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
                        f'{fx + "," if fx else ""}loudnorm=I=-16:TP=-1.5,areverse,afade=t=in:d=0.03,areverse',   # ujung dilandaikan 30 ms (tanpa klik)
                        '-ar', '48000', '-ac', '1', wav], check=True)
        with wave.open(wav) as w: dur = w.getnframes() / w.getframerate()
        meta.append(dict(n=i, who=who, text=text, caption=cap, wav=os.path.relpath(wav, ROOT), dur=round(dur, 3)))
        print(f'{i:02d} {who:5s} {dur:4.2f}s  {text}', flush=True)
    json.dump(meta, open(os.path.join(ROOT, 'out', ep, 'lines.json'), 'w'), indent=1, ensure_ascii=False)
    return meta


def build_timeline(ep, start, end, rewind, inserts, extra=None, max_pause=None):
    """start: {nomor baris: detik mulai}. Gerak mulut: buka bila keras bingkai ≥ 22% puncak baris itu.
    max_pause (detik): jeda di dalam satu baris yang lebih panjang dari ini dipendekkan jadi sepanjang ini."""
    lines = json.load(open(os.path.join(ROOT, 'out', ep, 'lines.json')))
    out = os.path.join(ROOT, 'out', ep, 'voice-t'); os.makedirs(out, exist_ok=True)
    mix = array.array('h', bytes(2 * int(RATE * end)))
    data = dict(fps=FPS, end=end, rewind=rewind, inserts=inserts, lines=[], **(extra or {}))
    for L in lines:
        n, who = L['n'], L['who']
        src = os.path.join(ROOT, L['wav']); dst = os.path.join(out, f'{n:02d}-{who}.wav')
        squeeze = f'silenceremove=stop_periods=-1:stop_duration={max_pause}:stop_threshold=-40dB:stop_silence={max_pause},' if max_pause else ''
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', src, '-af', f'{squeeze}atempo={TEMPO.get(who, DEFAULT_TEMPO)}',
                        '-ar', str(RATE), '-ac', '1', dst], check=True)
        with wave.open(dst) as w: pcm = array.array('h', w.readframes(w.getnframes()))
        dur = len(pcm) / RATE; st = start[n]; off = int(st * RATE)
        for i, v in enumerate(pcm):
            j = off + i
            if j < len(mix): mix[j] = max(-32768, min(32767, mix[j] + v))
        hop = RATE // FPS
        env = [(sum(x * x for x in pcm[k:k + hop]) / max(1, len(pcm[k:k + hop]))) ** .5 for k in range(0, len(pcm), hop)]
        peak = max(env) or 1
        talk = [e >= .22 * peak for e in env]
        for k in range(1, len(talk) - 1):
            if not talk[k] and talk[k - 1] and talk[k + 1]: talk[k] = True
        data['lines'].append(dict(n=n, who=who, text=L['text'], caption=L.get('caption', L['text']), start=st, dur=round(dur, 3),
                                  f0=int(round(st * FPS)) + 1, talk=[k for k, v in enumerate(talk) if v],
                                  level=[round(min(1, e / peak * 1.4), 2) for e in env]))
        print(f'{n:02d} {who:5s} {st:5.2f}–{st + dur:5.2f}  {L["text"]}')
    for a, b in zip(data['lines'], data['lines'][1:]):
        assert a['start'] + a['dur'] <= b['start'] + .05, f"baris {a['n']} bertumpuk dengan {b['n']}"
    with wave.open(os.path.join(ROOT, 'out', ep, 'voice-mix.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(mix.tobytes())
    os.makedirs(os.path.join(ROOT, 'blender', 'data'), exist_ok=True)
    json.dump(data, open(os.path.join(ROOT, 'blender', 'data', f'{ep}_timeline.json'), 'w'))
    print('ok')
    return data
