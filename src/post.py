# python post.py RENDERS OUT   : renders -> graded, outlined, packed WebP + atlas.js + colour measurements
import sys, os, math, json, glob
import numpy as np
from PIL import Image, ImageFilter
SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- colour
def s2l(c): return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def l2s(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])
def lab(l): return np.cbrt(np.clip(l @ M1.T, 0, None)) @ M2.T
def unlab(o): return ((o @ np.linalg.inv(M2).T) ** 3) @ np.linalg.inv(M1).T
CVD = {'normal': np.eye(3),   # Machado, Oliveira, Fernandes 2009, full severity, on linear RGB
       'red-blind': np.array([[.152286, 1.052583, -.204868], [.114503, .786281, .099216], [-.003882, -.048116, 1.051998]]),
       'green-blind': np.array([[.367322, .860646, -.227968], [.280085, .672501, .047413], [-.011820, .042940, .968881]]),
       'blue-blind': np.array([[1.255528, -.076749, -.178779], [-.078411, .930809, .147602], [.004733, .691367, .303900]])}
hx = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
tohex = lambda c: '#%02x%02x%02x' % tuple(int(round(v * 255)) for v in np.clip(c, 0, 1))

# mean colour each terrain is moved to (keeps its texture). Chosen so no pair is close, colour-blind sight included
TARGET = dict(wood='#293e1b', brick='#b25729', sheep='#7ca772', wheat='#f7b733', ore='#687889', desert='#e9ddc0', gold='#120809', fog='#afbed8')
SEA = '#015681'

def load(n): return np.asarray(Image.open(os.path.join(SRC, n + '.png')).convert('RGBA')).astype(float) / 255
def exists(n): return os.path.exists(os.path.join(SRC, n + '.png'))
def save(a, n, q=80):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA' if a.shape[2] == 4 else 'RGB')
    p = os.path.join(OUT, n + '.webp'); im.save(p, quality=q, method=6, alpha_quality=85); return os.path.getsize(p)

# ---------------------------------------------------------------- tiles: 2.0 x 2.4 radii, centre = hex centre
S3 = math.sqrt(3); means = {}
def hexd(x, y, flat):
    d = np.full(x.shape, 9.0)
    for i in range(6):
        a = math.pi / 3 * i + (math.pi / 6 if flat else 0); d = np.minimum(d, S3 / 2 - (x * math.cos(a) + y * math.sin(a)))
    return d
sizes = {}
for f in sorted(glob.glob(os.path.join(SRC, '*.png'))):
    n = os.path.basename(f)[:-4]; k = n.replace('_flat', '').rstrip('0123456789')
    if k not in TARGET: continue
    a = load(n); H, W = a.shape[:2]; flat = n.endswith('_flat')
    X, Y = np.meshgrid((np.arange(W) + .5) / W * 2 - 1, 1.2 - (np.arange(H) + .5) / H * 2.4)
    d = hexd(X, Y, flat); r = np.hypot(X, Y)
    see = (a[..., 3] > .9) & (d > .09) & (r > .42)                     # what shows round the number token
    L = lab(s2l(a[..., :3])); m = L[see].mean(0); t = lab(s2l(hx(TARGET[k])))
    w = np.clip((d - .035) / .06, 0, 1)[..., None]                     # the sandy margin keeps its own colour
    w = np.maximum(w, (Y > 0)[..., None] * (d < 0)[..., None] * 1.0)   # things that poke over the top edge
    if k in ('wood', 'ore'): gain = 1.0
    else: gain = dict(wheat=.70, desert=.75).get(k, .85)
    G = L.copy(); G[..., 0] = t[0] + (L[..., 0] - m[0]) * gain; G[..., 1:] = L[..., 1:] + (t[1:] - m[1:])
    if k in ('sheep', 'ore'): keep = np.clip((L[..., 0] - .86) / .08, 0, 1)[..., None]; G = G * (1 - keep) + L * keep   # white wool and snow stay white
    if k == 'sheep': keep = np.clip((.42 - L[..., 0]) / .08, 0, 1)[..., None]; G = G * (1 - keep) + L * keep
    if k == 'gold':                                                    # nuggets stay gold on near-black earth; only the purest, or the tile's mean drifts to the forest's
        keep = np.clip((L[..., 2] - .118) / .03, 0, 1)[..., None]; m = (L[see] * (1 - keep[see])).sum(0) / (1 - keep[see]).sum()
        G[..., 0] = t[0] + (L[..., 0] - m[0]) * .6; G[..., 1:] = L[..., 1:] + (t[1:] - m[1:]); G = G * (1 - keep) + L * keep
    if k == 'desert': G[..., 2] = np.maximum(G[..., 2], .046); G[..., 1] = np.maximum(G[..., 1], .004)                    # warm shadows on sand
    c = l2s(unlab(G * w + L * (1 - w)))
    a = np.dstack([c, a[..., 3]])
    means.setdefault(k, []).append(s2l(c)[see].mean(0)); sizes[n] = save(a, n, 80)

