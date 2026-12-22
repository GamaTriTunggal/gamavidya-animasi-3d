# Kerangka tokoh manusia bertulang (badan menekuk halus), wajah berekspresi, pakaian, dan kerah.
# Tokohnya sendiri didefinisikan di example_cast.py. Ruang koordinat: y ke atas, tokoh menghadap +z (lihat kit.py).
import bpy, bmesh, math
from mathutils import Vector, Matrix
from kit import (material, lin, T, R, S, empty, obj, bake, sphere, cyl, cube, torus, lathe, REMESH, SMOOTH, SUB, BEVEL, SOLID,
                 HEAD, sculpt_bm)
from mathutils.bvhtree import BVHTree


def rot3(x=0, y=0, z=0):
    """Rotasi berurutan seperti Euler 'XYZ' three.js (matriks = Rx · Ry · Rz)."""
    return Matrix.Rotation(x, 3, 'X') @ Matrix.Rotation(y, 3, 'Y') @ Matrix.Rotation(z, 3, 'Z')


def seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t)


# ---------- ekspresi ----------
EXPR = {
    'ramah': dict(eyes='open', brow=(0, 0), mouth='smile'),
    'kaget': dict(eyes='wide', brow=(.09, 0), mouth='O'),
    'pusing': dict(eyes='open', brow=(.03, .32), mouth='wavy', sweat=True, look=(.55, .5)),
    'lega': dict(eyes='closed', brow=(.02, .12), mouth='smile', big=True),
    'ooh': dict(eyes='wide', brow=(.07, -.08), mouth='oh'),
    'kesal': dict(eyes='open', brow=(-.03, -.26), mouth='flat'),   # tidak sabar
    'senang': dict(eyes='open', brow=(.025, 0), mouth='smile', big=True),   # senyum lebar
    # muka memerah, mata menyipit, keringat deras
    'kesal_merah': dict(eyes='narrow', brow=(-.05, -.32), mouth='frown', sweat=2, flush=1.0),
}
FLUSH = '#c8432c'   # warna muka memerah (dicampur ke warna kulit sebesar `flush`)


