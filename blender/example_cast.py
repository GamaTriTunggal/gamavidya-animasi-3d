# Tokoh contoh: dua penjual (Bu Ratna, Mas Bayu) dan dua pembeli (Dimas, Lia). Wajah harus menyerupai manusia, tanpa merek,
# tanpa pola berlubang rapat. Kerangka & wajah = cast.Human; tokoh baru dibuat dengan pola yang sama.
import bpy, bmesh, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from kit import T, R, S, obj, sphere, cyl, cube, torus, hair_bm, hair_material, SUB, SOLID, BEVEL
from cast import Human, _pants_and_shoes, _arms_skin, shirt_untucked, round_collar, phone_in_hand

RATNA = dict(
    R=.182, legLen=.6, torso=.48, waist=.205, belly=.222, chest=.228, shoulder=.2, neck=.06, hipX=.102,
    shape=dict(w=.93, jaw=.3, chin=.14), brow=(.31, .07), iris='#2a180d', brow_color='#231a15', face=dict(eyeS=.96),
    mats=dict(skin=('#c98e63', dict(rough=.45, sss=.17)), shirt=('#6b4a78', dict(rough=.8, sheen=.35)), collar=('#5c3f68', dict(rough=.8, sheen=.35)),
              pants=('#3f3a45', dict(rough=.82, sheen=.2)), shoe=('#8a5a3c', dict(rough=.5)), hair=('#1c1512', dict(rough=.5, sheen=.18)),
              grey=('#8f8983', dict(rough=.5)),
              apron=('#d39b2a', dict(rough=.85, sheen=.3)), apron_dark=('#b9831c', dict(rough=.85, sheen=.3)), lash=('#1d1612', dict(rough=.35))),
)
BAYU = dict(
    R=.18, legLen=.66, torso=.5, waist=.19, belly=.195, chest=.218, shoulder=.222, neck=.066, hipX=.1,
    shape=dict(w=.9, jaw=.33, chin=.15), brow=(.34, .1), iris='#24160c', brow_color='#17120f',
    mats=dict(skin=('#9a6542', dict(rough=.45, sss=.15)), shirt=('#3d434c', dict(rough=.82, sheen=.3)), collar=('#33383f', dict(rough=.82, sheen=.3)),
              pants=('#384a66', dict(rough=.85, sheen=.15)), shoe=('#2b2b2e', dict(rough=.4, coat=.3)), hair=('#15100d', dict(rough=.55, sheen=.12)),
              apron=('#9a6640', dict(rough=.75, sheen=.25)), apron_dark=('#82532f', dict(rough=.75, sheen=.25))),
)
DIMAS = dict(
    R=.178, legLen=.67, torso=.49, waist=.172, belly=.175, chest=.205, shoulder=.215, neck=.062, hipX=.095,
    shape=dict(w=.86, jaw=.44, chin=.2), brow=(.3, .07), iris='#24160c', brow_color='#1a1411',
    mats=dict(skin=('#d29a72', dict(rough=.45, sss=.17)), shirt=('#f0ece4', dict(rough=.82, sheen=.35)), sleeve=('#2f4b7c', dict(rough=.82, sheen=.35)),
              pants=('#5677a8', dict(rough=.85, sheen=.15)), shoe=('#ece9e2', dict(rough=.55)), hair=('#17110e', dict(rough=.55, sheen=.12)),
              headset=('#26282c', dict(rough=.35, coat=.3)), cushion=('#3d4046', dict(rough=.7, sheen=.3)), ring=('#e2a33a', dict(rough=.4))),
)
LIA = dict(
    R=.176, legLen=.63, torso=.46, waist=.178, belly=.19, chest=.21, shoulder=.192, neck=.056, hipX=.098,
    shape=dict(w=.84, jaw=.46, chin=.21), brow=(.27, .05), iris='#2a180d', brow_color='#241a15', face=dict(eyeS=1.06),
    mats=dict(skin=('#e2ab86', dict(rough=.45, sss=.18)), shirt=('#c0533a', dict(rough=.8, sheen=.35)), collar=('#a84630', dict(rough=.8, sheen=.35)),
              pants=('#e3d6bf', dict(rough=.85, sheen=.2)), shoe=('#d9c2b0', dict(rough=.5)), hair=('#1b1411', dict(rough=.5, sheen=.18)),
              tie=('#2f2a33', dict(rough=.5)), band=('#f3e9d8', dict(rough=.35, coat=.3)), lash=('#1d1612', dict(rough=.35)),
              phone=('#22262b', dict(rough=.25, coat=.6)), glass=('#0f1418', dict(rough=.08, coat=1))),
)

