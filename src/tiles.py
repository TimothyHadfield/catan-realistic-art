# blender --background --factory-startup --python-exit-code 1 --python tiles.py -- OUTDIR name[,name] [flat] [draft]
# names: wood0 wood1 brick0 brick1 sheep0 sheep1 wheat0 wheat1 ore0 ore1 desert0 desert1 gold0 fog0
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

args = sys.argv[sys.argv.index('--') + 1:]
OUT, NAMES = args[0], args[1].split(',')
FLAT, DRAFT = 'flat' in args, 'draft' in args
TILT, WU, HU, PPU = 32, 2.0, 2.4, 140          # picture = 2.0 x 2.4 hex radii, hexagon centre = picture centre
PATH = lin('#c9b184')                          # the sandy margin all tiles share; roads lie on it

def scatter(rng, n, fn, dmin, rmin=0, tries=6000, edge=.1):
    """random points in the hexagon, dmin apart, outside radius rmin (the number token sits in the middle)"""
    P = []
    for _ in range(tries):
        if len(P) >= n: break
        x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
        if hexd(np.array(x), np.array(y), FLAT) < edge or math.hypot(x, y) < rmin or not fn(x, y): continue
        if any((x - a) ** 2 + (y - b) ** 2 < dmin * dmin for a, b in P): continue
        P.append((x, y))
    return sorted(P, key=lambda p: -p[1])

def margin(col, d, x, y, seed, w=.055):
    n = fbm(x, y, seed + 900, 4, 9)
    return mix(PATH * (.86 + .28 * n)[:, None], col, smooth(w * .75, w * 1.35, d + (n - .5) * .03))

def rise(d, a=.05, b=.22): return smooth(a, b, d)

# ---- small things
def conifer(m, bark, seed, layers=8):
    rng = random.Random(seed); V, F = [], []
    H, R = 1.0, .30
    for l in range(layers):
        t = l / (layers - 1); z1 = .14 + t * .70; r = R * (1 - t) ** .85 + .035; h = .27 * (1 - t * .45); n = 22
        base = len(V); V.append((0, 0, z1 + h)); ph = rng.random() * 6
        for i in range(n):
            a = 2 * math.pi * i / n + ph; rr = r * (1.0 if i % 2 else .62) * rng.uniform(.82, 1.12)
            V.append((rr * math.cos(a), rr * math.sin(a), z1 - (.045 if i % 2 else 0) + rng.uniform(-.015, .015)))
        F += [(base, base + 1 + i, base + 1 + (i + 1) % n) for i in range(n)]
    k = len(V)
    for z in (0, .2):
        for i in range(6): V.append((.035 * math.cos(i * math.pi / 3), .035 * math.sin(i * math.pi / 3), z))
    me = mesh('conifer', V, F + [(k + i, k + (i + 1) % 6, k + 6 + (i + 1) % 6, k + 6 + i) for i in range(6)], m)
    me.materials.append(bark)
    for p in list(me.polygons)[-6:]: p.material_index = 1
    return me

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

