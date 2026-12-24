"""Works out how light bounces about inside the ship and stores it in light.webp, which light.js reads.
Run after make.py:  python bake.py [RAYS]      needs numpy, pillow and embreex
A grid of points 30 cm apart fills the ship. From each, rays go out in every direction; what they meet is lit by the lamps it can really see and by
the light found there on the round before, so after a few rounds the light has been handed on from wall to wall. Two kinds are kept apart: the lamps', in colour,
and the sky's, as a share of open daylight, since the weather sets how bright that is. Each point keeps how much arrives and which way it mostly comes from."""
import io, json, multiprocessing as mp, os, struct, sys, time
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); RAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 128; ROUNDS = 5
CELL = .3; LO = np.array([-67.2, .3, -8.7]); DIM = np.array([448, 74, 59])                  # x along her, y up, z to starboard
LAMP = np.array([1, .624, .279]); UPPER, LOWER, REACH = 1.7, 6., 10.                        # as viewer.js hangs them
SEA = .35                                                                                  # how bright the water is against the sky
HANG = [[41.5, 4.9, 1.8], [47, 4.9, -1.8], [9.5, 4.9, 2.6], [16.5, 4.9, -2.6]]               # cargo lamps let down on their cables into the deep holds, which had none; light.js hangs them
CLEAR = ('glass', 'lampglass')

