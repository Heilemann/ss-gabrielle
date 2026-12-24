"""Works out how the boardroom is lit. Called by room.py. Every spot of the light map looks for each lamp in turn, softly, since lamps have size, and then sends rays out
in all directions to see what light the rest of the room hands it; done three times over, the light has gone round. Dusk, lamps and fire are kept apart, so that the fire
can flicker and so that they can be weighed against each other afterwards without working it all out again (python room_light.py WEIGHTS: dusk lamps fire)."""
import json, os, sys, time, multiprocessing as mp, numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.environ.get('ROOM_RAW', '/tmp/room_light.npz'); G = {}; COL = np.array([[1, 1, 1], [1, .68, .40], [1, .44, .16]], 'f4'); WEIGH = (60., 2.3, 1.1)

def share(n, seed):
    """n directions about a pole, more of them near it, as a flat surface sees light."""
    i = np.arange(n) + .5; r = np.sqrt(i / n); a = i * 2.399963 + seed; return np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - i / n)], -1).astype('f4')
def basis(n):
    s = np.where(n[:, 2:] >= 0, 1, -1)[:, 0]; a = -1 / (s + n[:, 2]); b = n[:, 0] * n[:, 1] * a; return np.stack([1 + s * n[:, 0] ** 2 * a, s * b, -s * n[:, 0]], -1), np.stack([b, s + n[:, 1] ** 2 * a, -n[:, 1]], -1)
def cuts(n, m): return [(a, min(a + m, n)) for a in range(0, n, m)]

def straight(c):
    a, b = c; P, N = G['P'][a:b], G['N'][a:b]; out = np.zeros((b - a, 3), 'f4'); r = np.random.default_rng(a); n = 28
    for l in G['L']:
        v = l[:3] - P; d2 = (v * v).sum(1); e = l[3] * 1000 * (v * N).sum(1) / np.maximum(d2, 9) ** 1.5; i = np.where(e > .0015)[0]
        i = i if G['two'] is None else np.where((e > .0015) | (G['two'][a:b] & (e < -.0015)))[0]
        if not len(i): continue
        j = r.normal(size=(len(i), n, 3)); j *= (l[4] / np.linalg.norm(j, axis=2))[..., None]; q = np.repeat(i, n); side = np.sign((v[q] * N[q]).sum(1)); o = P[q] + N[q] * (.06 * side)[:, None]; w = l[:3] + j.reshape(-1, 3) - o; far = np.linalg.norm(w, axis=1); w /= far[:, None]
        hit = G['scene'].run(o.astype('f4'), w.astype('f4'), dists=(far - .05).astype('f4'), query='OCCLUDED'); see = ((hit != 0) & (hit != -2)).reshape(-1, n).mean(1); out[i, int(l[5])] += np.abs(e[i]) * see
    return a, b, out

def gather(c):
    a, b, n, k = c; P, N = G['P'][a:b], G['N'][a:b]; E = np.load(G['file'], mmap_mode='r'); X, Y = basis(N); r = np.random.default_rng(a + k * 7919); F = share(n, 0); t = r.random(b - a) * 6.283; F = F[None] * 1.; ct, st = np.cos(t)[:, None], np.sin(t)[:, None]; fx, fy = F[..., 0] * ct - F[..., 1] * st, F[..., 0] * st + F[..., 1] * ct
    d = (X[:, None] * fx[..., None] + Y[:, None] * fy[..., None] + N[:, None] * F[..., 2:]).reshape(-1, 3).astype('f4'); o = np.repeat(P + N * .06, n, 0).astype('f4'); q = G['scene'].run(o, d, output=True); i = q['primID'].astype('i4'); R = np.zeros((len(i), 3, 3), 'f4'); h = np.where(i >= 0)[0]; back = np.zeros(len(i), bool)
    s = h[i[h] >= G['nt']]; m = i[s] - G['nt']; R[s] = G['shipC'][m][:, None] * G['shipE'][None] / np.pi
    s = h[i[h] < G['nt']]; m = i[s]; u, v = q['u'][s], q['v'][s]; L = G['TL'][m]; l = L[:, 0] * (1 - u - v)[:, None] + L[:, 1] * u[:, None] + L[:, 2] * v[:, None]; K = G['TK'][m]; B = G['box'][K]; x = B[:, 0] + np.clip(np.round(l[:, 0] * (B[:, 2] - 1)), 0, B[:, 2] - 1).astype(int); y = B[:, 1] + np.clip(np.round(l[:, 1] * (B[:, 3] - 1)), 0, B[:, 3] - 1).astype(int)
    bk = ((d[s] * G['TN'][m]).sum(1) > 0) & ~G['Ttwo'][m]; back[s] = bk; g = ~bk; mat = G['TM'][m]; R[s[g]] = G['alb'][mat[g]][:, None] * E[G['at'][y[g], x[g]]] / np.pi + G['emit'][mat[g]]
    return a, b, R.reshape(b - a, n, 3, 3).mean(1) * np.pi, (back & (q['tfar'] < 40)).reshape(b - a, n).mean(1)

