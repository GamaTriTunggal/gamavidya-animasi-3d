# Alat bantu bersama untuk membuat bentuk, bahan, cahaya, dan setelan render di Blender.
# Semua geometri ditulis dengan y ke atas dan tokoh menghadap +z ("ruang three" di komentar), di bawah induk ROOT yang
# diputar +90° pada sumbu X.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, '..', 'engine')


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    root = bpy.data.objects.new('three_space', None)
    scene.collection.objects.link(root)
    root.rotation_euler = (math.pi / 2, 0, 0)
    return scene, root


def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


def material(name, color, rough=.6, metal=0, sss=0, sheen=0, coat=0, emit=None, strength=1.0, image=None, image_emit=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (1.0, .45, .25)
        b.inputs['Subsurface Scale'].default_value = .03
    if sheen: b.inputs['Sheen Weight'].default_value = sheen
    if coat: b.inputs['Coat Weight'].default_value = coat
    if emit:
        b.inputs['Emission Color'].default_value = (*lin(emit), 1); b.inputs['Emission Strength'].default_value = strength
    if image and os.path.exists(image):  # tanpa berkas gambar → warna polos
        tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(image)
        nt.links.new(tex.outputs['Color'], b.inputs['Base Color'])
        if image_emit:
            nt.links.new(tex.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = strength
    return m


def T(x, y, z): return Matrix.Translation((x, y, z))
def R(x=0, y=0, z=0): return Euler((x, y, z), 'XYZ').to_matrix().to_4x4()
def S(x, y=None, z=None): return Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1))
UP = R(-math.pi / 2, 0, 0)   # sumbu Z bmesh → sumbu Y ruang three


def empty(name, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e)
    e.parent = parent; e.location = loc; e.rotation_euler = rot
    return e


def obj(name, bm, mat, parent, smooth=True, mods=()):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth: me.shade_smooth()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    if mat: o.data.materials.append(mat)
    for kind, props in mods:
        md = o.modifiers.new(kind.lower(), kind)
        for k, v in props.items(): setattr(md, k, v)
    return o


def bake(o):
    """Terapkan semua modifier (remesh/haluskan) jadi mesh final — wajib sebelum diberi bobot tulang."""
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(deps))
    mats = list(o.data.materials)
    o.modifiers.clear(); o.data = me
    if not me.materials:
        for m in mats: me.materials.append(m)
    return o


def sphere(bm, r, m, seg=48, rings=32): bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r, matrix=m)
def cyl(bm, r1, r2, h, m, seg=40): bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h, matrix=m @ UP)
def cube(bm, sx, sy, sz, m): bmesh.ops.create_cube(bm, size=1.0, matrix=m @ S(sx, sy, sz))


def torus(bm, R0, r, m, seg=48, tube=16, arc=2 * math.pi):
    # cincin di bidang XY mengelilingi sumbu Z (sama dengan TorusGeometry three)
    full = abs(arc - 2 * math.pi) < 1e-6; n = seg if full else seg + 1
    rows = []
    for i in range(n):
        a = arc * i / seg; ring = []
        for j in range(tube):
            b = 2 * math.pi * j / tube
            ring.append(bm.verts.new(m @ Vector(((R0 + r * math.cos(b)) * math.cos(a), (R0 + r * math.cos(b)) * math.sin(a), r * math.sin(b)))))
        rows.append(ring)
    for i in range(seg):
        a, b = rows[i], rows[(i + 1) % n]
        for j in range(tube):
            bm.faces.new((a[j], b[j], b[(j + 1) % tube], a[(j + 1) % tube]))


def lathe(bm, pts, m, seg=64):
    rows = [[bm.verts.new(m @ Vector((r * math.sin(2 * math.pi * i / seg), y, r * math.cos(2 * math.pi * i / seg)))) for i in range(seg)] for r, y in pts]
    for k in range(len(rows) - 1):
        for i in range(seg):
            bm.faces.new((rows[k][i], rows[k][(i + 1) % seg], rows[k + 1][(i + 1) % seg], rows[k + 1][i]))
    if pts[0][0] > 0: bm.faces.new(rows[0][::-1])
    if pts[-1][0] > 0: bm.faces.new(rows[-1])