def load():
    raw = open(f'{HERE}/gabrielle.glb', 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; d = json.loads(raw[20:20 + n]); b = raw[28 + n:]
    def acc(i):
        a = d['accessors'][i]; v = d['bufferViews'][a['bufferView']]; t = {5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']]; w = {'VEC3': 3, 'SCALAR': 1}[a['type']]
        return np.frombuffer(b, t, a['count'] * w, v['byteOffset']).reshape(-1, w)
    mean = []
    for im in d['images']: v = d['bufferViews'][im['bufferView']]; p = np.asarray(Image.open(io.BytesIO(b[v['byteOffset']:v['byteOffset'] + v['byteLength']])).convert('RGB').resize((64, 64), Image.BOX)) / 255; mean.append((p ** 2.2).mean((0, 1)))
    P, C = [], []
    for nd in d['nodes']:
        q = d['meshes'][nd['mesh']]['primitives'][0]; m = d['materials'][q['material']]
        if m['name'] in CLEAR or 'lamp' in nd['name'].lower(): continue                       # light passes the glass, and a lamp's own cage does not dim it
        k = m['pbrMetallicRoughness']; c = np.array(k['baseColorFactor'][:3]); c = c * mean[d['textures'][k['baseColorTexture']['index']]['source']] if 'baseColorTexture' in k else c
        t = acc(q['attributes']['POSITION'])[acc(q['indices']).ravel().astype(int)].reshape(-1, 3, 3); P.append(t); C.append(np.tile(np.clip(c, .02, .85), (len(t), 1)))
    return np.concatenate(P).astype('f4'), np.concatenate(C).astype('f4')

def fib(n):
    i = np.arange(n) + .5; y = 1 - 2 * i / n; r = np.sqrt(1 - y * y); a = i * 2.399963; return np.c_[r * np.cos(a), y, r * np.sin(a)]

def spin(rng, n):
    q = rng.normal(size=(n, 4)); q /= np.linalg.norm(q, axis=1)[:, None]; w, x, y, z = q.T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)

def shine(p, n, rng):
    """What the lamps give a spot straight: one of them picked by weight, and looked for."""
    tot = np.zeros(len(p), 'f4'); pick = np.full(len(p), -1); lo, hi = p.min(0) - REACH, p.max(0) + REACH
    for j, l in enumerate(G['L']):
        if (l[:3] < lo).any() or (l[:3] > hi).any(): continue
        i = np.where((np.abs(p - l[:3]) < REACH).all(1))[0]; v = l[:3] - p[i]; r2 = np.maximum((v * v).sum(1), .01); r = np.sqrt(r2); c = (v * n[i]).sum(1) / r
        e = np.where((c > 0) & (r < REACH), l[3] * np.maximum(c, 0) * r ** -1.5 * np.clip(1 - (r / REACH) ** 4, 0, 1) ** 2, 0); tot[i] += e
        hit = rng.random(len(i)) * tot[i] < e; pick[i[hit]] = j
    i = np.where(pick >= 0)[0]
    if len(i):
        o = (p[i] + n[i] * .015).astype('f4'); v = (G['L'][pick[i], :3] - o).astype('f4'); far = np.linalg.norm(v, axis=1); v /= far[:, None]
        t = G['scene'].run(o, v, dists=(far - .12).astype('f4'), query='OCCLUDED'); tot[i[t >= 0]] = 0; tot[i[t == -2]] = 0
    return tot

def straight(p):
    """Every lamp's own light at open points: how much, and from where. Seen at a distance this stands in for the lamps themselves."""
    s, m = np.zeros(len(p), 'f4'), np.zeros((len(p), 3), 'f4'); lo, hi = p.min(0) - REACH, p.max(0) + REACH
    for l in G['L']:
        if (l[:3] < lo).any() or (l[:3] > hi).any(): continue
        v = l[:3] - p; r = np.linalg.norm(v, axis=1); i = np.where(r < REACH)[0]
        if not len(i): continue
        d = v[i] / np.maximum(r[i], .01)[:, None]; e = l[3] * np.maximum(r[i], .3) ** -1.5 * (1 - (r[i] / REACH) ** 4) ** 2; t = G['scene'].run(p[i].astype('f4'), d.astype('f4'), dists=np.maximum(r[i] - .12, .01).astype('f4'), query='OCCLUDED'); e[(t == 0) | (t == -2)] = 0; s[i] += e; m[i] += d * e[:, None]
    return np.c_[s, m / np.maximum(s, 1e-6)[:, None]]

G = {}
def points(k):
    a, b = G['cuts'][k], G['cuts'][k + 1]; g = np.stack(np.meshgrid(np.arange(a, b), np.arange(DIM[1]), np.arange(DIM[2]), indexing='ij'), -1).reshape(-1, 3); return g, (LO + g * CELL)

def trace(k):
    rng = np.random.default_rng(k); g, p = points(k); R = spin(rng, len(p)); F = fib(RAYS); prim, dist, lit = [], [], []
    for s in range(0, len(p), 2000):
        d = np.einsum('nij,rj->nri', R[s:s + 2000], F).reshape(-1, 3).astype('f4'); o = np.repeat(p[s:s + 2000], RAYS, 0).astype('f4'); q = G['scene'].run(o, d, output=True); i = q['primID'].astype('i4'); t = np.where(i >= 0, q['tfar'], 1e3).astype('f4')
        e = np.zeros(len(i), 'f4'); h = np.where(i >= 0)[0]; n = G['N'][i[h]]; n = n * -np.sign((n * d[h]).sum(1))[:, None]; e[h] = np.minimum(shine(o[h] + d[h] * t[h, None], n, rng), 5); prim.append(i); dist.append(t); lit.append(e)
    np.savez(f"{G['tmp']}/{k}.npz", prim=np.concatenate(prim), dist=np.concatenate(dist), lit=np.concatenate(lit), R=R.astype('f4')); d = np.concatenate(dist).reshape(-1, RAYS); return k, np.median(d, 1) > .16, straight(p)

def gather(k):
    """One round: every point sums what its rays find."""
    z = np.load(f"{G['tmp']}/{k}.npz"); V = np.load(f"{G['tmp']}/vol.npy", mmap_mode='r'); g, p = points(k); F = fib(RAYS); out = np.zeros((len(p), 10), 'f4'); R, prim, dist, lit = z['R'], z['prim'], z['dist'], z['lit']
    for s in range(0, len(p), 2000):
        d = np.einsum('nij,rj->nri', R[s:s + 2000], F).reshape(-1, 3).astype('f4'); u = slice(s * RAYS, s * RAYS + len(d)); i, t = prim[u], dist[u]; L = np.zeros((len(d), 4), 'f4'); L[:, 3] = np.where(i < 0, np.where(d[:, 1] > 0, 1, SEA), 0)
        h = np.where(i >= 0)[0]; n = G['N'][i[h]]; n = n * -np.sign((n * d[h]).sum(1))[:, None]; q = np.repeat(p[s:s + 2000], RAYS, 0)[h] + d[h] * t[h, None] + n * CELL
        c = np.clip(np.round((q - LO) / CELL).astype(int), 0, DIM - 1); v = V[c[:, 0], c[:, 1], c[:, 2]]; a = G['C'][i[h]]
        el = np.maximum(v[:, :3] + v[:, :3] * 2 * (v[:, 4:7] * n).sum(1)[:, None], 0); es = np.maximum(v[:, 3] * (1 + 2 * (v[:, 7:10] * n).sum(1)), 0)
        L[h, :3] = a * (el + lit[u][h, None] / np.pi * LAMP); L[h, 3] = a.dot(np.array([.3, .59, .11], 'f4')) * es
        L = L.reshape(-1, RAYS, 4); d = d.reshape(-1, RAYS, 3); m = L.mean(1); w = L[:, :, :3].mean(2); out[s:s + 2000, :4] = m
        out[s:s + 2000, 4:7] = (d * w[:, :, None]).mean(1) / np.maximum(w.mean(1), 1e-6)[:, None]; out[s:s + 2000, 7:10] = (d * L[:, :, 3:]).mean(1) / np.maximum(m[:, 3], 1e-6)[:, None]
    return k, out

def spread(V, ok):
    """Points that fell inside something solid take after their neighbours."""
    V = V * ok[..., None]; have = ok.copy()
    for _ in range(3):
        s, n = np.zeros_like(V), np.zeros(ok.shape, 'f4')
        for ax in range(3):
            for d in (1, -1): h = np.roll(have, d, ax); s += np.roll(V, d, ax) * h[..., None]; n += h
        new = ~have & (n > 0); V[new] = s[new] / n[new][:, None]; have |= new
    return V

def calm(V, ok, a, dirs, soft):
    """Takes the grain out: no point may far outshine its neighbours, and with soft it is averaged with those that are nearly as bright, which keeps walls sharp."""
    lum = V[..., a].sum(-1) if isinstance(a, slice) else V[..., a]; lum = np.where(ok, lum, 0); near = np.sort(np.stack([np.roll(lum, d, ax) for ax in range(3) for d in (1, -1)]), 0)
    f = np.minimum(1, near[-3] * 1.15 / np.maximum(lum, 1e-9)); f = np.where(near[-3] > 0, f, 1).astype('f4')[..., None]; V[..., a if isinstance(a, slice) else slice(a, a + 1)] *= f
    if not soft: return
    lum = lum * f[..., 0]; idx = [*(range(a.start, a.stop) if isinstance(a, slice) else [a]), *range(dirs.start, dirs.stop)]; s, w = V[..., idx].copy(), np.ones(ok.shape, 'f4')
    for ax in range(3):
        for d in (1, -1): q = np.roll(lum, d, ax); k = ok & np.roll(ok, d, ax) & (q < lum * 1.7) & (lum < q * 1.7); s += np.roll(V, d, ax)[..., idx] * k[..., None]; w += k
    V[..., idx] = s / w[..., None]

def main():
    from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
    import tempfile; t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True); P, C = load(); N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    L = np.array([[*l[:3], UPPER if l[1] > 12.3 else LOWER] for l in json.load(open(f'{HERE}/nav.json'))['lamps'] if l[3] not in ('deck', 'mast')] + [[*p, LOWER] for p in HANG])
    scene = rs.EmbreeScene(); TriangleMesh(scene, P); jobs = 112; tmp = tempfile.mkdtemp(); G.update(scene=scene, N=N.astype('f4'), C=C, L=L, tmp=tmp, cuts=np.linspace(0, DIM[0], jobs + 1).astype(int)); scene.run(np.zeros((1, 3), 'f4'), np.ones((1, 3), 'f4')); say(len(P), 'triangles', len(L), 'lamps')
    V = np.zeros((*DIM, 10), 'f4'); ok = np.zeros(DIM, bool); np.save(f'{tmp}/vol.npy', V)
    with mp.get_context('fork').Pool(max(1, os.cpu_count() - 8)) as pool:
        D = np.zeros((*DIM, 4), 'f4')
        for k, o, s in pool.imap_unordered(trace, range(jobs)): D[G['cuts'][k]:G['cuts'][k + 1]] = s.reshape(-1, *DIM[1:], 4); ok[G['cuts'][k]:G['cuts'][k + 1]] = o.reshape(-1, *DIM[1:])
        D = spread(D, ok); say('traced', f'{(~ok).mean():.3f} inside something')
        for r in range(ROUNDS):
            for k, o in pool.imap_unordered(gather, range(jobs)): V[G['cuts'][k]:G['cuts'][k + 1]] = o.reshape(-1, *DIM[1:], 10)
            V = spread(V, ok); calm(V, ok, slice(0, 3), slice(4, 7), r > ROUNDS - 3); calm(V, ok, 3, slice(7, 10), r > ROUNDS - 3); np.save(f'{tmp}/new.npy', V); os.replace(f'{tmp}/new.npy', f'{tmp}/vol.npy'); say('round', r + 1, 'lamps', V[..., :3].mean().round(5), 'sky', V[..., 3].mean().round(5))
    for f in os.listdir(tmp): os.unlink(f'{tmp}/{f}')
    os.rmdir(tmp); top = float(np.percentile(V[..., :3].max(-1), 99.95)); B = lambda x: np.uint8(np.clip(np.round(x * 255), 0, 255)); Q = D.transpose(1, 2, 0, 3); near = float(np.percentile(D[..., 0], 99.9)); W = V.transpose(1, 2, 0, 3)                       # y, z, x
    dim = lambda v, l: np.round((np.where(l[..., None] > 1e-3, v, 0) * .5 + .5) * 85) / 85          # directions need no finer steps, and pack far smaller
    sheet = [B(np.sqrt(np.clip(W[..., :3] / top, 0, 1))), B(dim(W[..., 4:7], W[..., :3].max(-1))), B(dim(W[..., 7:10], W[..., 3])), B(np.repeat(np.sqrt(np.clip(W[..., 3:4], 0, 1)), 3, -1)), B(dim(Q[..., 1:], Q[..., 0])), B(np.repeat(np.sqrt(np.clip(Q[..., :1] / near, 0, 1)), 3, -1))]
    Image.fromarray(np.concatenate([q.reshape(-1, DIM[0], 3) for q in sheet], 1)).save(f'{HERE}/light.webp', lossless=True, quality=60, method=4)
    json.dump(dict(dim=DIM.tolist(), lo=LO.tolist(), cell=CELL, top=round(top, 5), near=round(near, 5), hang=HANG), open(f'{HERE}/light.json', 'w')); say('light.webp', os.path.getsize(f'{HERE}/light.webp') // 1000, 'KB', 'brightest', round(top, 3))

if __name__ == '__main__': main()
