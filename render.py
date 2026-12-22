#!/usr/bin/env python3
# Membuat satu video dari awal sampai jadi, di Windows maupun Mac.
#   python render.py --cek                        periksa alat: Blender, FFmpeg, Pillow
#   python render.py latihan01                    video jadi → out/latihan01-catat-yang-dicari.mp4
#   python render.py latihan01 --gambar 1,3,6,9   gambar diam di detik itu saja (cepat, tanpa tulisan di layar)
#   python render.py latihan01 --susun            susun ulang tulisan, gelembung, dan efek suara saja (sesudah render penuh)
#   python render.py latihan01 --susun --gambar 1,8   gambar diam lengkap dengan tulisan, dari hasil render penuh
#   python render.py lembar_tokoh                 semua tokoh berjajar + wajah dekat → out/lembar-tokoh.jpg
#   python render.py lembar_tempat                warung dengan dan tanpa tokoh → out/lembar-tempat.jpg
# Di Mac, ganti `python` dengan `python3`.
#
# Urutan kerja video penuh:
#   1. jadwal suara  → out/<nama>/voice-mix.wav + blender/data/<nama>_timeline.json
#   2. letak gelembung (Blender, BOXES=1) → blender/out/<nama>/boxes.json
#   3. cek fisika lalu render (Blender) → blender/out/<nama>-raw.mp4; cek fisika gagal = berhenti, video tidak dibuat
#   4. susun video: tulisan, gelembung, suara, efek suara → out/<nama>-....mp4
# --susun mengulang langkah 1 dan 4 saja. Pakai hanya bila suara dan adegan tidak berubah sejak render penuh terakhir.
import glob, os, re, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.join(ROOT, 'blender')


def find_blender():
    if os.environ.get('BLENDER'):
        return os.environ['BLENDER']
    found = []
    if sys.platform == 'win32':
        base = os.environ.get('ProgramFiles', r'C:\Program Files')
        found = glob.glob(os.path.join(base, 'Blender Foundation', 'Blender*', 'blender.exe'))
        found.sort(key=lambda p: [int(x) for x in re.findall(r'\d+', os.path.basename(os.path.dirname(p)))], reverse=True)
    elif sys.platform == 'darwin':
        found = ['/Applications/Blender.app/Contents/MacOS/Blender',
                 os.path.expanduser('~/Applications/Blender.app/Contents/MacOS/Blender')]
    on_path = shutil.which('blender')
    if on_path:
        found.append(on_path)
    return next((p for p in found if os.path.exists(p)), None)


