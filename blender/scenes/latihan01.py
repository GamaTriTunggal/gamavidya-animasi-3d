# Video latihan ebook "Catat yang dicari" (naskah video/latihan01-catat-yang-dicari/README.md, jadwal
# blender/data/latihan01_timeline.json). Tokoh & tempat contoh ebook: Bu Ratna di balik meja warung, Dimas pembeli.
#   0–0,9    Dimas melangkah masuk sambil melihat rak (kejadian terlihat sejak bingkai 1); Bu Ratna membaca bukunya
#   0,55     "Bu, ada baterai jam?" (dari balik bahu Bu Ratna)
#   2,35     "Habis, Mas. Bentar, saya catat dulu." (dari jalan, di balik bahu Dimas) → sela dekat: garis hitungan ke-4
#   5,6      "Lho, yang nggak ada kok malah dicatat?" (wajah Dimas dari balik meja)
#   7,8      "Yang sering dicari tapi nggak ada, itu yang besok saya beli buat stok." (Bu Ratna dari depan kiri)
#   11,45–   halaman buku dari atas + semboyan (pasca-render)
#   blender -b --factory-startup -P scenes/latihan01.py -- [persen]      (CHECK=1 hanya periksa fisika; PREVIEW=detik,detik)
import bpy, bmesh, math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from mathutils import Vector
from kit import reset_scene, material, T, R, cyl, HERE
from warung import make_warung, SPOT, TOP
from example_cast import make_ratna, make_dimas
from motion import face_yaw, prog, walk_pose, along
from episode import load_timeline, vis, Actor, camera, check_and_render, keyed, lerp_yaw, REST

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PCT = int(argv[0]) if argv else 100
TL = load_timeline('latihan01')
FPS, END = TL['fps'], TL['end']; N = int(FPS * END)
L = {x['n']: (x['start'], x['start'] + x['dur']) for x in TL['lines']}
WALK_END, SHOT_RATNA, SHOT_WRITE, STROKE, PEN_DOWN = TL['walk_end'], TL['shot_ratna'], TL['shot_write'], TL['stroke'], TL['pen_down']
SHOT_DIMAS, SHOT_EXPLAIN, SHOT_NOTE = TL['shot_dimas'], TL['shot_explain'], TL['shot_note']
t0 = time.time()
scene, root = reset_scene()
tex = lambda n: os.path.join(HERE, 'tex', f'latihan01_{n}.png')
BOOK = (-.32, -.5)
W = make_warung(root, notebook=dict(at=BOOK, yaw=0.0, left=tex('kiri'), right=[tex('kanan3'), tex('kanan4')]))
pages, _ = W['notebook']
# lembar bergambar setebal 1 mm menempel rata di atas tumpukan kertas: tidak ikut pemeriksa tembus (pemeriksa menyusutkan
# benda 6 mm, lembar setipis ini jadi terbalik dan dianggap tembus walau pulpen masih 0,1 mm di atasnya — diukur 20 Des).
# Tumpukan kertas 12 mm di bawahnya tetap diperiksa.
for o in bpy.data.objects:
    if o.name.startswith('halaman_'): o['effect'] = 1
ratna, dimas = make_ratna(root), make_dimas(root)
CAST = dict(ratna=ratna, dimas=dimas)
RA, DA = Actor(ratna, TL, 3), Actor(dimas, TL, 5)
K, F = SPOT['keeper'], SPOT['front']

# ---------- tangan menulis (tangan kanan Bu Ratna = tulang 'L', sisi −x) ----------
# pose dicari di laptop tanpa render (titik tulis = garis hitungan «baterai jam»): badan condong −0,36 ke buku
R_YAW = -.36
WRITE = (-.9, -.1, -.8)                       # ujung pulpen di halaman
HOVER = (-.97, -.1, -.74)                     # pulpen terangkat ±2–3 cm (membaca / berbicara)
LIFT = (-1.0, -.05, -1.35)                    # siku ditekuk dulu sebelum lengan turun (tidak menyapu tepi meja)
TUCK = (-.25, .12, -1.7)                      # lengan atas hampir tegak, tangan di depan dada (di belakang tepi meja)
SIDE = (-.1, .5, -1.4)                        # lengan dibuka ke samping dulu: pulpen tidak menyapu meja di depannya
P = Vector((BOOK[0] - .113 - .056, TOP + .0175, BOOK[1] + .003))   # titik tulis (ruang three)