# ---------------------------------------------------------------- sea and table: seamless, made with numpy
def pnoise(n, beta, seed, sx=1, sy=1, lo=0, hi=1e9):
    g = np.random.RandomState(seed); fx, fy = np.meshgrid(np.fft.fftfreq(n) * n * sx, np.fft.fftfreq(n) * n * sy); f = np.hypot(fx, fy); f[0, 0] = 1
    A = f ** -beta * (f >= lo) * (f <= hi); A[0, 0] = 0
    z = np.fft.ifft2(np.fft.fft2(g.normal(size=(n, n))) * A).real; return z / z.std()
def lit(z, amp):
    gx, gy = (np.roll(z, -1, 1) - np.roll(z, 1, 1)) / 2 * amp, (np.roll(z, -1, 0) - np.roll(z, 1, 0)) / 2 * amp
    N = np.dstack([-gx, gy, np.ones_like(z)]); return N / np.linalg.norm(N, axis=2, keepdims=True)
sun = np.array([-.52, .47, .71]); view = np.array([0, -.35, .94]); hv = (sun + view) / np.linalg.norm(sun + view)
n = 480
z = pnoise(n, 2.6, 5, 1.5, .62, 6, 34) + .05 * pnoise(n, 1.6, 6, 1.3, .6, 24, 70)   # long low swells, little grain
N = lit(z, 1.9); dif = np.clip(N @ sun, 0, 1); spec = np.clip(N @ hv, 0, 1) ** 60; dep = pnoise(n, 1.9, 9, 1, 1, 1, 9)
base = s2l(hx(SEA))[None, None] * (1 + .10 * dep[..., None]); c = base * (.42 + .82 * dif[..., None]) + np.array([.55, .75, .85]) * (spec * .09)[..., None]
c = c * (s2l(hx(SEA)) / c.reshape(-1, 3).mean(0)) ** .8
sizes['sea'] = save(l2s(c), 'sea', 60); means['sea'] = [c.reshape(-1, 3).mean(0)]
# walnut planks
g = pnoise(n, 1.5, 21, 14, 1, 1, 200) * .6 + pnoise(n, 1.0, 22, 22, 1, 20, 239) * .45
pl = np.arange(n) // (n // 4); rs = np.random.RandomState(3); tone = rs.uniform(-.16, .16, 4)[pl][:, None]; g = np.stack([np.roll(g[i], int(pl[i]) * 137) for i in range(n)])
seam = np.minimum(np.arange(n) % (n // 4), n // 4 - 1 - np.arange(n) % (n // 4)); sm = np.clip(seam / 2.2, 0, 1)[:, None]
c = s2l(hx('#4a2f1e'))[None, None] * np.clip(1 + tone + .20 * g, .3, 2)[..., None] * (.35 + .65 * sm)[..., None]
sizes['table'] = save(l2s(c), 'table', 62)

# ---------------------------------------------------------------- pieces: outline + soft shadow, then one sheet per colour
FR = dict(town=(48, 150, 0, .24), city=(48, 150, 0, .30), road=(40, 130, 0, .05), ship=(56, 130, 0, .38), pirate=(56, 130, 0, .42), barb=(56, 130, 0, .42), robber=(56, 160, .02, .38),
          knight=(58, 150, 0, .50), knightoff=(50, 150, 0, .15), wall=(48, 130, 0, .15), metro=(56, 130, 0, .66), token=(20, 160, 0, .03), pier=(20, 130, 0, .03), die=(24, 100, 0, .5), res=(62, 150, 0, .38))
def dil(al, r):
    """alpha grown by r px with a soft one-pixel edge"""
    s = 3; im = Image.fromarray((al * 255).astype(np.uint8)).resize((al.shape[1] * s, al.shape[0] * s), Image.BICUBIC).point(lambda v: 255 if v > 110 else 0)
    k = int(r * s);
    while k > 0: q = min(k, 4); im = im.filter(ImageFilter.MaxFilter(q * 2 + 1)) if q % 2 == 0 or q == 1 else im.filter(ImageFilter.MaxFilter(q * 2 + 1)); k -= q
    im = im.filter(ImageFilter.GaussianBlur(s * r * .45)).point(lambda v: max(0, min(255, int((v - 100) * 4.6))))
    return np.asarray(im.resize((al.shape[1], al.shape[0]), Image.LANCZOS)).astype(float) / 255
def over(top, bot):
    ta, ba = top[..., 3:], bot[..., 3:]; oa = ta + ba * (1 - ta)
    return np.dstack([(top[..., :3] * ta + bot[..., :3] * ba * (1 - ta)) / np.maximum(oa, 1e-6), oa])
def solid(al, col): return np.dstack([np.broadcast_to(np.array(col), al.shape + (3,)), al])
KP = 1.6     # pieces are rendered at 1.6 x the pixels per radius in FR
def dress(a, dark=3.0, pale=0, shadow=True, pad=20):
    dark *= KP; pale *= KP
    a = np.pad(a, ((pad, pad), (pad, pad), (0, 0))); al = a[..., 3]; o = a
    if dark: o = over(o, solid(dil(al, dark), hx('#17110c')))
    if pale: o = over(o, solid(dil(al, dark + pale), hx('#f6ecd4')))
    if shadow:
        s = np.asarray(Image.fromarray((o[..., 3] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(float) / 255
        s = np.roll(np.roll(s, 6, 1), 6, 0); o = over(o, solid(s * .5, (0, 0, 0)))
    return o
atlas = {}
STYLE = {'robber': (2.4, 3.0), 'pirate': (2.4, 3.0), 'barb': (3, 0), 'token': (0, 0), 'pier': (1.6, 0), 'die': (0, 0), 'res': (2.2, 0), 'wall': (2.2, 0), 'metro': (2.8, 0)}
def sheet(name, items, q=82, extra=None):
    items = [i for i in items if exists(i)]
    if not items: return
    ims = []
    for i in items:
        base = i.split('_')[0]; k = base.rstrip('0123456789'); t, ppu, tx, tz = FR[k]; ppu *= KP; d, p = STYLE.get(k, (3.0, 0))
        a = dress(load(i), d, p); H, W = a.shape[:2]; ax, ay = W / 2 - tx * ppu, H / 2 + tz * math.sin(math.radians(t)) * ppu      # where the scene's ground point 0,0 falls
        ys, xs = np.where(a[..., 3] > .02); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        ims.append((base, a[y0:y1, x0:x1], ax - x0, ay - y0, ppu))
    ims.sort(key=lambda t: -t[1].shape[0]); LIM = 900; x = y = rowh = 0; pos = []; wmax = 0
    for b, a, ax, ay, ppu in ims:
        h, w = a.shape[:2]
        if x and x + w > LIM: x = 0; y += rowh + 2; rowh = 0
        pos.append((x, y)); x += w + 2; rowh = max(rowh, h); wmax = max(wmax, x)
    S = np.zeros((y + rowh, wmax, 4))
    for (b, a, ax, ay, ppu), (x, y) in zip(ims, pos):
        S[y:y + a.shape[0], x:x + a.shape[1]] = a; atlas.setdefault(name, {})[b] = [x, y, a.shape[1], a.shape[0], round(ax, 1), round(ay, 1), ppu]
    atlas[name]['size'] = [S.shape[1], S.shape[0]]; sizes[name] = save(S, name, q)
C = ['red', 'blue', 'white', 'orange', 'green', 'brown']
for c in C:
    sheet('p-' + c, ['town_' + c, 'city_' + c] + ['road%d_%s' % (d, c) for d in (30, 90, 150)])
    sheet('p-%s-flat' % c, ['road%d_%s' % (d, c) for d in (0, 60, 120)])
    sheet('sea-' + c, ['ship_' + c]); sheet('ck-' + c, ['knight_' + c, 'knightoff_' + c])
sheet('table-bits', ['robber', 'token', 'pier'])
sheet('dice', ['die%d' % i for i in range(1, 7)], 78)
sheet('res', ['res%d' % i for i in range(5)])
sheet('sea-bits', ['pirate']); sheet('ck-bits', ['barb', 'wall', 'metro0', 'metro1', 'metro2'])
open(os.path.join(OUT, 'atlas.js'), 'w').write('// sheet -> piece -> [x, y, w, h, anchorX, anchorY, pixels per hex radius]; size = the sheet\nwindow.REAL_ATLAS = ' + json.dumps(atlas) + ';\n')

# ---------------------------------------------------------------- how different are the tiles?
today = dict(wood='#3f7d3a', brick='#b55a3c', sheep='#8fbf5a', wheat='#e2b845', ore='#8a929b', desert='#dcc48e', sea='#3f80a5')
def worst(P):
    r = []
    for s, M in CVD.items():
        o = {k: lab(np.clip(v @ M.T, 0, 1)) for k, v in P.items()}; ks = list(o)
        r += [(round(float(np.linalg.norm(o[a] - o[b]) * 100), 1), a, b, s) for i, a in enumerate(ks) for b in ks[i + 1:]]
    return sorted(r)
rep = {'today': worst({k: s2l(hx(v)) for k, v in today.items()})[:4]}
P = {k: np.mean(v, 0) for k, v in means.items()}
rep['realistic, finished pictures'] = worst(P)[:8]; rep['means'] = {k: tohex(l2s(v)) for k, v in P.items()}
rep['bytes'] = sizes
b = [k for k in sizes if not (k.endswith('_flat') or k.endswith('-flat') or k.startswith(('sea-', 'ck-', 'gold', 'fog')))]
rep['base game bytes'] = sum(sizes[k] for k in b); rep['all bytes'] = sum(sizes.values())
json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); print(json.dumps({k: v for k, v in rep.items() if k != 'bytes'}, indent=1))