def first_line(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return None


def check_tools():
    ok = True
    blender = find_blender()
    line = first_line([blender, '--version']) if blender else None
    print(f'Blender : {line or "TIDAK DITEMUKAN"}' + (f'  ({blender})' if blender else ''))
    ok &= bool(line)
    line = first_line(['ffmpeg', '-version'])
    print(f'FFmpeg  : {line or "TIDAK DITEMUKAN"}')
    ok &= bool(line)
    try:
        import PIL
        print(f'Pillow  : {PIL.__version__}')
    except ImportError:
        print('Pillow  : TIDAK DITEMUKAN (pasang dengan: python -m pip install --user pillow)')
        ok = False
    print(f'Python  : {sys.version.split()[0]}')
    return ok, blender


def video_dir(name):
    hits = sorted(glob.glob(os.path.join(ROOT, 'video', name + '-*'))) or sorted(glob.glob(os.path.join(ROOT, 'video', name)))
    return hits[0] if hits else None


def make_sheet(blender, name):
    """Lembar tinjauan (tokoh, tempat): adegan Blender berisi gambar diam + pemeriksaan, lalu digabung jadi satu gambar."""
    start = time.time()
    code = run('Periksa, lalu gambar', blender_cmd(blender, name), cwd=BLENDER_DIR)
    if code == 2:
        sys.exit('\nPemeriksaan menemukan bagian yang menembus. Gambar dibatalkan; betulkan dulu.')
    if code:
        sys.exit('Gambar gagal.')
    post = os.path.join(BLENDER_DIR, 'scenes', f'post_{name}.py')
    if os.path.exists(post) and run('Gabungkan gambar', [sys.executable, post]):
        sys.exit('Menggabungkan gambar gagal.')
    print(f'\nSelesai dalam {(time.time() - start) / 60:.1f} menit.')


def run(step, cmd, cwd=ROOT, extra_env=None):
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1', **(extra_env or {}))
    print(f'\n== {step}', flush=True)
    t = time.time()
    code = subprocess.run(cmd, cwd=cwd, env=env).returncode
    print(f'   ({time.time() - t:.0f} dtk)', flush=True)
    return code


def blender_cmd(blender, name):
    return [blender, '-b', '--factory-startup', '-P', os.path.join(BLENDER_DIR, 'scenes', f'{name}.py'), '--', '100']


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        with open(__file__, encoding='utf-8') as f:
            print(''.join(l[2:] for l in f if l.startswith('# ')))
        return
    ok, blender = check_tools()
    if args[0] == '--cek':
        sys.exit(0 if ok else 1)
    if not ok:
        sys.exit('\nAda alat yang belum terpasang. Pasang dulu, lalu jalankan lagi.')
    name = args[0]
    stills = args[args.index('--gambar') + 1] if '--gambar' in args else None
    folder = video_dir(name)
    if not folder:
        if os.path.exists(os.path.join(BLENDER_DIR, 'scenes', f'{name}.py')):
            return make_sheet(blender, name)
        sys.exit(f'Tidak ada video/{name}-... maupun blender/scenes/{name}.py.')
    start = time.time()

    if run('Jadwal suara', [sys.executable, os.path.join(folder, 'timeline.py')]):
        sys.exit('Jadwal suara gagal.')

    post = [sys.executable, os.path.join(BLENDER_DIR, 'scenes', f'post_{name}.py')]
    if '--susun' in args:
        if not os.path.exists(os.path.join(BLENDER_DIR, 'out', f'{name}-raw.mp4')):
            sys.exit(f'Belum ada hasil render untuk {name}. Render penuh dulu: python render.py {name}')
        if stills:
            if run('Gambar diam dengan tulisan', post, extra_env={'TEST': stills}):
                sys.exit('Gambar diam gagal.')
            print(f'\nGambar diam ada di blender/out/ (nama {name}-test-<detik>.png).')
            return
        if run('Susun video', post):
            sys.exit('Susun video gagal.')
        return report(name, start)

    if stills:
        if run('Gambar diam', blender_cmd(blender, name), cwd=BLENDER_DIR,
               extra_env={'PREVIEW': stills, 'SKIP_CHECK': '1'}):
            sys.exit('Gambar diam gagal.')
        print(f'\nGambar diam ada di blender/out/{name}/ (nama pv-<detik>.png).')
        return

    if not os.path.exists(post[1]):
        sys.exit(f'Belum ada blender/scenes/post_{name}.py (tulisan, gelembung, dan efek suara). Buat dulu, supaya render '
                 'penuh tidak berhenti di tahap terakhir. Contoh: blender/scenes/post_latihan01.py.')

    if run('Letak gelembung ucapan', blender_cmd(blender, name), cwd=BLENDER_DIR,
           extra_env={'BOXES': '1', 'SKIP_CHECK': '1'}):
        sys.exit('Letak gelembung gagal.')

    code = run('Cek fisika, lalu render', blender_cmd(blender, name), cwd=BLENDER_DIR, extra_env={'VIDEO': '1'})
    if code == 2:
        sys.exit('\nCek fisika menemukan gerakan yang menembus benda. Render dibatalkan; betulkan gerakannya dulu.')
    if code:
        sys.exit('Render gagal.')

    if run('Susun video', post):
        sys.exit('Susun video gagal.')
    report(name, start)


def report(name, start):
    made = sorted(glob.glob(os.path.join(ROOT, 'out', f'{name}-*.mp4')), key=os.path.getmtime)
    print(f'\nSelesai dalam {(time.time() - start) / 60:.1f} menit.')
    if made:
        print('Video:', os.path.relpath(made[-1], ROOT))


if __name__ == '__main__':
    main()
