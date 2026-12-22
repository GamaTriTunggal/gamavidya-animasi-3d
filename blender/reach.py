# Tangan meraih titik: hitung sudut lengan [shX, shZ, elX, putar] supaya titik genggam tangan tepat di sasaran (tanpa
# Blender menghitung ulang adegan). Rumusnya sama dengan cast.Human.pose: tulang root → pelvis → spine → chest →
# upper_arm → forearm → hand, tiap putaran dinyatakan dalam ruang tokoh di kepala tulangnya.
#   grip = Grip(tokoh, -1)                         sisi -1 = tulang 'L' (tangan KANAN tokoh, sisi −x), 1 = 'R'
#   arm = grip.solve(sasaran, pos, yaw, lean=.1)   sasaran (ruang three) untuk titik genggam di antara ibu jari & telunjuk
#   M = grip.hand(arm, pos, yaw, lean=.1)          matriks dunia tulang tangan (untuk menaruh uang/barang di tangan)
import math
import bpy
from mathutils import Matrix, Vector, Euler
from kit import T, R


def _rot3(x=0, y=0, z=0):
    return Matrix.Rotation(x, 3, 'X') @ Matrix.Rotation(y, 3, 'Y') @ Matrix.Rotation(z, 3, 'Z')


class Grip:
    # batas sudut: lengan atas ke depan/atas … ke belakang, ke dalam … ke luar, siku, putar. Siku paling dalam −2,05: lebih
    # dari itu kain lengan baju pendek menyentuh lengan bawah (pemeriksa fisika)
    LO = (-2.9, -.7, -2.05, -1.2)
    HI = (.9, 1.5, 0.0, 1.2)

    def __init__(self, ch, side):
        self.ch, self.s = ch, side
        k = 'L' if side < 0 else 'R'
        self.chain = ['root', 'pelvis', 'spine', 'chest', 'upper_arm.' + k, 'forearm.' + k, 'hand.' + k]
        B = ch.arm.data.bones
        self.rest = {b: B[b].matrix_local.copy() for b in self.chain}
        self.par = {b: (B[b].parent.name if B[b].parent else None) for b in self.chain}
        s, A = side, ch.A
        hand = ch.el[s] @ T(0, -.29 * A, 0)
        thumb = (hand @ T(-s * .01, -.012, .045) @ R(.6, 0, -s * .4) @ T(0, -.045, 0)).translation
        index = (hand @ T(-s * .006, -.05, .025) @ R(0, 0, -s * .45) @ T(0, -.045 * .72, 0)).translation
        self.grip_rest = (thumb + index) / 2                       # titik jepit ibu jari–telunjuk (ruang tokoh, pose diam)
        self.palm_rest = hand.translation.copy()
        el = ch.el[s]                                              # titik-titik lengan bawah & tangan (untuk cek cepat)
        self.fore_rest = [el.translation.copy()] + [(el @ T(0, -.245 * A * k, 0)).translation for k in (.35, .7, 1.0)]
        self.hand_rest = [hand.translation.copy(), (hand @ T(0, -.06, 0)).translation, self.grip_rest.copy()]
        # titik-titik permukaan tangan sungguhan (mesh lengan, bobot tulang tangan > 0,5), untuk syarat `floor`
        o = bpy.data.objects[f'{ch.name}_lengan{k}']; gi = o.vertex_groups.get('hand.' + k)
        pts = [v.co.copy() for v in o.data.vertices if gi and any(g.group == gi.index and g.weight > .5 for g in v.groups)]
        self.skin_rest = pts[::max(1, len(pts) // 80)]
        o = ch.o
        knee_h = o['legLen'] * .5 + .02
        self.leg = (o['legLen'] - knee_h, knee_h - .08)

    def _basis(self, b, Rm, loc=None):
        M = self.rest[b].to_3x3()
        q = (M.inverted() @ Rm @ M).to_quaternion()
        out = q.to_matrix().to_4x4()
        if loc: out = Matrix.Translation(loc) @ out
        return out

    def pose_mats(self, arm, lean=0, twist=0, tilt=0, bob=0):
        s = self.s
        shx, shz, elx, *tw = arm
        rest = _rot3(0, 0, s * .16)
        rot = {'root': None, 'pelvis': _rot3(), 'spine': _rot3(lean, twist, tilt), 'chest': _rot3(),
               self.chain[4]: _rot3(shx, -s * (tw[0] if tw else 0), s * shz) @ rest.inverted(),
               self.chain[5]: rest @ _rot3(elx + .3, 0, 0) @ rest.inverted(), self.chain[6]: _rot3()}
        P = {}
        for b in self.chain:
            basis = Matrix.Translation((0, bob, 0)) if b == 'root' else self._basis(b, rot[b])
            p = self.par[b]
            P[b] = (P[p] @ self.rest[p].inverted() @ self.rest[b] @ basis) if p else self.rest[b] @ basis
        return P

    def world(self, pos, yaw):
        return Matrix.Translation(pos) @ Euler((0, yaw, 0)).to_matrix().to_4x4()

    def hand(self, arm, pos, yaw, **body):
        """Matriks dunia (ruang three) tulang tangan dalam pose, termasuk letak & arah tokoh."""
        return self.world(pos, yaw) @ self.pose_mats(arm, **body)[self.chain[6]]

    def deform(self, arm, pos, yaw, **body):
        """Matriks: titik tangan dalam pose diam (ruang tokoh) → letak dunia sesudah berpose."""
        b = self.chain[6]
        return self.world(pos, yaw) @ self.pose_mats(arm, **body)[b] @ self.rest[b].inverted()

    def arm_points(self, arm, pos, yaw, **body):
        """Titik dunia sepanjang lengan bawah (siku → pergelangan) dan tangan (telapak, jari, titik genggam)."""
        P = self.pose_mats(arm, **body); Wm = self.world(pos, yaw)
        Df = Wm @ P[self.chain[5]] @ self.rest[self.chain[5]].inverted(); Dh = Wm @ P[self.chain[6]] @ self.rest[self.chain[6]].inverted()
        return [Df @ p for p in self.fore_rest], [Dh @ p for p in self.hand_rest]

    def point(self, arm, pos, yaw, p=None, **body):
        return self.deform(arm, pos, yaw, **body) @ (self.grip_rest if p is None else p)

    def low(self, arm, pos, yaw, **body):
        """Titik terendah permukaan tangan (dunia, ruang three)."""
        D = self.deform(arm, pos, yaw, **body)
        return min((D @ p for p in self.skin_rest), key=lambda v: v.y)

    def solve(self, target, pos, yaw, guess=(-.6, .15, -1.0, 0.0), point=None, palm=None, w_palm=.15, prefer=None, elbow_min=None, floor=None, **body):
        """Kuadrat terkecil teredam: titik genggam → sasaran. palm = arah dunia yang diinginkan untuk punggung/telapak
        (sumbu x lokal tangan dikali sisi: menghadap ke dalam saat lengan tergantung). prefer = sudut pilihan (lemah).
        elbow_min = siku minimal setinggi ini (m): lengan bawah melewati tepi meja/laci dari atas, bukan menyapunya.
        floor = permukaan tangan tidak boleh lebih rendah dari ini (m), mis. tutup kotak yang disentuh."""
        target = Vector(target); x = list(guess) + [0.0] * (4 - len(guess))
        pref = list(prefer or x); wr = .02
        def resid(v):
            r = list(self.point(v, pos, yaw, point, **body) - target)
            if palm is not None:
                D = self.deform(v, pos, yaw, **body).to_3x3()
                n = (D @ Vector((-self.s, 0, 0))).normalized()
                r += list((n - Vector(palm).normalized()) * w_palm)
            if elbow_min is not None:
                r.append(max(0.0, elbow_min - self.arm_points(v, pos, yaw, **body)[0][0].y))
            if floor is not None:
                r.append(2 * max(0.0, floor - self.low(v, pos, yaw, **body).y))
            r += [(v[i] - pref[i]) * wr for i in range(4)]
            return r
        lam = 1e-3
        for _ in range(200):
            r0 = resid(x); e0 = sum(c * c for c in r0)
            J = []
            for i in range(4):
                d = list(x); d[i] += 1e-4
                J.append([(a - b) / 1e-4 for a, b in zip(resid(d), r0)])
            JTJ = Matrix([[sum(J[i][k] * J[j][k] for k in range(len(r0))) + (lam if i == j else 0) for j in range(4)] for i in range(4)])
            g = Vector([sum(J[i][k] * r0[k] for k in range(len(r0))) for i in range(4)])
            step = JTJ.inverted_safe() @ g
            nx = [min(self.HI[i], max(self.LO[i], x[i] - step[i])) for i in range(4)]
            e1 = sum(c * c for c in resid(nx))
            if e1 < e0:
                x, lam = nx, lam * .5
                if e0 - e1 < 1e-12: break
            else:
                lam *= 4
                if lam > 1e6: break
        self.err = (self.point(x, pos, yaw, point, **body) - target).length
        return tuple(round(v, 4) for v in x)
