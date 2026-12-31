# Shared Blender helpers for the "Realistic" board art. All geometry and materials are original and procedural.
import bpy, math, random
import numpy as np
from mathutils import Vector, Matrix

S3 = math.sqrt(3)

# ---------------------------------------------------------------- numpy noise
def _hash(ix, iy, seed):
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0

def vnoise(x, y, seed=0):
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    u, v = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v   # 0..1

def fbm(x, y, seed=0, oct=5, f=1.0, gain=.5):
    s, a, t = 0, 1.0, 0
    for o in range(oct):
        s = s + a * vnoise(x * f + 17.3 * o, y * f - 9.1 * o, seed + o * 31); t += a; a *= gain; f *= 2.03
    return s / t

def ridged(x, y, seed=0, oct=5, f=1.0):
    s, a, t = 0, 1.0, 0
    for o in range(oct):
        s = s + a * (1 - np.abs(2 * vnoise(x * f + 5.7 * o, y * f + 3.1 * o, seed + o * 17) - 1)) ** 2; t += a; a *= .5; f *= 2.07
    return s / t

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def lin(h):  # '#rrggbb' -> linear rgb
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return np.array([x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c])

def mix(a, b, t):
    t = np.asarray(t)[..., None]; return a * (1 - t) + b * t

# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.62, .76, 1, 1); bg.inputs[1].default_value = .55
    out = w.node_tree.nodes.get('World Output') or w.node_tree.nodes.new('ShaderNodeOutputWorld')
    w.node_tree.links.new(bg.outputs[0], out.inputs[0])
    # ONE light for everything: a warm sun from the upper left
    L = bpy.data.lights.new('sun', 'SUN'); L.energy = 3.6; L.angle = math.radians(4); L.color = (1, .945, .85)
    o = bpy.data.objects.new('sun', L); sc.collection.objects.link(o)
    d = Vector((.62, -.55, -.80)); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return sc

def camera(sc, tilt, wu, hu, ppu, target=(0, 0, 0), flat=True):
    """Orthographic, tilted `tilt` degrees from straight down, looking north. flat=True stretches the picture so the
    ground plane is NOT foreshortened: a ground point (x, y, 0) lands at exactly (x, y), height z moves it up z*tan(tilt)."""
    t = math.radians(tilt)
    c = bpy.data.cameras.new('cam'); c.type = 'ORTHO'
    o = bpy.data.objects.new('cam', c); sc.collection.objects.link(o); sc.camera = o
    o.rotation_euler = (t, 0, 0)
    tv = Vector(target); o.location = tv + Vector((0, -math.sin(t) * 20, math.cos(t) * 20))
    W, H = round(wu * ppu), round(hu * ppu)
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.render.pixel_aspect_x = 1 / math.cos(t) if flat else 1
    sc.render.pixel_aspect_y = 1
    c.sensor_fit = 'HORIZONTAL'
    # with HORIZONTAL fit ortho_scale is the width in world units; the pixel aspect only squeezes the vertical
    c.ortho_scale = wu
    c.clip_end = 100
    return o

def render(sc, path, samples=48):
    sc.cycles.samples = samples
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path, flush=True)

