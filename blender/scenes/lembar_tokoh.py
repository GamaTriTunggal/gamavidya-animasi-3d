# Lembar tokoh: semua tokoh di example_cast.BUILDERS berjajar (tampak depan, 3/4, belakang) + wajah dekat tiap tokoh.
# Sebelum digambar, tokoh diperiksa: tidak ada bagian yang menembus tubuh sendiri atau lantai.
#   python render.py lembar_tokoh                    → out/lembar-tokoh.jpg
#   TOKOH=ratna,dimas python render.py lembar_tokoh  → hanya tokoh itu
import bpy, bmesh, math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from mathutils import Vector
from kit import reset_scene, setup_render, look_rot, light, material, lin, T, cube, obj, HERE
from example_cast import BUILDERS
from checks import check, summarize, _world_tree, _meshes

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PCT = int(argv[0]) if argv else 100
OUT = os.path.join(HERE, 'out', 'lembar_tokoh'); os.makedirs(OUT, exist_ok=True)
if not os.environ.get('ONLY'):   # gambar lama dari tokoh yang sudah tidak dipilih tidak ikut tergabung
    for old in os.listdir(OUT):
        os.remove(os.path.join(OUT, old))
t0 = time.time()
scene, root = reset_scene()

bm = bmesh.new(); cube(bm, 40, .02, 40, T(0, -.01, 0)); obj('lantai', bm, material('lantai', '#d3cdc4', rough=.6), root, smooth=False)
bm = bmesh.new(); cube(bm, 40, 12, .1, T(0, 6, -9)); obj('latar', bm, material('latar', '#e6e0d6', rough=.9), root, smooth=False)
light(root, 'AREA', 'kunci', 1300, '#fff3e2', (3.5, 4.2, 5.5), rot=look_rot((3.5, 4.2, 5.5), (0, 1.0, 0)), size=5.0)
light(root, 'AREA', 'isi', 550, '#eef3ff', (-5.0, 2.6, 3.5), rot=look_rot((-5.0, 2.6, 3.5), (0, 1.1, 0)), size=6.0)
light(root, 'AREA', 'atas', 800, '#ffffff', (0, 6.0, 1.0), rot=look_rot((0, 6.0, 1.0), (0, 0, .01)), size=7.0, size_y=6.0)
light(root, 'AREA', 'tepi', 750, '#ffe9d0', (-2.5, 3.2, -5.0), rot=look_rot((-2.5, 3.2, -5.0), (0, 1.1, 0)), size=5.0)
world = bpy.data.worlds.new('dunia'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (*lin('#e9e4dc'), 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = .5

pick = [x for x in os.environ.get('TOKOH', '').split(',') if x] or list(BUILDERS)
unknown = [x for x in pick if x not in BUILDERS]
if unknown:
    sys.exit(f'Tokoh tidak dikenal: {unknown}. Yang ada: {list(BUILDERS)}')
cast = {n: BUILDERS[n](root) for n in pick}
print('build s', round(time.time() - t0, 1), flush=True)

REST = dict(arms=dict(l=(0, .14, -.35), r=(0, .14, -.35)))
# berjajar 1,1 m, sedikit melengkung dan menghadap ke tengah
LINE = {}
for i, n in enumerate(cast):
    x = (i - (len(cast) - 1) / 2) * 1.1
    LINE[n] = ((x, 0, .05 - .055 * x * x), -.085 * x)
SPREAD = max(1.0, ((len(cast) - 1) * 1.1 + 1) / 4.3)   # kamera mundur bila tokoh lebih dari empat
for n, ch in cast.items():
    ch.place(1, *LINE[n]); ch.pose(1, REST); ch.face(1, 'ramah')

items = {n: ch.root for n, ch in cast.items()}
feet = {n: [o for o in bpy.data.objects if o.name.startswith(n + '_sepatu')] for n in cast}
issues = check(scene, items, [], 30, [1], feet=feet)
# pemeriksa aksesori: celemek, kuncir, ikat rambut, bando, headphone tidak boleh masuk ke tubuh sendiri (checks.py hanya memeriksa lengan)
scene.frame_set(1); deps = bpy.context.evaluated_depsgraph_get()
ACC = ('celemek', 'kuncir', 'ikat', 'headset', 'bando')
BODY = ('_badan', '_kepala', '_leher', '_celana', '_lenganL', '_lenganR', '_telinga', '_sepatu', '_kerah')
for n, r in items.items():
    ms = _meshes(r)
    body = _world_tree([o for o in ms if any(o.name.endswith(k) or k + '-' in o.name or o.name.startswith(n + k) for k in BODY)], deps, shrink=.001)[0]   # ketat: 1 mm
    for o in ms:
        if any(a in o.name for a in ACC):
            t = _world_tree([o], deps)[0]
            if t and body and t.overlap(body): issues.append(f'bingkai 1 (0.00 dtk): {o.name} menembus tubuh {n}')
print(summarize(issues), flush=True)
if issues and os.environ.get('FORCE') != '1':
    sys.exit(2)
if os.environ.get('CHECK') == '1':
    sys.exit(0)

cam = bpy.data.cameras.new('kamera'); co = bpy.data.objects.new('kamera', cam); scene.collection.objects.link(co); co.parent = root
scene.camera = co; cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24
setup_render(scene, os.path.join(OUT, 'x.png'), PCT, samples=64, motion_blur=False)


def head(n):
    (x, _, z), yaw = LINE[n]; hy = cast[n].head_c.y
    return Vector((x, hy, z)), yaw


SHOTS = [  # nama, posisi, sasaran, fov vertikal, resolusi
    ('hero', (0, 1.25, 7.4 * SPREAD), (0, .88, 0), 22, (1600, 900)),
    ('three', (3.6 * SPREAD, 1.55, 4.6 * SPREAD), (.1, .9, 0), 26, (1600, 900)),
    ('back', (-1.2 * SPREAD, 1.5, -6.4 * SPREAD), (0, .9, 0), 24, (1600, 900)),
]
for n in cast:
    h, yaw = head(n)
    eye = h + Vector((math.sin(yaw) * 1.9 + .1, .04, math.cos(yaw) * 1.9))
    SHOTS.append(('face_' + n, tuple(eye), tuple(h + Vector((0, -.03, 0))), 24, (900, 900)))
only = os.environ.get('ONLY')
scene.frame_set(1)
for name, pos, look, fov, (w, h) in SHOTS:
    if only and name not in only.split(','): continue
    co.location = pos; co.rotation_euler = look_rot(pos, look); cam.lens = 12 / math.tan(math.radians(fov) / 2)
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.filepath = os.path.join(OUT, name + '.png')
    t1 = time.time(); bpy.ops.render.render(write_still=True); print('render', name, round(time.time() - t1, 1), flush=True)