REMESH = lambda v: ('REMESH', {'mode': 'VOXEL', 'voxel_size': v, 'use_smooth_shade': True})
SMOOTH = lambda f=.6, it=6: ('SMOOTH', {'factor': f, 'iterations': it})
SUB = lambda l=2: ('SUBSURF', {'levels': l, 'render_levels': l})
BEVEL = lambda w, s=4: ('BEVEL', {'width': w, 'segments': s, 'limit_method': 'ANGLE'})
SOLID = lambda t: ('SOLIDIFY', {'thickness': t, 'offset': -1})

# ---------- kepala dipahat ----------
HEAD = dict(w=.9, h=1.12, d=.97, jaw=.42, flat=.84, chin=.22)


def sculpt(x, y, z, o):
    below = max(0, -y)
    x *= (1 - o['jaw'] * below ** 1.6) * o['w']
    z *= (1 - .18 * below * below) * o['d']
    if z > 0: z *= o['flat']
    if y < -.5 and z > 0: z += o['chin'] * (-.5 - y)
    if z < 0: z *= 1.04
    return x, y * o['h'], z


def sculpt_bm(bm, shape, k=1.0):
    for v in bm.verts:
        L = v.co.length or 1
        x, y, zz = sculpt(v.co.x / L, v.co.y / L, v.co.z / L, shape)
        v.co = Vector((x, y, zz)) * L * k


def cap_bm(theta, tilt, shape, k, R, top=1.0, seg=64, rings=28):
    bm = bmesh.new(); rows = []
    for i in range(rings + 1):
        th = theta * i / rings
        if i == 0:
            rows.append([bm.verts.new((0, 1, 0))]); continue
        rows.append([bm.verts.new((math.sin(th) * math.sin(2 * math.pi * j / seg), math.cos(th), math.sin(th) * math.cos(2 * math.pi * j / seg))) for j in range(seg)])
    for j in range(seg): bm.faces.new((rows[0][0], rows[1][j], rows[1][(j + 1) % seg]))
    for i in range(1, rings):
        for j in range(seg):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][(j + 1) % seg], rows[i][(j + 1) % seg]))
    rot = Matrix.Rotation(tilt, 4, 'X')
    for v in bm.verts: v.co = rot @ v.co
    sculpt_bm(bm, shape)
    for v in bm.verts: v.co = Vector((v.co.x * k * R, v.co.y * k * R * top, v.co.z * k * R))
    return bm


def cap_parts(shape, R, theta, tilt, k, top, reach, span, slope, droop):
    """Topi pet: badan topi (cap_bm) + lidah yang tumbuh langsung dari tepi depan badan topi + letak kancing atas.
    Tepi belakang lidah = tepi depan badan topi yang ditarik sedikit ke dalam (tersembunyi di balik kain badan topi),
    jadi keduanya menyatu tanpa celah (lidah yang melayang di bawah badan topi memperlihatkan rambut di selanya).
    reach = panjang lidah di tengah (x R), span = setengah lebar lidah (radian azimut),
    slope = turun ke depan, droop = ujung kiri-kanan melengkung turun (x R)."""
    rot = Matrix.Rotation(tilt, 3, 'X')
    def point(phi, th):
        v = rot @ Vector((math.sin(th) * math.sin(phi), math.cos(th), math.sin(th) * math.cos(phi)))
        x, y, z = sculpt(v.x, v.y, v.z, shape)
        return Vector((x * k * R, y * k * R * top, z * k * R))
    crown = cap_bm(theta, tilt, shape, k, R, top=top)
    bm = bmesh.new(); N, ROWS = 33, 6; grid = []
    for i in range(N):
        u = -1 + 2 * i / (N - 1); phi = u * span
        inner = point(phi, theta - .07) * .965
        edge = point(phi, theta)
        rch = reach * R * math.sqrt(max(0.0, 1 - u * u)) + .015 * R
        out = Vector((edge.x * (1 + .1 * (1 - u * u)), edge.y - slope * rch - droop * R * u * u, edge.z + rch))
        row = []
        for r in range(ROWS + 1):
            q = r / ROWS
            row.append(bm.verts.new(inner.lerp(edge, q / .25) if q < .25 else edge.lerp(out, (q - .25) / .75)))
        grid.append(row)
    for i in range(N - 1):
        for r in range(ROWS):
            bm.faces.new((grid[i][r], grid[i][r + 1], grid[i + 1][r + 1], grid[i + 1][r]))
    bm.normal_update()
    up = rot @ Vector((0, 1, 0))
    button = Matrix.Translation(point(0, 0) + up * .012 * R) @ Matrix.Rotation(tilt, 4, 'X') @ Matrix.Diagonal((1, .5, 1, 1))
    return crown, bm, button