class Human:
    """Tokoh manusia bertulang. Semua pose/ekspresi ditulis sebagai keyframe per bingkai."""

    def __init__(self, name, o, parent, build_clothes, build_face_extras):
        self.name, self.o = name, o
        self.root = empty(name, parent)
        self.prev_q = {}
        Rr, T0 = o['R'], o['torso']
        # armL = panjang lengan relatif; bawaan 1
        self.A = A = o.get('armL', 1.0)
        self.bodyY = bodyY = o['legLen'] + .04
        # ---- titik sendi (posisi diam) ----
        self.sh, self.el = {}, {}
        for s in (-1, 1):
            self.sh[s] = T(s * (o['shoulder'] + .035), bodyY + T0 * .86, 0) @ R(0, 0, s * .16)
            self.el[s] = self.sh[s] @ T(0, -.27 * A, 0) @ R(-.3, 0, 0)
        self.head_c = Vector((0, bodyY + T0 + .07 + Rr * 1.12 * .78 + o.get('headDY', 0.0), 0))   # headDY: kepala lebih rendah = leher pendek
        self._build_armature()
        bpy.context.view_layer.update()
        self.M = {b.name: b.matrix_local.to_3x3() for b in self.arm.data.bones}
        self.mats = {k: material(f'{name}_{k}', c, **kw) for k, (c, kw) in o['mats'].items()}
        build_clothes(self)
        self._build_head(build_face_extras)

    # ---------- tulang ----------
    def _build_armature(self):
        o, bodyY, T0 = self.o, self.bodyY, self.o['torso']
        ad = bpy.data.armatures.new(self.name + '_rig'); arm = bpy.data.objects.new(self.name + '_rig', ad)
        bpy.context.scene.collection.objects.link(arm); arm.parent = self.root
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        def bone(n, h, t, p=None):
            eb = ad.edit_bones.new(n); eb.head = h; eb.tail = t; eb.roll = 0
            if p: eb.parent = ad.edit_bones[p]
        bone('root', (0, 0, 0), (0, .15, 0))
        bone('pelvis', (0, o['legLen'] - .02, 0), (0, bodyY + .12, 0), 'root')
        bone('spine', (0, bodyY + .12, 0), (0, bodyY + T0 * .6, 0), 'pelvis')
        bone('chest', (0, bodyY + T0 * .6, 0), (0, bodyY + T0, 0), 'spine')
        bone('neck', (0, bodyY + T0, 0), (0, bodyY + T0 + .07, 0), 'chest')
        bone('head', (0, bodyY + T0 + .07, 0), (0, bodyY + T0 + .37, 0), 'neck')
        for s in (-1, 1):
            k = 'L' if s < 0 else 'R'
            sh, el = self.sh[s], self.el[s]
            bone('upper_arm.' + k, sh.translation, el.translation, 'chest')
            A = self.A
            bone('forearm.' + k, el.translation, (el @ T(0, -.245 * A, 0)).translation, 'upper_arm.' + k)
            bone('hand.' + k, (el @ T(0, -.245 * A, 0)).translation, (el @ T(0, -.36 * A, 0)).translation, 'forearm.' + k)
            hx = s * o['hipX']; knee = o['legLen'] * .5 + .02
            bone('thigh.' + k, (hx, o['legLen'], 0), (hx, knee, 0), 'pelvis')
            bone('shin.' + k, (hx, knee, 0), (hx, .08, 0), 'thigh.' + k)
            bone('foot.' + k, (hx, .08, 0), (hx, .04, .17), 'shin.' + k)
        bpy.ops.object.mode_set(mode='OBJECT')
        arm.hide_render = True
        for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
        self.arm = arm

    def bind(self, o, weights):
        """weights(p) → {tulang: bobot}. Mesh harus sudah final (bake)."""
        groups = {}
        for v in o.data.vertices:
            for b, w in weights(v.co).items():
                if w < .004: continue
                if b not in groups: groups[b] = o.vertex_groups.new(name=b)
                groups[b].add([v.index], w, 'REPLACE')
        md = o.modifiers.new('rig', 'ARMATURE'); md.object = self.arm
        return o

    def chain(self, bones, k=6):
        segs = [(b, Vector(self.arm.data.bones[b].head_local), Vector(self.arm.data.bones[b].tail_local)) for b in bones]
        def w(p):
            ws = {b: 1 / (seg_dist(p, a, c) + 1e-3) ** k for b, a, c in segs}
            tot = sum(ws.values()); return {b: x / tot for b, x in ws.items()}
        return w

    def torso_w(self, p):
        b, T0 = self.bodyY, self.o['torso']
        a = smoothstep(b + .02, b + .2, p.y); c = smoothstep(b + T0 * .45, b + T0 * .7, p.y)
        return {'pelvis': 1 - a, 'spine': a * (1 - c), 'chest': a * c}

    def rigid(self, bone):
        return lambda p: {bone: 1.0}

    def part(self, name, bm, mat, weights, mods=(), smooth=True):
        o = obj(f'{self.name}_{name}', bm, mat, self.root, smooth=smooth, mods=mods)
        if mods: bake(o)
        return self.bind(o, weights)

    # ---------- kepala & wajah ----------
    def _build_head(self, extras):
        o, Rr = self.o, self.o['R']
        shape = dict(HEAD, **o['shape'])
        self.shape = shape
        hc = empty(self.name + '_head_ctrl', self.arm)
        hc.parent_type = 'BONE'; hc.parent_bone = 'head'
        bpy.context.view_layer.update()
        b = self.arm.data.bones['head']
        rest_tail = self.arm.matrix_world @ b.matrix_local @ T(0, b.length, 0)
        hc.matrix_parent_inverse = rest_tail.inverted()
        hc.matrix_basis = self.arm.matrix_world @ T(*self.head_c)
        self.hc = hc
        m = self.mats
        bm = bmesh.new(); sphere(bm, 1, Matrix(), 64, 48); sculpt_bm(bm, shape)
        for v in bm.verts: v.co *= Rr
        tree = BVHTree.FromBMesh(bm)
        def surf(x, y):
            hit = tree.ray_cast(Vector((x, y, 5)), Vector((0, 0, -1)))
            return hit[0].z if hit[0] is not None else 0
        self.surf = surf
        self.face_m = face_m = self._face_material(m['skin'], Rr)
        obj(self.name + '_kepala', bm, face_m, hc, mods=[SUB(1)])
        for s in (-1, 1):
            bm = bmesh.new(); sphere(bm, .17 * Rr, T(s * .9 * Rr * shape['w'], -.05 * Rr, -.06 * Rr) @ R(0, s * .3, 0) @ S(.42, 1, .72), 24, 16)
            obj(self.name + '_telinga', bm, face_m, hc)
        white = material(self.name + '_mata', '#fbfaf7', rough=.12, coat=.6)
        iris = material(self.name + '_iris', o.get('iris', '#2a1b10'), rough=.08, coat=.8)
        dark = material(self.name + '_garis', '#1d1612', rough=.35)
        brow_m = material(self.name + '_alis', o.get('brow_color', '#2f2925'), rough=.7)
        self.eyes = {}
        bw, bh = o.get('brow', (.3, .07))
        F = o.get('face', {})   # letak mata/alis/mulut/hidung & besar mata; tanpa isian = ukuran bawaan
        eS, eX, eY, bY = F.get('eyeS', 1.0), F.get('eyeX', .37), F.get('eyeY', .06), F.get('browY', .33)
        eH = F.get('eyeH', 1.0)   # mata sedikit lebih tinggi (dari atas-samping mata memipih)
        for s in (-1, 1):
            ex, ey = s * eX * Rr, eY * Rr
            eye = empty(f'{self.name}_eye{s}', hc, (ex, ey, surf(ex, ey) - .035 * Rr), (0, s * .22, 0))
            # face() menulis skala `eye` tiap bingkai (kedip/kaget), jadi besar mata chibi dipasang di anak tersendiri
            eg = empty(f'{self.name}_eyeg{s}', eye) if eS != 1.0 else eye
            if eS != 1.0: eg.scale = (eS, eS, eS)
            bm = bmesh.new(); sphere(bm, .16 * Rr, S(1.1, .86 * eH, .42), 32, 20); obj(f'{self.name}_sklera{s}', bm, white, eg)
            pupil = empty(f'{self.name}_pupil{s}', eg)
            bm = bmesh.new(); sphere(bm, .1 * Rr, T(0, -.008 * Rr, .045 * Rr) @ S(1, 1.08, .45), 24, 16); obj(f'{self.name}_iris{s}', bm, iris, pupil)
            bm = bmesh.new(); sphere(bm, .028 * Rr, T(.035 * Rr, .035 * Rr, .095 * Rr), 12, 8); obj(f'{self.name}_kilau{s}', bm, white, pupil)
            if F.get('lashArc'):
                # chibi: garis bulu mata melengkung mengikuti tepi atas mata (garis lurus mendatar terbaca mengantuk dari
                # atas-samping); tiap titik diletakkan di permukaan bola mata
                a, b, c = .176 * Rr, .1376 * eH * Rr, .0672 * Rr
                bm = bmesh.new(); torus(bm, .158 * Rr, .016 * Rr, S(1, .86 * eH, 1) @ R(0, 0, .28), seg=24, tube=8, arc=math.pi - .56)
                for v in bm.verts:
                    v.co.z += c * math.sqrt(max(0.0, 1 - (v.co.x / a) ** 2 - (v.co.y / b) ** 2)) + .004 * Rr
                obj(f'{self.name}_bulu{s}', bm, dark, eg)
            else:
                bm = bmesh.new(); cube(bm, .33 * Rr, .022 * Rr, .024 * Rr, T(0, .115 * Rr, .06 * Rr)); obj(f'{self.name}_bulu{s}', bm, dark, eg, mods=[BEVEL(.004, 2)])
            # mata terpejam bahagia (lengkung)
            bm = bmesh.new(); torus(bm, .11 * Rr * eS, .022 * Rr, T(ex, ey - .02 * Rr * eS, surf(ex, ey) + .015 * Rr) @ R(0, s * .22, 0) @ S(1, .8, 1), seg=24, tube=8, arc=math.pi)
            arc = obj(f'{self.name}_lengkung{s}', bm, dark, hc)
            bx, by = s * (eX + .01) * Rr, bY * Rr
            brow = empty(f'{self.name}_alis{s}', hc, (bx, by, surf(bx, by) + .012 * Rr), (0, s * .2, 0))
            if F.get('browArc'):   # chibi: alis melengkung ramah
                span = 1.0; rad = bw * Rr / (2 * math.sin(span / 2))
                bm = bmesh.new(); torus(bm, rad, bh * Rr * .5, T(0, -rad + bh * Rr * .2, 0) @ R(0, 0, math.pi / 2 - span / 2) @ S(1, 1, .7), seg=16, tube=8, arc=span)
                obj(f'{self.name}_alis_m{s}', bm, brow_m, brow, mods=[SUB(1)])
            else:
                bm = bmesh.new(); cube(bm, bw * Rr, bh * Rr, .06 * Rr, Matrix()); obj(f'{self.name}_alis_m{s}', bm, brow_m, brow, mods=[BEVEL(.012, 3), SUB(1)])
            self.eyes[s] = dict(eye=eye, eyeg=eg, pupil=pupil, arc=arc, brow=brow, brow_y=by)
        # hidung (chibi: digeser turun noseY dan diperkecil noseS)
        bm = bmesh.new(); nY, nS = F.get('noseY', 0.0), F.get('noseS', 1.0)
        if nS == 1.0:
            cube(bm, .1 * Rr, .3 * Rr, .12 * Rr, T(0, (-.02 + nY) * Rr, surf(0, (-.02 + nY) * Rr) - .02 * Rr) @ R(-.22, 0, 0))
        sphere(bm, .1 * Rr * nS, T(0, (-.14 + nY) * Rr, surf(0, (-.14 + nY) * Rr) + .03 * Rr * nS) @ S(1.25, .9, .95), 24, 16)
        for s in (-1, 1): sphere(bm, .06 * Rr * nS, T(s * .1 * Rr * nS, (-.17 + nY) * Rr, surf(s * .1 * Rr * nS, (-.14 + nY) * Rr) + .005 * Rr) @ S(1, .8, .8), 16, 12)
        obj(self.name + '_hidung', bm, face_m, hc, mods=[REMESH(.0025), SMOOTH(.5, 4)])
        # mulut: senyum (lengkung) + terbuka (rongga)
        my = F.get('mouthY', -.5) * Rr
        self.mouth = mouth = empty(self.name + '_mulut', hc, (0, my, surf(0, my) - .005 * Rr))
        bm = bmesh.new(); torus(bm, .19 * Rr, .032 * Rr, R(0, 0, math.pi), seg=32, tube=10, arc=math.pi)
        # garis senyum ikut melengkung mengikuti pipi (tanpa ini ujungnya mencuat keluar wajah saat dilihat dari samping);
        # dihitung pada skala senyum biasa (y .62)
        sy0 = my + .03 * Rr
        for v in bm.verts: v.co.z += surf(v.co.x, sy0 + .62 * v.co.y) - surf(0, sy0)
        lip_m = material(self.name + '_bibir', '#5a2620', rough=.5)
        self.smile = obj(self.name + '_senyum', bm, lip_m, mouth)
        self.smile.location = (0, .03 * Rr, .012 * Rr)
        # cemberut: lengkung terbalik dengan bentuk sendiri, ikut melengkung mengikuti pipi pada letaknya sendiri
        # (membalik skala senyum membuat ujungnya tenggelam 2 cm ke dagu)
        bm = bmesh.new(); torus(bm, .19 * Rr, .032 * Rr, S(.7, .42, 1), seg=32, tube=10, arc=math.pi)
        fy0 = my - .04 * Rr
        for v in bm.verts: v.co.z += surf(v.co.x, fy0 + v.co.y) - surf(0, my)
        self.frown = obj(self.name + '_cemberut', bm, lip_m, mouth)
        self.frown.location = (0, -.04 * Rr, .012 * Rr)
        bm = bmesh.new(); sphere(bm, .13 * Rr, Matrix(), 24, 16)
        self.open = obj(self.name + '_mangap', bm, material(self.name + '_rongga', '#4a1a1a', rough=.6), mouth)
        self.open.location = (0, 0, .0)
        # keringat: tetes berujung lancip ke atas, menempel di kulit wajah di bawah garis rambut. Titik ditembak lurus ke
        # wajah lalu digeser sepanjang normal kulit sejauh 0,63 jari-jari (tetes pipih 0,6 → dasarnya 0,4–0,6 mm dari kulit, tidak menembus).
        # Tetes pertama = keringat biasa (sweat=1); sisanya = keringat deras (sweat=2).
        water = material(self.name + '_air', '#8fd3f5', rough=.1, coat=1)
        drops = []
        for i, (x, y, r) in enumerate(((.68, .14, .065), (.05, .45, .07), (-.66, .16, .065), (-.6, -.22, .055), (.56, -.3, .05))):
            hit = tree.ray_cast(Vector((x * Rr, y * Rr, 5)), Vector((0, 0, -1)))
            n = hit[1].normalized(); ax = Vector((0, 1, 0)).cross(n).normalized(); ay = n.cross(ax)
            M = Matrix((ax, ay, n)).transposed().to_4x4(); M.translation = hit[0] + n * (.63 * r * Rr)
            bm = bmesh.new(); sphere(bm, r * Rr, M @ S(1, 1, .6), 16, 12)
            # kerucut menyinggung bola: ujung 2r di atas pusat, alas di 0,5r berjari-jari 0,866r
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r * Rr * .866, radius2=0, depth=r * Rr * 1.5,
                                  matrix=M @ T(0, 1.25 * r * Rr, 0) @ R(-math.pi / 2, 0, 0) @ S(1, .6, 1))
            drops.append(obj(f'{self.name}_keringat{i}', bm, water, hc))
        self.sweat, self.sweat_more = drops[0], drops[1:]
        for o in drops + [self.frown]: o.hide_render = True   # baru tampil bila face() memintanya
        extras(self, hc, surf)

    def _face_material(self, skin, Rr):
        """Salinan bahan kulit untuk kepala/telinga/hidung yang bisa memerah (`self.flush`, 0..1, di-keyframe oleh face()).
        Merah memudar di dagu (penuh di atas -0,6 R, nol di -1,0 R) supaya sambungan leher tetap warna kulit biasa."""
        m = skin.copy(); m.name = self.name + '_wajah'
        nt = m.node_tree; b = nt.nodes['Principled BSDF']
        sock = lambda node, ident, out=False: next(x for x in (node.outputs if out else node.inputs) if x.identifier == ident)
        tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        rng = nt.nodes.new('ShaderNodeMapRange')
        rng.inputs['From Min'].default_value, rng.inputs['From Max'].default_value = -1.0 * Rr, -.6 * Rr
        self.flush = nt.nodes.new('ShaderNodeValue'); self.flush.outputs[0].default_value = 0
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
        sock(mix, 'A_Color').default_value = b.inputs['Base Color'].default_value[:]
        sock(mix, 'B_Color').default_value = (*lin(FLUSH), 1)
        nt.links.new(tc.outputs['Object'], sep.inputs[0]); nt.links.new(sep.outputs['Y'], rng.inputs['Value'])
        nt.links.new(rng.outputs['Result'], mul.inputs[0]); nt.links.new(self.flush.outputs[0], mul.inputs[1])
        nt.links.new(mul.outputs[0], sock(mix, 'Factor_Float')); nt.links.new(sock(mix, 'Result_Color', True), b.inputs['Base Color'])
        return m

    # ---------- keyframe ----------
    def _key_rot(self, bone, Rm, f):
        q = (self.M[bone].inverted() @ Rm @ self.M[bone]).to_quaternion()
        p = self.prev_q.get(bone)
        if p is not None and q.dot(p) < 0: q.negate()
        self.prev_q[bone] = q
        pb = self.arm.pose.bones[bone]; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=f)

    def pose(self, f, o=None):
        """Pose satu bingkai: lean/twist/tilt badan, kepala, lengan [shX, shZ(luar), elX], kaki."""
        o = o or {}
        # kaki yang paling lurus menapak lantai: pinggul diturunkan sebesar "pemendekan" kaki itu
        knee_h = self.o['legLen'] * .5 + .02; thigh, shin = self.o['legLen'] - knee_h, knee_h - .08
        ext = lambda leg, knee: thigh * math.cos(leg) + shin * math.cos(leg + knee)
        drop = (thigh + shin) - max(ext(o.get('legL', 0), o.get('kneeL', 0)), ext(o.get('legR', 0), o.get('kneeR', 0)))
        pb = self.arm.pose.bones['root']; pb.location = (0, o.get('bob', 0) - drop, 0); pb.keyframe_insert('location', frame=f)
        self._key_rot('spine', rot3(o.get('lean', 0), o.get('twist', 0), o.get('tilt', 0)), f)
        self._key_rot('head', rot3(o.get('headX', 0), o.get('headY', 0), o.get('headZ', 0)), f)
        self._key_rot('chest', rot3(), f); self._key_rot('neck', rot3(), f); self._key_rot('pelvis', rot3(), f)
        arms = o.get('arms', {})
        for s, key in ((-1, 'l'), (1, 'r')):
            k = 'L' if s < 0 else 'R'
            # unsur ke-4 (boleh tidak ada) = putar lengan atas pada sumbunya, positif = telapak menghadap ke belakang/bawah
            shx, shz, elx, *tw = arms.get(key, (0, .16, -.3))
            rest = rot3(0, 0, s * .16)
            self._key_rot('upper_arm.' + k, rot3(shx, -s * (tw[0] if tw else 0), s * shz) @ rest.inverted(), f)
            self._key_rot('forearm.' + k, rest @ rot3(elx + .3, 0, 0) @ rest.inverted(), f)
            self._key_rot('hand.' + k, rot3(), f)
            leg = o.get('legL' if s < 0 else 'legR', 0); knee = o.get('kneeL' if s < 0 else 'kneeR', 0)
            self._key_rot('thigh.' + k, rot3(leg, 0, 0), f)
            self._key_rot('shin.' + k, rot3(knee, 0, 0), f)
            # telapak sejajar lantai; footX = kemiringan badan ke belakang saat duduk bersandar (akar tokoh dimiringkan)
            self._key_rot('foot.' + k, rot3(-(leg + knee) + o.get('footX', 0), 0, 0), f)

    def face(self, f, name='ramah', blink=False, mouth=None, level=None, flush=None, sweat_n=None):
        """level (0..1) = keras suara bingkai ini; mulut 'talk' membuka sebanding (gerak mulut mengikuti suara).
        flush (0..1) = menimpa merah muka ekspresi (untuk memerah perlahan); sweat_n = jumlah tetes keringat deras yang
        sudah muncul (untuk bercucuran satu per satu; None = semua)."""
        e = EXPR.get(name, EXPR['ramah']); Rr = self.o['R']
        closed = e['eyes'] == 'closed'; wide = e['eyes'] == 'wide'
        for s, E in self.eyes.items():
            sy = .02 if closed else .1 if blink else 1.2 if wide else .72 if e['eyes'] == 'narrow' else 1.0
            E['eye'].scale = (1.06 if wide else 1, sy, 1); E['eye'].keyframe_insert('scale', frame=f)
            E['arc'].hide_render = not closed; E['arc'].keyframe_insert('hide_render', frame=f)
            lx, ly = e.get('look', (0, 0))
            E['pupil'].location = (lx * .03 * Rr, ly * .035 * Rr, 0); E['pupil'].keyframe_insert('location', frame=f)
            E['brow'].location.y = E['brow_y'] + e['brow'][0] * Rr; E['brow'].keyframe_insert('location', frame=f)
            E['brow'].rotation_euler.z = s * -e['brow'][1]; E['brow'].keyframe_insert('rotation_euler', frame=f)
        m = mouth or e['mouth']
        self.smile.hide_render = m not in ('smile', 'wavy', 'flat'); self.smile.keyframe_insert('hide_render', frame=f)
        self.frown.hide_render = m != 'frown'; self.frown.keyframe_insert('hide_render', frame=f)
        self.open.hide_render = m not in ('O', 'oh', 'talk'); self.open.keyframe_insert('hide_render', frame=f)
        flat = m in ('wavy', 'flat'); big = e.get('big')
        self.smile.scale = (.8 if flat else 1.15 if big else 1, .25 if flat else .85 if big else .62, 1); self.smile.keyframe_insert('scale', frame=f)
        self.open.scale = {'O': (.9, 1.05, .4), 'oh': (.75, .75, .4), 'talk': (1.1, .5, .4)}.get(m, (1, 1, .4))
        if m == 'talk' and level is not None: self.open.scale = (.95 + .2 * level, .22 + .6 * level, .4)
        self.open.keyframe_insert('scale', frame=f)
        self.sweat.hide_render = not e.get('sweat'); self.sweat.keyframe_insert('hide_render', frame=f)
        for i, d in enumerate(self.sweat_more):
            d.hide_render = e.get('sweat', 0) < 2 or (sweat_n is not None and i >= sweat_n); d.keyframe_insert('hide_render', frame=f)
        self.flush.outputs[0].default_value = e.get('flush', 0) if flush is None else flush
        self.flush.outputs[0].keyframe_insert('default_value', frame=f)

    def place(self, f, pos, yaw):
        self.root.location = pos; self.root.rotation_euler = (0, yaw, 0)
        self.root.keyframe_insert('location', frame=f); self.root.keyframe_insert('rotation_euler', frame=f)


