# Set contoh: warung kelontong kecil umum, tanpa merek. Isi barang = kotak, botol, kemasan polos berwarna. Tidak ada
# deretan bulatan rapat: tutup botol dalam krat, butir telur, dan permen kecil sengaja tidak dipakai, karena sebagian
# penonton tidak nyaman melihat pola seperti itu.
#   meja jualan di tengah (z ≈ -.35), penjual di belakangnya (z ≈ -1.0), pembeli di depan (z ≈ .4);
#   muka warung terbuka ke jalan (+z), rak barang di dinding belakang, papan nama di atas rak.
import bpy, bmesh, math, os, random
from kit import HERE, material, lin, T, R, UP, obj, sphere, cyl, cube, BEVEL, SUB, light, look_rot

TOP = .845                     # tinggi meja mengikuti proporsi tokoh
SPOT = dict(keeper=(-.15, 0, -1.0), front=(.45, 0, .4))
WALL_Z, SIDE_X, FRONT_Z, CEIL = -1.95, 2.0, .7, 3.0


def _uv_planar(o, inv, w, h):
    me = o.data; uv = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = inv @ me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (v.x / w + .5, v.y / h + .5)


def _tiles(name, c1, c2, grout, scale):
    m = material(name, c1, rough=.3)
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    br = nt.nodes.new('ShaderNodeTexBrick'); br.offset = 0; br.squash = 1
    br.inputs['Color1'].default_value = (*lin(c1), 1); br.inputs['Color2'].default_value = (*lin(c2), 1)
    br.inputs['Mortar'].default_value = (*lin(grout), 1); br.inputs['Scale'].default_value = scale
    br.inputs['Mortar Size'].default_value = .012; br.inputs['Brick Width'].default_value = .5; br.inputs['Row Height'].default_value = .5
    nt.links.new(br.outputs['Color'], b.inputs['Base Color'])
    co = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value = (math.pi / 2, 0, 0)
    nt.links.new(co.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], br.inputs['Vector'])
    return m


def _glass(name):
    """Kaca toples: tembus pandang lewat alfa (kaca transmisi Eevee tampil hitam pekat di render pertama)."""
    m = material(name, '#f4f8fa', rough=.06, coat=.6)
    m.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .22
    if hasattr(m, 'surface_render_method'): m.surface_render_method = 'BLENDED'
    return m


PALETTE = ['#e2463b', '#f2c040', '#2f86de', '#2bb673', '#f08a3c', '#8f5bd6', '#e85a8a', '#3fb6c6', '#f4efe6', '#c0533a']


def _shelf_goods(root, rng, x0, x1, y, z_back, depth, mats, kind):
    """Satu papan rak diisi barang berjajar rapat dari kiri ke kanan; ukuran & warna acak (bibit tetap)."""
    x = x0 + .02
    while True:
        if kind == 'box':
            w, h, d = rng.uniform(.1, .2), rng.uniform(.16, .3), rng.uniform(.12, .22)
        elif kind == 'bottle':
            w = rng.uniform(.07, .09); h = rng.uniform(.22, .3); d = w
        else:   # kemasan bantal (mi, kopi sachet besar, gula 1 kg)
            w, h, d = rng.uniform(.12, .18), rng.uniform(.18, .24), rng.uniform(.06, .09)
        if x + w > x1 - .02: break
        c = rng.choice(PALETTE); cx = x + w / 2; cz = z_back + .03 + d / 2 + rng.uniform(0, depth - d - .06)
        bm = bmesh.new()
        if kind == 'bottle':
            cyl(bm, w / 2, w / 2, h * .72, T(cx, y + h * .36, cz), seg=24)
            cyl(bm, w / 2, w * .2, h * .16, T(cx, y + h * .8, cz), seg=24)
            obj('botol', bm, mats['plastic'][c], root, mods=[BEVEL(.006, 2)])
            bm = bmesh.new(); cyl(bm, w * .2, w * .2, h * .08, T(cx, y + h * .92, cz), seg=16)
            obj('tutup_botol', bm, mats['cap'], root)
            bm = bmesh.new(); cyl(bm, w / 2 + .002, w / 2 + .002, h * .22, T(cx, y + h * .4, cz), seg=24)
            obj('label_botol', bm, mats['label'], root)
        elif kind == 'box':
            cube(bm, w, h, d, T(cx, y + h / 2, cz)); obj('kotak', bm, mats['card'][c], root, mods=[BEVEL(.004, 2)])
            bm = bmesh.new(); cube(bm, w + .002, h * .28, d + .002, T(cx, y + h * .55, cz)); obj('pita_kotak', bm, mats['label'], root)
        else:
            cube(bm, w, h, d, T(cx, y + h / 2, cz)); obj('kemasan', bm, mats['plastic'][c], root, mods=[BEVEL(.025, 3), SUB(1)])
        x += w + rng.uniform(.012, .03)


