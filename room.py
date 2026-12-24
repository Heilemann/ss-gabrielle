"""Builds the owners' boardroom in which the model stands, lights it, and writes room/room.glb, room/light.webp and room/fire.webp.
    python room_skins.py; python room.py [RAYS]        needs numpy, pillow and embreex
One unit is a centimetre. x runs along the ship to her bow, y is up, z is to starboard; the ship's keel is at y = 0 and the floor at -96. Everything is made of
patches: sheets of points that know where they lie on the two light maps, so that room_light.py can work out how bright each spot of each of them is."""
import json, os, struct, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BASE, TABLE, FLOOR, W, D, H = -9., -18., -96., 940., 820., 330.
rng = np.random.default_rng(3); MAP = 2048; FINER = 1.3; TAU = 2 * np.pi

# name: (picture or None, tint, roughness, metal, bump, (more for the viewer), two-sided)
STUFF = {
 'mahogany': ('mahogany', (1, 1, 1), 1, 0, .5, {}, 0), 'table': ('mahogany', (.62, .68, .74), .8, 0, .35, {}, 0), 'walnut': ('walnut', (1, 1, 1), 1, 0, .6, {}, 0), 'parquet': ('parquet', (.95, .9, .85), 1, 0, .8, {}, 0),
 'damask': ('damask', (1, 1, 1), 1, 0, .7, {}, 0), 'plaster': ('plaster', (.8, .78, .74), .95, 0, .12, {}, 0), 'rug': ('rug', (.92, .88, .84), 1, 0, 1, {}, 0), 'leather': ('leather', (1, 1, 1), 1, 0, .8, {}, 0), 'greenhide': ('leather', (.42, 1.25, .85), 1, 0, .8, {}, 0),
 'velvet': ('velvet', (1, 1, 1), .85, 0, .8, {}, 1), 'silk': ('silk', (.42, .36, .27), .9, 0, .4, dict(glow=(1.0, .56, .22), much=1.7), 1), 'marble': ('marble', (1, 1, 1), .16, 0, 0, {}, 0), 'brick': ('brick', (.7, .66, .62), .95, 0, 1.2, {}, 0),
 'spines': ('spines', (1, 1, 1), .52, 0, .8, {}, 0), 'paper': (None, (.46, .40, .28), .95, 0, 0, {}, 0), 'page': ('page', (.55, .53, .48), .95, 0, 0, {}, 1), 'brass': (None, (.80, .56, .24), .24, 1, 0, {}, 0), 'darkbrass': (None, (.42, .29, .13), .38, 1, 0, {}, 0),
 'iron': (None, (.035, .034, .036), .5, .3, 0, {}, 0), 'soot': (None, (.02, .017, .015), 1, 0, 0, {}, 0), 'log': (None, (.10, .055, .03), 1, 0, 0, {}, 0), 'ember': (None, (.05, .02, .01), 1, 0, 0, dict(glow=(1., .22, .03), much=5, fire=1), 0),
 'greenglass': (None, (.02, .20, .10), .12, 0, 0, dict(glow=(.02, .30, .12), much=.55), 1), 'opal': (None, (.03, .027, .02), .4, 0, 0, dict(glow=(1, .62, .28), much=1.3), 1), 'bulb': (None, (0, 0, 0), 1, 0, 0, dict(glow=(1., .62, .28), much=6), 0),
 'white': (None, (.56, .52, .43), .5, 0, 0, {}, 0), 'china': (None, (.42, .40, .35), .16, 0, 0, {}, 0), 'black': (None, (.012, .012, .014), .3, 0, 0, {}, 0), 'leaf': (None, (.035, .10, .03), .5, 0, 0, {}, 1), 'soil': (None, (.03, .02, .012), 1, 0, 0, {}, 0),
 'view': ('harbour', (1, 1, 1), 1, 0, 0, dict(glow=(1, 1, 1), much=1.25, picture=1), 0), 'plate': ('plate', (1, 1, 1), .3, .35, 0, {}, 0), 'clock': ('clock', (.95, .92, .85), .4, 0, 0, {}, 0), 'globe': ('globe', (1, .95, .85), .35, 0, 0, {}, 0), 'cover': (None, (.10, .045, .03), .5, 0, 0, {}, 0), 'coverg': (None, (.035, .07, .05), .5, 0, 0, {}, 0), 'coverb': (None, (.03, .045, .085), .5, 0, 0, {}, 0),
 'whisky': (None, (.30, .11, .02), .05, 0, 0, dict(glow=(.35, .13, .02), much=.12), 0), 'crystal': (None, (.35, .38, .38), .05, .2, 0, {}, 0), 'mirror': (None, (.5, .5, .5), .03, 1, 0, {}, 0),
 'hang_brass': (None, (.80, .56, .24), .24, 1, 0, {}, 0), 'hang_green': (None, (.02, .20, .10), .12, 0, 0, dict(glow=(.02, .30, .12), much=.35), 0), 'hang_opal': (None, (.03, .027, .02), .4, 0, 0, dict(glow=(1, .62, .27), much=1.4), 0), 'hang_bulb': (None, (0, 0, 0), 1, 0, 0, dict(glow=(1., .62, .28), much=6), 0),
 'pic_chart': (None, (.42, .37, .27), .4, 0, 0, dict(own='chart'), 0), 'pic_ship': (None, (.35, .33, .3), .4, 0, 0, dict(own='papers', cell=(0, .5, .5, .5)), 0), 'pic_plan': ('drawing', (1, 1, 1), .4, 0, 0, {}, 0)}
SOLO = {}                                                      # patches kept by themselves in the light map: name -> index
parts = {k: dict(P=[], N=[], U=[], L=[], K=[], I=[], n=0) for k in STUFF}; patches = []; frame = [(np.eye(3), np.zeros(3))]; DENS = [.45]

class at:
    """Everything made inside this is moved to x, y, z and turned by ry about the upright (then tipped by rx or rz, if given)."""
    def __init__(s, x=0, y=0, z=0, ry=0, rx=0, rz=0):
        c, n = np.cos, np.sin; Y = np.array([[c(ry), 0, n(ry)], [0, 1, 0], [-n(ry), 0, c(ry)]]); X = np.array([[1, 0, 0], [0, c(rx), -n(rx)], [0, n(rx), c(rx)]]); Z = np.array([[c(rz), -n(rz), 0], [n(rz), c(rz), 0], [0, 0, 1]]); s.m = Y @ X @ Z, np.array([x, y, z], float)
    def __enter__(s): R, t = frame[-1]; frame.append((R @ s.m[0], R @ s.m[1] + t))
    def __exit__(s, *a): frame.pop()
class fine:
    """How many light-map spots there are to a centimetre."""
    def __init__(s, d): s.d = d
    def __enter__(s): DENS.append(s.d)
    def __exit__(s, *a): DENS.pop()

def add(mat, P, N, U, L, k, I):
    if mat == 'leaf': R, t = frame[-1]; P = (np.clip(P @ R.T + t, (-W / 2 + 3, FLOOR, -D / 2 + 6), (W / 2 - 3, FLOOR + H, D / 2 - 3)) - t) @ R                # fronds bend at the walls
    t = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); back = (t * N[I].sum(1)).sum(1) < 0; I = np.where(back[:, None], I[:, ::-1], I)              # every triangle faces the way its corners say
    R, t = frame[-1]; q = parts[mat]; q['P'].append(P @ R.T + t); q['N'].append(N @ R.T); q['U'].append(U); q['L'].append(L); q['K'].append(np.full(len(P), k)); q['I'].append(I + q['n']); q['n'] += len(P)
def grid(mat, P, U=None, flip=False, N=None, size=None, dens=None, wrap=False):
    """A sheet of a by b points. Which way it faces follows from their order; flip turns it over. wrap: its first and last rows are one seam."""
    P = np.asarray(P, float); a, b = P.shape[:2]
    if N is None:
        du = np.gradient(P, axis=0) if a > 1 else 0; dv = np.gradient(P, axis=1)
        if wrap: du[0] = du[-1] = (P[1] - P[-2]) / 2
        N = np.cross(du, dv); l = np.linalg.norm(N, axis=-1, keepdims=True); bad = l[..., 0] < 1e-9
        if bad.any(): m = N.sum(0); m2 = N.sum(1); N = np.where(bad[..., None], np.where(np.linalg.norm(m, axis=-1)[None, :, None] > 1e-9, m[None], m2[:, None]), N); l = np.linalg.norm(N, axis=-1, keepdims=True)
        N = N / np.maximum(l, 1e-12) * (-1 if flip else 1)
    w = np.linalg.norm(np.diff(P, axis=0), axis=-1).sum(0).max(); h = np.linalg.norm(np.diff(P, axis=1), axis=-1).sum(1).max()
    if U is None: U = np.stack(np.meshgrid(np.linspace(0, w / 60, a), np.linspace(0, h / 60, b), indexing='ij'), -1) + rng.random(2)
    L = np.stack(np.meshgrid(np.linspace(0, 1, a), np.linspace(0, 1, b), indexing='ij'), -1); i, j = np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing='ij'); q = (i * b + j).ravel(); I = np.stack([q, q + b, q + b + 1, q, q + b + 1, q + 1], 1).reshape(-1, 3); I = I[:, ::-1] if flip else I
    R, t = frame[-1]; dn = dens or DENS[-1]; patches.append(dict(P=P @ R.T + t, N=N @ R.T, mat=mat, w=max(2, int(np.ceil(w * dn * FINER))), h=max(2, int(np.ceil(h * dn * FINER))))); add(mat, P.reshape(-1, 3), N.reshape(-1, 3), np.asarray(U, float).reshape(-1, 2), L.reshape(-1, 2), len(patches) - 1, I); return len(patches) - 1

