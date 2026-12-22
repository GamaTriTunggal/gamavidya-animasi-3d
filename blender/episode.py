# Alat bersama adegan video: jadwal suara → mulut, pose & jalan tokoh, bidikan kamera berpotongan, pemeriksa fisika, render.
import bpy, json, math, os, sys, time
from mathutils import Vector
from kit import setup_render, look_rot, HERE
from checks import check, summarize
from motion import prog, blinking, walk_pose, along

REST = (0, .14, -.35)   # lengan santai di samping badan [shX, shZ, elX]


def load_timeline(ep):
    TL = json.load(open(os.path.join(HERE, 'data', f'{ep}_timeline.json')))
    for L in TL['lines']: L['_talk'] = set(L['talk'])
    return TL


def vis(o, f, on):
    o.hide_render = not on; o.keyframe_insert('hide_render', frame=f)


class Actor:
    """Pose, jalan, wajah satu tokoh per bingkai; mulut mengikuti jadwal suara."""

    def __init__(self, ch, TL, seed):
        self.ch, self.seed = ch, seed
        self.lines = [L for L in TL['lines'] if L['who'] == ch.name]

    def voice(self, f):
        for L in self.lines:
            k = f - L['f0']
            if 0 <= k < len(L['level']):
                return (k in L['_talk']), L['level'][k]
        return False, 0.0

    def _face(self, f, t, face):
        talk, lv = self.voice(f)
        self.ch.face(f, face, blink=blinking(t, self.seed), mouth='talk' if talk else None, level=lv if talk else None)

    def stand(self, f, t, pos, yaw, arms=None, face='ramah', head=None, lean=0):
        self.ch.place(f, pos, yaw)
        o = dict(arms=arms or dict(l=REST, r=REST), bob=math.sin(t * 2 + self.seed) * .004, lean=lean)
        if head: o.update(head)
        self.ch.pose(f, o); self._face(f, t, face)

    def walk(self, f, t, pos, yaw, phase, face='ramah', arms=None):
        self.ch.place(f, pos, yaw)
        self.ch.pose(f, walk_pose(phase, 1, dict(arms=arms) if arms else None)); self._face(f, t, face)

    def path(self, f, t, pts, ta, tb, end_yaw, face='ramah', arms=None):
        """Berjalan di jalur pts selama ta..tb; sebelum/sesudahnya berdiri di ujung."""
        w = along(pts, t, ta, tb)
        if w['moving']: self.walk(f, t, w['pos'], w['yaw'], w['phase'], face, arms)
        else: self.stand(f, t, pts[0] if t <= ta else pts[-1], end_yaw, face=face)


def lerp_yaw(a, b, p):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * p


def keyed(keys, t):
    if t <= keys[0][0]: return keys[0][1]
    for (ta, a), (tb, b) in zip(keys, keys[1:]):
        if t <= tb:
            p = prog(t, ta, tb)
            return tuple(x + (y - x) * p for x, y in zip(a, b))
    return keys[-1][1]


def camera(scene, root, shots, N, FPS, END):
    camd = bpy.data.cameras.new('kamera'); cam = bpy.data.objects.new('kamera', camd); scene.collection.objects.link(cam); cam.parent = root
    camd.sensor_fit = 'VERTICAL'; camd.sensor_height = 24; camd.dof.use_dof = True; camd.dof.aperture_fstop = 4.0
    scene.camera = cam
    for f in range(1, N + 1):
        t = (f - 1) / FPS
        i = max(k for k, s in enumerate(shots) if t >= s[0])
        st, fov, pos, look = shots[i]; end = shots[i + 1][0] if i + 1 < len(shots) else END
        p = prog(t, st, end)
        P = Vector(pos[0]).lerp(Vector(pos[1]), p); L = Vector(look[0]).lerp(Vector(look[1]), p)
        cam.location = P; cam.rotation_euler = look_rot(tuple(P), tuple(L))
        camd.lens = 12 / math.tan(math.radians(fov) / 2); camd.dof.focus_distance = (P - L).length
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
        camd.keyframe_insert('lens', frame=f); camd.dof.keyframe_insert('focus_distance', frame=f)
    def fcurves(action):
        if hasattr(action, 'layers') and action.layers:
            for layer in action.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags: yield from cb.fcurves
        else:
            yield from getattr(action, 'fcurves', [])
    for a in (cam.animation_data.action, camd.animation_data.action):   # potongan bidikan tegas (tanpa sapuan kabur)
        for fc in fcurves(a):
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'