def look_rot(pos, target):
    """Rotasi kamera/lampu (ruang three): -Z lokal menghadap target, Y lokal ke atas."""
    z = (Vector(pos) - Vector(target)).normalized()
    x = Vector((0, 1, 0)).cross(z).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def light(root, kind, name, energy, color, pos, rot=(0, 0, 0), size=None, size_y=None):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = lin(color)
    if kind == 'AREA':
        d.shape = 'RECTANGLE'; d.size = size or 1; d.size_y = size_y or size or 1
    if kind == 'POINT' and size: d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o); o.parent = root
    o.location = pos; o.rotation_euler = rot
    return o


def setup_render(scene, out, pct=100, samples=32, motion_blur=True, video=False):
    r = scene.render
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    r.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'  # 4.x vs 5.x
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, pct
    r.filepath = out
    if video:
        # video H.264 nyaris tanpa rugi (tulisan & suara ditambahkan sesudahnya)
        try:
            r.image_settings.media_type = 'VIDEO'  # Blender 5.x
        except (AttributeError, TypeError):
            pass
        r.image_settings.file_format = 'FFMPEG'
        r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'
        r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'; r.ffmpeg.ffmpeg_preset = 'GOOD'
    else:
        r.image_settings.file_format = 'PNG'
    r.use_motion_blur = motion_blur
    # rana dibuka MULAI dari bingkai (bukan di tengahnya): kamera berpotongan tegas (interpolasi CONSTANT) tidak lagi
    # menyisakan satu bingkai berbayang campuran dua bidikan di tiap potongan
    if hasattr(r, 'motion_blur_position'): r.motion_blur_position = 'START'
    ee = scene.eevee; ee.taa_render_samples = samples; ee.use_raytracing = True; ee.use_shadows = True
    scene.view_settings.view_transform = 'AgX'
    for look in ('AgX - Punchy', 'Punchy'):  # nama tampilan berbeda antar-versi
        try:
            scene.view_settings.look = look; break
        except TypeError:
            pass