# ---------- pakaian & badan per tokoh ----------
def _pants_and_shoes(ch, pants_m, shoe_m):
    o = ch.o
    bm = bmesh.new()
    for s in (-1, 1):
        lr0, lr1 = o.get('legR', (.088, .072))   # legR: jari-jari kaki atas/bawah
        cyl(bm, lr0, lr1, o['legLen'] - .05, T(s * o['hipX'], o['legLen'] - (o['legLen'] - .05) / 2, 0))
    cyl(bm, o['waist'] * 1.02, o['waist'] * 1.06, .12, T(0, o['legLen'] + .02, 0) @ S(1, 1, .75))
    legs = {s: ch.chain([f'thigh.{"L" if s < 0 else "R"}', f'shin.{"L" if s < 0 else "R"}']) for s in (-1, 1)}
    def w(p):
        top = smoothstep(o['legLen'] - .07, o['legLen'] + .01, p.y)
        out = {k: v * (1 - top) for k, v in legs[-1 if p.x < 0 else 1](p).items()}
        out['pelvis'] = top; return out
    ch.part('celana', bm, pants_m, w, mods=[REMESH(.008), SMOOTH(.5, 4)])
    for s in (-1, 1):
        k = o.get('shoe', 1.0)
        bm = bmesh.new(); cube(bm, .14 * k, .085 * k, .27 * k, T(s * o['hipX'], .042 * k, .05 * k))
        ch.part(f'sepatu{s}', bm, shoe_m, ch.rigid('foot.' + ('L' if s < 0 else 'R')), mods=[BEVEL(.03, 4), SUB(2)])