def export_screen_boxes(scene, cast, props, N, FPS, out, step=2, res=(1080, 1920)):
    """Kotak di layar (px) kepala tiap tokoh dan benda penting, tiap `step` bingkai → JSON untuk menaruh gelembung ucapan
    tanpa menutup wajah/mulut. Tanpa render; cukup bangun adegan."""
    import json
    from bpy_extras.object_utils import world_to_camera_view
    scene.render.resolution_x, scene.render.resolution_y = res
    groups = {n: [bpy.data.objects[f'{ch.name}_kepala']] for n, ch in cast.items() if f'{ch.name}_kepala' in bpy.data.objects}
    for p in props:
        if p in bpy.data.objects: groups[p] = [bpy.data.objects[p]]
    data = {}
    for f in range(1, N + 1, step):
        scene.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); row = {}
        for k, objs in groups.items():
            xs, ys = [], []
            for o in objs:
                if o.hide_render: continue
                ev = o.evaluated_get(dg)
                for c in ev.bound_box:
                    v = world_to_camera_view(scene, scene.camera, ev.matrix_world @ Vector(c))
                    if v.z > 0: xs.append(v.x); ys.append(v.y)
            if not xs: continue
            x0, x1, y0, y1 = min(xs) * res[0], max(xs) * res[0], (1 - max(ys)) * res[1], (1 - min(ys)) * res[1]
            if x1 < 0 or x0 > res[0] or y1 < 0 or y0 > res[1]: continue
            row[k] = [round(x0), round(y0), round(x1), round(y1)]
        for n_, ch in cast.items():                         # tangan (gerakan penting: menepuk meja, mengibas, menyodorkan)
            arm = getattr(ch, 'arm', None)
            if arm is None or ch.root.hide_render: continue
            for side in ('L', 'R'):
                pb = arm.pose.bones.get('hand.' + side)
                if pb is None: continue
                pts = [arm.matrix_world @ pb.head, arm.matrix_world @ pb.tail]
                vs = [world_to_camera_view(scene, scene.camera, p_) for p_ in pts]
                vs = [v for v in vs if v.z > 0]
                if not vs: continue
                pad = .07 / max(.3, min(v.z for v in vs)) / (2 * math.tan(scene.camera.data.angle_y / 2)) * res[1]
                x0 = min(v.x for v in vs) * res[0] - pad; x1 = max(v.x for v in vs) * res[0] + pad
                y0 = (1 - max(v.y for v in vs)) * res[1] - pad; y1 = (1 - min(v.y for v in vs)) * res[1] + pad
                if x1 < 0 or x0 > res[0] or y1 < 0 or y0 > res[1]: continue
                row[f'{n_}.hand{side}'] = [round(x0), round(y0), round(x1), round(y1)]
        data[f] = row
    json.dump({'fps': FPS, 'step': step, 'res': list(res), 'boxes': data}, open(out, 'w'))
    print('boxes', out, len(data), flush=True)


def check_and_render(scene, ep, cast, N, FPS, END, PCT, exempt, feet=None, ground=None, res=None):
    """cast: {nama: tokoh (punya .root) atau objek akar}. feet/ground: lihat checks.check (bawaan: sepatu tokoh, lantai datar).
    res=(lebar, tinggi): ukuran bingkai selain 1080×1920 (mis. dua adegan yang masing-masing mengisi separuh layar)."""
    actors = {n: getattr(ch, 'root', ch) for n, ch in cast.items()}
    mine = set()
    for r in actors.values(): mine |= {o.name for o in r.children_recursive}
    # efek cahaya (objek bertanda 'effect') bukan benda padat: tidak ikut diperiksa tembus
    statics = [o for o in scene.objects if o.type == 'MESH' and o.name not in mine and not o.name.startswith('lantai') and not o.get('effect')]
    if feet is None:
        feet = {n: fs for n in cast if (fs := [o for o in bpy.data.objects if o.name.startswith(n + '_sepatu')])}
    if os.environ.get('SKIP_CHECK') != '1':
        tc = time.time()
        a, b = (int(x) for x in os.environ.get('CHECK_RANGE', f'1,{N}').split(','))
        issues = check(scene, actors, statics, FPS, range(a, b + 1, int(os.environ.get('CHECK_STEP', '3'))), exempt, feet, ground)
        print(summarize(issues), f'(periksa {time.time() - tc:.0f} dtk)', flush=True)
        if issues and os.environ.get('FORCE') != '1':
            sys.exit(2)
        if os.environ.get('CHECK') == '1':
            sys.exit(0)
    scene.render.fps = FPS; scene.frame_start, scene.frame_end = 1, N
    out_dir = os.path.join(HERE, 'out', ep); os.makedirs(out_dir, exist_ok=True)
    video = os.environ.get('VIDEO') == '1'
    setup_render(scene, os.path.join(HERE, 'out', f'{ep}-raw.mp4') if video else os.path.join(out_dir, 'f_'), PCT,
                 samples=int(os.environ.get('SAMPLES', '32')), video=video)
    if res: scene.render.resolution_x, scene.render.resolution_y = res
    pv = os.environ.get('PREVIEW')
    chunk = int(os.environ.get('CHUNK', '0'))
    if video and chunk and not pv:
        # video per potongan CHUNK bingkai (berguna bila komputer bisa mati di tengah render): tiap potongan ditulis
        # ke part-*.mp4 lalu diganti nama jadi chunk-*.mp4 sesudah selesai. Dijalankan ulang → potongan yang sudah jadi
        # dilewati; potongan-potongan itu lalu digabung menjadi satu video.
        for a in range(1, N + 1, chunk):
            b = min(N, a + chunk - 1)
            final = os.path.join(out_dir, f'chunk-{a:04d}-{b:04d}.mp4')
            if os.path.exists(final):
                print('potongan sudah ada', a, b, flush=True); continue
            part = os.path.join(out_dir, f'part-{a:04d}-{b:04d}.mp4')
            scene.frame_start, scene.frame_end = a, b; scene.render.filepath = part
            t1 = time.time(); bpy.ops.render.render(animation=True)
            os.replace(part, final); print('render potongan', a, b, round(time.time() - t1, 1), flush=True)
    elif pv:
        for sec in [float(x) for x in pv.split(',')]:
            scene.frame_set(int(sec * FPS) + 1); scene.render.filepath = os.path.join(out_dir, f'pv-{sec:05.1f}.png')
            t1 = time.time(); bpy.ops.render.render(write_still=True); print('preview', sec, round(time.time() - t1, 1), flush=True)
    else:
        t1 = time.time(); bpy.ops.render.render(animation=True); print('render s', round(time.time() - t1, 1), flush=True)