# ---------------------------------------------------------------- materials
def mat(name, col=None, rough=.8, attr=None, noise=0, nscale=40, bump=0, bscale=60, coat=0, metal=0, spec=.3, rnd=0, sheen=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N.get('Principled BSDF')
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    if coat: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .25
    if sheen: b.inputs['Sheen Weight'].default_value = sheen
    if attr:
        a = N.new('ShaderNodeAttribute'); a.attribute_name = attr; src = a.outputs['Color']
    else:
        r = N.new('ShaderNodeRGB'); r.outputs[0].default_value = (*(lin(col) if isinstance(col, str) else col), 1); src = r.outputs[0]
    tc = N.new('ShaderNodeTexCoord')
    if noise:
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = nscale; n.inputs['Detail'].default_value = 5
        L.new(tc.outputs['Object'], n.inputs['Vector'])
        h = N.new('ShaderNodeHueSaturation'); mr = N.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = .3; mr.inputs['From Max'].default_value = .7
        mr.inputs['To Min'].default_value = 1 - noise; mr.inputs['To Max'].default_value = 1 + noise
        L.new(n.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], h.inputs['Value']); L.new(src, h.inputs['Color']); src = h.outputs[0]
    if rnd:
        oi = N.new('ShaderNodeObjectInfo'); h = N.new('ShaderNodeHueSaturation')
        mr = N.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 1 - rnd; mr.inputs['To Max'].default_value = 1 + rnd
        L.new(oi.outputs['Random'], mr.inputs[0]); L.new(mr.outputs[0], h.inputs['Value'])
        mh = N.new('ShaderNodeMapRange'); mh.inputs['To Min'].default_value = .5 - rnd * .05; mh.inputs['To Max'].default_value = .5 + rnd * .05
        L.new(oi.outputs['Random'], mh.inputs[0]); L.new(mh.outputs[0], h.inputs['Hue'])
        L.new(src, h.inputs['Color']); src = h.outputs[0]
    L.new(src, b.inputs['Base Color'])
    if bump:
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = bscale; n.inputs['Detail'].default_value = 6
        L.new(tc.outputs['Object'], n.inputs['Vector'])
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .02
        L.new(n.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    return m

# ---------------------------------------------------------------- meshes
def mesh(name, V, F, m=None, smooth_=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F]); me.update()
    if m: me.materials.append(m)
    if smooth_: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return me

def put(me, loc=(0, 0, 0), rot=(0, 0, 0), sc=1, coll=None, name=None):
    o = bpy.data.objects.new(name or me.name, me)
    o.location = loc; o.rotation_euler = rot; o.scale = (sc, sc, sc) if not hasattr(sc, '__len__') else sc
    (coll or bpy.context.scene.collection).objects.link(o); return o

def bevel(o, w=.012, seg=3):
    b = o.modifiers.new('b', 'BEVEL'); b.width = w; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(30)
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    w2 = o.modifiers.new('w', 'WEIGHTED_NORMAL'); w2.keep_sharp = False
    return o

def box(x, y, z, sx, sy, sz, m, bw=.01, rot=(0, 0, 0)):
    """box with its BASE centre at x, y, z"""
    a, b = sx / 2, sy / 2
    V = [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (-a, -b, sz), (a, -b, sz), (a, b, sz), (-a, b, sz)]
    F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = put(mesh('box', V, F, m), (x, y, z), rot)
    if bw: bevel(o, bw)
    return o

def prism(profile, y0, y1, m, loc=(0, 0, 0), rot=(0, 0, 0), bw=.01):
    """extrude an (x, z) outline (counter-clockwise seen from the south) along y"""
    n = len(profile)
    V = [(x, y0, z) for x, z in profile] + [(x, y1, z) for x, z in profile]
    F = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    o = put(mesh('prism', V, F, m), loc, rot)
    if bw: bevel(o, bw)
    return o

def revolve(pts, m, n=48, loc=(0, 0, 0), sc=1, smooth_=True):
    """(r, z) profile, bottom to top, turned around z"""
    V, F = [], []
    for r, z in pts:
        for i in range(n):
            a = 2 * math.pi * i / n; V.append((r * math.cos(a), r * math.sin(a), z))
    for j in range(len(pts) - 1):
        for i in range(n):
            k = (i + 1) % n; F.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    F.append(tuple(range(n - 1, -1, -1))); F.append(tuple((len(pts) - 1) * n + i for i in range(n)))
    return put(mesh('rev', V, F, m, smooth_), loc, (0, 0, 0), sc)

def ico(sub=3):
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    V = np.array([v.co[:] for v in bm.verts]); F = [[v.index for v in f.verts] for f in bm.faces]; bm.free()
    return V, F