def inst(coll, loc, rz, s):
    e = bpy.data.objects.new('i', None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = (0, 0, rz); e.scale = (s, s, s); bpy.context.scene.collection.objects.link(e)

def rocks(m, rng, pts, zf, a=.03, b=.07):
    M = [blob('rock%d' % i, m, 2, .5, 1.6, i * 7 + 3, (1, .8, .6), True) for i in range(4)]
    for x, y in pts: put(rng.choice(M), (x, y, zf(x, y)), (0, 0, rng.uniform(0, 6)), rng.uniform(a, b))

def nearest(x, y, z):  # height lookup on the ground
    return lambda a, b: float(z[np.argmin((x - a) ** 2 + (y - b) ** 2)])

def slope(x, y, h, e=.012):
    z = h(x, y); return z, np.hypot(h(x + e, y) - z, h(x, y + e) - z) / e

# ---- terrain
def wood(v):
    rng = random.Random(50 + v); x, y, F, d = hexgrid(130, FLAT)
    z = (fbm(x, y, 10 + v, 4, 2) - .3) * .10 * rise(d)
    n = fbm(x, y, 20 + v, 5, 5)
    c = mix(lin('#1c3315'), lin('#3a4a1e'), smooth(.3, .7, n)); c = mix(c, lin('#4b3a20'), .45 * smooth(.55, .75, fbm(x, y, 33 + v, 4, 4)))
    ground(x, y, z, F, margin(c, d, x, y, v), mat('g', attr='col', rough=.95, bump=.6, bscale=30))
    bark = mat('bark', '#3d2a1a', .9)
    M = [mat('n%d' % i, k, .75, rnd=.28, noise=.25, nscale=14, spec=.15) for i, k in enumerate(('#1f4a20', '#28551f', '#183f26'))]
    T = [conifer(M[i % 3], bark, i) for i in range(6)]
    leaf = mat('leaf', '#3f6a20', .8, rnd=.2, noise=.35, nscale=6, bump=.8, bscale=7)
    B = [blob('bush%d' % i, leaf, 4, .45, 2.8, i, (1, 1, .85)) for i in range(3)]
    zf = nearest(x, y, z)
    for a, b in scatter(rng, 95, lambda a, b: True, .104, .25, edge=.135):
        r = math.hypot(a, b); s = rng.uniform(.27, .36) * (.70 + .36 * min(1, max(0, (r - .3) / .4)))
        if b < -.45: s *= .86
        if rng.random() < .13: put(rng.choice(B), (a, b, zf(a, b) + s * .22), (0, 0, rng.uniform(0, 6)), s * .24)
        else: put(rng.choice(T), (a, b, zf(a, b)), (rng.uniform(-.05, .05), rng.uniform(-.05, .05), rng.uniform(0, 6)), (s * 1.12, s * 1.12, s))

def brick(v):
    rng = random.Random(70 + v); x, y, F, d = hexgrid(190, FLAT)
    M = [(-.42, .42, .44, .27), (.38, .47, .46, .30), (.60, -.12, .36, .20), (-.58, -.20, .34, .18), (.05, -.62, .40, .17)] if v == 0 else \
        [(.05, .60, .48, .30), (-.56, .18, .38, .24), (.58, .12, .38, .22), (-.32, -.52, .40, .19), (.40, -.50, .36, .17)]
    def h(x, y):
        wx, wy = x + .10 * (fbm(x, y, 5 + v, 4, 3) - .5), y + .10 * (fbm(x, y, 8 + v, 4, 3) - .5)
        s = 0
        for cx, cy, r, a in M: s = s + a * np.clip(1 - ((wx - cx) ** 2 + (wy - cy) ** 2) / r ** 2, 0, 1) ** 1.5
        gully = ridged(x, y, 40 + v, 4, 3.2)
        s = s * (1 - .32 * gully)
        st = .042; k = s / st; f = k - np.floor(k); s2 = st * (np.floor(k) + smooth(.55, .98, f))   # cut terraces
        return (s * .45 + s2 * .55 + .012 * fbm(x, y, 3, 4, 12)) * rise(hexd(x, y, FLAT), .05, .2)
    z, sl = slope(x, y, h)
    band = vnoise(z * 55 + fbm(x, y, 2, 3, 3) * 1.5, z * 0, 9)
    c = mix(lin('#8f3518'), lin('#b8502a'), band); c = mix(c, lin('#6c2412'), .7 * smooth(.35, 1.1, sl))
    c = mix(c, lin('#c4673c'), .5 * smooth(.55, .8, fbm(x, y, 77 + v, 5, 6)) * (sl < .5))
    c = c * (.82 + .36 * fbm(x, y, 12, 4, 26))[:, None]
    ground(x, y, z, F, margin(c, d, x, y, v + 10), mat('g', attr='col', rough=.9, bump=.55, bscale=38))
    zf = nearest(x, y, z)
    bm = [mat('b%d' % i, k, .85, noise=.2, nscale=60, rnd=.15) for i, k in enumerate(('#a2411f', '#b95430', '#8a331a'))]
    for cx, cy, rz in ([(-.10, .50, .3), (.36, -.44, -.5)] if v == 0 else [(-.12, -.62, .2), (.62, -.20, .9)]):   # stacked bricks
        zz = zf(cx, cy)
        for lv in range(4):
            for i in range(3 - (lv > 2)):
                for j in range(2):
                    px, py = (i - 1) * .066, (j - .5) * .05
                    if lv % 2: px, py = (i - 1) * .05, (j - .5) * .066
                    q = Matrix.Rotation(rz, 3, 'Z') @ Vector((px, py, 0))
                    box(cx + q.x, cy + q.y, zz + lv * .032, .06 if not lv % 2 else .044, .044 if not lv % 2 else .06, .029, rng.choice(bm), .004, (0, 0, rz + rng.uniform(-.06, .06)))
    sh = mat('shrub', '#5a6426', .85, rnd=.2, noise=.3, nscale=6, bump=.7, bscale=8); S = blob('shrub', sh, 3, .5, 2.6, 5, (1, 1, .8))
    for a, b in scatter(rng, 9, lambda a, b: True, .2, .44): put(S, (a, b, zf(a, b) + .012), (0, 0, rng.uniform(0, 6)), rng.uniform(.022, .042))

def sheepT(v):
    rng = random.Random(90 + v); x, y, F, d = hexgrid(150, FLAT)
    z = (fbm(x, y, 60 + v, 4, 1.5) - .25) * .20 * rise(d, .05, .3)
    n, n2 = fbm(x, y, 61 + v, 5, 3), fbm(x, y, 64 + v, 4, 22)
    c = mix(lin('#4f9a35'), lin('#79bb4c'), smooth(.32, .68, n)); c = mix(c, lin('#8fc45c'), .5 * smooth(.55, .8, fbm(x, y, 66 + v, 4, 6)))
    c = c * (.78 + .44 * n2)[:, None]
    ground(x, y, z, F, margin(c, d, x, y, v + 20), mat('g', attr='col', rough=.95, bump=.5, bscale=55, sheen=.2))
    zf = nearest(x, y, z)
    # grass tufts give the surface a pile
    gm = mat('grass', '#5da63c', .8, rnd=.3); V, Fc = [], []
    for i in range(7):
        a = i * .9; q = len(V); V += [(.12 * math.cos(a + 1.5), .12 * math.sin(a + 1.5), 0), (-.12 * math.cos(a + 1.5), -.12 * math.sin(a + 1.5), 0), (.7 * math.cos(a), .7 * math.sin(a), 1)]; Fc.append((q, q + 1, q + 2))
    G = mesh('tuft', V, Fc, gm)
    for a, b in scatter(rng, 900, lambda a, b: True, .02, .36, 5000, .065): put(G, (a, b, zf(a, b)), (0, 0, rng.uniform(0, 6)), rng.uniform(.012, .024))
    coll = bpy.data.collections.new('sheep')
    sheep(mat('wool', '#f3efe2', .95, noise=.08, nscale=9, sheen=.5), mat('face', '#2b2725', .7), coll)
    P = [(-.45, .52, .5, 1.1), (.40, .56, 3.4, 1), (.66, .10, 1.9, .95), (-.66, -.12, 5.6, 1), (.30, -.62, .2, 1.1), (-.28, -.60, 2.7, 1)] if v == 0 else \
        [(.02, .66, 3.0, 1.1), (-.62, .28, .3, 1), (.60, .32, 4.2, 1), (.56, -.34, 2.8, 1.1), (-.46, -.46, .9, 1.05), (.02, -.72, 5.9, .9)]
    for a, b, r, s in P: inst(coll, (a, b, zf(a, b) - .004), r, .25 * s)
    bush = mat('bush', '#2f6424', .8, rnd=.2, noise=.35, nscale=6, bump=.8, bscale=7); B = blob('bush', bush, 4, .45, 2.8, 2, (1, 1, .8))
    for a, b in scatter(rng, 7, lambda a, b: all(math.hypot(a - p[0], b - p[1]) > .2 for p in P), .2, .5, edge=.09): put(B, (a, b, zf(a, b) + .02), (0, 0, rng.uniform(0, 6)), rng.uniform(.035, .06))

def wheat(v):
    rng = random.Random(110 + v); x, y, F, d = hexgrid(150, FLAT)
    z = (fbm(x, y, 80 + v, 3, 1.2) - .3) * .08 * rise(d)
    ang = .35 if v == 0 else -.55; ca, sa = math.cos(ang), math.sin(ang)
    row = lambda a, b: -a * sa + b * ca
    along = lambda a, b: a * ca + b * sa
    cut = (lambda a, b: (row(a, b) < -.30)) if v == 0 else (lambda a, b: (row(a, b) > .38))      # harvested part
    lane = lambda a, b: np.abs(np.abs(along(a, b) + .08) - (.30)) < .022
    c = mix(lin('#8a6420'), lin('#b98a30'), fbm(x, y, 81 + v, 5, 8))
    st = (.5 + .5 * np.sin(row(x, y) * 2 * math.pi / .062))
    c = np.where(cut(x, y)[:, None], mix(lin('#c79a3c'), lin('#e2bd62'), st), c)
    ground(x, y, z, F, margin(c, d, x, y, v + 30), mat('g', attr='col', rough=.95, bump=.5, bscale=50))
    zf = nearest(x, y, z)
    wm = [mat('w%d' % i, k, .65, rnd=.22, spec=.2) for i, k in enumerate(('#efbf3c', '#e3ab2c', '#f6cf5a'))]
    def clump(seed, m):
        r = random.Random(seed); V, Fc = [], []
        for i in range(9):
            a, q = r.uniform(0, 6.28), r.uniform(0, .30); bx, by = q * math.cos(a), q * math.sin(a)
            tx, ty, h = bx + r.uniform(-.10, .26), by + r.uniform(-.14, .14), r.uniform(.8, 1.15)
            k = len(V); w = .018; V += [(bx - w, by, 0), (bx + w, by, 0), (tx + w, ty, h * .8), (tx - w, ty, h * .8)]; Fc.append((k, k + 1, k + 2, k + 3))
            k = len(V); e = .055   # the ear
            V += [(tx, ty, h * .74), (tx + e, ty, h * .92), (tx, ty + e, h * .92), (tx - e, ty, h * .92), (tx, ty - e, h * .92), (tx + .05, ty, h * 1.18)]
            Fc += [(k, k + 1, k + 2), (k, k + 2, k + 3), (k, k + 3, k + 4), (k, k + 4, k + 1), (k + 5, k + 2, k + 1), (k + 5, k + 3, k + 2), (k + 5, k + 4, k + 3), (k + 5, k + 1, k + 4)]
        return mesh('clump', V, Fc, m)
    C = [clump(i, wm[i % 3]) for i in range(6)]
    s, u = -1.1, 0
    while s < 1.1:
        t = -1.1
        while t < 1.1:
            a, b = t * ca - s * sa, t * sa + s * ca; a += rng.uniform(-.008, .008); b += rng.uniform(-.006, .006)
            if hexd(np.array(a), np.array(b), FLAT) > .075 and math.hypot(a, b) > .33 and not cut(a, b) and not lane(a, b):
                put(rng.choice(C), (a, b, zf(a, b)), (0, 0, rng.uniform(-.5, .5)), rng.uniform(.085, .115))
            t += .027
        s += .047
    hay = mat('hay', '#d9ab48', .9, noise=.3, nscale=30, bump=.8, bscale=30, rnd=.12)
    for a, b in ([(-.42, -.56), (.02, -.70), (.36, -.52), (.10, -.52)] if v == 0 else [(-.05, .72), (.33, .60), (.60, .36)]):
        o = tube((-.055, 0, 0), (.055, 0, 0), .058, hay, 24); r = rng.uniform(0, 3); dv = Vector((math.cos(r), math.sin(r), 0))
        o.rotation_quaternion = dv.to_track_quat('Z', 'Y'); o.location = Vector((a, b, zf(a, b) + .055)) - dv * .055; bevel(o, .01)

def ore(v):
    x, y, F, d = hexgrid(210, FLAT)
    M = [(-.38, .34, .52, .62), (.32, .42, .55, .74), (.66, -.06, .38, .36), (-.66, -.14, .36, .34), (-.22, -.60, .36, .27), (.32, -.58, .36, .30)] if v == 0 else \
        [(.02, .46, .58, .80), (-.56, .22, .42, .46), (.58, .20, .42, .50), (.54, -.38, .36, .30), (-.48, -.44, .40, .34), (.04, -.68, .30, .22)]
    def h(x, y):
        wx, wy = x + .16 * (fbm(x, y, 15 + v, 4, 2.6) - .5), y + .16 * (fbm(x, y, 18 + v, 4, 2.6) - .5)
        s = 0
        for i, (cx, cy, r, a) in enumerate(M):
            an = np.arctan2(wy - cy, wx - cx); rr = np.hypot(wx - cx, wy - cy) / (r * (1 + .17 * np.cos(an * 3 + i) + .09 * np.cos(an * 7 + 2 * i)))
            s = np.maximum(s, a * np.clip(1 - rr, 0, 1) ** 1.12)
        s = s * (.70 + .50 * ridged(x, y, 45 + v, 5, 3.4)) + .03 * ridged(x, y, 49 + v, 4, 7)
        return s * rise(hexd(x, y, FLAT), .05, .20)
    z, sl = slope(x, y, h, .009)
    n = fbm(x, y, 91 + v, 5, 9)
    c = mix(lin('#5b6472'), lin('#8791a0'), smooth(.3, .7, n)); c = mix(c, lin('#454c59'), .75 * smooth(.9, 2.0, sl))
    c = mix(c, lin('#767c84'), smooth(.10, .03, z));
    snow = smooth(.30, .40, z + .10 * (n - .5)) * smooth(2.7, 1.5, sl)
    c = mix(c, lin('#f2f6fb'), snow)
    ground(x, y, z, F, margin(c, d, x, y, v + 40), mat('g', attr='col', rough=.85, bump=.8, bscale=28))
    rng = random.Random(130 + v); zf = nearest(x, y, z)
    rocks(mat('rock', '#79828f', .85, noise=.3, nscale=5, bump=.4, bscale=6), rng, scatter(rng, 26, lambda a, b: zf(a, b) < .12, .07, .3), zf, .018, .045)

def desert(v):
    x, y, F, d = hexgrid(190, FLAT); a = .5 if v == 0 else -.4
    def h(x, y):
        u = x * math.cos(a) + y * math.sin(a) + .34 * (fbm(x, y, 21 + v, 3, 1.6) - .5)
        w = fbm(x, y, 25 + v, 3, 1.5); k = u / .40 + .35 * w; f = k - np.floor(k)
        dune = np.where(f < .72, (f / .72) ** 1.5, ((1 - f) / .28) ** 1.0)
        rip = np.sin((y * math.cos(a * .3) + x * .35) * 105 + 9 * fbm(x, y, 28, 3, 3)) * .0022
        return (dune * .15 * (.35 + w) + rip) * rise(hexd(x, y, FLAT), .04, .25)
    z = h(x, y); n = fbm(x, y, 95 + v, 5, 7)
    c = mix(lin('#dcc9a4'), lin('#f0e2c4'), smooth(.3, .7, n))
    ground(x, y, z, F, margin(c, d, x, y, v + 50), mat('g', attr='col', rough=.95, bump=.25, bscale=90))
    rng = random.Random(150 + v); zf = nearest(x, y, z)
    P = [(-.52, .50), (-.44, .56), (-.56, .42), (.58, -.42), (.50, -.48)] if v == 0 else [(.50, .52), (.58, .44), (.44, .58), (-.60, -.34), (-.52, -.44)]
    rocks(mat('rock', '#a5805a', .9, noise=.25, nscale=4, bump=.5, bscale=6), rng, P, zf, .05, .10)
    dry = mat('dry', '#8c7a48', .9, rnd=.2)
    for a_, b_ in scatter(rng, 8, lambda a, b: True, .25, .5):
        for i in range(12):
            r = rng.uniform(0, 6.28); l = rng.uniform(.03, .055); zz = zf(a_, b_)
            tube((a_, b_, zz), (a_ + l * math.cos(r) * .8, b_ + l * math.sin(r) * .8, zz + l), .0028, dry, 5, .001)

def gold(v):
    """Seafarers: river gold. Dark gravel, a stream, big nuggets"""
    x, y, F, d = hexgrid(190, FLAT)
    mid = lambda y: .30 * np.sin(y * 2.4 + .6) + .06 * np.sin(y * 7)
    def h(x, y):
        s = .24 * ridged(x, y, 141, 5, 2.0) * smooth(.12, .5, np.abs(x - mid(y))) + .02 * fbm(x, y, 3, 4, 14)
        return s * rise(hexd(x, y, FLAT), .05, .2)
    z, sl = slope(x, y, h); r = np.abs(x - mid(y)) + .05 * (fbm(x, y, 9, 4, 8) - .5)
    c = mix(lin('#5e452b'), lin('#86663f'), fbm(x, y, 143, 5, 8)); c = mix(c, lin('#3f2d1c'), .6 * smooth(.4, 1.2, sl))
    vein = smooth(.80, .90, ridged(x, y, 147, 3, 2.7)); c = mix(c, lin('#f2b01e'), vein * .95)
    c = mix(c, lin('#a58a5c'), smooth(.15, .10, r)); c = mix(c, lin('#2f7f95'), smooth(.085, .070, r))
    z = z - .02 * smooth(.10, .06, r)
    ground(x, y, z, F, margin(c, d, x, y, 60), mat('g', attr='col', rough=.6, bump=.5, bscale=40, spec=.5))
    rng = random.Random(160); zf = nearest(x, y, z); g = mat('gold', '#ffc02e', .22, metal=.85, rnd=.1)
    M = [blob('nug%d' % i, g, 2, .55, 1.5, i * 5, (1, .8, .7), True) for i in range(4)]
    for a, b in scatter(rng, 38, lambda a, b: True, .085, .40): put(rng.choice(M), (a, b, zf(a, b) + .015), (rng.random(), 0, rng.uniform(0, 6)), rng.uniform(.028, .062))

def fog(v):
    """Seafarers: a tile not turned over yet, under cloud"""
    m = mat('cloud', '#cfd8e4', 1, bump=.3, bscale=6, spec=0, rnd=.06); rng = random.Random(8)
    x, y, F, d = hexgrid(60, FLAT); ground(x, y, x * 0, F, np.tile(lin('#7f93ab'), (len(x), 1)), mat('g', attr='col'))
    B = [blob('c%d' % i, m, 4, .35, 2.2, i * 3, (1, 1, .55)) for i in range(5)]
    for a, b in scatter(rng, 70, lambda a, b: True, .13, 0, edge=.13): put(rng.choice(B), (a, b, .04), (0, 0, rng.uniform(0, 6)), rng.uniform(.11, .17))

KIND = dict(wood=wood, brick=brick, sheep=sheepT, wheat=wheat, ore=ore, desert=desert, gold=gold, fog=fog)
os.makedirs(OUT, exist_ok=True)
for name in NAMES:
    sc = reset(); camera(sc, TILT, WU, HU, PPU)
    KIND[name[:-1]](int(name[-1]))
    if 'save' in args: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + '.blend'), compress=True)
    render(sc, os.path.join(OUT, name + ('_flat' if FLAT else '') + '.png'), 20 if DRAFT else 72)