def _torso(ch, shirt_m, sleeve_len_short=None, rolled=None):
    o, T0, bodyY = ch.o, ch.o['torso'], ch.bodyY
    prof = [(o['waist'], 0), (o['belly'], T0 * .3), (o['chest'], T0 * .62), (o['shoulder'], T0 * .86), (o['shoulder'] * .78, T0 * .97), (o['neck'] * 1.25, T0)]
    bm = bmesh.new(); lathe(bm, prof, T(0, bodyY, 0) @ S(1, 1, .74))
    ch.part('badan', bm, shirt_m, ch.torso_w, mods=[SUB(2)])
    for s in (-1, 1):
        k = 'L' if s < 0 else 'R'; sh = ch.sh[s]
        bm = bmesh.new()
        if sleeve_len_short:
            cyl(bm, .078, .072, sleeve_len_short, sh @ T(0, -sleeve_len_short / 2, 0))
        elif rolled:
            # lengan digulung DI ATAS siku (gulungan tepat di siku membuat kain menembus lengan
            # saat siku menekuk) — di bawah gulungan terlihat kulit lengan atas sampai siku
            cyl(bm, .07, .064, rolled, sh @ T(0, -rolled / 2, 0))
            torus(bm, .064, .024, sh @ T(0, -(rolled - .01), 0) @ R(math.pi / 2, 0, 0), seg=32, tube=12)
        else:
            cyl(bm, .07, .062, .27 * ch.A, sh @ T(0, -.135 * ch.A, 0))
            torus(bm, .064, .024, sh @ T(0, -.26 * ch.A, 0) @ R(math.pi / 2, 0, 0), seg=32, tube=12)
        sphere(bm, .066, sh @ T(0, -.015, 0), 24, 16)
        ch.part('lengan_baju' + k, bm, shirt_m, ch.rigid('upper_arm.' + k), mods=[REMESH(.006), SMOOTH(.5, 3)])


