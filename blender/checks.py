# Pemeriksa "hukum fisika" sebelum render:
#   1. tembus: bagian tokoh tidak boleh menembus benda set (meja, rak, monitor, dinding…) atau tokoh lain;
#   2. pijak: sepatu tidak tenggelam ke lantai dan tidak melayang (minimal satu kaki menapak);
#   3. tubuh sendiri (penting saat tokoh menelepon, melipat tangan, atau menunjuk): saat siku
#      ditekuk, (a) KAIN lengan baju tidak boleh bersinggungan dengan lengan bawah/tangan sama sekali (toleransi sentuh
#      6 mm saja), (b) lengan bawah/tangan tidak boleh masuk ke badan, kepala, atau telinga sendiri, (c) kulit lengan
#      bawah tidak boleh menembus kulit lengan atas lebih dari lipatan daging wajar (1,5 cm per sisi; daerah sendi ±9 cm
#      dari siku tidak dihitung). Tonjolan ke udara tidak bisa diukur dengan cara ini — dicegah lewat bentuk
#      (cast._torso rolled=: gulungan lengan baju di ATAS siku; cast._arms_skin: lengan bawah mulai di titik putar).
# Pengecualian yang disengaja (mis. tangan yang memang memegang barang) ditulis eksplisit beserta jendela waktunya.
import bpy, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


TOL = .006   # sentuhan ringan (bertumpu) diizinkan; menembus lebih dari ini = pelanggaran


def _world_tree(objs, deps, shrink=0.0):
    verts, polys = [], []
    for o in objs:
        ev = o.evaluated_get(deps)
        me = ev.to_mesh()
        M = ev.matrix_world
        base = len(verts)
        verts.extend(M @ (v.co - v.normal * shrink) for v in me.vertices)
        polys.extend([base + i for i in p.vertices] for p in me.polygons)
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None, verts


def _aabb(objs, deps, pad=.01):
    """Kotak pembatas dunia (dari bound_box hasil evaluasi, ikut tulang) — penyaring murah sebelum BVH."""
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in objs:
        ev = o.evaluated_get(deps); M = ev.matrix_world
        for c in ev.bound_box:
            w = M @ Vector(c)
            for k in range(3): lo[k] = min(lo[k], w[k] - pad); hi[k] = max(hi[k], w[k] + pad)
    return lo, hi


def _hit(a, b):
    return all(a[0][k] <= b[1][k] and b[0][k] <= a[1][k] for k in range(3))


def _meshes(root):
    return [o for o in root.children_recursive if o.type == 'MESH' and not o.hide_render]


JOINT = .09            # (c) jari-jari daerah sendi siku yang tidak dihitung
CREASE = .015          # (c) lipatan daging: tiap permukaan kulit boleh tertekan sedalam ini
BEND = math.radians(45)   # siku ditekuk kurang dari ini → lengan bawah tak mungkin mencapai kain/lengan atas (dilewati)
_SEG = {}


def _segments(o, side):
    """Label per titik (0 = lengan atas, 1 = lengan bawah + tangan, -1 = lain) dan poligon per jumlah sudut — sekali per objek."""
    if o.name in _SEG: return _SEG[o.name]
    gi = {g.name: g.index for g in o.vertex_groups}
    up, lo = gi.get('upper_arm.' + side), {gi.get('forearm.' + side), gi.get('hand.' + side)} - {None}
    lab = np.full(len(o.data.vertices), -1, dtype=np.int8)
    for v in o.data.vertices:
        wu = sum(g.weight for g in v.groups if g.group == up); wl = sum(g.weight for g in v.groups if g.group in lo)
        if wu or wl: lab[v.index] = 0 if wu >= wl else 1
    polys = {}
    for p in o.data.polygons: polys.setdefault(len(p.vertices), []).append(tuple(p.vertices))
    _SEG[o.name] = (lab, {n: np.array(v, dtype=np.int64) for n, v in polys.items()})
    return _SEG[o.name]


def _tree(parts):
    verts, polys = [], []
    for w, P in parts:
        base = len(verts); verts.extend(map(tuple, w)); polys.extend((P + base).tolist())
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _self_hits(root, deps):
    """Per sisi, bila siku ditekuk: (a) kain lengan baju × lengan bawah, (b) lengan bawah × badan/kepala/telinga,
    (c) kulit lengan atas × kulit lengan bawah melebihi lipatan daging wajar."""
    rig = next((o for o in root.children_recursive if o.type == 'ARMATURE'), None)
    if rig is None or 'forearm.R' not in rig.pose.bones: return []
    out = []
    ms = _meshes(root)
    body = _world_tree([o for o in ms if o.name.endswith('_badan')], deps, shrink=TOL)[0]
    head = _world_tree([o for o in ms if o.name.endswith('_kepala') or '_telinga' in o.name], deps, shrink=TOL)[0]
    for side in 'LR':
        ua, fa = rig.pose.bones['upper_arm.' + side], rig.pose.bones['forearm.' + side]
        if (ua.tail - ua.head).angle(fa.tail - fa.head, 0) < BEND: continue
        elbow = np.array(rig.matrix_world @ fa.head)
        low_all, low_far, up_far = [], [], []
        for o in ms:
            if not o.name.endswith('_lengan' + side): continue
            lab, polys = _segments(o, side)
            ev = o.evaluated_get(deps); me = ev.to_mesh(); n = len(me.vertices)
            co, nr = np.empty(n * 3), np.empty(n * 3)
            me.vertices.foreach_get('co', co); me.vertices.foreach_get('normal', nr); ev.to_mesh_clear()
            M = np.array(ev.matrix_world); R3 = M[:3, :3]
            w = co.reshape(-1, 3) @ R3.T + M[:3, 3]
            nw = nr.reshape(-1, 3) @ R3.T; nw /= np.maximum(np.linalg.norm(nw, axis=1, keepdims=True), 1e-9)
            far = np.linalg.norm(w - elbow, axis=1) > JOINT
            for keep, shrink, dst in ((lab == 1, TOL, low_all), (far & (lab == 1), CREASE, low_far), (far & (lab == 0), CREASE, up_far)):
                idx = np.cumsum(keep) - 1; ws = (w - nw * shrink)[keep]
                for k, P in polys.items():
                    sel = P[keep[P].all(axis=1)]
                    if len(sel): dst.append((ws, idx[sel]))
        lower, lower_far, upper_far = _tree(low_all), _tree(low_far), _tree(up_far)
        cloth = _world_tree([o for o in ms if o.name.endswith('_lengan_baju' + side)], deps, shrink=TOL)[0]
        if lower is None: continue
        if cloth and cloth.overlap(lower): out.append(f'kain lengan baju {side} menembus lengan bawah')
        if body and body.overlap(lower): out.append(f'lengan {side} menembus badan sendiri')
        if head and head.overlap(lower): out.append(f'tangan {side} masuk ke kepala/telinga')
        if upper_far and lower_far and upper_far.overlap(lower_far): out.append(f'siku {side}: lengan bawah menembus lengan atas')
    return out