def quad(mat, o, u, v, s=60., cell=None, turn=None, dens=None, off=None):
    """A flat rectangle from corner o along u and v; it faces u x v. s: centimetres to one repeat of the picture, whose grain runs along the longer side. cell: a piece of the picture to show instead."""
    o, u, v = (np.asarray(q, float) for q in (o, u, v)); w, h = np.linalg.norm(u), np.linalg.norm(v); P = np.array([[o, o + v], [o + u, o + u + v]]); r = rng.random(2) if off is None else off
    if cell: x, y, a, b = cell; U = [[(x, y + b), (x, y)], [(x + a, y + b), (x + a, y)]]
    elif (w >= h) if turn is None else not turn: U = [[(0, 0), (0, h / s)], [(w / s, 0), (w / s, h / s)]] + r
    else: U = [[(0, 0), (h / s, 0)], [(0, w / s), (h / s, w / s)]] + r
    return grid(mat, P, U, dens=dens)

def box(mat, w, h, d, x=0, y=0, z=0, ry=0, bev=.4, skip='', s=60., dens=None):
    """A block, x y z the middle of its foot, its edges eased so that they catch the light. skip: faces left out, of 'xXyYzZ' (small: the low side)."""
    e = np.array([w, h, d]) / 2.; b = min(bev, e.min() * .6); long = int(np.argmax([w, h, d])); r = rng.random(2)
    with at(x, y + h / 2, z, ry):
        ids = {}
        for k in range(3):
            for sg in (-1, 1):
                if 'xyz'[k] in skip and sg < 0 or 'XYZ'[k] in skip and sg > 0: continue
                i, j = (k + 1) % 3, (k + 2) % 3
                if sg < 0: i, j = j, i
                o = np.zeros(3); o[k] = sg * e[k]; o[i] = -(e[i] - b); o[j] = -(e[j] - b); u = np.zeros(3); u[i] = 2 * (e[i] - b); v = np.zeros(3); v[j] = 2 * (e[j] - b); turn = j == long if long in (i, j) else None; ids[k, sg] = quad(mat, o, u, v, s, turn=turn, dens=dens, off=r + k * .37 + sg * .11), i, j
        for (k, sg), (id_, i, j) in list(ids.items()):                                   # the eased edges borrow their light from the face beside them
            for (k2, s2), _ in list(ids.items()):
                if k2 <= k: continue
                m = 3 - k - k2; lo = np.zeros(3); lo[k] = sg * e[k]; lo[k2] = s2 * (e[k2] - b); lo[m] = -(e[m] - b); hi = lo.copy(); hi[m] *= -1; lo2 = lo.copy(); lo2[k] = sg * (e[k] - b); lo2[k2] = s2 * e[k2]; hi2 = lo2.copy(); hi2[m] *= -1
                P = np.array([lo, hi, hi2, lo2]); n1 = np.zeros(3); n1[k] = sg; n2 = np.zeros(3); n2[k2] = s2; N = np.array([n1, n1, n2, n2]) + .25 * np.array([n2, n2, n1, n1]); N /= np.linalg.norm(N, axis=1)[:, None]
                f = lambda p: [(p[i] / (e[i] - b) + 1) / 2, (p[j] / (e[j] - b) + 1) / 2]; L = np.clip(np.array([f(lo), f(hi), f(hi), f(lo)]), 0, 1); U = np.array([[0, 0], [2 * e[m] / s, 0], [2 * e[m] / s, b / s], [0, b / s]]) + r
                I = np.array([[0, 1, 2], [0, 2, 3]]); I = I if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), n1 + n2) > 0 else I[:, ::-1]; add(mat, P, N, U, L, id_, I)

def lathe(mat, pts, x=0, y=0, z=0, seg=28, s=40., dens=None, smooth=3):
    """Something turned: pts are (radius, height) from the foot up."""
    p = np.array(pts, float)
    if smooth and len(p) > 3:
        q = np.linspace(0, len(p) - 1, (len(p) - 1) * smooth + 1); i = np.minimum(q.astype(int), len(p) - 2); t = (q - i)[:, None]; A = np.r_[p[:1], p, p[-1:]]; a, b, c, d = A[i], A[i + 1], A[i + 2], A[i + 3]; k = .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3); p = np.c_[np.maximum(k[:, 0], 0), k[:, 1]]
    t = np.linspace(0, TAU, seg + 1); P = np.stack([np.cos(t)[:, None] * p[:, 0], np.ones(seg + 1)[:, None] * p[:, 1], np.sin(t)[:, None] * p[:, 0]], -1)
    n = np.gradient(p, axis=0); n = np.c_[n[:, 1], -n[:, 0]]; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; N = np.stack([np.cos(t)[:, None] * n[:, 0], np.ones(seg + 1)[:, None] * n[:, 1], np.sin(t)[:, None] * n[:, 0]], -1); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    U = np.stack(np.meshgrid(np.arange(seg + 1) / seg * max(1, round(TAU * p[:, 0].max() / s)), l / s, indexing='ij'), -1)[..., ::-1] + rng.random(2)
    with at(x, y, z): return grid(mat, P, U, N=N, flip=True, dens=dens)

def run(mat, prof, a, b, up=(0, 1, 0), out=(0, 0, 1), miter=(0, 0), s=60., dens=None, soft=False):
    """A length of moulding from a to b. prof: (outward, upward) points, from the bottom up. miter: how much each end grows or shrinks with outward."""
    a, b, up, out = (np.asarray(q, float) for q in (a, b, up, out)); d = (b - a) / np.linalg.norm(b - a); L = np.linalg.norm(b - a); p = np.array(prof, float); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    A = np.stack([a + out * q[0] + up * q[1] - d * q[0] * miter[0] for q in p]); B = np.stack([b + out * q[0] + up * q[1] + d * q[0] * miter[1] for q in p]); n = np.diff(p, axis=0); n = n[:, :1] * up * -1 + n[:, 1:] * out; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    flip = np.dot(np.cross(d, up), out) < 0; m = len(p) - 1; PP, NN, UU = [], [], []; r = rng.random(2); near = [np.array([n[max(j - 1, 0)] + n[min(j, m - 1)]])[0] for j in range(m + 1)]; near = [q / max(np.linalg.norm(q), 1e-9) for q in near]
    for j in range(m):
        for e in (j, j + 1): c = near[e] if (np.dot(n[max(e - 1, 0)], n[min(e, m - 1)]) > .6 or soft) else n[j]; PP.append([A[e], B[e]]); NN.append([c, c]); UU.append([(r[0], r[1] + l[e] / s), (r[0] + L / s, r[1] + l[e] / s)])
    P = np.array(PP).transpose(1, 0, 2); return grid(mat, P, np.array(UU).transpose(1, 0, 2), N=np.array(NN).transpose(1, 0, 2), flip=flip, dens=dens)

def ring(mat, w, h, prof, x=0, y=0, z=0, dens=None):
    """A moulded frame standing up and facing +z, w by h inside. prof: (away from the opening, toward the eye)."""
    pr = list(prof)[::-1]
    with at(x, y, z):
        for c, d, l in (((0, h / 2), (0, 1), w), ((0, -h / 2), (0, -1), w), ((w / 2, 0), (1, 0), h), ((-w / 2, 0), (-1, 0), h)):
            o = np.array([*d, 0.]); t = np.array([-d[1], d[0], 0.]); c = np.array([*c, 0.]); run(mat, pr, c - t * l / 2, c + t * l / 2, up=(0, 0, 1), out=o, miter=(1, 1), dens=dens)