def _arms_skin(ch, skin_m, from_shoulder=False):
    o = ch.o
    for s in (-1, 1):
        k = 'L' if s < 0 else 'R'; sh, el = ch.sh[s], ch.el[s]
        bm = bmesh.new()
        A, hs = ch.A, o.get('handS', 1.0)   # handS: besar tangan
        if from_shoulder:
            cyl(bm, .056, .052, .2 * A, sh @ T(0, -.17 * A, 0))
            sphere(bm, .053, el, 16, 12)
            cyl(bm, .05, .043, .26 * A, el @ T(0, -.12 * A, 0))
        else:
            # lengan bawah mulai TEPAT di titik putar siku + bola sendi: bila mulai 1 cm di atas siku, ujung
            # silinder mencuat di belakang siku saat lengan menekuk dalam (mis. menelepon)
            sphere(bm, .05, el, 16, 12)
            cyl(bm, .05, .043, .25 * A, el @ T(0, -.125 * A, 0))
        hand = el @ T(0, -.29 * A, 0)
        if hs != 1.0: hand = hand @ S(hs, hs, hs)
        if o.get('mitt'):
            # chibi: telapak bulat tanpa jari terpisah (jari kecil di ±45 px terbaca seperti cakar) + ibu jari
            sphere(bm, .052, hand @ T(0, -.02, 0) @ S(.62, 1.05, .9), 24, 16)
            sphere(bm, .022, hand @ T(-s * .006, -.012, .04) @ S(.8, 1.2, .8), 16, 12)
            fingers = ()
        else:
            sphere(bm, .052, hand @ S(.55, 1.0, .9), 24, 16)
            fingers = (-.026, -.009, .008, .025)
        for i, dz in enumerate(fingers):
            ln = (.8, .95, .9, .72)[i]
            fz = hand @ T(-s * .006, -.05, dz) @ R(0, 0, -s * .45)
            cyl(bm, .0165, .015, .045 * ln, fz @ T(0, -.02 * ln, 0), seg=12)
            sphere(bm, .0155, fz @ T(0, -.045 * ln, 0), 12, 8)
        if not o.get('mitt'):
            th = hand @ T(-s * .01, -.012, .045) @ R(.6, 0, -s * .4)
            cyl(bm, .015, .013, .05, th @ T(0, -.022, 0), seg=12); sphere(bm, .014, th @ T(0, -.045, 0), 12, 8)
        bones = (['upper_arm.' + k] if from_shoulder else []) + ['forearm.' + k, 'hand.' + k]
        if not from_shoulder:
            c = ch.chain(['forearm.' + k, 'hand.' + k])
            ub = Vector(ch.arm.data.bones['forearm.' + k].head_local)
            def w(p, c=c, ub=ub, k=k):
                out = c(p); near = 1 - smoothstep(.0, .05, (p - ub).length)
                if near > 0:
                    out = {b: v * (1 - near * .5) for b, v in out.items()}; out['upper_arm.' + k] = near * .5
                return out
        else:
            w = ch.chain(bones)
        ch.part('lengan' + k, bm, skin_m, w, mods=[REMESH(.0035), SMOOTH(.5, 5)])
    # leher dibubut bertingkat (bukan silinder 2 cincin) — tanpa garis seperti kerah rajut
    nb = ch.bodyY + o['torso']; r = o['neck']
    bm = bmesh.new(); lathe(bm, [(r * 1.12, -.04), (r * 1.06, .0), (r * 1.0, .03), (r * .98, .06), (r * 1.0, .09), (r * 1.04, .11)], T(0, nb, 0), seg=48)
    ch.part('leher', bm, skin_m, lambda p: {'chest': 1 - smoothstep(nb - .02, nb + .06, p.y), 'neck': smoothstep(nb - .02, nb + .06, p.y)}, mods=[SUB(1)])