# ---------- rambut halus (rambut dari gumpalan bulat kecil terlihat "bentol") ----------
def hair_bm(R, shape, k, front, side, back, top=1.06, sideburn=0.0, temple=0.0, sweep=0.0, bulges=(), seg=128, rings=56,
            edge_k=(1.0, 1.0), taper=.3, grooves=(14, .012), locks=(0, 0.0, 0.0), back_locks=(0, 0.0)):
    """Satu cangkang rambut halus mengikuti bentuk kepala (tanpa gumpalan bola).
    Garis rambut = sudut dari ubun-ubun per arah: depan `front`, samping `side`, belakang `back` (π/2 = setinggi mata);
    `sideburn` cambang, `temple` pelipis naik, `sweep` garis depan miring ke satu sisi.
    Ketebalan: `k` di ubun-ubun → `edge_k` (depan, belakang) di tepi pada `taper` terakhir — 1,0 = menyatu ke kulit kepala
    (tanpa tepi tebal seperti helm); >k = mengembang (rambut sebahu).
    `grooves` (jumlah, dalam) = alur sisiran memanjang dari ubun-ubun; `locks` (jumlah, panjang, fase) = ujung rambut
    besar di garis depan; `back_locks` (jumlah, panjang) = ujung di tepi belakang/bawah. `bulges` = jambul/volume lembut."""
    def front_w(az): return max(0.0, math.cos(az))
    def edge(az):
        c = math.cos(az)
        e = side + (front - side) * c ** 1.6 if c >= 0 else side + (back - side) * (-c) ** 1.4
        a = abs((az + math.pi) % (2 * math.pi) - math.pi)
        e += sideburn * math.exp(-((a - 1.3) / .16) ** 2) - temple * math.exp(-((a - .62) / .2) ** 2)
        e += sweep * math.sin(az) * front_w(az)
        n, ln, ph = locks
        if n: e += ln * (.5 + .5 * math.cos(n * (az - ph))) ** 3 * front_w(az) ** .5
        n, ln = back_locks
        if n: e += ln * (.5 + .5 * math.cos(n * az)) ** 3 * max(0.0, -c) ** .5
        return e
    bm = bmesh.new(); rows = [[bm.verts.new((0, 1, 0))]]
    for i in range(1, rings + 1):
        f = i / rings; row = []
        for j in range(seg):
            az = 2 * math.pi * j / seg; th = edge(az) * f
            u = Vector((math.sin(th) * math.sin(az), math.cos(th), math.sin(th) * math.cos(az)))
            c = math.cos(az); ek = edge_k[0] * max(0, c) + edge_k[1] * max(0, -c) + (1 - abs(c)) * (edge_k[0] + edge_k[1]) / 2
            t = max(0.0, (f - (1 - taper)) / taper); t = t * t * (3 - 2 * t)
            r = k + (ek - k) * t
            n, g = grooves
            r *= 1 + g * math.cos(n * az + 1.5 * th) * min(1.0, f / .35)
            s = 1.0
            for d, a, w in bulges: s += a * math.exp(-(1 - u.dot(Vector(d).normalized())) / w) * (1 - t)
            row.append(bm.verts.new(u * r * s))
        rows.append(row)
    for j in range(seg): bm.faces.new((rows[0][0], rows[1][j], rows[1][(j + 1) % seg]))
    for i in range(1, rings):
        for j in range(seg):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][(j + 1) % seg], rows[i][(j + 1) % seg]))
    sculpt_bm(bm, shape)
    for v in bm.verts: v.co = Vector((v.co.x * R, v.co.y * R * top, v.co.z * R))
    return bm


def hair_material(name, color, grey=None, grey_from=.32, grey_to=.1):
    """Bahan rambut: kilap lembut + serat sangat halus (kontras rendah). `grey` = uban di
    samping/belakang bawah, membaur menurut tinggi (ruang objek kepala)."""
    m = material(name, color, rough=.62, sheen=.12)   # tidak mengkilap (kilap tebal = terlihat seperti helm)
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    co = nt.nodes.new('ShaderNodeTexCoord')
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'
    wv.inputs['Scale'].default_value = 26; wv.inputs['Distortion'].default_value = 5; wv.inputs['Detail'].default_value = 1.5
    nt.links.new(co.outputs['Object'], wv.inputs['Vector'])
    rp = nt.nodes.new('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].color = (.94, .94, .94, 1); rp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(wv.outputs['Fac'], rp.inputs['Fac'])
    base = b.inputs['Base Color'].default_value[:]
    src = None
    if grey:
        sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(co.outputs['Object'], sep.inputs['Vector'])
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = grey_from; mr.inputs['From Max'].default_value = grey_to
        nt.links.new(sep.outputs['Y'], mr.inputs['Value'])   # Y lokal = atas di ruang three (kepala)
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
        mix.inputs['A'].default_value = base; mix.inputs['B'].default_value = (*lin(grey), 1)
        nt.links.new(mr.outputs['Result'], mix.inputs['Factor']); src = mix.outputs['Result']
    mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 1
    if src: nt.links.new(src, mul.inputs['A'])
    else: mul.inputs['A'].default_value = base
    nt.links.new(rp.outputs['Color'], mul.inputs['B']); nt.links.new(mul.outputs['Result'], b.inputs['Base Color'])
    return m
