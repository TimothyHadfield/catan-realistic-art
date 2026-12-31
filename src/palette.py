# find natural-looking tile colours that stay apart for normal and colour-blind sight (OKLab distance x 100)
import numpy as np
src = open(__file__.replace('palette.py', 'post.py'), encoding='utf8').read()
exec(src[src.index('def s2l'):src.index('# mean colour each terrain')])
# allowed natural range per terrain: OKLCH lightness, chroma, hue
B = dict(wood=((.27, .36), (.05, .08), (135, 150)), brick=((.46, .60), (.10, .14), (36, 46)), sheep=((.60, .72), (.09, .13), (128, 140)), wheat=((.80, .88), (.12, .155), (82, 92)),
         ore=((.52, .68), (.015, .04), (245, 262)), desert=((.88, .94), (.02, .045), (75, 90)), sea=((.40, .50), (.07, .10), (235, 246)), gold=((.30, .50), (.03, .08), (300, 420)), fog=((.76, .95), (.005, .04), (240, 270)))
K = list(B); M = [CVD[k].T for k in CVD]; rng = np.random.RandomState(1)
lo = np.array([[r[0] for r in B[k]] for k in K]); hi = np.array([[r[1] for r in B[k]] for k in K])
def rgb(P): h = np.radians(P[:, 2]); return unlab(np.stack([P[:, 0], P[:, 1] * np.cos(h), P[:, 1] * np.sin(h)], 1))
nb = len(K) - 2; I = np.triu_indices(len(K), 1); base = (I[0] < nb) & (I[1] < nb)
def score(P):
    c = rgb(P)
    if c.min() < -.002 or c.max() > 1.002: return -1, 0
    d = np.min([np.linalg.norm((lambda o: o[I[0]] - o[I[1]])(lab(np.clip(c @ m, 0, 1))), axis=1) for m in M], 0) * 100
    return min(d[base].min(), 14) + .5 * min(d.min(), 13), (d[base].min(), d.min())
best = None
for s in range(10):
    P = lo + rng.rand(*lo.shape) * (hi - lo); v, i = score(P); st = .3
    for t in range(5000):
        Q = np.clip(P + rng.normal(size=P.shape) * (hi - lo) * st * (rng.rand(len(K), 1) < .3), lo, hi); w, j = score(Q)
        if w > v: P, v, i = Q, w, j
        st = max(.03, st * .9994)
    if best is None or v > best[0]: best = (v, i, P)
print('smallest difference: base %.1f, with expansion tiles %.1f' % best[1]); print({k: tohex(l2s(c)) for k, c in zip(K, rgb(best[2]))})