def shirt_untucked(ch, m, sleeve, flare=1.12):
    """Baju tidak dimasukkan: ujung bawahnya menutupi pinggang celana (_torso memakai o['waist'])."""
    w = ch.o['waist']; ch.o['waist'] = w * flare
    try: _torso(ch, m, sleeve_len_short=sleeve)
    finally: ch.o['waist'] = w


def round_collar(ch, m, k=1.4):
    """Kerah bulat kaus."""
    o, b = ch.o, ch.bodyY
    bm = bmesh.new(); torus(bm, o['neck'] * k, .013, T(0, b + o['torso'] - .014, .005) @ R(math.pi / 2 + .14, 0, 0) @ S(1, 1, .8), seg=40, tube=10)
    ch.part('kerah', bm, m['collar'], ch.rigid('chest'))


def phone_in_hand(ch, side=1):
    """HP di telapak tangan. Sembunyikan/tampilkan per bingkai dengan show_phone()."""
    k = 'L' if side < 0 else 'R'; hand = ch.el[side] @ T(0, -.29, 0)
    bm = bmesh.new(); cube(bm, .016, .13, .066, hand @ T(-side * .042, -.035, .0))
    o = ch.part('hp', bm, ch.mats['phone'], ch.rigid('hand.' + k), mods=[BEVEL(.006, 3)])
    bm = bmesh.new(); cube(bm, .002, .115, .056, hand @ T(-side * .05, -.035, .0))
    g = ch.part('hp_layar', bm, ch.mats['glass'], ch.rigid('hand.' + k))
    ch.phone_parts = [o, g]
    return o