def blob(name, m, sub=3, amp=.15, f=2.0, seed=0, scale=(1, 1, 1), flat=False):
    V, F = ico(sub)
    n = (fbm(V[:, 0] * f + V[:, 2] * f * .7 + 50, V[:, 1] * f - V[:, 2] * f * .6 + 50, seed, 4) - .5) * 2
    V = V * (1 + amp * n)[:, None] * np.array(scale)
    return mesh(name, V, F, m, not flat)

def tube(p, q, r, m, n=12, r2=None):
    p, q = Vector(p), Vector(q); d = q - p; L = d.length
    V, F = [], []
    for k, rr in ((0, r), (1, r2 if r2 is not None else r)):
        for i in range(n):
            a = 2 * math.pi * i / n; V.append((rr * math.cos(a), rr * math.sin(a), k * L))
    F = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)] + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    o = put(mesh('tube', V, F, m, True), p); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    return o

# ---------------------------------------------------------------- the hexagon of ground
def hexgrid(n=150, flat=False):
    """triangle lattice filling a unit hexagon exactly. Returns xy, faces, d = distance to the nearest side"""
    q, r = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1), indexing='ij')
    ok = np.abs(q + r) <= n
    idx = -np.ones(q.shape, int); idx[ok] = np.arange(ok.sum())
    Q, R = q[ok] / n, r[ok] / n
    x, y = Q + R / 2, R * S3 / 2            # corners at 0, 60, 120 ... degrees = flat top
    if not flat: x, y = -y, x               # turn by 90: a corner points up
    F = []
    a, b, c, d = idx[:-1, :-1], idx[1:, :-1], idx[:-1, 1:], idx[1:, 1:]
    k = (a >= 0) & (b >= 0) & (c >= 0); F.append(np.stack([a[k], b[k], c[k]], 1))
    k = (b >= 0) & (d >= 0) & (c >= 0); F.append(np.stack([b[k], d[k], c[k]], 1))
    F = np.concatenate(F)
    return x, y, F, hexd(x, y, flat)

def hexd(x, y, flat=False):
    d = np.full(np.shape(x), 9.0)
    for i in range(6):
        a = math.pi / 3 * i + (math.pi / 6 if flat else 0)
        d = np.minimum(d, S3 / 2 - (x * math.cos(a) + y * math.sin(a)))
    return d

def ground(x, y, z, F, col, m):
    me = bpy.data.meshes.new('ground'); me.from_pydata(np.stack([x, y, z], 1).tolist(), [], F.tolist()); me.update()
    at = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
    at.data.foreach_set('color', np.concatenate([np.clip(col, 0, 1), np.ones((len(x), 1))], 1).ravel().astype(np.float32))
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(m)
    return put(me)

# ---------------------------------------------------------------- shared by the pasture and the wool card
def sheep(wool, dark, coll):
    """one sheep, 1 unit long, facing +x"""
    V, F = ico(4); rng = np.random.RandomState(4)
    C = rng.normal(size=(90, 3)); C /= np.linalg.norm(C, axis=1)[:, None]
    dd = np.sort(np.arccos(np.clip(V @ C.T, -1, 1)), 1)
    V = V * (1 + .13 * np.sqrt(np.clip(1 - (dd[:, 0] / .27) ** 2, 0, 1)))[:, None] * np.array([.40, .27, .27]) + np.array([0, 0, .42])
    L = [put(mesh('wool', V, F, wool, True), coll=coll)]
    L.append(put(blob('head', dark, 3, .03, 1, 1, (.15, .095, .11)), (.45, 0, .50), (0, .5, 0), coll=coll))
    L.append(put(blob('cap', wool, 3, .15, 3, 2, (.10, .10, .07)), (.37, 0, .62), coll=coll))
    for s in (-1, 1): L.append(put(blob('ear', dark, 2, 0, 1, 0, (.03, .075, .02)), (.40, s * .13, .55), (s * .4, 0, 0), coll=coll))
    for x in (-.22, .2):
        for y in (-.12, .12):
            o = tube((x, y, 0), (x, y, .26), .032, dark, 8)
            bpy.context.scene.collection.objects.unlink(o); coll.objects.link(o)
