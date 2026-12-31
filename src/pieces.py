# blender --background --factory-startup --python-exit-code 1 --python pieces.py -- OUTDIR name[,name] [draft] [save]
# player pieces (one render per colour):  town_red  city_blue  road0_white (road direction in degrees: 0 30 60 90 120 150)
#   ship_red  knight_red  knightoff_red  (red blue white orange green brown)
# shared: robber pirate barb wall metro0 metro1 metro2 token pier die1..die6 res0..res4
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

args = sys.argv[sys.argv.index('--') + 1:]
OUT, NAMES = args[0], args[1].split(',')
COL = dict(red='#d2463c', blue='#3d74d6', white='#ece6d8', orange='#e8892f', green='#4fae5c', brown='#9a6a3e')   # js/engine.js COLORS
shade = lambda c, k: tuple(np.clip(lin(c) * k, 0, 1))
DARK = '#241d18'

def paint(c, k=1, n='paint'): return mat(n, shade(c, k), .45, coat=.10, spec=.2, bump=.06, bscale=14, noise=.05, nscale=9)

def gable(w, l, h, roof, x=0, y=0, z=0, wall=None, top=None):
    """a house body, ridge running north-south so the gable faces the viewer"""
    box(x, y, z, w, l, h, wall, .012)
    a = w / 2 + .05
    prism([(x - a, z + h - .035), (x + a, z + h - .035), (x + a, z + h + .02), (x, z + h + roof), (x - a, z + h + .02)], y - l / 2 - .045, y + l / 2 + .045, top, bw=.014)
    prism([(x - w / 2 + .02, z + h - .02), (x + w / 2 - .02, z + h - .02), (x, z + h + roof - .085)], y - l / 2 - .052, y - l / 2, wall, bw=.004)

def window(x, y, z, m, w=.07, h=.10): box(x, y, z, w, .02, h, m, .004)

def town(c):
    W, T, D = paint(c, 1.0), paint(c, .90, 'roof'), mat('dark', DARK, .5)
    gable(.50, .46, .30, .30, wall=W, top=T)
    box(0, -.235, 0, .13, .03, .19, D, .006)
    for s in (-1, 1): window(s * .165, -.232, .11, D)
    box(.14, .10, .40, .09, .09, .24, W, .008)

def city(c):
    W, T, D = paint(c, 1.0), paint(c, .90, 'roof'), mat('dark', DARK, .5)
    gable(.50, .50, .30, .26, x=.24, wall=W, top=T)
    box(.24, -.255, 0, .13, .03, .19, D, .006)
    for s in (-1, 1): window(.24 + s * .165, -.252, .11, D)
    box(-.24, 0, 0, .40, .46, .60, W, .012)                                   # the tower
    box(-.24, 0, .60, .47, .53, .05, T, .01)
    for i in range(3):
        for y in (-.215, .215): box(-.24 + (i - 1) * .165, y, .65, .10, .10, .10, W, .008)
    for y in (0,):
        for s in (-1, 1): box(-.24 + s * .185, y, .65, .10, .10, .10, W, .008)
    for z in (.12, .38): window(-.24, -.232, z, D, .08, .13)

def road(c, deg):
    W, T = paint(c), paint(c, .80, 'side')
    r = Matrix.Rotation(math.radians(deg), 4, 'Z'); L, w = .70, .19
    o = prism([(-w / 2, 0), (w / 2, 0), (w / 2, .06), (w / 2 - .035, .105), (-w / 2 + .035, .105), (-w / 2, .06)], -L / 2, L / 2, W, bw=.012)
    o.rotation_euler = (0, 0, math.radians(deg - 90))
    for i in range(6):                                                        # shallow plank joints
        p = r @ Vector(((i - 2.5) * L / 6.6, 0, .1035)); box(p.x, p.y, p.z, .012, w * .60, .004, T, 0, (0, 0, math.radians(deg)))

def hull(m, deck, L=.80, B=.24, H=.17):
    V, F, n, k = [], [], 24, 7
    for i in range(n + 1):
        t = i / n * 2 - 1; b = B / 2 * max(.02, (1 - abs(t) ** 2.6)) ** .7; sheer = .07 * t * t
        for j in range(k):
            a = math.pi * j / (k - 1); s = math.sin(a) ** .6
            V.append((t * L / 2 * (1 - .10 * s), -b * math.cos(a), H + sheer - (H * .95) * s * (1 - .3 * t * t)))
    for i in range(n):
        for j in range(k - 1): F.append((i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1))
    put(mesh('hull', V, F, m, True)); D = [(i * k, i * k + k - 1) for i in range(n + 1)]
    put(mesh('deck', [(V[q][0], V[q][1] * .9, V[q][2] - .02) for p in D for q in p], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], deck))