def tube(mat, pts, r, seg=10, dens=None, s=40., curve=6):
    """A bent rod through the given points; r may be one radius or one for each."""
    p = np.array(pts, float); r = np.broadcast_to(np.asarray(r, float), len(p)).astype(float)
    if curve and len(p) > 2: q = np.linspace(0, len(p) - 1, (len(p) - 1) * curve + 1); i = np.minimum(q.astype(int), len(p) - 2); t = (q - i)[:, None]; A = np.r_[2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]]; a, b, c, d = A[i], A[i + 1], A[i + 2], A[i + 3]; r = np.interp(q, np.arange(len(p)), r); p = .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
    T = np.gradient(p, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; n = np.cross(T[0], [.31, .9, .27]); n /= np.linalg.norm(n); F = []
    for q in T: n = n - q * np.dot(n, q); n /= np.linalg.norm(n); F.append((n, np.cross(q, n)))
    t = np.linspace(0, TAU, seg + 1); N = np.stack([[np.cos(a) * f[0] + np.sin(a) * f[1] for f in F] for a in t]); P = p[None] + N * r[None, :, None]; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; U = np.stack(np.meshgrid(np.linspace(0, 1, seg + 1) * TAU * r.max() / s, l / s, indexing='ij'), -1)[..., ::-1] + rng.random(2); grid(mat, P, U, N=N, dens=dens)

def ball(mat, r, x=0, y=0, z=0, seg=20, dens=None, whole=False):
    a, b = np.linspace(0, TAU, seg + 1), np.linspace(-np.pi / 2, np.pi / 2, seg // 2 + 1); N = np.stack([np.cos(a)[:, None] * np.cos(b), np.ones(seg + 1)[:, None] * np.sin(b), np.sin(a)[:, None] * np.cos(b)], -1); U = np.stack(np.meshgrid(1 - a / TAU, .5 - b / np.pi, indexing='ij'), -1) if whole else None
    with at(x, y, z): grid(mat, N * np.broadcast_to(np.asarray(r, float), 3), U, N=N / np.linalg.norm(N, axis=-1, keepdims=True), flip=True, dens=dens)

def pad(mat, w, h, d, x=0, y=0, z=0, sq=.45, n=22, s=50., dens=None, ry=0, rx=0, rz=0):
    """A stuffed cushion, x y z its middle: a ball pushed out toward a block, less so the nearer sq is to 1."""
    a, b = np.linspace(0, TAU, 2 * n + 1), np.linspace(-np.pi / 2, np.pi / 2, n + 1); f = lambda q: np.sign(q) * np.abs(q) ** sq; ca, sa, cb, sb = np.cos(a)[:, None], np.sin(a)[:, None], np.cos(b), np.sin(b)
    P = np.stack([f(ca) * np.abs(cb) ** sq * w / 2, np.ones_like(ca) * f(sb) * h / 2, f(sa) * np.abs(cb) ** sq * d / 2], -1); g = lambda q: np.sign(q) * np.abs(q) ** (2 - sq); N = np.stack([g(ca) * np.abs(cb) ** (2 - sq) / w, np.ones_like(ca) * g(sb) / h, g(sa) * np.abs(cb) ** (2 - sq) / d], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    U = np.stack(np.meshgrid(np.linspace(0, 1, 2 * n + 1) * 2 * (w + d) / s, np.linspace(0, 1, n + 1) * (h + min(w, d)) / s, indexing='ij'), -1) + rng.random(2)
    with at(x, y, z, ry, rx, rz): grid(mat, P, U, N=N, flip=True, dens=dens)

def tufted(mat, w, h, x, y, z, ry=0, lean=.12, roll=9, cols=6, rows=3, thick=9, bend=0):
    """A deep-buttoned leather back: diamonds of stuffing between buttons, rolling over at the top."""
    a, b = max(20, cols * 9), 40; u = np.linspace(0, 1, a); v = np.linspace(0, 1, b); X, V = np.meshgrid((u - .5) * w, v, indexing='ij'); p, q = X / w * cols + V * rows, X / w * cols - V * rows; f = np.abs(np.sin(np.pi * p) * np.sin(np.pi * q)) ** .42; edge = np.minimum(1, np.minimum(u, 1 - u) * 9)[:, None]; puff = thick * (.35 + .65 * f) * edge ** .5
    t = np.clip((V - .80) / .20, 0, 1) * 2.6; Y = np.where(V < .8, V / .8 * (h - roll), h - roll + roll * np.sin(t)); Z = puff * np.where(V < .8, 1, np.cos(np.minimum(t, 1.57))) - np.where(V < .8, 0, roll * (1 - np.cos(t))) - Y * lean + bend * (2 * X / w) ** 2
    with at(x, y, z, ry):
        grid(mat, np.stack([X, Y, Z], -1), dens=.6)
        for j in range(1, rows):
            for i in range(-cols, cols + 1):
                c, vv = (i / cols) / 2 * 1., j / rows
                if (i + j) % 2 or abs(c) > .47 or vv > .78: continue
                ball(mat, 1.3, c * w, vv / .8 * (h - roll), thick * .42 - vv / .8 * (h - roll) * lean + bend * (2 * c) ** 2, seg=8, dens=.8)

# ---------------------------------------------------------------- profiles
def ovolo(r, n=5, x=0, y=0): return [(x + r * np.sin(t), y + r * (1 - np.cos(t))) for t in np.linspace(0, np.pi / 2, n)]
SKIRT = [(2.2, 0), (2.2, 14), (1.6, 15), (1.9, 16.2), (1.2, 17.5), (.4, 18.6), (0, 19)]; RAIL = [(0, 0), (1, .6), (1.6, 2), (2.6, 2.6), (4.2, 3), (4.6, 4), (4.2, 5), (2.4, 5.6), (2, 7), (0, 7.4)]; PICT = [(0, 0), (1.6, .8), (2.2, 2), (1.6, 3), (2.4, 3.6), (0, 4.4)]
CORN = [(0, 0), (1.5, .5), (2, 3), (3.5, 3.6), (3.5, 8), (5, 8.6), (6.5, 10.5), (9.5, 13), (13.5, 15), (15, 17), (15, 19.5), (17, 20), (19, 22), (19.5, 24)]; BEAD = [(0, 0), (.3, 1.2), (1.2, 1.9), (2.2, 1.5), (2.8, .4), (3.6, 0)]
GILT = [(0, 0), (.3, 1.6), (1.4, 2), (2.2, 1.2), (3.6, 2.6), (5.2, 4.2), (6.6, 4.4), (7.4, 3.2), (7.8, 0)]; PLAIN = [(0, 0), (0, 1.2), (1, 1.8), (3.4, 1.6), (4, 0)]

def field(w, h, x, y, z=0, mat='walnut', dens=None):
    """A raised panel in a wall or door: a moulding round it, a sloping margin, and the flat middle."""
    ring(mat, w - 7.2, h - 7.2, BEAD, x, y, z, dens=dens); w -= 7.2; h -= 7.2; m = 5
    with at(x, y, z):
        ring(mat, w - 2 * m, h - 2 * m, [(0, 1.1), (m, 0)], dens=dens); quad(mat, (-w / 2 + m, -h / 2 + m, 1.1), (w - 2 * m, 0, 0), (0, h - 2 * m, 0), dens=dens)

def wall(L, ry, off, holes=(), low=()):
    """One side of the room, seen from inside, its middle at x = 0. holes: (x, width, bottom, top) of windows. low: (x, width) where furniture or a breast hides the panelling."""
    with at(0, FLOOR, 0, ry), at(0, 0, -off):
        xs = sorted({-L / 2, L / 2, *[h[0] + s * h[1] / 2 for h in holes for s in (-1, 1)]})
        for a, b in zip(xs, xs[1:]):
            hole = next((h for h in holes if abs((a + b) / 2 - h[0]) < h[1] / 2), None)
            quad('damask', (a, 130, 0), (b - a, 0, 0), (0, (hole[2] if hole else H) - 130, 0), dens=.3) if not hole or hole[2] > 131 else None
            if hole: quad('damask', (a, hole[3], 0), (b - a, 0, 0), (0, H - hole[3], 0), dens=.3)
            d = parts['damask']                                               # hang the paper true: its pattern goes by where it is on the wall
            top = min(130, hole[2] if hole else 130); n = max(1, round((b - a) / 74)); s = (b - a) / n; quad('walnut', (a, 0, 0), (b - a, 0, 0), (0, top, 0), dens=.3, turn=False)
            for i in range(n):
                x = a + s * (i + .5)
                if any(abs(x - q[0]) < q[1] / 2 - s * .3 for q in low): continue
                field(s - 14, top - 46, x, 24 + (top - 46) / 2, 0, dens=.4)
            run('walnut', SKIRT, (a, 0, 0), (b, 0, 0)); run('mahogany' if 0 else 'walnut', RAIL, (a, 123, 0), (b, 123, 0)) if not hole or hole[2] > 130 else None
        run('walnut', PICT, (-L / 2, H - 62, 0), (L / 2, H - 62, 0)); run('plaster', CORN, (-L / 2, H - 24, 0), (L / 2, H - 24, 0), miter=(-1, -1)); n = int(L / 9)
        for i in range(n): box('plaster', 4.6, 3.6, 2.4, -L / 2 + (i + .5) * L / n, H - 19.6, 4.4, skip='zY', bev=.2, dens=.3)

def paper():
    d = parts['damask']                                                       # 72 cm to a repeat across, 108 up
    for P, N, i in zip(d['P'], d['N'], range(len(d['P']))): across = np.where(np.abs(N[:, 0]) > .5, P[:, 2], P[:, 0]); d['U'][i] = np.c_[across / 56, -(P[:, 1] - FLOOR) / 84]

def books(w, h, z=0, full=1., deep=20):
    """A row of books standing on a shelf, from x = 0 to w, their backs toward +z."""
    x = .3; tall = h - 5
    while x < w - 3:
        if rng.random() > full: x += rng.uniform(4, 14); continue
        run_ = rng.integers(1, 7); t0, h0, c0 = rng.uniform(2.6, 5.2), min(tall, rng.uniform(19, 31)), rng.integers(32)
        for _ in range(run_):
            t = t0 * rng.uniform(.92, 1.08); hh = h0 * rng.uniform(.985, 1.01); c = c0 if run_ > 2 else rng.integers(32)
            if x + t > w: return
            back = z + rng.uniform(-1.4, .3); quad('spines', (x + .1, 0, back), (t - .2, 0, 0), (0, hh, 0), cell=((c % 16 + .03) / 16, c // 16 / 2, .94 / 16, .5), dens=.5); quad('paper', (x + .3, hh - .4, back - .4), (t - .6, 0, 0), (0, 0, -deep), dens=.3)
            quad(cv := ('cover', 'coverg', 'coverb')[c % 3], (x + t - .1, 0, back), (0, 0, -deep), (0, hh, 0), dens=.3); quad(cv, (x + .1, 0, back - deep), (0, 0, deep), (0, hh, 0), dens=.3); x += t

def stack(n, x, y, z, seed=0):
    r = np.random.default_rng(seed)
    for i in range(n): w, d, h = r.uniform(20, 26), r.uniform(14, 18), r.uniform(2.6, 4.4); cv = ('cover', 'coverg', 'coverb')[r.integers(3)]; ry = r.uniform(-.35, .35); [box(cv, w, .35, d, x, y + q, z, ry, bev=.1, dens=1) for q in (0, h - .35)]; box('paper', w - 1, h - .7, d - .8, x + .4, y + .35, z, ry, bev=.02, dens=1, skip='yY'); c = r.integers(32); \
        run_quad(c, w, h, d, x, y, z, ry); y += h
def run_quad(c, w, h, d, x, y, z, ry):
    with at(x, y, z, ry): quad('spines', (-w / 2, 0, d / 2 + .05), (0, h, 0), (-0.001, 0, 0), dens=1) if 0 else None; P = np.array([[[-w / 2, 0, d / 2 + .06], [-w / 2, h, d / 2 + .06]], [[w / 2, 0, d / 2 + .06], [w / 2, h, d / 2 + .06]]]); u0, v0 = (c % 16) / 16, c // 16 / 2; grid('spines', P, [[(u0 + .06, v0 + .5), (u0, v0 + .5)], [(u0 + .06, v0), (u0, v0)]], dens=1)

# ---------------------------------------------------------------- furniture; each stands on the floor at y = 0 and faces +z
LIGHTS = []                                                    # (place, how strong, how wide, which: 0 dusk 1 lamps 2 fire), filled in as lamps are made
def light(p, k, r, which=1): R, t = frame[-1]; LIGHTS.append((*(R @ np.array(p, float) + t), k, r, which))

def shade(r0, r1, h, y, mat='silk'): lathe(mat, [(r1, y), (r1 - .15, y + .1), (r0, y + h)], smooth=0, seg=36, dens=.6); [lathe('darkbrass', [(r - .1, q - .3), (r + .25, q), (r - .1, q + .3)], smooth=0, seg=36) for r, q in ((r1, y), (r0, y + h))]
def floorlamp(k=1.):
    lathe('darkbrass', [(0, 0), (15, 0), (15, 1.5), (13, 2.6), (5, 4), (2.4, 7), (1.6, 12), (2.6, 15), (1.5, 18), (1.2, 60), (2.2, 63), (1.2, 66), (1.1, 138), (2.4, 141), (1.2, 144), (1, 150), (0, 150)], seg=20); ball('bulb', 3, 0, 153, 0, 24); shade(14, 25, 27, 140); light((0, 153, 0), 52 * k, 2.6)
def sconce(k=1.):
    k *= 1.9
    lathe('brass', [(0, 0), (5, .2), (5.4, 1), (3, 2), (0, 2.6)], seg=20) if 0 else None
    with at(0, 0, 0, rx=np.pi / 2): lathe('brass', [(6, 0), (5.6, 1), (3, 1.8), (1.4, 3), (0, 3.4)], seg=22)
    for s in (-1, 1): tube('brass', [(0, 0, 2), (s * 3, -6, 8), (s * 9, -5, 12), (s * 10, 3, 12)], .55, 8); lathe('brass', [(0, 0), (2.6, .6), (2.8, 1.2), (.8, 1.4), (.8, 6)], s * 10, 3, 12, seg=14, smooth=1); ball('bulb', (1.1, 1.9, 1.1), s * 10, 11, 12, 10); [None for _ in [0]]; lathe('silk', [(6.6, 9), (6.5, 9.1), (3.4, 18)], s * 10, 0, 12, smooth=0, seg=22, dens=.8); light((s * 10, 11.5, 12), 5.5 * k, 1.1)
def picture(mat, w, h, gilt='darkbrass', lamp=0, cell=(0, 0, 1, 1), prof=GILT):
    """A framed picture, its middle at the origin, hung on the wall behind it."""
    quad(mat, (-w / 2, -h / 2, 1.2), (w, 0, 0), (0, h, 0), cell=cell, dens=.6); ring(gilt, w, h, prof, dens=.5)
    if lamp: y = h / 2 + 14; tube('brass', [(0, h / 2 + 4, 0), (0, y, 6), (0, y + 1, 17)], .5, 8); T_ = np.linspace(-.4, np.pi + .4, 14); P = np.array([[[x, y + 2.6 * np.sin(t), 18 + 2.6 * np.cos(t)] for t in T_] for x in (-17, 17)]); grid('brass', P, flip=False); grid('brass', P * [1, 1, 1] + 0, flip=True); [light((x, y - .3, 18), 3.3 * lamp, 1.2) for x in (-11, 0, 11)]; quad('bulb', (-15, y - .6, 17), (30, 0, 0), (0, 0, 2), dens=.3)

def table():
    T_ = [(0, 0), (.8, .3), (1.6, 1), (2, 2), (1.6, 3), (.9, 3.4), (.9, 4), (0, 4.6)]; w, d, y = 286, 124, TABLE - 4.6
    with fine(1.5): SOLO['table'] = quad('table', (-w / 2, TABLE, d / 2), (w, 0, 0), (0, 0, -d), s=130)
    for p, q, o, l in (((-w / 2, d / 2), (w / 2, d / 2), (0, 0, 1), 0), ((w / 2, -d / 2), (-w / 2, -d / 2), (0, 0, -1), 0), ((w / 2, d / 2), (w / 2, -d / 2), (1, 0, 0), 0), ((-w / 2, -d / 2), (-w / 2, d / 2), (-1, 0, 0), 0)): run('mahogany', T_, (p[0], y, p[1]), (q[0], y, q[1]), out=o, miter=(1, 1), dens=.8)
    for a, b, c, e in ((262, 1.2, 0, 50), (262, 1.2, 0, -50)): box('mahogany', a, 12, 3, 0, y - 12, e, bev=.3, skip='Y')
    for s in (-1, 1): box('mahogany', 3, 12, 98, s * 129, y - 12, 0, skip='Y')
    quad('mahogany', (-w / 2, y, -d / 2), (w, 0, 0), (0, 0, d), dens=.2); leg = [(0, 0), (3.6, 0), (4.4, 2), (3, 5), (3.6, 7), (5, 9), (3.2, 12), (3.4, 16), (6.4, 26), (7.2, 32), (5.4, 40), (3.4, 48), (3, 52), (4.6, 54), (3.6, 56), (4.4, 58.5)]
    for x in (-126, 126):
        for z in (-47, 47): lathe('mahogany', leg, x, FLOOR, z, seg=26); box('mahogany', 9.5, 14.9, 9.5, x, FLOOR + 58.5, z)
        tube('mahogany', [(x, FLOOR + 14, -47), (x, FLOOR + 14, 47)], 2.2, curve=0)
    tube('mahogany', [(-126, FLOOR + 14, 0), (126, FLOOR + 14, 0)], 2.4, curve=0)

def plinth():
    with fine(2):
        w, d = 116, 19; quad('mahogany', (-w / 2, BASE, d / 2), (w, 0, 0), (0, 0, -d), s=80); P = [(6, 0), (6.2, 1.2), (5.6, 2), (4.4, 2.3), (4.1, 2.9), (4.6, 3.3), (2.2, 3.5), (2.2, 7.1), (3, 7.3), (3.2, 7.8), (2.4, 8.5), (.8, 8.9), (0, 9)]
        for p, q, o in (((-w / 2, d / 2), (w / 2, d / 2), (0, 0, 1)), ((w / 2, -d / 2), (-w / 2, -d / 2), (0, 0, -1)), ((w / 2, d / 2), (w / 2, -d / 2), (1, 0, 0)), ((-w / 2, -d / 2), (-w / 2, d / 2), (-1, 0, 0))): run('mahogany', P, (p[0], TABLE, p[1]), (q[0], TABLE, q[1]), out=o, miter=(1, 1), s=50)
        for s in (0, np.pi):
            with at(0, 0, 0, s): quad('plate', (-13.6, TABLE + 3.6, d / 2 + 2.27), (27.2, 0, 0), (0, 3.4, 0), cell=(0, 0, 1, 1))
        for x in (-31, 31): lathe('brass', [(0, 0), (3.6, 0), (3.6, .6), (2.9, 1), (1.7, 1.5), (1.05, 2.5), (1.15, 3.3), (1.9, 4), (1.2, 4.7), (.95, 5.6), (1.15, 6.7), (1.9, 7.7), (2.8, 8.2), (2.8, 9.05), (0, 9.05)], x, BASE, 0, seg=40, smooth=4)

def clutter():
    y = TABLE
    with fine(1.6):
        with at(112, y, -40): lathe('brass', [(0, 0), (9.5, 0), (9.5, 1), (8.6, 1.8), (4, 2.8), (1.6, 4.6), (1, 8), (1.5, 11), (1, 14), (.9, 30), (1.8, 32), (1, 34), (.9, 42), (1.6, 43.4), (0, 44.5)], seg=30); ball('bulb', 2.4, 0, 34, 4, 28); light((0, 34, 4), 13, 1.8)
        with at(112, y + 40, -36, 0):                                       # the banker's shade: a long hood of green glass, white within
            t = np.linspace(-1.35, 1.35, 15); X = np.linspace(-13, 13, 9); P = np.array([[[x, 7 * np.cos(q) * (1 - .10 * (x / 13) ** 4) - 6, 9 * np.sin(q)] for q in t] for x in X]); grid('greenglass', P, flip=True); grid('opal', P - [0, .35, 0], flip=False); [ball('brass', 1, s * 13, 0, 0, 8) for s in (-1, 1)]; tube('brass', [(0, 2, -4), (0, 1.6, 0)], .8, 8, curve=0)
        with at(100, y + .12, 38, -.2): grid('pic_chart', [[[-32 + i * 4, .9 * max(0, abs(i / 8 - 1) - .8) ** 2 * 120, 22 - j * 22] for j in range(3)] for i in range(17)], [[(i / 16, 1 - j / 2) for j in range(3)] for i in range(17)])
        for s in (.2, -.2): tube('brass', [(96, y + 1.4, 36), (96 + 15 * np.cos(.5 + s), y + .6, 36 + 15 * np.sin(.5 + s))], [.55, .1], 8, curve=0)
        ball('brass', 1, 96, y + 1.4, 36, 10); box('brass', 26, .5, 4, 116, y + .3, 50, -.35, bev=.1); stack(3, -113, y, -38, 2)
        for x, z, a in ((-94, 42, .3), (-88, 45, .12), (-118, 40, -.22)):
            with at(x, y + .1 + .04 * a, z, a): quad('page', (-10.5, .02, 14.8), (21, 0, 0), (0, 0, -29.7), cell=(0, 0, 1, 1))
        with at(-70, y, 47, .2): box('mahogany', 24, 2, 12, bev=.5); [lathe('crystal', [(0, 0), (3, 0), (3, 3.4), (1.6, 4.4), (1.8, 5), (0, 5)], s * 7, 2, -1, seg=16, smooth=1) for s in (-1, 1)]; tube('black', [(-8, 2.6, 4), (8, 2.6, 4)], [.5, .35], 8, curve=0)
        with at(74, y, -46, .7): tube('brass', [(-14, 3, 0), (-2, 3, 0)], 2.6, 18, curve=0); tube('leather', [(-2, 3, 0), (14, 3, 0)], 3.1, 18, curve=0); [lathe('brass', [(0, -.4), (3.3, -.4), (3.3, .4), (0, .4)], 0, 0, 0, smooth=0) if 0 else None]
        with at(-60, y, -48): lathe('china', [(0, .5), (3, .5), (7, 1.6), (7.2, 1.9), (3, 1.2), (0, 1.1)], seg=26); lathe('china', [(0, 1.3), (2.2, 1.3), (3.8, 3.6), (4.2, 7), (4, 7), (3.5, 3.6), (0, 2.2)], seg=26); lathe('black', [(3.7, 5.6), (0, 5.62)], smooth=0); tube('china', [(4, 6, 0), (6.4, 5.6, 0), (6, 3.4, 0), (3.6, 3.2, 0)], .4, 8)
        with at(60, y, 50, -.5): lathe('crystal', [(0, .1), (5.5, .1), (6.4, 2), (5.8, 2.1), (4.8, .9), (0, .8)], seg=26); tube('leather', [(-1, 1.6, 0), (4, 2.4, 0), (9, 3.4, 0)], [1.5, .6, .4], 10)

def armchair(mat='leather'):
    for x in (-30, 30):
        for z in (-28, 30): lathe('mahogany', [(0, 0), (1.8, 0), (2.6, 2), (1.8, 4), (3.2, 10), (0, 10)], x, 0, z, seg=14)
    pad(mat, 76, 24, 72, 0, 22, 1, .25); pad(mat, 52, 17, 60, 0, 40, 6, .35); tufted(mat, 60, 62, 0, 36, -20, cols=4, rows=3, lean=.22, bend=5); pad(mat, 74, 66, 15, 0, 58, -38, .4, rx=-.2)
    for s in (-1, 1): pad(mat, 15, 40, 72, s * 33, 40, 1, .35); P = [(s * 34, 59, 36), (s * 34, 59, 10), (s * 35, 61, -20), (s * 33, 70, -36)]; tube(mat, P, [9, 9, 8.4, 5], 20, curve=5); ball(mat, (9, 9, 2.4), s * 34, 59, 36, 18); ball('darkbrass', .9, s * 34, 59, 38.3, 8)
def sofa(mat='leather', w=214):
    for x in (-w / 2 + 12, w / 2 - 12):
        for z in (-32, 32): lathe('mahogany', [(0, 0), (2.4, 0), (3.6, 3), (2.6, 6), (4, 11), (0, 11)], x, 0, z, seg=14)
    pad(mat, w - 6, 22, 82, 0, 21, 0, .15)
    for i in range(3): pad(mat, (w - 40) / 3 - .6, 17, 66, (i - 1) * (w - 40) / 3, 39, 6, .22)
    tufted(mat, w - 24, 44, 0, 36, -24, cols=13, rows=3, lean=.1, roll=10); tube(mat, [(-w / 2 + 6, 74, -34), (w / 2 - 6, 74, -34)], 11, 22, curve=0); pad(mat, w - 8, 62, 12, 0, 46, -36, .2)
    for s in (-1, 1): pad(mat, 18, 54, 80, s * (w / 2 - 8), 38, 0, .3); tube(mat, [(s * (w / 2 - 6), 70, 40), (s * (w / 2 - 6), 73, -36)], 11, 22, curve=0); ball(mat, (11, 11, 2.6), s * (w / 2 - 6), 70, 40, 20)
def captain(mat='leather'):
    """A boardroom chair: hoop back on turned spindles, a leather seat."""
    pad(mat, 50, 7, 46, 0, 47, 0, .45); pad('mahogany', 53, 5, 49, 0, 43, 0, .4)
    for x in (-19, 19):
        for z in (-17, 18): tube('mahogany', [(x * 1.18, 0, z * 1.2), (x * 1.12, 12, z * 1.14), (x, 42, z)], [1.7, 2.7, 2], 12)
    tube('mahogany', [(-21, 14, 0), (21, 14, 0)], 1.4, curve=0); [tube('mahogany', [(x * 1.12, 14, -19), (x * 1.12, 14, 20)], 1.3, curve=0) for x in (-19, 19)]
    hoop = [(28 * np.cos(t), 72 + 6 * max(0, np.sin(t)) ** 2, -25 * np.sin(t) + 1) for t in np.linspace(-.5, np.pi + .5, 11)]; tube('mahogany', hoop, [2.6, 2.4, 2, 2, 2.2, 2.4, 2.2, 2, 2, 2.4, 2.6], 12)
    for t in np.linspace(-.1, np.pi + .1, 13): tube('mahogany', [(23 * np.cos(t), 47, -20 * np.sin(t) + 1), (25.5 * np.cos(t), 58, -22.5 * np.sin(t) + 1), (28 * np.cos(t), 71 + 6 * max(0, np.sin(t)) ** 2, -25 * np.sin(t) + 1)], [.8, 1.4, .8], 8, curve=3)
    pad(mat, 34, 15, 4, 0, 82, -25, .35, rx=-.1)

def fireplace():
    """The chimney breast with its marble, mantel, fire and overmantel. Faces +z; the breast stands 36 out from the wall."""
    w, d, ow, oh = 236, 52, 100, 84
    for s in (-1, 1):
        a, b = (ow / 2, w / 2) if s > 0 else (-w / 2, -ow / 2); quad('walnut', (a, 0, d), (b - a, 0, 0), (0, H, 0), turn=True, dens=.4); quad('walnut', (s * w / 2, 0, d if s > 0 else 0), (0, 0, -s * d), (0, H, 0), dens=.3, turn=True); run('walnut', SKIRT, (s * 104, 0, d), (s * w / 2, 0, d)) if 0 else None
        field(d - 8, 180, 0, 0, 0) if 0 else None
    quad('walnut', (-ow / 2, oh, d), (ow, 0, 0), (0, H - oh, 0), dens=.4); hw = ow / 2
    run('plaster', CORN, (-w / 2, H - 24, d), (w / 2, H - 24, d), miter=(1, 1)); [run('plaster', CORN, (s * w / 2, H - 24, d if s > 0 else 0), (s * w / 2, H - 24, 0 if s > 0 else d), out=(s, 0, 0), miter=(1, 0) if s > 0 else (0, 1)) for s in (-1, 1)]; run('walnut', PICT, (-w / 2, H - 62, d), (w / 2, H - 62, d), miter=(1, 1))
    q = [(-hw, d), (-hw * .72, 2), (hw * .72, 2), (hw, d)]                # the brick box, open to the room
    for (x0, z0), (x1, z1) in zip(q, q[1:]): quad('brick', (x0, 0, z0), (x1 - x0, 0, z1 - z0), (0, oh + 20, 0), s=52, turn=False, dens=.8, off=np.zeros(2))
    quad('soot', (-hw, oh + 18, 1), (2 * hw, 0, 0), (0, 0, 52), dens=.2); quad('brick', (-hw, .4, d), (2 * hw, 0, 0), (0, 0, -50), s=52, turn=False, dens=.8); box('marble', 172, 5, 42, 0, 0, d + 21, bev=.8, skip='yz', s=90)
    for s in (-1, 1): box('marble', 19, oh + 6, 7, s * (hw + 9.5), 5, d + 3.5, skip='yz', s=70); x = s * (hw + 30); box('mahogany', 22, 106, 11, x, 5, d + 5.5, skip='z'); box('mahogany', 25, 12, 14, x, 5, d + 7, skip='z'); field(15, 74, x, 60, d + 11.1, 'mahogany', .6); lathe('mahogany', [(0, 0), (4.5, .3), (5, 1.3), (3.4, 2.2), (0, 2.6)], x, 0, 0) if 0 else None
    box('marble', ow + 38, 16, 7, 0, 5 + oh - 6, d + 3.5, skip='z', s=90); box('mahogany', 182, 21, 11, 0, 106, d + 5.5, skip='z'); field(96, 15, 0, 116.5, d + 11.1, 'mahogany', .6)
    M = [(0, 0), (2, .6), (3, 2.4), (6, 4), (8, 4.6), (8, 7), (9.4, 7.6), (9.8, 9), (9, 10.2)]; y = 127
    run('mahogany', M, (-91, y, d + 11), (91, y, d + 11), miter=(1, 1), dens=.8); run('mahogany', M, (91, y, d + 11), (91, y, d), out=(1, 0, 0), miter=(1, 0)); run('mahogany', M, (-91, y, d), (-91, y, d + 11), out=(-1, 0, 0), miter=(0, 1)); quad('mahogany', (-100, y + 10.2, d + 20), (200, 0, 0), (0, 0, -20), dens=.9)
    with at(0, 206, d): picture('pic_plan', 150, 58, 'mahogany', lamp=1.15)
    y += 10.2
    with fine(1):
        with at(0, y, d + 9): box('marble', 34, 4, 13, bev=.4); box('marble', 26, 22, 10, 0, 4, 0, bev=.5); run('marble', [(0, 0), (1.6, .8), (2, 2.4), (0, 3)], (-13, 26, 5), (13, 26, 5), miter=(1, 1)); box('marble', 28, 3, 11, 0, 26, 0); quad('clock', (-8, 7, 5.3), (16, 0, 0), (0, 16, 0), cell=(0, 0, 1, 1)); [None]; T_ = np.linspace(0, TAU, 33); tube('brass', [(8.4 * np.cos(t), 15 + 8.4 * np.sin(t), 5.4) for t in T_], .7, 8, curve=1); [ball('brass', 2, s * 11, 31, 0, 12) for s in (-1, 1)]
        for x in (-84, 84):
            with at(x, y, d + 9): lathe('brass', [(0, 0), (5.4, 0), (5.4, 1), (3, 2), (1.1, 4), (1.9, 7), (1, 10), (1, 18), (2, 20), (1.1, 21), (2.8, 23), (0, 23.4)], seg=20); lathe('paper', [(1.1, 23), (1.1, 37), (.8, 37.6), (0, 37.7)], seg=12, smooth=1)
        with at(52, y, d + 9, .3): lathe('china', [(0, 0), (4, 0), (3.6, 1.4), (7.4, 9), (7, 15), (3.4, 20), (4, 23), (3.5, 23), (2.8, 20), (0, 19)], seg=26)
        with at(-50, y, d + 8, -.2): box('mahogany', 17, 13, 10, bev=.4); box('brass', 5, 3, .6, 0, 6, 5.2)
        for s in (-1, 1):                                                    # fire-dogs, fender, irons
            tube('iron', [(s * 24, 5, 44), (s * 24, 9, 38), (s * 24, 9, 10)], 1.5, 8); lathe('brass', [(0, 0), (3, 0), (1.4, 3), (2.4, 8), (1.2, 12), (1.6, 20), (3.2, 23), (2.2, 26), (0, 27.6)], s * 24, 5, 46, seg=16)
        F = [(-66, 5, d + 4), (-66, 5, d + 34), (-58, 5, d + 40), (58, 5, d + 40), (66, 5, d + 34), (66, 5, d + 4)]; [tube('brass', [(a, h, c) for a, _, c in F], .9, 8, curve=3) for h in (7, 21)]; [lathe('brass', [(.4, 0), (.9, 3), (.4, 7), (.9, 11), (.4, 14)], x, 7, d + 40, seg=8, smooth=1) for x in np.linspace(-56, 56, 21)]
    frame.append((frame[-1][0], frame[-1][1] + frame[-1][0] @ np.array([0, 0, 20.]))); r = np.random.default_rng(5)
    for a, b, k in (((-26, 11, 6), (24, 12, 2), 5), ((-22, 12, -6), (27, 11, -4), 5.4), ((-18, 19, 4), (21, 21, -5), 4.4), ((-9, 26, -3), (16, 29, 3), 3.4)): tube('log', [a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 1, (a[2] + b[2]) / 2 + 1), b], [k, k * 1.05, k * .92], 12, curve=4, dens=.8); [tube('ember', [np.array(a) * (1 - t) + np.array(b) * t + [0, -k * .7, k * .5], np.array(a) * (1 - t - .16) + np.array(b) * (t + .16) + [0, -k * .8, k * .45]], k * .5, 8, curve=0, dens=.8) for t in (.15, .5)]
    for i in range(60): p = r.normal(0, 1, 2) * (16, 6); ball('ember' if r.random() < .6 else 'soot', r.uniform(1.4, 3.4), p[0], 2.4, p[1], 6, dens=.4)
    for x, y0, k in ((-12, 24, 62), (3, 30, 90), (15, 22, 62), (0, 7, 34)): light((x, y0, 6), k, 8, 2)
    frame.pop()

def bookcase(w=262, h=246, d=38, seed=0):
    """Cupboards below, shelves above, a cornice on top."""
    r = np.random.default_rng(seed); n = 3; s = w / n; box('mahogany', w, 7, d + 3, 0, 0, d / 2 + 1.5, skip='yz'); quad('mahogany', (-w / 2, 7, d + 1), (w, 0, 0), (0, 72, 0), turn=False, dens=.4); box('mahogany', w + 4, 4, d + 7, 0, 79, d / 2 + 3, skip='z', bev=.9)
    for s_ in (-1, 1): quad('mahogany', (s_ * w / 2, 0, d if s_ > 0 else 0), (0, 0, -s_ * d), (0, h, 0), dens=.4, turn=True)
    for i in range(n):
        x = -w / 2 + s * (i + .5); field(s / 2 - 5, 62, x - s / 4 + .5, 43, d + 1, 'mahogany'); field(s / 2 - 5, 62, x + s / 4 - .5, 43, d + 1, 'mahogany'); [ball('brass', 1.3, x + q, 48, d + 3.4, 10) for q in (-3.4, 3.4)]
    quad('mahogany', (-w / 2, 83, 1), (w, 0, 0), (0, h - 83, 0), dens=.3)
    for i in range(n + 1): box('mahogany', 5, h - 87, d - 2, -w / 2 + s * i + (2.5 if i == 0 else -2.5 if i == n else 0), 83, d / 2 - 1, skip='yYz'); run('mahogany', [(0, -2.5), (1.4, -2), (2, 0), (1.4, 2), (0, 2.5)], (-w / 2 + s * i + (2.5 if i == 0 else -2.5 if i == n else 0), 83, d - 2), (-w / 2 + s * i + (2.5 if i == 0 else -2.5 if i == n else 0), h - 4, d - 2), up=(-1, 0, 0), soft=True)
    lv = [83, 117, 150, 181, 212]
    for i in range(n):
        x0 = -w / 2 + s * i + 5
        for j, y in enumerate(lv):
            if j: box('mahogany', s - 5, 2.2, d - 6, x0 - 2.5 + s / 2, y - 2.2, d / 2 - 2, skip='xXz', bev=.5)
            top = (lv + [h - 4])[j + 1] - y - 2.4; o = r.random()
            with at(x0, y, 0):
                if o < .12 and j: books((s - 10) * .52, top, 29, .97); [stack(4, s * .72, 0, 18, seed + i * 7 + j)]
                elif o < .2 and j < 4: books((s - 10) * .5, top, 29, .97); lathe('brass', [(0, 0), (6, 0), (6, 1), (2, 3), (1.4, 8), (0, 8)], s * .7, 0, 18, seg=18); ball('globe', 8.6, s * .7, 17, 18, 22, whole=True, dens=.8)
                else: books(s - 10, top, 29, .985)
    run('mahogany', [(0, 0), (1, .6), (1.4, 3), (3, 4), (6, 7), (7.5, 9), (7.5, 11), (0, 11)], (-w / 2, h - 5, d), (w / 2, h - 5, d), miter=(1, 1)); [run('mahogany', [(0, 0), (1, .6), (1.4, 3), (3, 4), (6, 7), (7.5, 9), (7.5, 11), (0, 11)], (s_ * w / 2, h - 5, d if s_ > 0 else 0), (s_ * w / 2, h - 5, 0 if s_ > 0 else d), out=(s_, 0, 0), miter=(1, 0) if s_ > 0 else (0, 1)) for s_ in (-1, 1)]

def window(w=124, y0=58, y1=288):
    """Sashes, a deep reveal, a seat below, and velvet drawn half across under a pelmet."""
    h = y1 - y0; dp = 26; quad('view', (-w / 2 - 4, y0 - 4, -dp), (w + 8, 0, 0), (0, h + 8, 0), cell=(0, 0, 1, 1), dens=.15)
    for s in (-1, 1): quad('white', (s * w / 2, y0, -dp if s < 0 else 0), (0, 0, dp * (1 if s < 0 else -1)), (0, h, 0)); quad('white', (-w / 2, y0 if s < 0 else y1, 0 if s < 0 else -dp), (w, 0, 0), (0, 0, -dp if s < 0 else dp))
    ring('white', w, h, [(0, 0), (.4, 1.6), (2, 2.2), (3.4, 1.4), (8, 2.6), (10, 4), (11.4, 3.4), (12, 0)], 0, (y0 + y1) / 2, 0); mid = (y0 + y1) / 2
    for y, a, z in ((y0, 7, -14), (mid - 2.5, 5, -14), (mid - 1.5, 4, -19), (y1 - 6, 6, -19)): box('white', w, a, 4.4, 0, y, z, skip='xX', bev=.5)
    for z, a, b in ((-14, y0 + 7, mid - 2.5), (-19, mid + 2.5, y1 - 6)):
        for x in (-w / 2 + 2.4, w / 2 - 2.4): box('white', 4.8, b - a, 4.4, x, a, z, skip='yY')
        for x in (-w / 6, w / 6): box('white', 1.8, b - a, 3, x, a, z, skip='yY', bev=.6)
        box('white', w - 9, 1.8, 3, 0, (a + b) / 2, z, skip='xX', bev=.6)
    box('mahogany', w + 34, 4, 34, 0, 46, 17, skip='z', bev=1); box('mahogany', w + 26, 46, 28, 0, 0, 14, skip='yYz'); [field(w / 3 + 2, 38, (i - 1) * (w / 3 + 6), 23, 28.1, 'mahogany') for i in range(3)]; pad('velvet', w + 24, 9, 30, 0, 53, 17, .2); [pad('velvet', 34, 30, 12, s * 42, 70, 12, .55, rx=-.3, rz=s * .1) for s in (-1, 1)]
    for s in (-1, 1):
        a, b = 58, 30; u = np.linspace(-1, 1, a); v = np.linspace(0, 1, b); U, V = np.meshgrid(u, v, indexing='ij'); tie = np.exp(-(((V - .40) / .17) ** 2)); fall = np.clip((.40 - V) / .4, 0, 1); wd = 27 * (1 - .60 * tie) * (1 - .12 * fall); amp = 6.2 * (1 - .4 * tie); ph = U * 13 + 1.1 * np.sin(V * 4 + s) + .8 * np.sin(U * 5)
        X = s * (w / 2 + 22) + U * wd + s * tie * 13; Z = 24 + amp * np.sin(ph) + 1.6 * np.sin(ph * 2.3 + V * 3) + tie * 2; Y = 1 + V * 291; grid('velvet', np.stack([X, Y, Z], -1), np.stack([U * .8, V * 4], -1), flip=False, dens=.5); y = 1 + .40 * 291; tube('darkbrass', [(s * (w / 2 + 22) + s * 13 + 12.5 * np.cos(t), y + 1.6 * np.cos(t) * s, 26 + 8.5 * np.sin(t)) for t in np.linspace(0, TAU, 17)], 1.1, 8, curve=2)
    P = w / 2 + 54; u = np.linspace(-1, 1, 120); v = np.linspace(0, 1, 12); U, V = np.meshgrid(u, v, indexing='ij'); scal = 27 + 9 * np.abs(np.cos(U * np.pi * 2.5)); Y = 299 - V * scal; Z = 37 + 1.7 * np.sin(U * 58) * (.35 + .65 * V); grid('velvet', np.stack([U * P, Y, Z], -1), np.stack([U * 3, V * .6], -1), flip=True, dens=.5); grid('darkbrass', np.stack([U * P, 299 - scal - 1.6 + V * 3.0, Z + .4], -1), flip=False, dens=.4); box('mahogany', 2 * P + 6, 5, 42, 0, 298, 20, skip='z', bev=1); [quad('velvet', (s * P, 262, 0), (0, 0, 37), (0, 37, 0), dens=.4) for s in (-1, 1)]

def longcase():
    """A longcase clock."""
    box('mahogany', 48, 42, 27, 0, 0, 13.5, skip='z'); field(36, 28, 0, 22, 27, 'mahogany'); run('mahogany', RAIL[::-1] if 0 else [(0, 0), (3, .5), (3, 2), (0, 5)], (-20, 42, 24), (20, 42, 24), miter=(1, 1)); box('mahogany', 38, 100, 22, 0, 42, 11, skip='yYz'); field(26, 84, 0, 92, 22, 'mahogany'); box('mahogany', 48, 52, 27, 0, 142, 13.5, skip='z'); quad('clock', (-17, 151, 27.4), (34, 0, 0), (0, 34, 0), cell=(0, 0, 1, 1), dens=1); ring('brass', 34, 34, [(0, 0), (.4, 1), (1.6, 1), (2, 0)], 0, 168, 27); run('mahogany', CORN[:9], (-24, 194, 27), (24, 194, 27), miter=(1, 1)); [run('mahogany', CORN[:9], (s * 24, 194, 27 if s > 0 else 0), (s * 24, 194, 0 if s > 0 else 27), out=(s, 0, 0), miter=(1, 0) if s > 0 else (0, 1)) for s in (-1, 1)]
    box('mahogany', 60, 3, 34, 0, 209, 16, skip='z'); [ball('brass', 3, x, 216, 22, 12) for x in (-24, 0, 24)]; [lathe('mahogany', [(0, 0), (2, 0), (1.5, 3), (1.5, 46), (2, 49), (0, 49)], x, 143.5, 27, seg=14, smooth=1) for x in (-22, 22)]
def globe():
    for a in range(3): t = a * TAU / 3 + .5; tube('mahogany', [(30 * np.cos(t), 0, 30 * np.sin(t)), (24 * np.cos(t), 8, 24 * np.sin(t)), (6 * np.cos(t), 20, 6 * np.sin(t))], [2.6, 2.4, 2.2], 10)
    lathe('mahogany', [(0, 14), (5, 16), (3, 22), (6, 30), (3, 38), (2.6, 42), (4, 46), (0, 48)], seg=20); ball('globe', 30, 0, 84, 0, 44, whole=True, dens=1); lathe('mahogany', [(31.5, 82), (40, 82), (41, 84), (40, 86), (31.5, 86), (31.5, 82)], seg=44, smooth=0); tube('brass', [(32 * np.cos(t), 84 + 32 * np.sin(t), 0) for t in np.linspace(0, TAU, 33)], 1, 8, curve=1)
    for a in range(4): t = a * TAU / 4 + .8; tube('mahogany', [(4 * np.cos(t), 44, 4 * np.sin(t)), (26 * np.cos(t), 52, 26 * np.sin(t)), (37 * np.cos(t), 82, 37 * np.sin(t))], [2, 1.8, 1.8], 10)
def palm():
    lathe('brass', [(0, 0), (15, 0), (17, 3), (20, 18), (21, 30), (19, 33), (21, 36), (19.4, 36), (17, 31), (0, 31)], seg=30); lathe('soil', [(18, 32), (0, 33)], smooth=0); r = np.random.default_rng(6)
    for i in range(15):
        a = i * 2.4 + r.uniform(-.2, .2); L = r.uniform(80, 130); lean = r.uniform(.35, 1.0); t = np.linspace(0, 1, 9); R = L * (np.sin(lean) * t + .35 * t * t * lean); Y = 32 + L * (np.cos(lean * .7) * t * 1.15 - .55 * lean * t ** 3); tube('leaf', np.c_[R * np.cos(a), Y, R * np.sin(a)], np.linspace(1, .25, 9), 5, curve=1, dens=.3); side = np.array([-np.sin(a), 0, np.cos(a)]); out = np.array([np.cos(a), 0, np.sin(a)])
        for q in np.linspace(.25, .98, 17):
            p = np.array([np.interp(q, t, R) * np.cos(a), np.interp(q, t, Y), np.interp(q, t, R) * np.sin(a)]); l = 30 * np.sin(np.pi * (q * .85 + .12)) + 6
            for s in (-1, 1): e = side * s * .85 + out * .6; m = p + e * l * .5 + [0, 1.5, 0]; z = p + e * l + [0, -l * .28, 0]; n = np.cross(e, [0, 1, 0]); n = n / np.linalg.norm(n) * 1.5; grid('leaf', [[p - n * .4, p + n * .4], [m - n, m + n], [z - n * .1, z + n * .1]], dens=.12)
def sideboard():
    w, h, d = 210, 92, 52; box('mahogany', w, 8, d - 4, 0, 0, d / 2, skip='yz'); box('mahogany', w, h - 12, d, 0, 8, d / 2, skip='Yz'); box('marble', w + 8, 3.4, d + 6, 0, h - 4, d / 2 + 2, skip='z', bev=1, s=100, dens=.8)
    for i in range(4): x = -w / 2 + w / 8 * (2 * i + 1); field(w / 4 - 6, 52, x, 38, d, 'mahogany'); field(w / 4 - 6, 15, x, 76, d, 'mahogany'); ball('brass', 1.5, x, 76, d + 2.6, 10); ball('brass', 1.4, x + (18 if i % 2 == 0 else -18), 40, d + 2.4, 10)
    y = h - .6
    with fine(1.2):
        with at(38, y, 30): lathe('brass', [(0, 0), (22, 0), (23, 1.4), (22, 1.4), (21, .6), (0, .6)], seg=36, smooth=0)
        for x, z, k in ((30, 26, 1), (46, 25, .92)):
            with at(x, y + .8, z): lathe('whisky', [(0, 0), (6 * k, 0), (6.4 * k, 1), (6.2 * k, 9 * k), (0, 9 * k)], seg=24); lathe('crystal', [(5.8 * k, 9 * k), (4.6 * k, 13), (2, 16), (1.8, 20), (3, 21), (0, 21)], seg=24); ball('crystal', 2.6, 0, 23.5, 0, 10)
        for x, z in ((33, 40), (42, 41), (51, 37)): lathe('crystal', [(0, 0), (3, 0), (3.4, 8.4), (3.1, 8.4), (2.8, 1.4), (0, 1.4)], x, y + .8, z, seg=18, smooth=0)
        with at(-46, y, 28, .25): box('mahogany', 34, 3, 30); t = np.linspace(-1.05, 1.05, 15); tube('brass', [(17 * np.sin(q), 24 - 17 * np.cos(q) + 0, 2) for q in t], .8, 8, curve=1); [tube('brass', [(0, 26, 2), (17 * np.sin(q), 24 - 17 * np.cos(q), 2)], .6, 8, curve=0) for q in (-1.05, -.35, .4, 1.05)]; tube('brass', [(-6, 23, 5), (7, 25, 5)], 1.5, 12, curve=0); ball('brass', 2, 0, 26, 2, 10)       # a sextant
        stack(3, -84, y, 26, 8); [lathe('brass', [(0, 0), (6, 0), (5, 2), (1.2, 4), (2, 9), (1, 12), (1, 22), (3, 24), (0, 24.4)], x, y, 24, seg=18) for x in (88,)]; lathe('paper', [(1.2, 24), (1.2, 36), (0, 36.6)], 88, y, 24, seg=12, smooth=1)
def door(w=150, h=226):
    ring('mahogany', w, h, [(0, 0), (.4, 2), (2, 2.8), (4, 2), (9, 3), (12, 5), (14, 4.4), (15, 0)], 0, h / 2, 0); run('mahogany', CORN[:9], (-w / 2 - 16, h + 14, 0), (w / 2 + 16, h + 14, 0), miter=(1, 1))
    for s in (-1, 1): quad('mahogany', (0 if s > 0 else -w / 2, 0, 1), (w / 2, 0, 0), (0, h, 0), turn=True); [field(w / 2 - 15, a, s * w / 4, y, 1, 'mahogany') for y, a in ((36, 52), (100, 56), (174, 72))]; ball('brass', 3, s * 7, 100, 7, 14); box('brass', 5, 22, .8, s * 7, 90, 1.4, skip='z')
def sidetable(r=26, h=58):
    lathe('mahogany', [(0, h - 2.4), (r - 1, h - 2.4), (r, h - 1.6), (r, h - .6), (r - 1, h), (0, h)], seg=36, smooth=0, dens=.9); lathe('mahogany', [(4, 12), (5, 15), (3, 19), (5.4, 28), (3, 38), (2.4, 48), (4.6, 55)], seg=20)
    for a in range(3): t = a * TAU / 3; tube('mahogany', [(26 * np.cos(t), 1.5, 26 * np.sin(t)), (16 * np.cos(t), 7, 16 * np.sin(t)), (3 * np.cos(t), 18, 3 * np.sin(t))], [1.6, 2, 2.4], 10)

PEND = [(-62, 112, 0), (62, 112, 0)]
def pendant():
    """Two green shades on a brass bar over the table. The viewer lifts it away when the eye goes up there."""
    top = FLOOR + H; tube('hang_brass', [(-62, 134, 0), (62, 134, 0)], 1, 10, curve=0); [ball('hang_brass', 2.4, s * 66, 134, 0, 14) for s in (-1, 1)]
    for s in (-1, 1): tube('hang_brass', [(s * 34, 134, 0), (s * 34, top, 0)], .6, 8, curve=0); lathe('hang_brass', [(6, top - 1), (5, top - 3), (0, top - 4)], s * 34, 0, 0, seg=20)
    for x, y, z in PEND:
        with at(x, y, z): lathe('hang_green', [(21, -4), (20.6, -3), (15, 4), (7, 10), (4, 12)], seg=40, dens=.5); c = parts['hang_opal']; lathe('hang_opal', [(3.6, 11.4), (6.6, 9.6), (14.6, 3.6), (20.6, -3.8)], seg=40, dens=.5); lathe('hang_brass', [(4.4, 11), (4.6, 13), (3, 15), (1.6, 17), (1.6, 22), (0, 22)], seg=22); lathe('hang_brass', [(20.8, -4.4), (21.4, -4), (20.8, -3.4)], seg=40, smooth=0); ball('hang_bulb', 3, 0, 1, 0, 28); light((0, 1, 0), 58, 2.2)

def build():
    hx, hz = W / 2, D / 2
    quad('parquet', (-hx, FLOOR, hz), (W, 0, 0), (0, 0, -D), dens=.5); P = parts['parquet']['P'][0]; q = np.pi / 4; parts['parquet']['U'][0] = np.c_[P[:, 0] * np.cos(q) - P[:, 2] * np.sin(q), P[:, 0] * np.sin(q) + P[:, 2] * np.cos(q)] / 150
    quad('plaster', (-hx, FLOOR + H, -hz), (W, 0, 0), (0, 0, D), s=200, dens=.12); quad('rug', (-272, FLOOR + 1.2, 172), (544, 0, 0), (0, 0, -344), cell=(0, 0, 1, 1), dens=.6)
    wall(W, 0, hz, holes=[(x, 124, 58, 288) for x in (-150, 150)]); wall(D, np.pi / 2, hx, low=[(0, 236), (264, 270), (-264, 270)]); wall(W, np.pi, hz, low=[(-300, 170)]); wall(D, -np.pi / 2, hx); paper()
    with at(-hx, FLOOR, 0, np.pi / 2):
        fireplace()
        for i, x in enumerate((-256, 256)):
            with at(x, 0, 0): bookcase(seed=20 + i)
        for x in (-96, 96):
            with at(x, 204, 52.4): sconce(.9)
    with at(0, FLOOR, -hz):
        for x in (-150, 150):
            with at(x, 0, 0): window()
        with at(0, 208, 1): picture('pic_chart', 96, 70, 'darkbrass', lamp=.9)
        with at(0, 0, 4): box('mahogany', 100, 4, 34, 0, 76, 17, skip='z', bev=.9); box('mahogany', 92, 12, 28, 0, 64, 15, skip='Yz'); [tube('mahogany', [(x, 0, z), (x * .98, 30, z), (x, 66, z)], [1.8, 2.6, 3.2], 12) for x in (-42, 42) for z in (5, 26)]; stack(4, -26, 80, 16, 31)
        with at(20, 80, 19): lathe('china', [(0, 0), (5, 0), (4.6, 1.6), (10, 11), (9.6, 20), (4.6, 27), (4.8, 33), (6.4, 36), (5.8, 36), (3.8, 32), (0, 30)], seg=32)
        with at(316, 0, 2): longcase()
        with at(-318, 0, 74): globe()
        with at(405, 0, 60): palm()
    with at(hx, FLOOR, 0, -np.pi / 2):
        with at(0, 0, 3): sideboard()
        with at(0, 212, 1): picture('pic_ship', 88, 88, 'darkbrass', lamp=1., cell=(0, 0, 1, 1))
        for x in (-128, 128):
            with at(x, 198, .5): sconce(1.)
        with at(-248, 0, 40, .35): captain('greenhide')
        with at(262, 0, 1): door()
        with at(-250, 206, 1): picture('pic_plan', 118, 46, 'mahogany', prof=PLAIN)
    with at(0, FLOOR, hz, np.pi):
        with at(0, 0, 46): sofa()
        with at(0, 210, 1): picture('pic_plan', 190, 74, 'darkbrass', lamp=1.1)
        for x in (-140, 140):
            with at(x, 0, 40): sidetable()
        for x in (-150, 150):
            with at(x, 200, .5): sconce(1.)
        with at(-300, 0, 1): door()
        with at(310, 0, 1): pass
    for x, z, r in ((-262, 208, 2.35), (262, 222, -2.4)):
        with at(x, FLOOR, z, r): armchair('leather')
    for x, z in ((172, 300), (-196, 292)):
        with at(x, FLOOR, z): floorlamp(1.)
    for x, z, r in ((196, 34, -1.25), (204, -52, -1.9), (-196, -46, 1.9), (-190, 40, 1.2)):
        with at(x, FLOOR, z, r): captain('greenhide')
    with at(360, FLOOR, 330, -2.4): palm()
    table(); plinth(); clutter(); pendant()

def pack():
    """Finds every patch its own place on the light map."""
    o = sorted(range(len(patches)), key=lambda i: (-patches[i]['h'], -patches[i]['w'])); x = y = row = 0; pad_ = 2
    for i in o:
        p = patches[i]; w, h = p['w'], p['h']
        if x + w + pad_ > MAP: x = 0; y += row; row = 0
        p['x'], p['y'] = x + 1, y + 1; x += w + pad_; row = max(row, h + pad_)
    return y + row

def write(high):
    """One mesh for each material: places, facings, picture coordinates and light-map coordinates."""
    js = dict(asset=dict(version='2.0', generator='room.py'), extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization'], scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[{}]); blob = bytearray(); XY = np.array([[p['x'], p['y'], p['w'], p['h']] for p in patches], float)
    def view(a, kind, target, n=False, mm=False):
        while len(blob) % 4: blob.append(0)
        t = {'f': 5126, 'H': 5123, 'h': 5122, 'I': 5125, 'b': 5120}[a.dtype.char if a.dtype.char != 'L' else 'I']; js['bufferViews'].append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, target=target, **({'byteStride': a.shape[1] * a.itemsize} if a.ndim > 1 else {}))); c = dict(bufferView=len(js['bufferViews']) - 1, componentType=t, count=len(a), type=kind); blob.extend(a.tobytes())
        if n: c['normalized'] = True
        if mm: c['min'] = a[:, :3].min(0).tolist(); c['max'] = a[:, :3].max(0).tolist()
        js['accessors'].append(c); return len(js['accessors']) - 1
    tris = 0
    for k, q in parts.items():
        if not q['n']: continue
        P, N, U, L, K, I = (np.concatenate(q[a]) for a in 'PNULKI'); b = XY[K]; uv = np.c_[(b[:, 0] + .5 + L[:, 0] * (b[:, 2] - 1)) / MAP, (b[:, 1] + .5 + L[:, 1] * (b[:, 3] - 1)) / high]; n = np.zeros((len(N), 4), 'i1'); n[:, :3] = np.round(N * 127); tris += len(I)
        p = np.zeros((len(P), 4), 'i2'); assert np.abs(P).max() < 511, k; p[:, :3] = np.round(P * 64); lo, hi = np.full((len(patches), 2), 1e9), np.full((len(patches), 2), -1e9); np.minimum.at(lo, K, U); np.maximum.at(hi, K, U); cellular = k in ('spines', 'view', 'plate', 'clock', 'page', 'rug', 'globe') or k.startswith('pic_'); U = U if cellular else U - np.floor((lo + hi) / 2)[K]; assert np.abs(U).max() < 15.9, (k, np.abs(U).max())
        a = dict(POSITION=view(p, 'VEC3', 34962, mm=True), NORMAL=view(n, 'VEC3', 34962, n=True), TEXCOORD_0=view(np.int16(np.round(U * 2048)), 'VEC2', 34962), TEXCOORD_1=view(np.uint16(np.round(uv * 65535)), 'VEC2', 34962, n=True)); js['materials'].append(dict(name=k)); js['meshes'].append(dict(primitives=[dict(attributes=a, indices=view(I.astype('u4' if len(P) > 65535 else 'u2').ravel(), 'SCALAR', 34963), material=len(js['materials']) - 1)])); js['nodes'].append(dict(mesh=len(js['meshes']) - 1, name=k, scale=[1 / 64] * 3)); js['scenes'][0]['nodes'].append(len(js['nodes']) - 1)
    while len(blob) % 4: blob.append(0)
    js['buffers'][0]['byteLength'] = len(blob); j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); open(f'{HERE}/room/room.glb', 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(blob)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob))
    lit = {'': [[round(float(q), 2) for q in l[:4]] + [int(l[5])] for l in LIGHTS if l[3] >= 20 and l[5] == 1] + [[*[round(float(q), 2) for q in np.mean([l[:3] for l in LIGHTS if l[5] == 2], 0)], sum(l[3] for l in LIGHTS if l[5] == 2), 2]]}
    json.dump({**lit, **{k: dict(map=v[0], color=v[1], rough=v[2], metal=v[3], bump=v[4], two=v[6], **v[5]) for k, v in STUFF.items() if parts[k]['n']}}, open(f'{HERE}/room/room.json', 'w'), separators=(',', ':')); print(len(patches), 'patches', tris, 'triangles', os.path.getsize(f'{HERE}/room/room.glb') // 1000, 'KB, map', MAP, 'x', high, flush=True)

if __name__ == '__main__':
    build(); high = (pack() + 3) // 4 * 4; write(high)
    if '--shape' not in sys.argv: import room_light; room_light.bake(patches, parts, STUFF, LIGHTS, (MAP, high), int(next((a for a in sys.argv[1:] if a.isdigit()), 256)))