def bake(patches, parts, STUFF, LIGHTS, size, rays):
    from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh; import bake as shipbake; t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True); W, H = size; names = list(STUFF); PS, NS, two = [], [], []; at = np.full((H, W), -1, 'i4'); n = 0; own = np.full((H, W), -1, 'i4')
    for k, p in enumerate(patches):
        a, b = p['P'].shape[:2]; w, h = p['w'], p['h']; u = np.linspace(0, a - 1, w); v = np.linspace(0, b - 1, h); i = np.minimum(u.astype(int), a - 2); j = np.minimum(v.astype(int), b - 2); fu, fv = (u - i)[None, :, None], (v - j)[:, None, None]; f = lambda A: (A[i][:, j].transpose(1, 0, 2) * (1 - fu) + A[i + 1][:, j].transpose(1, 0, 2) * fu) * (1 - fv) + (A[i][:, j + 1].transpose(1, 0, 2) * (1 - fu) + A[i + 1][:, j + 1].transpose(1, 0, 2) * fu) * fv
        q, m = f(p['P']).reshape(-1, 3), f(p['N']).reshape(-1, 3); PS.append(q); NS.append(m / np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None]); two.append(np.full(len(q), bool(STUFF[p['mat']][6]))); at[p['y']:p['y'] + h, p['x']:p['x'] + w] = np.arange(n, n + w * h).reshape(h, w); own[p['y']:p['y'] + h, p['x']:p['x'] + w] = k; n += w * h
    T, TK, TL, TM, TN = [], [], [], [], []
    for mi, k in enumerate(names):
        q = parts[k]
        if not q['n'] or 'bulb' in k: continue
        P, N, L, K, I = (np.concatenate(q[a]) for a in 'PNLKI'); T.append(P[I]); TK.append(K[I[:, 0]]); TL.append(L[I]); TM.append(np.full(len(I), mi)); TN.append(N[I].mean(1))
    T = np.concatenate(T); nt = len(T); SP, SC = shipbake.load(); lum = lambda s: ((np.asarray(Image.open(f'{HERE}/room/{s}.webp').convert('RGB').resize((64, 64), Image.BOX)) / 255.) ** 2.2).mean((0, 1)); alb, emit = [], []
    for k in names:
        v = STUFF[k]; c = np.array(v[1]) * (lum(v[0]) if v[0] and os.path.exists(f'{HERE}/room/{v[0]}.webp') else 1); alb.append(np.clip(c * (.5 if v[3] == 1 else 1), 0, .85)); e = np.zeros((3, 3)); g = v[5]
        if 'glow' in g and 'bulb' not in k: e[0 if 'picture' in g else 2 if 'fire' in g else 1] = np.array(g['glow']) * g['much'] * (lum(v[0]) if 'picture' in g else 1)
        emit.append(e)
    scene = rs.EmbreeScene(); TriangleMesh(scene, np.concatenate([T, SP]).astype('f4')); P, N = np.concatenate(PS).astype('f4'), np.concatenate(NS).astype('f4'); f = RAW + '.npy'
    G.update(scene=scene, P=P, N=N, L=np.array(LIGHTS, float), two=np.concatenate(two), nt=nt, TK=np.concatenate(TK), TL=np.concatenate(TL).astype('f4'), TM=np.concatenate(TM), TN=np.concatenate(TN), Ttwo=np.array([bool(STUFF[k][6]) for k in names])[np.concatenate(TM)], box=np.array([[p['x'], p['y'], p['w'], p['h']] for p in patches]), at=at, alb=np.array(alb, 'f4'), emit=np.array(emit, 'f4'), shipC=SC.astype('f4'), shipE=np.zeros((3, 3), 'f4'), file=f); scene.run(np.zeros((1, 3), 'f4'), np.ones((1, 3), 'f4')); say(n, 'spots', nt, '+', len(SP), 'triangles', len(LIGHTS), 'lights')
    cpu = max(1, os.cpu_count() - 8); D = np.zeros((n, 3), 'f4')
    with mp.get_context('fork').Pool(cpu) as pool:
        for a, b, o in pool.imap_unordered(straight, cuts(n, 6000)): D[a:b] = o
    D = D[..., None] * COL[None]; say('straight light'); E = D.copy(); table = np.where((np.abs(P[:, 1] + 18) < .1) & (np.abs(P[:, 0]) < 90) & (np.abs(P[:, 2]) < 60))[0]
    for k, m in enumerate((48, 64, rays)):
        np.save(f, E); G['shipE'] = E[table].mean(0) * .6; I = np.zeros_like(E); bad = np.zeros(n, 'f4')
        with mp.get_context('fork').Pool(cpu) as pool:
            for a, b, o, q in pool.imap_unordered(gather, [(a, b, m, k) for a, b in cuts(n, max(200, 400000 // m))]): I[a:b] = o; bad[a:b] = q
        E = D + I; say('round', k + 1, 'mean', E.mean((0, 2)).round(3))
    os.unlink(f); np.savez(RAW, D=D.astype('f2'), I=I.astype('f2'), bad=bad, at=at, own=own); weigh(); say('done')

def weigh(w=WEIGH):
    z = np.load(RAW); at, own = z['at'], z['own']; ok = at >= 0; good = ok & (z['bad'][at] < .45)
    def lay(V):
        M = np.zeros((*at.shape, 3), 'f4'); M[ok] = V[at[ok]]; return M
    def smooth(M):                                                    # the light handed round is soft by nature, so its grain can go
        for _ in range(2):
            s, c = M.copy() * good[..., None], good.astype('f4')
            for d in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)): k = good & np.roll(good, d, (0, 1)) & (np.roll(own, d, (0, 1)) == own); s += np.roll(M, d, (0, 1)) * k[..., None]; c += k
            M = np.where(good[..., None], s / np.maximum(c, 1)[..., None], M)
        return M
    def finish(M):
        have = good.copy()
        for _ in range(12):                                            # spots inside something, and the gaps between patches, take after their neighbours
            s, c = np.zeros_like(M), np.zeros(have.shape, 'f4')
            for d in ((0, 1), (0, -1), (1, 0), (-1, 0)): k = np.roll(have, d, (0, 1)); s += np.roll(M, d, (0, 1)) * k[..., None]; c += k
            new = ~have & (c > 0); M[new] = s[new] / c[new][:, None]; have |= new
        return M
    r = np.random.default_rng(1); out = {}
    for name, layers in (('light', (0, 1)), ('fire', (2,))):
        M = finish(sum(w[l] * (lay(z['D'][:, l].astype('f4')) + smooth(lay(z['I'][:, l].astype('f4')))) for l in layers)); top = float(np.percentile(M[ok].max(-1), 99.)); q = np.clip(M / top, 0, 1); q = np.where(q <= .0031308, q * 12.92, 1.055 * q ** (1 / 2.4) - .055); Image.fromarray(np.uint8(np.clip(q * 255 + r.random(q.shape), 0, 255))).save(f'{HERE}/room/{name}.webp', quality=93, method=6); out[name] = round(top, 4)
    json.dump(out, open(f'{HERE}/room/light.json', 'w')); print(out, [os.path.getsize(f'{HERE}/room/{n}.webp') // 1000 for n in out], 'KB', flush=True)

if __name__ == '__main__': weigh(tuple(map(float, sys.argv[1:4])) if len(sys.argv) > 3 else WEIGH)