def sail(m, x, w, z0, z1, belly=.10, top=.8, y0=0):
    V, F, n = [], [], 14
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = i / n * 2 - 1, j / n; hw = w / 2 * (1 - (1 - top) * v)
            V.append((x + u * hw, y0 - belly * (1 - u * u) * math.sin(math.pi * (.15 + .75 * v)), z0 + (z1 - z0) * v))
    for i in range(n):
        for j in range(n): F.append((i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1))
    o = put(mesh('sail', V, F, m, True)); s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .012

def ship(c):
    wood, deck = mat('wood', '#5b3a20', .6, noise=.2), mat('deck', '#a9834f', .7, noise=.15)
    hull(wood, deck); tube((0, 0, .1), (0, 0, .92), .018, wood)
    sail(paint(c), .0, .56, .26, .86); tube((-.27, -.01, .27), (.27, -.01, .27), .013, wood); tube((-.24, -.01, .86), (.24, -.01, .86), .013, wood)

def pirate():
    blk, deck, cl = mat('blk', '#1c1a20', .5, noise=.2), mat('deck', '#4a3a2e', .7), mat('cl', '#26232c', .7, noise=.08)
    hull(blk, deck, 1.05, .30, .20)
    for x, w, h in ((-.22, .44, .96), (.24, .38, .84)):
        tube((x, 0, .1), (x, 0, h + .06), .02, blk); sail(cl, x, w, .28, h, .11); tube((x - w * .42, -.01, h), (x + w * .42, -.01, h), .014, blk)
    bone = mat('bone', '#efe9da', .6)                                        # a plain pale slash mark, readable when tiny
    for a in (-1, 1): tube((-.22 - .10 * a, -.135, .52), (-.22 + .10 * a, -.135, .74), .017, bone)

def barb():
    w, deck, cl = mat('w', '#4b2c1a', .6, noise=.2), mat('deck', '#8a6840', .7), mat('cl', '#a3231d', .8, noise=.08)
    hull(w, deck, 1.10, .28, .19); tube((0, 0, .1), (0, 0, .95), .022, w); sail(cl, 0, .66, .30, .88, .13, .95)
    st = mat('st', '#e9dfc6', .8)
    for z in (.45, .66): sail(st, 0, .655, z, z + .07, .137, .99)
    sh = [mat('s%d' % i, k, .5) for i, k in enumerate(('#d9b54a', '#7d8a93'))]
    for i in range(6):
        o = tube((-.36 + i * .145, -.125, .175), (-.36 + i * .145, -.160, .185), .050, sh[i % 2], 20)

def robber():
    """our own bandit: a wide hat, a broad cloak, a loot sack. Near-black; the pale rim is added in post"""
    c, h = mat('cloak', '#3a3540', .75, noise=.12, nscale=6, bump=.2, bscale=8), mat('hat', '#2a262e', .7, noise=.1, nscale=8)
    V, F, n = [], [], 72
    prof = [(.29, 0), (.295, .03), (.265, .20), (.235, .36), (.19, .47), (.11, .53)]
    for r, z in prof:
        for i in range(n):
            a = 2 * math.pi * i / n; f = 1 + .05 * math.sin(a * 8 + 1) * (1 - z / .55); V.append((r * f * math.cos(a), r * f * .86 * math.sin(a), z))
    for j in range(len(prof) - 1): F += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    put(mesh('cloak', V, F, c, True))
    put(blob('face', mat('face', '#b98a66', .7), 4, 0, 1, 0, (.115, .11, .13)), (0, -.01, .60))
    put(blob('scarf', mat('scarf', '#8c2f28', .85, noise=.15, nscale=9), 4, .06, 3, 2, (.135, .13, .085)), (0, -.015, .535))
    o = revolve([(.30, 0), (.305, .015), (.29, .028), (.15, .035), (.135, .10), (.125, .19), (.095, .215), (.004, .20)], h, 48, (0, 0, .675)); o.rotation_euler = (math.radians(-7), 0, 0)
    revolve([(.147, .045), (.15, .05), (.146, .085), (.142, .088)], mat('band', '#b08a4a', .6), 48, (0, 0, .675)).rotation_euler = (math.radians(-7), 0, 0)
    put(blob('sack', mat('sack', '#b79a68', .95, noise=.2, nscale=12, bump=.4, bscale=16), 4, .10, 1.8, 3, (.155, .14, .17)), (.27, -.13, .16))
    revolve([(.05, 0), (.035, .03), (.06, .08)], mat('neck', '#a08453', .9), 16, (.25, -.12, .31))