def _rest_tree(ch, parts):
    """BVH bagian tokoh dalam pose diam (mesh sudah final, koordinat = ruang akar tokoh)."""
    verts, polys = [], []
    for p in parts:
        o = bpy.data.objects[f'{ch.name}_{p}']
        base = len(verts); verts += [v.co.copy() for v in o.data.vertices]
        polys += [tuple(base + i for i in q.vertices) for q in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def _sheet(bm, grid):
    vs = [[bm.verts.new(p) for p in row] for row in grid]
    for j in range(len(vs) - 1):
        for i in range(len(vs[0]) - 1):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def waist_apron(ch, m, hem=.44, half=(.21, .19), band=.045):
    """Celemek pinggang. Tali pinggang kain melingkar di atas ujung kaus. Lembar depan jatuh lurus seperti kain
    sungguhan, tidak mengikuti lekuk tiap paha, sampai pertengahan paha; ada saku dua ruang. Simpul + dua ujung tali
    di belakang. Semua jarak dari tubuh diukur dengan sinar ke mesh badan & celana dalam pose diam. Tiap jarak lebih
    besar dari tebal kain, jadi kain tidak masuk ke tubuh walau tebalnya mengarah ke dalam."""
    tree = _rest_tree(ch, ('badan', 'celana'))
    b = ch.bodyY; y0, y1 = b - .012, b - .012 + band

    def radial(th, y):
        d = Vector((math.sin(th), 0, math.cos(th)))
        loc = tree.ray_cast(Vector((0, y, 0)) + d * .8, -d)[0]
        return Vector((loc.x, 0, loc.z)).length if loc is not None else 0.0

    def front(x, y):
        loc = tree.ray_cast(Vector((x, y, .8)), Vector((0, 0, -1)))[0]
        return loc.z if loc is not None else -1.0

    def back(x, y):
        loc = tree.ray_cast(Vector((x, y, -.8)), Vector((0, 0, 1)))[0]
        return loc.z if loc is not None else 1.0

    # tali pinggang: jari-jari tiap sudut = permukaan terluar sepanjang lebar tali (+ sedikit di atas/bawahnya) + 7 mm
    N = 96
    ring = []
    for i in range(N):
        th = 2 * math.pi * i / N
        r = max(radial(th, y0 - .01 + k * (band + .02) / 6) for k in range(7)) + .007
        ring.append((math.sin(th) * r, math.cos(th) * r))
    bm = bmesh.new(); vs = [[bm.verts.new((x, y, z)) for (x, z) in ring] for y in (y0, y1)]
    for i in range(N):
        bm.faces.new((vs[0][i], vs[0][(i + 1) % N], vs[1][(i + 1) % N], vs[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ch.part('celemek_tali', bm, m['apron_dark'], ch.torso_w, mods=[SOLID(.004), BEVEL(.0015, 2)])
    r_front = ring[0][1]

    # lembar depan: tirai lurus — z(x) = titik terdepan tubuh di kolom x (dari ujung bawah sampai bawah tali) + 1,2 cm;
    # ujung bawah sedikit mengembang
    nx, ny = 28, 22
    def xs(v): return half[0] + (half[1] - half[0]) * v
    curtain = {}
    def zc(x):
        k = round(x, 4)
        if k not in curtain:
            curtain[k] = max(front(x, hem + (y0 + .005 - hem) * t / 12) for t in range(13)) + .012
        return curtain[k]
    grid = []
    for j in range(ny + 1):
        v = j / ny; y = hem + (y0 + .006 - hem) * v; w = xs(v); row = []
        for i in range(nx + 1):
            u = i / nx; x = -w + 2 * w * u
            z = max(zc(x), 0.0) + .008 * (1 - v) ** 2
            if v > .85: z = min(z, r_front - .001 + (zc(x) - r_front) * (1 - (v - .85) / .15)) if zc(x) > r_front else z
            row.append(Vector((x, y, z)))
        grid.append(row)
    bm = bmesh.new(); _sheet(bm, grid)
    ch.part('celemek', bm, m['apron'], ch.rigid('pelvis'), mods=[SOLID(.004), BEVEL(.0015, 2)])

    # saku dua ruang: lembar di depan celemek (di luar tebal kain celemek ke arah mana pun) + jahitan tengah
    px, py0, py1 = .12, hem + .06, hem + .17
    grid = []
    for j in range(9):
        y = py0 + (py1 - py0) * j / 8; row = []
        for i in range(13):
            x = -px + 2 * px * i / 12
            row.append(Vector((x, y, max(zc(x), 0.0) + .008 * (1 - (y - hem) / (y0 - hem)) ** 2 + .009)))
        grid.append(row)
    bm = bmesh.new(); _sheet(bm, grid)
    ch.part('celemek_saku', bm, m['apron_dark'], ch.rigid('pelvis'), mods=[SOLID(.003), BEVEL(.001, 2)])
    zs = max(zc(0.0), 0.0) + .008 * (1 - ((py0 + py1) / 2 - hem) / (y0 - hem)) ** 2 + .0125
    bm = bmesh.new(); cube(bm, .006, py1 - py0 - .01, .002, T(0, (py0 + py1) / 2, zs))
    ch.part('celemek_jahitan', bm, m['apron'], ch.rigid('pelvis'))

    # simpul di belakang + dua ujung tali menjuntai (tiap titik diukur dari punggung/celana)
    yk = (y0 + y1) / 2
    r_back = ring[N // 2][1] * -1
    bm = bmesh.new(); sphere(bm, .024, T(0, yk, -(r_back + .004 + .013)) @ S(1.25, .85, .55), 24, 16)
    ch.part('celemek_simpul', bm, m['apron_dark'], ch.torso_w, mods=[SUB(1)])
    for sg in (-1, 1):
        rows = []
        for k in range(9):
            t = k / 8; x = sg * (.012 + .05 * t); y = yk - .01 - .14 * t
            zb = min(back(x + d, y + e) for d in (-.02, 0, .02) for e in (-.02, 0, .02))
            zb = min(zb, -(r_back + .004)) if y > y0 - .005 else zb
            c = Vector((x, y, zb - .009)); w = Vector((math.cos(sg * .3), math.sin(sg * .3), 0)) * .015
            rows.append((c - w, c + w))
        bm = bmesh.new(); _sheet(bm, [list(r) for r in rows])
        ch.part(f'celemek_ujung{sg}', bm, m['apron_dark'], ch.rigid('pelvis'), mods=[SOLID(.003)])


def _lashes(ch, m):
    """Bulu mata atas sedikit lebih tebal di ujung luar."""
    Rr = ch.o['R']
    for s in (-1, 1):
        bm = bmesh.new(); cube(bm, .1 * Rr, .03 * Rr, .03 * Rr, T(s * .16 * Rr, .12 * Rr, .055 * Rr) @ R(0, 0, s * -.35))
        obj(f'{ch.name}_bulu_ujung{s}', bm, m['lash'], ch.eyes[s]['eye'], mods=[BEVEL(.004, 2)])


def _tube(bm, pts, radii, flat=1.0, seg=24, tip=True):
    """Tabung melengkung: cincin per titik tegak lurus arah jalur; ujung akhir meruncing ke satu titik (tip) atau rata."""
    rings, prev_n = [], None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = prev_n if prev_n is not None else (Vector((1, 0, 0)) if abs(t.x) < .9 else Vector((0, 1, 0)))
        n = (n - t * n.dot(t)).normalized(); prev_n = n; bnorm = t.cross(n)
        rings.append([bm.verts.new(p + (n * math.cos(a) + bnorm * math.sin(a) * flat) * radii[i])
                      for a in (2 * math.pi * k / seg for k in range(seg))])
    for i in range(len(rings) - 1):
        for k in range(seg):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
    if tip:
        tv = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * radii[-1] * 1.4)
        for k in range(seg): bm.faces.new((rings[-1][k], rings[-1][(k + 1) % seg], tv))
    else:
        bm.faces.new(rings[-1])
    bm.faces.new(rings[0][::-1])


def make_ratna(parent):
    def clothes(ch):
        m = ch.mats
        _pants_and_shoes(ch, m['pants'], m['shoe'])
        shirt_untucked(ch, m['shirt'], .19, flare=1.1)             # kaus lengan pendek, tidak dimasukkan
        _arms_skin(ch, m['skin'], from_shoulder=True)
        round_collar(ch, m)
        waist_apron(ch, m)

    def face(ch, hc, surf):
        m, Rr, shape = ch.mats, ch.o['R'], ch.shape
        # rambut pendek bervolume (mengembang di kedua sisi), poni miring menyapu dari belahan kiri, sedikit uban di samping & belakang bawah;
        # cuping telinga tetap terlihat
        hm = hair_material('ratna_rambut_m', RATNA['mats']['hair'][0], grey=RATNA['mats']['grey'][0], grey_from=.05 * Rr, grey_to=-.25 * Rr)
        obj('ratna_rambut', hair_bm(Rr, shape, 1.13, front=.98, side=1.62, back=2.2, top=1.1, sweep=.42, edge_k=(1.08, 1.2), taper=.5,
                                    bulges=[((-.6, .6, .4), .1, .12), ((.6, .55, .35), .07, .14), ((.35, .85, .45), .08, .12)],
                                    grooves=(16, .02)), hm, hc, mods=[SOLID(.01), SUB(1)])
        _lashes(ch, m)

    return Human('ratna', RATNA, parent, clothes, face)


def make_bayu(parent):
    def clothes(ch):
        m = ch.mats
        _pants_and_shoes(ch, m['pants'], m['shoe'])
        shirt_untucked(ch, m['shirt'], .18)
        _arms_skin(ch, m['skin'], from_shoulder=True)
        round_collar(ch, m)
        waist_apron(ch, m, hem=.5, half=(.2, .18))

    def face(ch, hc, surf):
        Rr, shape = ch.o['R'], ch.shape
        # rambut belah tengah: garis rambut tinggi di tengah dahi, dua sisi jatuh menutupi pelipis, alur belahan di tengah
        hb = hair_bm(Rr, shape, 1.09, front=.86, side=1.36, back=1.9, top=1.1, sideburn=.12, locks=(4, .5, math.pi / 4),
                     bulges=[((-.45, .75, .5), .09, .1), ((.45, .75, .5), .09, .1)], grooves=(26, .014))
        for v in hb.verts:
            if v.co.z > 0 and v.co.y > .15 * Rr:
                v.co *= 1 - .06 * math.exp(-(v.co.x / (.07 * Rr)) ** 2)
        obj('bayu_rambut', hb, hair_material('bayu_rambut_m', BAYU['mats']['hair'][0]), hc, mods=[SOLID(.008), SUB(1)])

    return Human('bayu', BAYU, parent, clothes, face)


def neck_headphones(ch, m, gap=.005):
    """Headphone melingkar di leher. Bando kaku (lingkaran miring: belakang lebih tinggi) bersandar di kerah belakang;
    tingginya dinaikkan sampai seluruh bando berjarak >= 5 mm dari badan, leher, dan kerah (sinar ke bawah). Dua mangkuk
    rebah di dada atas kiri-kanan, dinaikkan selangkah demi selangkah sampai tidak bersinggungan dengan tubuh."""
    tree = _rest_tree(ch, ('badan', 'leher', 'kerah'))
    b, T0 = ch.bodyY, ch.o['torso']; rr, tube, a = ch.o['neck'] * 1.4 + .035, .011, .035

    def down(x, z):
        hit = tree.ray_cast(Vector((x, b + T0 + .5, z)), Vector((0, -1, 0)))
        return (hit[0], hit[1]) if hit[0] is not None else (None, None)

    span, N = math.radians(116), 48
    ths = [-span + 2 * span * i / N for i in range(N + 1)]
    need = []
    for th in ths:
        hmax = -1.0
        for dr in (-tube, 0, tube):
            for dt in (-.05, 0, .05):
                loc, _ = down((rr + dr) * math.sin(th + dt), -(rr + dr) * math.cos(th + dt))
                if loc is not None: hmax = max(hmax, loc.y)
        need.append(hmax + tube + gap - a * math.cos(th))
    yc = max(need)
    path = [Vector((rr * math.sin(th), yc + a * math.cos(th), -rr * math.cos(th))) for th in ths]
    bm = bmesh.new(); _tube(bm, path, [tube] * len(path), flat=.7, seg=16, tip=False)
    ch.part('headset_bando', bm, m['headset'], ch.rigid('chest'), mods=[BEVEL(.002, 2)])
    body_t = tree
    for s, P in ((-1, path[0]), (1, path[-1])):
        foot, nrm = down(P.x * 1.04, P.z + .03)
        out = Vector((P.x, 0, P.z)).normalized()
        ax = (nrm.normalized() + out * .8).normalized()
        rot = Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4()
        lift = .0
        for _ in range(40):
            c = foot + ax * (.016 + gap + lift)
            cup = bmesh.new(); cyl(cup, .042, .04, .03, T(*c) @ rot @ R(math.pi / 2, 0, 0), seg=32)
            if not BVHTree.FromBMesh(cup).overlap(body_t): break
            cup.free(); lift += .002
        ch.part(f'headset_mangkuk{s}', cup, m['headset'], ch.rigid('chest'), mods=[BEVEL(.006, 3)])
        bm = bmesh.new(); cyl(bm, .034, .034, .006, T(*(c + ax * .0175)) @ rot @ R(math.pi / 2, 0, 0), seg=32)
        ch.part(f'headset_cincin{s}', bm, m['ring'], ch.rigid('chest'), mods=[BEVEL(.002, 2)])


def make_dimas(parent):
    def clothes(ch):
        m = ch.mats
        _pants_and_shoes(ch, m['pants'], m['shoe'])
        shirt_untucked(ch, m['shirt'], .17)
        for k in 'LR':                                     # kaus dua warna: lengan & kerah biru tua
            ms = bpy.data.objects[f'dimas_lengan_baju{k}'].data.materials; ms.clear(); ms.append(m['sleeve'])
        _arms_skin(ch, m['skin'], from_shoulder=True)
        round_collar(ch, dict(collar=m['sleeve']))
        neck_headphones(ch, m)

    def face(ch, hc, surf):
        Rr, shape = ch.o['R'], ch.shape
        # rambut pendek rapi dengan poni tipis di atas alis
        obj('dimas_rambut', hair_bm(Rr, shape, 1.08, front=1.08, side=1.5, back=1.98, top=1.08, sideburn=.1,
                                    bulges=[((0, .9, .4), .05, .2)], grooves=(18, .014)),
            hair_material('dimas_rambut_m', DIMAS['mats']['hair'][0]), hc, mods=[SOLID(.01), SUB(1)])

    return Human('dimas', DIMAS, parent, clothes, face)


def make_lia(parent):
    def clothes(ch):
        m = ch.mats
        _pants_and_shoes(ch, m['pants'], m['shoe'])        # celana panjang krem
        shirt_untucked(ch, m['shirt'], .18, flare=1.1)             # kaus merah bata lengan pendek
        _arms_skin(ch, m['skin'], from_shoulder=True)
        round_collar(ch, m)
        phone_in_hand(ch, 1)                                       # HP di tangan kanan (bayar pakai kode QR di warung)

    def face(ch, hc, surf):
        m, Rr, shape = ch.mats, ch.o['R'], ch.shape
        # rambut disisir ke belakang (dahi terbuka), bando krem, dikuncir kuda di belakang-atas kepala
        hb = hair_bm(Rr, shape, 1.075, front=1.0, side=1.55, back=2.0, top=1.07, sideburn=.2, sweep=.1, grooves=(22, .012),
                     edge_k=(1.0, 1.02), taper=.4)
        hb.normal_update(); tree = BVHTree.FromBMesh(hb)   # tanpa normal_update normal sinar = nol
        hm = hair_material('lia_rambut_m', LIA['mats']['hair'][0])
        obj('lia_rambut', hb, hm, hc, mods=[SOLID(.01), SUB(1)])
        # bando: busur dari atas telinga kiri ke kanan, sedikit di depan ubun-ubun, 4 mm di atas permukaan rambut
        tilt, path = .42, []
        for i in range(31):
            ph = math.radians(-78 + 156 * i / 30)   # ujung di atas daun telinga, tidak melewatinya
            d = Vector((math.sin(ph), math.cos(ph) * math.cos(tilt), math.cos(ph) * math.sin(tilt)))
            hit, nrm = tree.ray_cast(d * 3 * Rr, -d)[:2]
            if nrm.dot(d) < 0: nrm = -nrm                   # normal sisi rambut bisa menghadap ke dalam: paksa keluar
            path.append(hit + nrm * .0105)
        bm = bmesh.new(); _tube(bm, path, [.0065] * len(path), flat=1.0, seg=12, tip=False)
        obj('lia_bando', bm, m['band'], hc, mods=[SUB(1)])
        # kuncir: karet di permukaan rambut, ekor keluar sedikit lalu jatuh karena berat sambil condong ke kiri tokoh,
        # menjuntai di belakang kepala; ujungnya di atas tengkuk (tidak menyentuh leher/bahu)
        d = Vector((0, .62, -.78)).normalized()
        hit, nrm = tree.ray_cast(d * 3 * Rr, -d)[:2]
        if nrm.dot(d) < 0: nrm = -nrm
        pin = hit + nrm * .06 * Rr
        pts = [hit - nrm * .03 * Rr, pin, hit + nrm * .2 * Rr + Vector((0, .05, 0)) * Rr,
               Vector((.03, .62, -1.32)) * Rr, Vector((.1, .3, -1.42)) * Rr, Vector((.2, -.05, -1.36)) * Rr,
               Vector((.3, -.4, -1.24)) * Rr, Vector((.38, -.72, -1.08)) * Rr]
        bm = bmesh.new(); _tube(bm, pts, [r * Rr for r in (.13, .11, .21, .25, .25, .22, .16, .07)], flat=.8)
        obj('lia_kuncir', bm, hm, hc, mods=[SUB(1)])
        rot = Vector((0, 0, 1)).rotation_difference(nrm).to_matrix().to_4x4()
        bm = bmesh.new(); torus(bm, .165 * Rr, .045 * Rr, T(*pin) @ rot, seg=32, tube=10)
        obj('lia_ikat', bm, m['tie'], hc)
        _lashes(ch, m)

    return Human('lia', LIA, parent, clothes, face)


BUILDERS = dict(ratna=make_ratna, bayu=make_bayu, dimas=make_dimas, lia=make_lia)
LABELS = dict(ratna='Bu Ratna - Pemilik warung', bayu='Mas Bayu - Penjaga warung', dimas='Dimas - Pembeli', lia='Lia - Pembeli')
