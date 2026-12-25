"""Assembles the SS Gabrielle and exports gabrielle.glb, labels.json and nav.json.
Run:  python make.py [--plain] [--only interior,below,exterior] [--out DIR]
build.py is the ship as drawn. interior.py, below.py and exterior.py furnish it; each just calls build's add() on import."""
import argparse, importlib, json, math, os, sys
import numpy as np, trimesh
import build as B
from build import M, X0, Z, CY, page, wx, waterline, PT_PER_FT, HB
from materials import MAT
HERE = os.path.dirname(os.path.abspath(__file__))
T = np.array([[M, 0, 0, -X0*M], [0, 0, M, 0], [0, -M, 0, 0], [0, 0, 0, 1]])       # to metres, y up, keel at 0, amidships at 0

def mesh_arrays(ms, tile, bend=46):
    """One part: smooth-shaded, moved to metres, with every face mapped flat along its main direction at true size."""
    V, N, U, F, n = [], [], [], [], 0
    for m in ms:
        uv = m.metadata.get('uv')
        easy = uv is None and m.metadata.get('round')
        if uv is None and not easy: m = trimesh.graph.smooth_shade(m, angle=math.radians(bend))
        m = m.copy(); m.apply_transform(T); v, f = np.array(m.vertices), np.array(m.faces)
        if easy:                                                         # shaded round its eased edges: each corner leans the way its largest face does
            k = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]); nn = np.zeros_like(v); [np.add.at(nn, f[:, i], k) for i in range(3)]; nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-12)[:, None]
        else: nn = np.array(m.vertex_normals)
        if uv is None:
            fn = np.abs(np.nan_to_num(m.face_normals)); ax = np.argmax(fn*(1, 1.0001, 1.0002), axis=1)
            if easy == 'block': ax = np.argmax(np.abs(nn), axis=1)[f]; key = f*3+ax      # one mapping a corner: only the narrow eased edges run from one to the next
            else: key = f*3+ax[:, None]
            k, inv = np.unique(key.ravel(), return_inverse=True); i, a = k//3, k % 3; v, nn = v[i], nn[i]; f = inv.reshape(-1, 3)
            uv = np.where((a == 0)[:, None], v[:, [2, 1]], np.where((a == 1)[:, None], v[:, [0, 2]], v[:, [0, 1]]))*(1, -1)/tile
            uv[a == 1, 1] *= -1
        V.append(v); N.append(nn); U.append(uv); F.append(f+n); n += len(v)
    return np.vstack(V), np.vstack(N), np.vstack(U), np.vstack(F)