def knight(c, on):
    S, P, D = mat('steel', '#c3c9d2', .28, metal=.75), paint(c), mat('dark', '#15130f', .8); G = mat('gold', '#ffc94a', .3, metal=.8)
    objs0 = set(bpy.data.objects)
    revolve([(.23, 0), (.23, .05), (.20, .07)], P if on else P, 40)
    revolve([(.15, .06), (.16, .20), (.13, .34), (.17, .46), (.16, .54), (.07, .58)], P, 32)                  # tabard body
    revolve([(.10, .55), (.128, .60), (.132, .72), (.11, .82), (.05, .885), (.004, .90)], S, 32)               # helmet
    box(0, -.118, .685, .19, .05, .030, D, .003); box(0, -.128, .60, .022, .04, .10, D, .003)
    prism([(-.018, .84), (.018, .84), (.018, .99), (-.018, .99)], -.09, .12, P, bw=.012)
    sh = prism([(0, .10), (.115, .22), (.12, .43), (-.12, .43), (-.115, .22)], -.225, -.185, P, (-.13, 0, 0), bw=.012)   # shield
    prism([(0, .135), (.018, .16), (.018, .40), (-.018, .40), (-.018, .16)], -.236, -.225, S, (-.13, 0, 0), bw=.002)
    tube((.21, -.10, .10), (.21, -.10, 1.02), .016, mat('w', '#6b4a2c', .6)); revolve([(.035, 0), (.03, .04), (.002, .17)], S, 12, (.21, -.10, 1.0))
    if on: prism([(0, .80), (.17, .87), (0, .96)], -.105, -.095, G, (.215, 0, 0), bw=.002)                     # awake: a gold pennant
    else:                                                                                                     # asleep: laid on his back
        R = Matrix.Translation((-.46, .02, .16)) @ Matrix.Rotation(math.radians(90), 4, 'Y') @ Matrix.Rotation(math.radians(-55), 4, 'Z')
        bpy.context.view_layer.update()
        for o in set(bpy.data.objects) - objs0: o.matrix_world = R @ o.matrix_world

def wall():
    m = [mat('st%d' % i, k, .9, noise=.2, nscale=30, rnd=.14, bump=.4, bscale=30) for i, k in enumerate(('#b7a78e', '#a89a84', '#c4b69c'))]; rng = random.Random(3)
    for lv in range(3):
        x = -.62 - (lv % 2) * .06
        while x < .60:
            w = rng.uniform(.13, .19); w = min(w, .64 - x); box(x + w / 2, 0, lv * .085, w - .008, .16, .08, rng.choice(m), .012); x += w
    for i in range(6): box(-.55 + i * .22, 0, .255, .12, .16, .09, rng.choice(m), .012)

def metro(k):
    """a tall gate tower in the track's colour (yellow trade, blue politics, green science), stone body, coloured spire"""
    c = ('#e8b838', '#3f7fd8', '#3fa65a')[k]; st = mat('stone', '#d9cfba', .8, noise=.14, nscale=14, bump=.3, bscale=18); P = paint(c); G = mat('gold', '#ffc94a', .25, metal=.85); D = mat('dark', DARK, .5)
    revolve([(.21, 0), (.20, .08), (.18, .10), (.18, .74), (.225, .80), (.225, .88)], st, 8)
    revolve([(.25, .88), (.20, .96), (.09, 1.20), (.004, 1.42)], P, 32); put(blob('ball', G, 3, 0, 1, 0, (.038,) * 3), (0, 0, 1.43))
    revolve([(.196, .52), (.20, .54), (.20, .62), (.196, .64)], P, 8)
    box(0, -.19, .02, .13, .05, .22, D, .02); window(0, -.175, .40, D, .06, .11)