def show_phone(ch, f, on):
    for o in ch.phone_parts:
        o.hide_render = not on; o.keyframe_insert('hide_render', frame=f)


# Kerah kemeja = satu lembar kain yang berdiri melingkari leher (stand), terlipat, lalu rebah di bahu dan berujung runcing
# di dada (dua lempeng kotak miring di samping leher terlihat seperti tempelan). Tepi luarnya diletakkan di permukaan badan
# yang SUDAH dihaluskan (sinar ke mesh badan) + 4 mm, jadi tidak melayang dan tidak menembus.
def collar_rays(ch):
    body = bpy.data.objects[f'{ch.name}_badan']
    tree = BVHTree.FromPolygons([v.co.copy() for v in body.data.vertices], [tuple(p.vertices) for p in body.data.polygons])
    nb = ch.bodyY + ch.o['torso']; centre = Vector((0, nb - .07, 0))
    def hit(theta, elev, gap=.004):
        d = Vector((math.sin(theta) * math.cos(elev), math.sin(elev), -math.cos(theta) * math.cos(elev)))
        loc, nrm, _, _ = tree.ray_cast(centre + d * .6, -d)
        return (loc + nrm * gap) if loc is not None else centre + d * .2
    return hit, nb


def shirt_collar(ch, mat, stand=.024, open_deg=26, tip_deg=176, back_elev=42, tip_elev=4, name='kerah'):
    """theta 0 = tengkuk, ±180 = depan. Satu lembar: kaki kerah melingkari leher, lipatan, daun kerah rebah sampai tepi luar."""
    o = ch.o; hit, nb = collar_rays(ch); rn = o['neck'] * 1.17
    th_in, th_out = math.radians(180 - open_deg), math.radians(tip_deg)
    N, rows = 72, []
    for i in range(N + 1):
        t = -1 + 2 * i / N; a = abs(t); sg = 1 if t >= 0 else -1
        th = sg * a * th_in; tho = sg * a ** 1.15 * th_out
        hs = stand * (1 - .45 * a ** 3)
        ring = lambda r, y, ang=th: Vector((math.sin(ang) * r, y, -math.cos(ang) * r))
        p0 = ring(rn - .002, nb - .016); p1 = ring(rn, nb + hs); p2 = ring(rn + .009, nb + hs + .004)
        e = hit(tho, math.radians(back_elev - (back_elev - tip_elev) * a ** 1.6))
        f = ring(rn + .016, nb + hs - .004)
        m1 = f.lerp(e, .45); m1.y += .005 * (1 - a)
        m2 = f.lerp(e, .78); m2.y += .002
        rows.append([p0, p1, p2, f, m1, m2, e])
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rows]
    for i in range(N):
        for j in range(len(rows[0]) - 1):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ch.part(name, bm, mat, ch.rigid('chest'), mods=[SOLID(.004), SUB(1)])


