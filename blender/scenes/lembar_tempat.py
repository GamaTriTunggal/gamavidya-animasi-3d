# Lembar tempat: warung dalam bidikan tegak 9:16 (bentuk video), dengan pasangan tokoh dan tanpa tokoh.
# Sebelum digambar, diperiksa: tokoh tidak menembus meja, rak, atau dinding.
#   python render.py lembar_tempat                                → out/lembar-tempat.jpg
#   PASANGAN=ratna+dimas,bayu+lia python render.py lembar_tempat   → penjual+pembeli per gambar (bawaan: ratna+dimas)
import bpy, json, math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import reset_scene, setup_render, look_rot, HERE
from example_cast import BUILDERS, LABELS
from warung import make_warung, SPOT
from checks import check, summarize

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PCT = int(argv[0]) if argv else 100
OUT = os.path.join(HERE, 'out', 'lembar_tempat'); os.makedirs(OUT, exist_ok=True)
if not os.environ.get('ONLY'):   # gambar lama dari tokoh yang sudah tidak dipilih tidak ikut tergabung
    for old in os.listdir(OUT):
        os.remove(os.path.join(OUT, old))
t0 = time.time()
scene, root = reset_scene()
before = set(bpy.data.objects)
make_warung(root)
statics = [o for o in bpy.data.objects if o not in before and o.type == 'MESH' and o.name.split('.')[0] not in ('lantai', 'jalan', 'luar')]
cast = {n: make(root) for n, make in BUILDERS.items()}
print('build s', round(time.time() - t0, 1), flush=True)

kx, _, kz = SPOT['keeper']; fx, _, fz = SPOT['front']
K_YAW = math.atan2(fx - kx, fz - kz)          # penjual menghadap pembeli
F_YAW = math.atan2(kx - fx, kz - fz)          # pembeli menghadap penjual
REST = dict(arms=dict(l=(0, .14, -.35), r=(0, .14, -.35)))
pairs = [tuple(p.split('+')) for p in os.environ.get('PASANGAN', 'ratna+dimas').split(',') if p]
bad = [n for p in pairs for n in p if n not in cast]
if bad or any(len(p) != 2 for p in pairs):
    sys.exit(f'PASANGAN salah: {pairs}. Bentuknya penjual+pembeli, tokoh yang ada: {list(cast)}')
PAIRS = {i + 1: p for i, p in enumerate(pairs)}
PAIRS[len(pairs) + 1] = ()
for f, pair in PAIRS.items():
    for i, (n, ch) in enumerate(cast.items()):
        if n in pair:
            keeper = pair.index(n) == 0
            ch.place(f, SPOT['keeper'] if keeper else SPOT['front'], K_YAW if keeper else F_YAW)
        else:
            ch.place(f, (i * 2.0 - 3, 0, -40), 0)    # di balik dinding, tidak terlihat
        ch.pose(f, REST); ch.face(f, 'ramah')

items = {n: ch.root for n, ch in cast.items()}
feet = {n: [o for o in bpy.data.objects if o.name.startswith(n + '_sepatu')] for n in cast}
issues = check(scene, items, statics, 30, list(PAIRS), feet=feet)
print(summarize(issues), flush=True)
if issues and os.environ.get('FORCE') != '1':
    sys.exit(2)
if os.environ.get('CHECK') == '1':
    sys.exit(0)

cam = bpy.data.cameras.new('kamera'); co = bpy.data.objects.new('kamera', cam); scene.collection.objects.link(co); co.parent = root
scene.camera = co; cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24
setup_render(scene, os.path.join(OUT, 'x.png'), PCT, samples=64, motion_blur=False)
SHOTS = [  # nama, bingkai, posisi, sasaran, fov vertikal
    # dari jalan, di balik bahu pembeli: wajah penjual di kiri tengah, pembeli di kanan (diukur tanpa render:
    # kepala penjual x ≈ 0,46 lebar bingkai, kepala pembeli ≈ 0,75, kaki pembeli masih di dalam bingkai)
] + [(f'pair{f}', f, (.4, 1.5, 3.4), (0, 1.12, -.45), 46) for f in PAIRS if PAIRS[f]] + [
    ('empty', len(PAIRS), (0, 1.6, 5.2), (0, 1.3, -1.0), 50),
]
json.dump([[f'pair{f}', ' + '.join(LABELS[n].split(' - ')[0] for n in p)] for f, p in PAIRS.items() if p] + [['empty', 'Tanpa tokoh']],
          open(os.path.join(OUT, 'panels.json'), 'w'))
only = os.environ.get('ONLY')
for name, f, pos, look, fov in SHOTS:
    if only and name not in only.split(','): continue
    scene.frame_set(f)
    co.location = pos; co.rotation_euler = look_rot(pos, look); cam.lens = 12 / math.tan(math.radians(fov) / 2)
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    scene.render.filepath = os.path.join(OUT, name + '.png')
    t1 = time.time(); bpy.ops.render.render(write_still=True); print('render', name, round(time.time() - t1, 1), flush=True)