def token():
    revolve([(.405, 0), (.42, .015), (.42, .055), (.405, .075), (.385, .078), (.375, .068), (.365, .066)], mat('ivory', '#efe4c8', .5, noise=.05, nscale=5, bump=.05, bscale=30, coat=.2), 96)

def pier():
    m = [mat('p%d' % i, k, .85, noise=.25, nscale=12, rnd=.12) for i, k in enumerate(('#d9bd8a', '#c8a972', '#e2cb9d'))]; post = mat('post', '#6b4a2c', .8); rng = random.Random(2)
    for s in (-1, 1): box(0, s * .055, 0, 1.0, .025, .03, post, .004)
    for i in range(16): box(-.47 + i * .0627, rng.uniform(-.006, .006), .03, .054, .17, .018, rng.choice(m), .004, (0, 0, rng.uniform(-.03, .03)))
    for x in (-.40, 0, .40):
        for s in (-1, 1): tube((x, s * .092, 0), (x, s * .092, .085), .018, post, 12)

PIPS = {1: [(0, 0)], 2: [(-1, 1), (1, -1)], 3: [(-1, 1), (0, 0), (1, -1)], 4: [(-1, 1), (1, 1), (-1, -1), (1, -1)], 5: [(-1, 1), (1, 1), (0, 0), (-1, -1), (1, -1)], 6: [(-1, 1), (1, 1), (-1, 0), (1, 0), (-1, -1), (1, -1)]}
def die(n):
    o = box(0, 0, 0, 1, 1, 1, mat('bone', '#f4ead3', .32, coat=.5, noise=.04, nscale=3), .13); o.modifiers['b'].segments = 6
    D = mat('pip', '#231a14' if n not in (1,) else '#b8321f', .35, coat=.4)
    for x, y in PIPS[n]: put(blob('pip', D, 3, 0, 1, 0, (.105, .105, .014)), (x * .25, y * .25, 1.0))
    s = {1: 2, 2: 3, 3: 5, 4: 1, 5: 4, 6: 5}[n]                                                                      # the side facing us
    for x, y in PIPS[s]: put(blob('pip', D, 3, 0, 1, 0, (.10, .012, .10)), (x * .25, -.5, .5 + y * .25))

def res(r):
    rng = random.Random(r + 4)
    if r == 0:                                                               # split logs
        b, e = mat('bark', '#5d3a20', .9, noise=.35, nscale=10, bump=.9, bscale=12), mat('end', '#dcae6c', .7, noise=.1, nscale=14)
        ring = mat('ring', '#b07b3f', .8)
        for x, z in ((-.29, .15), (.0, .15), (.29, .15), (-.145, .40), (.145, .40), (0, .65)):
            y = rng.uniform(-.03, .03); tube((x, .42 + y, z), (x, -.42 + y, z), .145, b, 28); tube((x, -.42 + y, z), (x, -.435 + y, z), .122, e, 28)
            for q in (.085, .045): tube((x, -.435 + y, z), (x, -.438 + y, z), q, ring, 28); tube((x, -.437 + y, z), (x, -.441 + y, z), q - .014, e, 28)
    if r == 1:
        m = [mat('b%d' % i, k, .85, noise=.18, nscale=16, bump=.35, bscale=22) for i, k in enumerate(('#b5492a', '#c65a35', '#9d3b20'))]
        for lv in range(4):
            o = .115 if lv % 2 else 0
            for x in ((-.235, .235) if not lv % 2 else (-.36, 0.0, .36)):
                w = .45 if not lv % 2 else (.215 if abs(x) > .1 else .45); box(x, 0, lv * .19, w, .42, .175, m[(lv + int(x * 9)) % 3], .018, (0, 0, rng.uniform(-.03, .03)))
    if r == 2:
        c = bpy.data.collections.new('s'); sheep(mat('wool', '#f4f0e4', .95, noise=.06, nscale=7, sheen=.5, bump=.4, bscale=9), mat('face', '#35302d', .7), c)
        e = bpy.data.objects.new('i', None); e.instance_type = 'COLLECTION'; e.instance_collection = c; e.rotation_euler = (0, 0, -.55); e.scale = (1.12,) * 3; e.location = (-.03, 0, 0); bpy.context.scene.collection.objects.link(e)
    if r == 3:                                                               # a tied sheaf
        s, g = mat('straw', '#dba534', .6, rnd=.2), mat('grain', '#f3c04a', .5, rnd=.15); E = blob('ear', g, 2, .25, 4, 1, (.036, .036, .125))
        for i in range(120):
            a, q = rng.uniform(0, 6.28), math.sqrt(rng.random()); x, y = q * math.cos(a), q * math.sin(a); top = Vector((x * .40, y * .30, .84 + rng.uniform(-.10, .10) - .16 * q))
            w = Vector((x * .095, y * .095, .36)); tube((x * .25, y * .22, 0), w, .011, s, 6); tube(w, top, .010, s, 6)
            o = put(E, top); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (top - w).to_track_quat('Z', 'Y')
        revolve([(.118, .31), (.13, .325), (.13, .395), (.118, .41)], mat('band', '#8a4f22', .7, bump=.5, bscale=20), 32)
    if r == 4:
        m = mat('ore', '#7d8898', .55, noise=.3, nscale=3, bump=.5, bscale=5, metal=.15); x = mat('cry', '#cfe0f2', .18, metal=.55)
        for i, (a, b, z, s) in enumerate(((-.24, .06, .20, .30), (.24, .04, .19, .28), (.02, .16, .42, .27), (.02, -.20, .16, .21))): put(blob('o%d' % i, m, 2, .55, 1.3, i * 9 + 2, (1, .85, .85), True), (a, b, z), (i, .3 * i, i), s)
        for a, b, z, s in ((-.20, -.17, .30, .075), (.22, -.19, .27, .07), (.05, -.05, .55, .07), (-.33, -.10, .18, .055), (.12, -.30, .30, .05)): put(blob('x', x, 1, .5, 2, int(z * 99), (1, .8, .9), True), (a, b, z), (a * 9, b * 9, 1), s)