class Glb:
    """A small glTF writer: byte normals, 16-bit indices where they fit, shared vertices merged, sheets embedded as they are."""
    def __init__(s): s.bin = bytearray(); s.d = dict(asset=dict(version='2.0', generator='make.py'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[{}], textures=[], images=[],
                                                     samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization']); s.mat = {}; s.tex = {}; s.lo, s.hi = np.full(3, 1e9), np.full(3, -1e9); s.tri = 0
    def view(s, raw, **k):
        while len(s.bin) % 4: s.bin.append(0)
        s.d['bufferViews'].append(dict(buffer=0, byteOffset=len(s.bin), byteLength=len(raw), **k)); s.bin += raw; return len(s.d['bufferViews'])-1
    def acc(s, arr, ctype, typ, stride=None, target=34962, **k):
        kw = dict(target=target); kw.update(byteStride=stride) if stride else None
        s.d['accessors'].append(dict(bufferView=s.view(arr.tobytes(), **kw), componentType=ctype, count=len(arr), type=typ, **k)); return len(s.d['accessors'])-1
    def material(s, k, plain):
        if k in s.mat: return s.mat[k]
        sheet, _, tint, metal, rough = MAT[k]; f = f'{HERE}/textures/{sheet}.jpg'; pic = sheet and not plain and os.path.exists(f)
        q = dict(baseColorFactor=[round(min(1, c*(1 if pic or not sheet else .5))**2.2, 4) for c in tint]+[1], metallicFactor=metal, roughnessFactor=rough)
        if pic:
            if sheet not in s.tex: s.d['images'].append(dict(uri=f'textures/{sheet}.jpg', name=sheet)); s.d['textures'].append(dict(sampler=0, source=len(s.d['images'])-1)); s.tex[sheet] = len(s.d['textures'])-1
            q['baseColorTexture'] = dict(index=s.tex[sheet])
        s.d['materials'].append(dict(name=k, doubleSided=True, pbrMetallicRoughness=q)); s.mat[k] = len(s.d['materials'])-1; return s.mat[k]
    def part(s, name, mat, V, N, U, F):
        bare = 'baseColorTexture' not in s.d['materials'][mat]['pbrMetallicRoughness']; U = U*0 if bare else U       # plain colour needs no mapping
        n = np.nan_to_num(N[F.ravel()]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; n8 = np.zeros((len(n), 4), 'i1'); n8[:, :3] = np.round(n*127)
        row = np.c_[np.round(V[F.ravel()]*5000), n8[:, :3], np.round(U[F.ravel()]*4096)].astype('i4'); key = np.ascontiguousarray(row).view(np.dtype((np.void, row.shape[1]*4))).ravel()
        _, first, inv = np.unique(key, return_index=True, return_inverse=True); order = np.argsort(first); rank = np.empty_like(order); rank[order] = np.arange(len(order)); first = first[order]; f = rank[inv.ravel()].reshape(-1, 3)
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; v = V[F.ravel()][first].astype('<f4'); lo, hi = v.min(0), v.max(0); s.lo, s.hi = np.minimum(s.lo, lo), np.maximum(s.hi, hi); s.tri += len(f); small = len(v) < 65535
        at = dict(POSITION=s.acc(v, 5126, 'VEC3', min=lo.tolist(), max=hi.tolist()), NORMAL=s.acc(n8[first], 5120, 'VEC3', stride=4, normalized=True))
        if not bare: at['TEXCOORD_0'] = s.acc(U[F.ravel()][first].astype('<f4'), 5126, 'VEC2')
        s.d['meshes'].append(dict(name=name, primitives=[dict(attributes=at, indices=s.acc(f.ravel().astype('<u2' if small else '<u4'), 5123 if small else 5125, 'SCALAR', target=34963), material=mat)]))
        s.d['nodes'].append(dict(name=name, mesh=len(s.d['meshes'])-1, extras=dict(name=name))); s.d['scenes'][0]['nodes'].append(len(s.d['nodes'])-1)
    def save(s, path):
        while len(s.bin) % 4: s.bin.append(0)
        s.d['buffers'][0]['byteLength'] = len(s.bin); j = json.dumps(s.d, separators=(',', ':')).encode(); j += b' '*(-len(j) % 4); w = lambda n: int(n).to_bytes(4, 'little')
        open(path, 'wb').write(b'glTF'+w(2)+w(28+len(j)+len(s.bin))+w(len(j))+b'JSON'+j+w(len(s.bin))+b'BIN\0'+bytes(s.bin))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--plain', action='store_true'); ap.add_argument('--only'); ap.add_argument('--out', default=HERE); o = ap.parse_args()
    drawn = {f'{l} / {n}' for l, n, _ in B.parts}
    for m in (o.only.split(',') if o.only is not None else ('exterior', 'interior', 'below', 'cargo', 'drive', 'rigging')):
        if m and os.path.exists(f'{HERE}/{m}.py'): importlib.import_module(m)
    import headroom; headroom.apply()
    g = Glb(); put = lambda name, mat, V, N, U, F: len(F) and g.part(name, g.material(mat, o.plain), V, N, U, F)
    count = {}
    for l, n, _ in B.parts: count[l, n] = count.get((l, n), 0)+1
    for (layer, name, mat), ms in B.parts.items():
        if not ms: continue
        V, N, U, F = mesh_arrays(ms, MAT[mat][1], 32 if layer == 'hull' else 46); label = f'{layer} / {name}'
        if (layer, name) == ('hull', 'shell'):                            # black topsides, red below the boot-topping
            low = V[F][:, :, 1].mean(1) < 84.5*M
            put(label+' (topsides)', 'hull', V, N, U, F[~low]); put(label+' (bottom)', 'bottom', V, N, U*MAT['hull'][1]/MAT['bottom'][1], F[low]); continue
        if (layer, name) == ('hull', 'bulwark'):                          # inboard face and capping painted white
            inb = (np.abs(N[F].mean(1)[:, 2]) > .2) & (np.sign(N[F].mean(1)[:, 2]) != np.sign(V[F].mean(1)[:, 2])) | (N[F].mean(1)[:, 1] > .7)
            put(label+' (outside)', 'hull', V, N, U, F[~inb]); put(label+' (inside)', 'white', V, N, U*MAT['hull'][1]/MAT['white'][1], F[inb]); continue
        put(label+('' if count[layer, name] == 1 else f' ({mat})'), mat, V, N, U, F)
    g.save(o.out+'/gabrielle.glb'); print(len(g.d['meshes']), 'parts', g.tri, 'triangles', os.path.getsize(o.out+'/gabrielle.glb')//1000, 'KB', 'size m', (g.hi-g.lo).round(2))
    labels(o.out); nav(o.out, sorted(drawn))

def nav(out, drawn):
    p = lambda x, y, z: [round((x-X0)*M, 3), round(z*M, 3), round(-y*M, 3)]
    s = []
    for q in B.nav['stairs']:                                             # foot and head of each flight, on its centreline, and its width
        c = sum(q['w'])/2; f = (lambda l, z: p(l, c, z)) if q['axis'] == 'x' else (lambda l, z: p(c, l, z)); s.append(dict(a=f(*q['a']), b=f(*q['b']), w=round(abs(q['w'][1]-q['w'][0])*M, 3)))
    d = dict(stairs=s, ladders=[dict(a=p(q['x'], q['y'], q['z0']), b=p(q['x'], q['y'], q['z1']), face=[q['face'][0], -q['face'][1]], off=p(*q['off'])) for q in B.nav['ladders']],
             lamps=[p(q['x'], q['y'], q['z'])+[q['kind']] for q in B.nav['lamps']], waterline=dict(y=round(Z['water']*M, 3), half=[[round((x-X0)*M, 2), round(waterline(x, Z['water'])*M, 3)] for x in np.linspace(120, 1601, 120)]))
    d['cameras'] = [dict(q, eye=p(*q['eye']), target=p(*q['target'])) for q in B.nav['cameras']]
    d['swings'] = [[round((q[i]-X0)*M, 3) if i % 2 == 0 else round(-q[i]*M, 3) for i in range(6)]+[round(q[6]*M, 2)] for q in B.nav['swings']]
    d['drive'] = B.nav.get('drive')
    d['drawn'] = drawn                                                    # parts that are on the blueprint, for the line drawing
    d['wires'] = [dict(q, pts=[p(*a) for a in q['pts']], r=round(q['r']*M, 4)) for q in B.nav['wires']]
    json.dump(d, open(out+'/nav.json', 'w'), separators=(',', ':'))

def labels(out):
    from headroom import point
    # Room labels: the drawing's own text, at the drawing's own positions.
    NAMES = {'1': 'WC', '2': 'Showers', '3': 'Cabin 3', '19': "Officers' mess", '20': 'Galley', '21': "Crew's mess", '22': 'Engine room top', '5': 'First mate', '6': 'Chief engineer', '26': 'Refrigeration', '23': "Bosun's stores",
             '24': 'Valve space', '27': "Captain's cabin", '28': "Captain's office", '29': 'Radio room', '30': "Owner's suite", '31': 'Bridge', '32': 'Chart room', '#1 tank': 'Deep tank', '#3 tank': 'Aft peak tank', 'peak tank': 'Fore peak tank', 'Peak tank': 'Fore peak tank', '1,2': 'WC, shower'}
    VIEWS = [('bridge', 1050, 1225, 197), ('super', 1262, 1435, 174), ('main', 1490, 1640, 151), ('tween', 1712, 1860, 113), ('holds', 1892, 2045, 45)]
    words, lab = [], []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(q['text'] for q in l['spans']).strip().replace('’', "'"); x0, y0, x1, y1 = l['bbox']
            if t and x0 < 1600: words.append((t, (x0+x1)/2, (y0+y1)/2, y1-y0))
    for t, x, y, h in words:
        for v, a, b, z in VIEWS:
            if not a < y < b or h < 9 or t in ('hatch', 'hatches', 'tweendeck'): continue
            if v == 'tween' and t.startswith('hold #'): t = 'Tweendeck ' + t
            n = NAMES.get(t) or ('Cabin '+t if t[0].isdigit() else t[0].upper()+t[1:]); lab.append([v, n, round((wx(v, x)-X0)*M, 2), round((point(wx(v, x), 0, z) if v in ('super', 'bridge') else z)*M, 2), round(-(CY[v]-y)*M, 2)])
    lab.append(['holds', "Lower bosun's store", round((1472-X0)*M, 2), round(84*M, 2), -2.6])      # over the deep tank, so set to one side of its name
    lab.append(['tween', 'Steering engine', round((172-X0)*M, 2), round(113*M, 2), 0])
    for n, x, z in (('Forecastle', 1545, 172), ('Aftcastle', 200, 170), ('Stack', 826, 282), ("Crow's nest", 1272, 250), ('Flying bridge', 892, 226), ('Engine room skylight', 729.5, 178), ('Aerial', 700, 282), ('Hatch #1', 1341, 149), ('Hatch #2', 1176, 149), ('Hatch #3', 1006, 149), ('Hatch #4', 502, 149), ('Hatch #5', 336, 149), ('Rudder', 138, 50)):
        lab.append(['whole', n, round((x-X0)*M, 2), round(point(x, 0, z, 99)*M, 2), 0])
    for q in lab:                                                          # the arrows' ends, where the drawing had to write outside the hull
        if q[1] == 'Chain locker': q[2], q[4] = 61.0, 1.05
        if q[1] == 'Fore peak tank': q[2] = 62.3                           # clear of the deep tank's name
        if q[1] == 'Valve space': q[4] = -.35
    open(out+'/labels.json', 'w').write('[\n'+',\n'.join(json.dumps(q, ensure_ascii=False) for q in lab)+'\n]\n')

if __name__ == '__main__': main()