def open_notebook(root, at, yaw, left_img, right_imgs):
    """Buku catatan terbuka di meja (dibaca dari balik meja): sampul, dua tumpuk halaman, dan lembar bergambar. Halaman
    kiri si penulis = +x dunia, kanan = −x (penulis menghadap +z). right_imgs = beberapa versi halaman kanan; semua
    dibuat, adegan mengatur mana yang tampil. Kembalikan {jalur gambar: objek halaman kanan} + titik tengah halaman kanan."""
    base = T(at[0], TOP, at[1]) @ R(0, yaw, 0)
    flip = R(0, math.pi, 0) @ R(-math.pi / 2, 0, 0)            # lembar: x lokal → −x, y lokal (atas gambar) → +z, tebal → atas
    bm = bmesh.new(); cube(bm, .46, .004, .31, base @ T(0, .002, 0)); obj('sampul_buka', bm, material('sampul', '#2bb673', rough=.6), root)
    M_pg = material('tumpuk_kertas', '#f4efe6', rough=.7)
    for sx in (-1, 1):
        bm = bmesh.new(); cube(bm, .222, .012, .3, base @ T(sx * .113, .01, 0)); obj('tumpuk_halaman', bm, M_pg, root, mods=[BEVEL(.002, 2)])
    def sheet(name, img, sx):
        M = base @ T(sx * .113, .0165, 0) @ flip
        bm = bmesh.new(); cube(bm, .216, .296, .001, M)
        o = obj(name, bm, material(name, '#ffffff', rough=.75, image=img), root, smooth=False); _uv_planar(o, M.inverted(), .216, .296)
        return o
    sheet('halaman_kiri', left_img, 1)
    right = {img: sheet('halaman_kanan_%d' % i, img, -1) for i, img in enumerate(right_imgs)}
    return right, (base @ T(-.113, .017, 0)).translation