# name -> (tilt, width, height, pixels per hex radius, point of the scene at the picture centre)
FR = dict(town=(48, .86, .96, 150, (0, 0, .24)), city=(48, 1.12, 1.10, 150, (0, 0, .30)), road=(40, 1.0, 1.0, 130, (0, 0, .05)), ship=(56, 1.0, 1.1, 130, (0, 0, .38)),
          pirate=(56, 1.3, 1.3, 130, (0, 0, .42)), barb=(56, 1.3, 1.2, 130, (0, 0, .42)), robber=(56, .90, 1.1, 160, (.02, 0, .38)), knight=(58, .90, 1.16, 150, (0, 0, .50)), knightoff=(50, 1.35, .80, 150, (0, 0, .15)),
          wall=(48, 1.45, .56, 130, (0, 0, .15)), metro=(56, .70, 1.5, 130, (0, 0, .66)), token=(20, .92, .92, 160, (0, 0, .03)), pier=(20, 1.08, .30, 130, (0, 0, .03)), die=(24, 1.24, 1.34, 100, (0, 0, .5)), res=(62, 1.16, 1.16, 150, (0, 0, .38)))
def fill():
    """a soft second light from the viewer's side, so fronts show the player's true colour. No shadow of its own"""
    L = bpy.data.lights.new('fill', 'SUN'); L.energy = 1.15; L.angle = math.radians(40); L.use_shadow = False
    o = bpy.data.objects.new('fill', L); bpy.context.scene.collection.objects.link(o); o.rotation_euler = Vector((.15, .85, -.5)).to_track_quat('-Z', 'Y').to_euler()
os.makedirs(OUT, exist_ok=True)
for name in NAMES:
    kind, _, c = name.partition('_'); base = kind.rstrip('0123456789'); num = kind[len(base):]
    t, w, h, ppu, tgt = FR[base]; ppu *= 1.6
    sc = reset(); fill(); camera(sc, t, w, h, ppu, tgt, flat=False)
    c = COL.get(c)
    {'town': lambda: town(c), 'city': lambda: city(c), 'road': lambda: road(c, int(num)), 'ship': lambda: ship(c), 'knight': lambda: knight(c, True), 'knightoff': lambda: knight(c, False),
     'robber': robber, 'pirate': pirate, 'barb': barb, 'wall': wall, 'metro': lambda: metro(int(num)), 'token': token, 'pier': pier, 'die': lambda: die(int(num)), 'res': lambda: res(int(num))}[base]()
    if 'save' in args: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + '.blend'), compress=True)
    render(sc, os.path.join(OUT, name + '.png'), 20 if 'draft' in args else 80)