def writing_arm(t):
    if t < SHOT_WRITE + .1: return HOVER if t < SHOT_WRITE - .3 else keyed([(SHOT_WRITE - .3, HOVER), (SHOT_WRITE + .1, WRITE)], t)
    if t < PEN_DOWN - .2:
        w = prog(t, SHOT_WRITE + .1, SHOT_WRITE + .2)
        return (WRITE[0], WRITE[1] + .006 * math.sin(t * 38) * w, WRITE[2] + .006 * math.sin(t * 29) * w)   # goresan ±2 mm
    if t < L[4][1] + .05: return keyed([(PEN_DOWN - .2, WRITE), (PEN_DOWN + .1, HOVER)], t)
    return keyed([(L[4][1] + .05, HOVER), (L[4][1] + .35, LIFT), (L[4][1] + .7, TUCK), (L[4][1] + 1.0, SIDE), (L[4][1] + 1.45, REST)], t)


# pulpen di tangan: dibentuk pada pose WRITE (ujung tepat di titik tulis, batang miring ke pangkal tangan), lalu dikunci
# ke tulang tangan — sesudahnya ikut tangan di semua bingkai tanpa berpindah sendiri
ratna.place(1, K, R_YAW); ratna.pose(1, dict(arms=dict(l=WRITE, r=REST))); scene.frame_set(1)
arm = ratna.arm; pb = arm.pose.bones['hand.L']
to_arm = ratna.root.matrix_world.inverted() @ root.matrix_world              # ruang three → ruang tokoh (= ruang tulang)
deform_inv = (pb.matrix @ pb.bone.matrix_local.inverted()).inverted()       # pose → posisi diam
tip = to_arm @ (P + Vector((0, .0025, 0)))
grip = to_arm @ ((root.matrix_world.inverted() @ arm.matrix_world) @ pb.tail)
axis = (grip - tip).normalized()
bm = bmesh.new()
rot = Vector((0, 1, 0)).rotation_difference(axis).to_matrix().to_4x4()
cyl(bm, .0045, .0045, .12, T(*(tip + axis * .074)) @ rot, seg=16)
bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=.0045, radius2=.0012, depth=.014, matrix=T(*(tip + axis * .007)) @ rot @ R(-math.pi / 2, 0, 0) @ R(math.pi, 0, 0))
for v in bm.verts: v.co = deform_inv @ v.co
pen = ratna.part('pulpen', bm, material('pulpen_ratna', '#2f5da8', rough=.3, coat=.4), ratna.rigid('hand.L'))

# ---------- tempat & arah ----------
DIMAS_PATH = [(.58, 0, 1.63), F]              # 1,24 m = dua langkah utuh
F_YAW = face_yaw(F, K)
SHELF_L, SHELF_R = (-.8, 1.25, -1.75), (.8, 1.35, -1.75)
R_HEAD = (K[0] - .05, 1.45, K[2] + .05)
D_HEAD = (F[0], 1.5, F[2])
BOOK_LOOK = (P.x + .05, TOP, P.z)


def head_to(pos, yaw, look, eye=1.6):
    y = (face_yaw(pos, look) - yaw + math.pi) % (2 * math.pi) - math.pi
    pitch = math.atan2(eye - look[1], max(math.hypot(look[0] - pos[0], look[2] - pos[2]), .2))
    return dict(headY=max(-.7, min(.7, y)), headX=max(-.25, min(.5, pitch)))


def blend_head(t, keys, pos, yaw, eye=1.6):
    """keys: [(detik, sasaran)] — kepala berpindah halus (0,3 dtk) ke sasaran berikutnya."""
    cur = max((k for k in keys if t >= k[0]), key=lambda k: k[0], default=keys[0])
    prev = [k for k in keys if k[0] < cur[0]]
    a = head_to(pos, yaw, prev[-1][1], eye) if prev else head_to(pos, yaw, cur[1], eye)
    b = head_to(pos, yaw, cur[1], eye); p = prog(t, cur[0], cur[0] + .3)
    return {k: a[k] + (b[k] - a[k]) * p for k in b}