def front_patch(ch, mat, x0, x1, y0, y1, gap=.0015, name='plaket', nx=6, ny=14, round_bottom=0.0):
    """Lembar kain tipis yang MENEMPEL di depan badan mengikuti lengkungnya (sinar dari depan ke badan yang sudah
    dihaluskan), bukan balok yang ditempel. round_bottom = ujung bawah dibulatkan (0 = lurus)."""
    body = bpy.data.objects[f'{ch.name}_badan']
    tree = BVHTree.FromPolygons([v.co.copy() for v in body.data.vertices], [tuple(p.vertices) for p in body.data.polygons])
    def on(x, y):
        loc, nrm, _, _ = tree.ray_cast(Vector((x, y, .8)), Vector((0, 0, -1)))
        return loc + nrm * gap, nrm
    bm = bmesh.new(); grid = []
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny; row = []
        for i in range(nx + 1):
            u = i / nx; x = x0 + (x1 - x0) * u
            if round_bottom and j == ny:            # ujung bawah membulat: titik tepi naik sedikit
                y_ = y + round_bottom * (2 * u - 1) ** 2
            else:
                y_ = y
            row.append(bm.verts.new(on(x, y_)[0]))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ch.part(name, bm, mat, ch.torso_w, mods=[SOLID(.0025), BEVEL(.0012, 2)])
    return on


def flat_button(ch, mat, on, x, y, r=.0068, name='kancing'):
    """Kancing baju = cakram pipih yang rebah di kain; bola kecil akan terlihat seperti paku."""
    p, nrm = on(x, y)
    rot = Vector((0, 0, 1)).rotation_difference(nrm).to_matrix().to_4x4()
    bm = bmesh.new(); cyl(bm, r, r * .92, .0026, T(*(p + nrm * .0026)) @ rot @ R(math.pi / 2, 0, 0), seg=24)
    ch.part(name, bm, mat, ch.torso_w, mods=[BEVEL(.0009, 2)])