def check(scene, actors, statics, fps, frames, exempt=(), feet=None, ground=None):
    """actors: {nama: objek_root}; statics: [objek]; exempt: [(aktor, awalan_nama_statik_atau_aktor, t0, t1)];
    feet: {nama: [objek sepatu]} — bisa juga ban mobil; objek yang sedang tersembunyi tidak dihitung.
    ground: fungsi (x, y) dunia Blender → tinggi tanah (polisi tidur); bawaan 0 = lantai datar. Kembalikan daftar
    pelanggaran (teks)."""
    deps = bpy.context.evaluated_depsgraph_get()
    stat, sbox = {}, {}
    for o in statics:
        t, _ = _world_tree([o], deps, shrink=TOL)
        if t: stat[o.name] = t; sbox[o.name] = _aabb([o], deps)
    issues = []
    for f in frames:
        scene.frame_set(f); deps = bpy.context.evaluated_depsgraph_get(); t = (f - 1) / fps
        # penyaring kotak pembatas: pohon BVH hanya dibangun untuk tokoh yang kotaknya bersinggungan dengan sesuatu
        # (hasil sama dengan memeriksa semuanya — tembus mustahil bila kotaknya saja tidak bersinggungan)
        objs = {n: [o for o in _meshes(r) if o.evaluated_get(deps).matrix_world.to_scale().length > .05] for n, r in actors.items()}
        box = {n: _aabb(ob, deps) for n, ob in objs.items() if ob}
        near_s = {n: [sn for sn, sb in sbox.items() if _hit(b, sb)] for n, b in box.items()}
        names = list(box)
        pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if _hit(box[a], box[b])]
        need = {n for n in names if near_s[n]} | {x for p in pairs for x in p}
        trees = {n: _world_tree(objs[n], deps)[0] for n in need}
        def allowed(a, b):
            return any(a == x and b.startswith(p) and t0 <= t <= t1 for x, p, t0, t1 in exempt)
        for name in need:
            tr = trees[name]
            if tr is None: continue
            for sname in near_s[name]:
                if tr.overlap(stat[sname]) and not allowed(name, sname):
                    issues.append(f'bingkai {f} ({t:.2f} dtk): {name} menembus {sname}')
        for a, b in pairs:
            if trees[a] and trees[b] and trees[a].overlap(trees[b]) and not allowed(a, b) and not allowed(b, a):
                issues.append(f'bingkai {f} ({t:.2f} dtk): {a} bersentuhan/menembus {b}')
        for name, r in actors.items():
            for msg in _self_hits(r, deps):
                if not allowed(name, 'self'): issues.append(f'bingkai {f} ({t:.2f} dtk): {name} — {msg}')
        for name, shoes in (feet or {}).items():
            lows = []
            for o in shoes:
                if o.hide_render: continue          # ban kempes/serep yang belum dipasang bukan pijakan
                _, vs = _world_tree([o], deps)
                lows.append(min(v.z - (ground(v.x, v.y) if ground else 0.0) for v in vs))   # dunia Blender: sumbu Z ke atas
            if not lows: continue
            low = min(lows)
            if low < -.015: issues.append(f'bingkai {f} ({t:.2f} dtk): sepatu {name} tenggelam {(-low) * 100:.1f} cm')
            if low > .03: issues.append(f'bingkai {f} ({t:.2f} dtk): {name} melayang {low * 100:.1f} cm')
    return issues


def summarize(issues, limit=25):
    if not issues: return 'FISIKA OK: tidak ada tembus, kaki menapak.'
    by = {}
    for s in issues:
        key = s.split(': ', 1)[1]; by.setdefault(key, []).append(s.split(' ')[1])
    lines = [f'FISIKA GAGAL: {len(issues)} pelanggaran']
    for k, fr in list(by.items())[:limit]:
        k = k.split(' melayang')[0] + ' melayang' if ' melayang' in k else k
        lines.append(f'  - {k} — bingkai {fr[0]}…{fr[-1]} ({len(fr)}x)')
    return '\n'.join(lines)