R_LOOK = [(0, BOOK_LOOK), (.95, D_HEAD), (3.55, BOOK_LOOK), (5.45, D_HEAD), (L[4][1] + .3, BOOK_LOOK), (L[4][1] + 1.1, D_HEAD)]
D_LOOK = [(-1, SHELF_L), (.2, SHELF_R), (.55, R_HEAD), (SHOT_WRITE, BOOK_LOOK), (5.45, R_HEAD)]
for f in range(1, N + 1):
    t = (f - 1) / FPS
    # ---------- Bu Ratna ----------
    rface = 'senang' if L[4][0] + .6 <= t < L[4][1] + .2 else 'ramah'
    head = blend_head(t, R_LOOK, K, R_YAW, eye=1.55)
    if L[4][0] < t < L[4][1]: head['headX'] += .05 * math.sin((t - L[4][0]) * 4.2)          # mengangguk kecil saat menjelaskan
    RA.stand(f, t, K, R_YAW, arms=dict(l=writing_arm(t), r=REST), face=rface, head=head)
    # ---------- Dimas ----------
    w = along(DIMAS_PATH, t, -.4, WALK_END)
    dface = 'ooh' if L[3][0] - .2 <= t < L[3][1] + .3 else ('senang' if t >= L[4][1] - .6 else 'ramah')
    if w['moving']:
        amt = min(1.0, (WALK_END - t) / .3)                    # langkah mengecil di ujung, berhenti dengan kaki rapat
        o = walk_pose(w['phase'], amt); o.update(blend_head(t, D_LOOK, w['pos'], w['yaw']))
        dimas.place(f, w['pos'], w['yaw']); dimas.pose(f, o); DA._face(f, t, dface)
    else:
        yaw = lerp_yaw(face_yaw(DIMAS_PATH[0], F), F_YAW, prog(t, WALK_END, WALK_END + .35))
        head = blend_head(t, D_LOOK, F, yaw)
        if t >= L[4][1] - .4: head['headX'] += .07 * math.sin((t - L[4][1] + .4) * 7) * (1 - prog(t, L[4][1] + .6, L[4][1] + 1.2))   # mengangguk paham
        DA.stand(f, t, F, yaw, face=dface, head=head)
# garis hitungan ke-4 muncul saat pulpen menggores
for f in (1, int(STROKE * FPS) + 1):
    on4 = f > 1
    vis(pages[tex('kanan3')], f, not on4); vis(pages[tex('kanan4')], f, on4)
print('build+anim s', round(time.time() - t0, 1), flush=True)

BX, BY, BZ = P.x + .056, TOP, BOOK[1]                         # tengah halaman kanan
OPEN = (44, [(.38, 1.62, -1.5), (.37, 1.61, -1.46)], [(.5, 1.38, .7), (.47, 1.4, .5)])            # dari balik bahu Bu Ratna: Dimas datang
RATNA_C = (46, [(.4, 1.5, 3.4), (.38, 1.5, 3.15)], [(0, 1.12, -.45)] * 2)                          # dari jalan, di balik bahu Dimas
WRITE_C = (38, [(.12, 1.36, -.8), (.1, 1.34, -.78)], [(P.x + .03, TOP + .02, P.z + .01)] * 2)     # sela dekat dari sisi kiri Bu Ratna (±40 cm dari kepalanya): goresan di depan tangan
DIMAS_C = (34, [(.25, 1.5, -.76), (.25, 1.5, -.72)], [(F[0], 1.42, F[2])] * 2)                    # wajah Dimas dari balik meja
EXPLAIN = (40, [(.02, 1.55, .75), (.02, 1.54, .62)], [(K[0] - .1, 1.22, K[2])] * 2)                # Bu Ratna dari sisi Dimas (wajahnya menghadap ke sini), setengah badan + buku
NOTE = (48, [(BX, TOP + .52, BZ - .12), (BX, TOP + .46, BZ - .1)], [(BX, TOP, BZ + .01)] * 2)     # halaman dari atas (dibaca seperti Bu Ratna)
SHOTS = [(0.0,) + OPEN, (SHOT_RATNA,) + RATNA_C, (SHOT_WRITE,) + WRITE_C, (SHOT_DIMAS,) + DIMAS_C, (SHOT_EXPLAIN,) + EXPLAIN,
         (SHOT_NOTE,) + NOTE]
camera(scene, root, SHOTS, N, FPS, END)
print('kamera s', round(time.time() - t0, 1), flush=True)
if os.environ.get('BOXES'):   # BOXES=1: kotak layar kepala + benda penting → out/latihan01/boxes.json (letak gelembung)
    from episode import export_screen_boxes
    os.makedirs(os.path.join(HERE, 'out', 'latihan01'), exist_ok=True)
    export_screen_boxes(scene, CAST, ['halaman_kanan_1'], N, FPS, os.path.join(HERE, 'out', 'latihan01', 'boxes.json'))
    sys.exit(0)
check_and_render(scene, 'latihan01', CAST, N, FPS, END, PCT, exempt=[])