def make_warung(root, notebook=None):
    """notebook=None → buku tertutup + pulpen di sisi depan meja (lembar desain). Atau dict(at=(x, z), yaw, left, right=[…])
    → buku terbuka (open_notebook); kembalian berisi 'notebook' = hasil open_notebook."""
    out = {}
    rng = random.Random(20261220)
    # lantai keramik 40 cm + jalan di depan
    bm = bmesh.new(); cube(bm, 4.0, .02, 2.65, T(0, -.01, (WALL_Z + FRONT_Z) / 2)); obj('lantai', bm, _tiles('keramik', '#ece6da', '#e4ddcf', '#c9bfae', 2.5), root, smooth=False)
    bm = bmesh.new(); cube(bm, 14, .02, 8, T(0, -.03, FRONT_Z + 4)); obj('jalan', bm, material('jalan', '#9a958c', rough=.9), root, smooth=False)
    # dinding: belakang + dua samping (muka warung terbuka); cat biru muda, plint keramik setinggi 1 m
    M_wall, M_tile = material('dinding', '#d7e6ee', rough=.9), _tiles('keramik_dinding', '#f4f1ea', '#efebe2', '#d5cfc3', 3.0)
    bm = bmesh.new(); cube(bm, 2 * SIDE_X, 3.0, .1, T(0, 1.5, WALL_Z - .05)); obj('dinding_belakang', bm, M_wall, root, smooth=False)
    for s in (-1, 1):
        bm = bmesh.new(); cube(bm, .1, 3.0, FRONT_Z - WALL_Z, T(s * (SIDE_X + .05), 1.5, (WALL_Z + FRONT_Z) / 2)); obj('dinding_samping', bm, M_wall, root, smooth=False)
        bm = bmesh.new(); cube(bm, .012, 1.0, FRONT_Z - WALL_Z, T(s * (SIDE_X - .006), .5, (WALL_Z + FRONT_Z) / 2)); obj('keramik_samping', bm, M_tile, root, smooth=False)
        # tiang muka warung (kayu) + papan atas muka
        bm = bmesh.new(); cube(bm, .14, 3.0, .14, T(s * (SIDE_X - .07), 1.5, FRONT_Z - .07)); obj('tiang', bm, material('tiang', '#7a5434', rough=.6), root, mods=[BEVEL(.01, 2)])
    bm = bmesh.new(); cube(bm, 2 * SIDE_X, .45, .14, T(0, 2.78, FRONT_Z - .07)); obj('balok_muka', bm, material('balok', '#7a5434', rough=.6), root, mods=[BEVEL(.01, 2)])
    bm = bmesh.new(); cube(bm, 2 * SIDE_X, 1.0, .012, T(0, .5, WALL_Z + .006)); obj('keramik_belakang', bm, M_tile, root, smooth=False)
    # plafon + dinding muka bangunan di atas balok (tanpa ini bidikan dari jalan melihat ruang kosong di atas)
    bm = bmesh.new(); cube(bm, 2 * SIDE_X + .2, .04, FRONT_Z - WALL_Z + .1, T(0, CEIL + .02, (WALL_Z + FRONT_Z) / 2)); obj('plafon', bm, material('plafon', '#f4f1ea', rough=.9), root, smooth=False)
    bm = bmesh.new(); cube(bm, 2 * SIDE_X + .5, 1.6, .16, T(0, CEIL + .8, FRONT_Z + .02)); obj('muka_atas', bm, material('muka_atas', '#e8dcc8', rough=.9), root, smooth=False)
    # atap teras: lembar miring di luar muka warung, garis merah-putih lebar (tanpa tiang di jalan: ditopang balok)
    for i in range(10):
        x0 = -SIDE_X - .1 + i * (2 * SIDE_X + .2) / 10
        bm = bmesh.new(); cube(bm, (2 * SIDE_X + .2) / 10, .02, .75, T(x0 + (2 * SIDE_X + .2) / 20, 2.72, FRONT_Z + .33) @ R(-.32, 0, 0))
        obj('atap_teras', bm, material('teras%d' % (i % 2), '#d9473a' if i % 2 == 0 else '#f4efe6', rough=.7), root, smooth=False)
    # rak kayu di dinding belakang: 5 papan, tiang di kedua ujung dan tengah
    M_wood = material('kayu_rak', '#9a6a40', rough=.55)
    rx0, rx1, rz, rd = -1.35, 1.35, WALL_Z + .02, .36
    for x in (rx0, 0.0, rx1):
        bm = bmesh.new(); cube(bm, .05, 2.15, rd, T(x, 1.075, rz + rd / 2)); obj('tiang_rak', bm, M_wood, root, mods=[BEVEL(.006, 2)])
    shelves = (.3, .74, 1.18, 1.62, 2.06)
    for y in shelves:
        bm = bmesh.new(); cube(bm, rx1 - rx0 + .05, .035, rd, T((rx0 + rx1) / 2, y, rz + rd / 2)); obj('papan_rak', bm, M_wood, root, mods=[BEVEL(.005, 2)])
    mats = dict(plastic={c: material('plastik' + c, c, rough=.3, coat=.4) for c in PALETTE},
                card={c: material('karton' + c, c, rough=.75) for c in PALETTE},
                cap=material('tutup', '#f4f1ea', rough=.35), label=material('label', '#fbf8f2', rough=.6))
    kinds = ('bottle', 'box', 'pack', 'box', 'bottle')
    for i, y in enumerate(shelves[:4]):
        for xa, xb in ((rx0 + .025, -.025), (.025, rx1 - .025)):
            _shelf_goods(root, rng, xa, xb, y + .0175, rz, rd, mats, kinds[(i + (xa > 0)) % len(kinds)])
    # papan nama di atas rak (tulisan umum, tanpa nama toko sungguhan)
    sign = T(0, 2.55, WALL_Z + .02)
    bm = bmesh.new(); cube(bm, 1.6, .5, .02, sign)
    so = obj('papan_nama', bm, material('papan_nama', '#ffffff', rough=.5, image=os.path.join(HERE, 'tex', 'ebook_warung_sign.png')), root, smooth=False)
    _uv_planar(so, sign.inverted(), 1.6, .5)
    # meja jualan: badan kayu bercat + daun meja kayu muda menjorok
    cz, cd, cw = -.35, .55, 2.0
    bm = bmesh.new(); cube(bm, cw, TOP - .045, cd, T(0, (TOP - .045) / 2, cz)); obj('meja', bm, material('meja', '#2e6f9e', rough=.6), root, mods=[BEVEL(.02, 3)])
    bm = bmesh.new(); cube(bm, cw + .1, .045, cd + .1, T(0, TOP - .0225, cz)); obj('daun_meja', bm, material('daun_meja', '#d9b07a', rough=.35, coat=.3), root, mods=[BEVEL(.01, 3)])
    bm = bmesh.new(); cube(bm, cw - .04, .1, .012, T(0, .05, cz + cd / 2 + .006)); obj('plint_meja', bm, material('plint_meja', '#24587e', rough=.6), root, mods=[BEVEL(.004, 2)])
    # di atas meja: tiga toples kaca berisi kerupuk/kue (isi = gumpalan rata, bukan butiran), buku catatan + pulpen
    glass, lidm = _glass('kaca_toples'), material('tutup_toples', '#d9473a', rough=.4, coat=.3)
    fills = ('#f0c27a', '#e9a35a', '#f6e1b0')
    for i, x in enumerate((.42, .64, .86)):
        base = T(x, TOP, cz + .08)
        bm = bmesh.new(); cyl(bm, .085, .085, .24, base @ T(0, .12, 0), seg=40); obj('toples', bm, glass, root, mods=[BEVEL(.012, 3)])
        bm = bmesh.new(); cyl(bm, .072, .072, .15, base @ T(0, .082, 0), seg=32); obj('isi_toples', bm, material('isi%d' % i, fills[i], rough=.8), root, mods=[BEVEL(.02, 3)])
        bm = bmesh.new(); cyl(bm, .092, .092, .035, base @ T(0, .2575, 0), seg=40); obj('tutup_toples', bm, lidm, root, mods=[BEVEL(.008, 2)])
    if notebook is None:
        nb = T(-.55, TOP, cz + .02) @ R(0, .25, 0)
        bm = bmesh.new(); cube(bm, .22, .018, .3, nb @ T(0, .009, 0)); obj('buku', bm, material('buku', '#f4efe6', rough=.7), root, mods=[BEVEL(.003, 2)])
        bm = bmesh.new(); cube(bm, .222, .004, .302, nb @ T(0, .002, 0)); obj('sampul_buku', bm, material('sampul', '#2bb673', rough=.6), root)
        bm = bmesh.new(); cyl(bm, .005, .005, .14, nb @ T(.06, .023, 0) @ R(math.pi / 2, 0, 0), seg=12); obj('pulpen', bm, material('pulpen', '#2f5da8', rough=.3, coat=.4), root)
    else:
        out['notebook'] = open_notebook(root, notebook['at'], notebook.get('yaw', 0.0), notebook['left'], notebook['right'])
    # jajanan renteng: tergantung di batang di sisi kiri & kanan muka warung (jauh dari tempat tokoh berdiri)
    M_rod = material('batang', '#c9cdd2', rough=.3, metal=.7)
    for xa, xb in ((-1.6, -1.0), (1.0, 1.6)):
        bm = bmesh.new(); cyl(bm, .012, .012, xb - xa + .1, T((xa + xb) / 2, 2.2, FRONT_Z - .25) @ R(0, 0, math.pi / 2), seg=12); obj('batang', bm, M_rod, root)
        for x in (xa - .03, xb + .03):   # batang digantung dua tali dari plafon
            bm = bmesh.new(); cyl(bm, .003, .003, CEIL - 2.2, T(x, (CEIL + 2.2) / 2, FRONT_Z - .25), seg=8); obj('tali_batang', bm, material('tali', '#3a3a3a', rough=.7), root)
        n = 5
        for k in range(n):
            x = xa + (xb - xa) * (k + .5) / n; c = PALETTE[(k * 3 + (xa > 0) * 2) % len(PALETTE)]
            m = mats['plastic'][c]
            for j in range(7):
                # tiap sachet bersambung dengan sachet di atasnya (satu lajur renteng), yang teratas menyentuh batang
                bm = bmesh.new(); cube(bm, .09, .1, .012, T(x, 2.138 - j * .1, FRONT_Z - .25)); obj('sachet', bm, m, root, mods=[BEVEL(.004, 2)])
    # kotak pendingin minuman (putih, tutup atas) di kanan, dus air mineral bertumpuk di kiri
    bm = bmesh.new(); cube(bm, .78, .82, .6, T(1.55, .41, -1.0)); obj('pendingin', bm, material('pendingin', '#f4f6f7', rough=.3, coat=.4), root, mods=[BEVEL(.03, 3)])
    bm = bmesh.new(); cube(bm, .8, .05, .62, T(1.55, .845, -1.0)); obj('tutup_pendingin', bm, material('tutup_pendingin', '#2f86de', rough=.35, coat=.3), root, mods=[BEVEL(.015, 3)])
    for k, (dx, dy) in enumerate(((0, 0), (0, .3), (.02, .6))):
        bm = bmesh.new(); cube(bm, .5, .29, .38, T(-1.5 + dx, .145 + dy, -.95)); obj('dus', bm, material('dus', '#c9a26b', rough=.85), root, mods=[BEVEL(.01, 2)])
        bm = bmesh.new(); cube(bm, .502, .07, .382, T(-1.5 + dx, .16 + dy, -.95)); obj('pita_dus', bm, material('pita_dus', '#2f86de', rough=.7), root)
    # lampu bohlam bertudung di atas meja
    lamp = T(0, 2.6, -.4)
    bm = bmesh.new(); cyl(bm, .004, .004, CEIL - 2.67, T(0, (CEIL + 2.67) / 2, -.4), seg=8); obj('kabel_lampu', bm, material('kabel', '#222222', rough=.5), root)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=48, radius1=.2, radius2=.04, depth=.14, matrix=lamp @ UP)
    obj('kap', bm, material('kap', '#f4efe6', rough=.4), root)
    bm = bmesh.new(); sphere(bm, .05, lamp @ T(0, -.06, 0), 24, 16); obj('bohlam', bm, material('bohlam', '#fff3d6', emit='#ffd9a0', strength=20), root)
    # langit/jalan jauh di depan (terlihat dari bidikan di belakang penjual)
    bm = bmesh.new(); cube(bm, 30, 12, .01, T(0, 6, FRONT_Z + 14)); obj('luar', bm, material('luar', '#e4eef5', emit='#e4eef5', strength=1.6), root, smooth=False)
    # seberang jalan: deretan ruko sederhana (dinding, pintu gulung bergaris mendatar, papan polos tanpa tulisan) — latar
    # bidikan dari balik meja ke arah jalan; kabur oleh kedalaman bidang kamera
    OZ = FRONT_Z + 6.5
    bm = bmesh.new(); cube(bm, 16, 3.8, .3, T(0, 1.9, OZ + .15)); obj('ruko_seberang', bm, material('ruko', '#ead9bc', rough=.9), root, smooth=False)
    shutter, groove = material('pintu_gulung', '#b3b7bb', rough=.5, metal=.3), material('alur_pintu', '#8f9398', rough=.5)
    for i, (x, c) in enumerate(((-4.2, '#3f8f9a'), (-1.0, '#d9473a'), (2.2, '#f2c040'), (5.4, '#2f86de'))):
        bm = bmesh.new(); cube(bm, 2.4, 2.4, .04, T(x, 1.2, OZ - .02)); obj('pintu_gulung', bm, shutter, root, smooth=False)
        for k in range(1, 12):
            bm = bmesh.new(); cube(bm, 2.4, .012, .01, T(x, k * .2, OZ - .045)); obj('alur_pintu', bm, groove, root, smooth=False)
        bm = bmesh.new(); cube(bm, 2.8, .55, .05, T(x, 2.95, OZ - .03)); obj('papan_ruko', bm, material('papan_ruko%d' % i, c, rough=.6), root, smooth=False)
    # cahaya: siang dari jalan, bohlam hangat, isi lembut
    light(root, 'POINT', 'lampu', 120, '#ffd7a8', (0, 2.5, -.4), size=.1)
    light(root, 'AREA', 'siang', 1600, '#fff1dc', (.8, 3.2, 3.6), rot=look_rot((.8, 3.2, 3.6), (0, .9, -.8)), size=4.0, size_y=2.5)
    light(root, 'AREA', 'siang_seberang', 2600, '#fff4e2', (0, 4.5, FRONT_Z + 2.5), rot=look_rot((0, 4.5, FRONT_Z + 2.5), (0, 1.5, FRONT_Z + 6.5)), size=10, size_y=3)
    light(root, 'AREA', 'isi', 300, '#eef3ff', (-1.6, 2.2, 1.5), rot=look_rot((-1.6, 2.2, 1.5), (.2, 1.0, -.8)), size=2.5)
    light(root, 'AREA', 'rak', 220, '#fff0dc', (0, 2.75, -1.2), rot=look_rot((0, 2.75, -1.2), (0, 1.0, -1.9)), size=2.6, size_y=.6)
    world = bpy.data.worlds.new('dunia'); bpy.context.scene.world = world; world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (*lin('#efe6d8'), 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .35
    return out
