"""Below decks and deck gear: engine and boiler room, holds and their cargo, stores, steering flat, and everything
standing about on the open decks. Same frame as build.py (points: x bow+, y port+, z up from the keel). None of this
is on the drawing except where build.py already has it; it is the usual fit-out of a freighter of the time, sized to the drawn spaces."""
import math, random
import numpy as np, trimesh
from trimesh.creation import cylinder
from trimesh.transformations import rotation_matrix
import build as B
from build import (add, rod, pipe, rail, stairs, ladder, lamp, camera, panel, crate, dial, half, waterline, tank_top, tween_z, tz, fc_deck,
                   main_hatches, tween_hatches, manholes, HW, HB, SHAFT, LIFT, BOATS, BY, BW)
rnd = random.Random(1933)

# ---------------------------------------------------------------- small shapes
def bb(x0, x1, y0, y1, z0, z1): return trimesh.creation.box(bounds=[(min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1))])
def lathe(prof, at, axis='z', n=12):
    """Turned shape: prof = [(radius, distance along the axis)]."""
    t = np.linspace(0, 2*math.pi, n, endpoint=False); V = np.array([(r*math.cos(a), r*math.sin(a), h) for r, h in prof for a in t]); F = []
    for i in range(len(prof)-1):
        for j in range(n): p, q = n*i+j, n*i+(j+1) % n; F += [(p, q, p+n), (q, q+n, p+n)]
    if axis == 'x': V = V[:, [2, 0, 1]]
    if axis == 'y': V = V[:, [1, 2, 0]]
    m = trimesh.Trimesh(V+np.array(at, float), F, process=True); m.update_faces(m.nondegenerate_faces()); return m
def ring(c, R, r, n, a=(0, 2*math.pi), axis='y', k=6):
    """Part or whole of a hoop."""
    full = abs(a[1]-a[0]-2*math.pi) < 1e-6; t = np.linspace(a[0], a[1], n+1); q = np.linspace(0, 2*math.pi, k, endpoint=False); V, F = [], []
    for s in t: V += [((R+r*math.cos(b))*math.cos(s), (R+r*math.cos(b))*math.sin(s), r*math.sin(b)) for b in q]
    for i in range(n):
        for j in range(k): p, o = k*i+j, k*i+(j+1) % k; F += [(p, p+k, o), (o, p+k, o+k)]
    V = np.array(V); V = {'y': V[:, [0, 2, 1]], 'x': V[:, [2, 0, 1]], 'z': V}[axis]; return trimesh.Trimesh(V+np.array(c, float), F, process=full)
def soft(x0, x1, y0, y1, z0, z1):
    """Stuffed thing: bale, sack, bundle. Four rounded rings, kept light because there are hundreds."""
    q = np.arange(8)*math.pi/4+math.pi/8; p = np.c_[np.sign(np.cos(q))*np.abs(np.cos(q))**.6, np.sign(np.sin(q))*np.abs(np.sin(q))**.6]; p /= np.abs(p).max(0); V = [(0, 0, .03)]; F = []
    for f, h in ((.72, 0), (1, .3), (1, .72), (.74, 1)): V += [(f*a, f*b, h) for a, b in p]
    V.append((0, 0, 1.04)); F += [(0, 1+(k+1) % 8, 1+k) for k in range(8)]+[(33, 25+k, 25+(k+1) % 8) for k in range(8)]
    for g in range(3): F += [t for k in range(8) for t in ((1+8*g+k, 1+8*g+(k+1) % 8, 9+8*g+k), (1+8*g+(k+1) % 8, 9+8*g+(k+1) % 8, 9+8*g+k))]
    m = trimesh.Trimesh(np.array(V)*((x1-x0)/2, (y1-y0)/2, z1-z0)+((x0+x1)/2, (y0+y1)/2, z0), F, process=False); v = m.vertices; m.metadata['uv'] = np.c_[v[:, 0]+v[:, 1], v[:, 2]*1.0]*.06; return m      # own mapping keeps it round-shaded
def turn(m, deg, at, axis=(0, 0, 1)): m.apply_transform(rotation_matrix(math.radians(deg), axis, at)); return m
def cloth(x0, x1, y0, y1, z0, height, nx=16, ny=12):
    """Canvas thrown over something: height(u, v) for u, v in 0..1, falling to z0 at the edges."""
    u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny), indexing='ij'); h = np.vectorize(height)(u, v); g = h.copy()
    for _ in range(2): g[1:-1, 1:-1] = np.maximum(h[1:-1, 1:-1], (g[:-2, 1:-1]+g[2:, 1:-1]+g[1:-1, :-2]+g[1:-1, 2:])/4)
    e = np.zeros_like(g, bool); e[[0, -1]] = True; e[:, [0, -1]] = True; g[e] = 0; X = x0+(x1-x0)*u; Y = y0+(y1-y0)*v
    V = np.c_[X.ravel(), Y.ravel(), z0+g.ravel()]; F = []
    for i in range(nx-1):
        for j in range(ny-1): p = i*ny+j; F += [(p, p+ny, p+1), (p+1, p+ny, p+ny+1)]
    return trimesh.Trimesh(V, F, process=False)
def link(c, d, up, L=3.3, w=1.0, r=.36):
    d = np.array(d, float); d /= np.linalg.norm(d); up = np.array(up, float); up -= d*up.dot(d); up /= np.linalg.norm(up); s = np.cross(d, up)
    p = [np.array(c)+d*(L/2-w/2-.2)*np.sign(math.cos(a))+(d*math.cos(a)+s*math.sin(a))*w*.8 for a in np.linspace(0, 2*math.pi, 8, endpoint=False)+.39]
    V, F = [], []
    for i, q in enumerate(p):
        o = q-np.array(c); o /= np.linalg.norm(o); V += [q+r*(o*math.cos(b)+up*math.sin(b)) for b in (0, 1.57, 3.14, 4.71)]
    for i in range(8):
        for j in range(4): a, b = 4*i+j, 4*i+(j+1) % 4; k = 4*((i+1) % 8); F += [(a, b, k+j), (b, k+(j+1) % 4, k+j)]
    return trimesh.Trimesh(V, F, process=False)
def chain(pts, step=2.35):
    pts = np.array(pts, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; out = []; s = np.arange(step/2, d[-1], step)
    P = np.c_[[np.interp(s, d, pts[:, i]) for i in range(3)]].T
    for i, c in enumerate(P):
        t = P[min(i+1, len(P)-1)]-P[max(i-1, 0)]; side_ = np.cross(t, (0, 0, 1)) if abs(t[2]) < .95*np.linalg.norm(t) else np.array((1., 0, 0)); out.append(link(c, t, side_ if i % 2 else np.cross(side_, t)))
    return trimesh.util.concatenate(out)
def coil(x, y, z, R=5, h=3, r=.6): return trimesh.util.concatenate([ring((x, y, z+r+k*2*r*.9), R-(k % 2)*.5-j*2*r, r, 14, axis='z', k=4) for k in range(max(1, int(h/(1.8*r)))) for j in range(2)])
def rope_over(x0, x1, y0, y1, z0, z1, r=.15):
    """Lashing: over the top of a load and down both sides, athwartships, at x0 and x1."""
    return trimesh.util.concatenate([rod(a, b, r, 5) for x in (x0, x1) for a, b in (((x, y0, z0), (x, y0-.2, z1)), ((x, y0-.2, z1+.2), (x, y1+.2, z1+.2)), ((x, y1+.2, z1), (x, y1, z0)))])
def wheel(c, R, axis='y', r=.35, spokes=4):
    q = np.arange(spokes)*math.pi/spokes; e = {'y': ((1, 0, 0), (0, 0, 1)), 'x': ((0, 1, 0), (0, 0, 1)), 'z': ((1, 0, 0), (0, 1, 0))}[axis]; e = np.array(e, float); c = np.array(c, float)
    return trimesh.util.concatenate([ring(c, R, r, 16, axis=axis, k=5)]+[rod(c-R*(math.cos(a)*e[0]+math.sin(a)*e[1]), c+R*(math.cos(a)*e[0]+math.sin(a)*e[1]), r*.6, 5) for a in q])
def cage_lamp(layer, x, y, z, n=(0, 0, -1), kind='bulkhead', name='Cage lamps'):
    """Well-glass lamp on a base, pointing along n."""
    n = np.array(n, float); c = np.array((x, y, z), float); g = c+n*1.0; o = np.cross(n, (0, 1, 0) if abs(n[1]) < .9 else (1, 0, 0)); o /= np.linalg.norm(o); q = np.cross(n, o)
    add(layer, name, 'metal', rod(c-n*.4, c+n*.9, 1.7, 10), *[rod(c+n*.9+1.55*(math.cos(a)*o+math.sin(a)*q), c+n*4.1+.8*(math.cos(a)*o+math.sin(a)*q), .13, 4) for a in np.arange(5)*2*math.pi/5], rod(c+n*4.0, c+n*4.2, .9, 8))
    m = trimesh.creation.icosphere(0); m.vertices = m.vertices*1.25; m.apply_translation(g+n*1.4); add(layer, name, 'lampglass', m, rod(g, g+n*1.8, 1.1, 6)); lamp(*(c+n*4.6), kind)
def tread(x0, x1, y0, y1, z, layer, name, holes=(), pitch=2.2):
    """Grating: bars over a dark plate (so it can be walked on), less any holes."""
    from shapely.geometry import box as sb
    from shapely.ops import unary_union
    g = sb(x0, y0, x1, y1)
    if holes: g = g.difference(unary_union([sb(*h) for h in holes]))
    add(layer, name, 'black', B.prism(g, z-.5, z-.12)); bars = []
    for x in np.arange(x0+pitch/2, x1, pitch):
        s = g.intersection(sb(x-.35, y0-1, x+.35, y1+1)); bars += [bb(*(q.bounds[i] for i in (0, 2, 1, 3)), z-.12, z) for q in B.polys(s)]
    add(layer, name, 'steel', *bars, B.prism(g.boundary.buffer(.4, cap_style=2, join_style=2), z-1.4, z+.05))

# ---------------------------------------------------------------- openings in what build.py made
def cut(layer, name, tool):
    for k, ms in B.parts.items():
        if k[:2] != (layer, name): continue
        for i, m in enumerate(ms):
            if (m.bounds[0] > tool.bounds[1]).any() or (m.bounds[1] < tool.bounds[0]).any(): continue
            m = m.copy(); m.merge_vertices()
            if not m.is_volume: m.fix_normals()
            ms[i] = trimesh.boolean.difference([m, tool], engine='manifold', check_volume=False)
def cyl(x, y, z0, z1, r): return cylinder(r, segment=[(x, y, z0), (x, y, z1)], sections=20)
R_HOLE = 4.4
BOOBY = [(410.5, 34), (430.5, 34), (1082.5, 34), (1103, 34), (1269.8, 34), (1437.4, 27)]      # holds 5, 4, 3, 2, 1 and the bosun's store
hold_mh = [m for m in manholes if m[0] < 1480]
low_store = manholes[5]                                                                      # port one of the pair in the bosun's store
for x, y in BOOBY: cut('main deck', 'main deck', cyl(x, y, 130, 145, R_HOLE))
for x, y in hold_mh+[low_store]: cut('tween deck', 'tween deck', cyl(x, y, 90, 112, R_HOLE))
B.parts[('tween deck', 'manholes', 'steel')] = [m for m in B.parts[('tween deck', 'manholes', 'steel')] if not any(abs(m.centroid[0]-x) < 1 and abs(m.centroid[1]-y) < 1 for x, y in hold_mh+[low_store])]
WB = ('holds', 'watertight bulkheads')
for x in (421, 587): cut(*WB, bb(x-2, x+2, -11.6, 11.6, tank_top(x)-.2, tz(x)-.6))                # the shaft tunnel runs through
cut(*WB, bb(703, 708, 3.2, 11.4, 9, 31.5))                                                     # tunnel door
cut(*WB, bb(585, 589, -13, 13, 103, 128))                                                      # reefer space, open to hold #4 on the drawing

# ---------------------------------------------------------------- the ship's bones: frames, beams, pillars
def ribs(xs, zlo, zhi, layer, name, d=2.0, n=9):
    V, F = [], []
    for x in xs:
        zs = np.linspace(zlo(x), zhi(x), n)
        for s in (1, -1):
            k = len(V)
            for z in zs:
                h = half(x, z)-.15; hi = max(.3, h-d); V += [(x-.25, s*h, z), (x-.25, s*hi, z), (x+1.1, s*hi, z)]
            for i in range(n-1):
                for j in (0, 1): p = k+3*i+j; F += [(p, p+1, p+3), (p+1, p+4, p+3)]
    add(layer, name, 'bulkhead', trimesh.Trimesh(V, F, process=False))
FR = 13.6; fx = np.arange(268, 1532, FR); fx = fx[[min(abs(x-b) for b in (421, 587, 705.8, 923.2, 1093.8, 1261.8, 1431.9)) > 2 for x in fx]]
er = (fx > 706) & (fx < 923)
ribs(fx[~er & (fx < 1431)], tank_top, lambda x: tween_z(x)-1, 'holds', 'hull frames'); ribs(fx[er], lambda x: 9, lambda x: 138, 'holds', 'hull frames', n=13)
ribs(fx[(fx > 1431)], lambda x: 67, lambda x: tween_z(x)-1, 'holds', 'hull frames'); ribs(np.r_[np.arange(208, 262, FR), fx[~er]], lambda x: tween_z(x)+.1, lambda x: 138, 'tween deck', 'hull frames', n=5)
holes_m = [(a, b, HW+1) for a, b in main_hatches]+[(705, 754, 19), (1441, 1470, 13.5), (201, 230, 5.6), (815, 837, 11)]
def beams(xs, z, holes, layer, name, spots=(), wz=None, d=2.6):
    out = []
    for x in xs:
        zt = z(x); h = half(x, zt-1)-1; w = max([q[2] for q in holes if q[0] < x < q[1]], default=0); gaps = [(sy-5.4, sy+5.4) for sx, sy in spots if abs(sx-x) < 5.6]
        runs = [(-h, -w), (w, h)] if w else [(-h, h)]
        for a, b in gaps: runs = [r for p, q in runs for r in ((p, min(q, a)), (max(p, b), q)) if r[1]-r[0] > 1]
        for a, b in runs: out += [bb(x-.25, x+.25, a, b, zt-d, zt), bb(x-.25, x+1.2, a, b, zt-d, zt-d+.3)]
    add(layer, name, 'bulkhead', *out)
beams(np.r_[np.arange(160, 262, FR), fx[~er]], lambda x: 138.2, holes_m, 'main deck', 'deck beams', BOOBY); beams(fx[er], lambda x: 138.2, holes_m, 'main deck', 'deck beams', d=1.1)      # shallow over the gallery, for headroom
beams(fx[~er], lambda x: tween_z(x)-.8, [(a, b, HW+1) for a, b in tween_hatches], 'tween deck', 'deck beams', hold_mh+[low_store])
for (a, b), (c, d) in zip(main_hatches, tween_hatches):
    for y in (HW+1.4, -HW-1.4):
        add('main deck', 'hatch girders', 'bulkhead', bb(a, b, y-.4, y+.4, 133.5, 138.2)); zt = tween_z((c+d)/2); add('tween deck', 'hatch girders', 'bulkhead', bb(c, d, y-.4, y+.4, zt-5, zt-.8))
        for x in (c, d): add('tween deck', 'pillars', 'steel', rod((x, y, tween_z(x)), (x, y, 134), 1.05, 12)); add('holds', 'pillars', 'steel', rod((x, y, tank_top(x)), (x, y, tween_z(x)-4), 1.3, 12))
def lining():
    """The plating seen from inside, painted grey."""
    V, F = [], []
    for xs, zs in ((np.linspace(158, 262, 22), np.linspace(108, 138.1, 9)), (np.r_[np.linspace(262, 420, 26), np.linspace(430, 1340, 20), np.linspace(1350, 1530, 24)], np.r_[np.linspace(4, 40, 9), np.linspace(47, 138.1, 13)]), (np.linspace(1530, 1592, 14), np.linspace(67, 138.1, 9))):
        for s in (1, -1):
            k = len(V); n = len(zs)
            for x in xs: V += [(x, s*max(.02, half(x, z)-.6), z) for z in zs]
            for i in range(len(xs)-1):
                for j in range(n-1): p = k+i*n+j; F += [(p, p+1, p+n), (p+1, p+n+1, p+n)]
    return trimesh.Trimesh(V, F, process=False)
add('hull', 'inner plating', 'bulkhead', lining())
# spar ceiling: battens that keep cargo off the plating
out = []
for x0, x1 in ((275, 419), (424, 585), (926, 1091), (1097, 1259), (1265, 1415)):
    for z in (30, 45, 60, 75, 90):
        xs = np.linspace(x0, x1, 9)
        for s in (1, -1):
            for p, q in zip(xs, xs[1:]):
                a, b = half(p, z)-2.7, half(q, z)-2.7
                V = [(x, s*(y-t), z+h) for x, y in ((p, a), (q, b)) for t, h in ((0, 0), (0, 3), (.6, 3), (.6, 0))]; out.append(trimesh.Trimesh(V, [(1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)], process=False))
add('holds', 'cargo battens', 'wood', *out)

# ---------------------------------------------------------------- ways down
def companion(x, y, z1, z0):
    """Booby hatch: a steel hood over a ladderway, its doorway facing the ship's side. Assumed; the drawing shows no way into the holds from the deck."""
    W, H = 6.2, 23; sg = 1
    add('main deck', 'booby hatches', 'white', bb(x-W, x-W+.5, y-6, y+6, 139, 139+H), bb(x+W-.5, x+W, y-6, y+6, 139, 139+H), bb(x-W, x+W, y-6, y-5.5, 139, 139+H), bb(x-W-.6, x+W+.6, y-6.6, y+6.8, 139+H, 139+H+.8), bb(x-W, x+W, y+5.6, y+6, 139, 140.4))
    d = bb(x+W, x+W+.6, y+6, y+17.4, 140.6, 139+H-.6); add('main deck', 'booby hatches', 'white', turn(d, -25, (x+W, y+6, 0))); add('main deck', 'booby hatches', 'metal', rod((x-W, y-6.6, 146), (x+W, y-6.6, 146), .3, 6))
    add('main deck', 'hold ladders', 'steel', ladder(x, y+R_HOLE-.5, z0, 139, (0, 1), w=4.6)); cage_lamp('main deck', x, y-5.4, 158, (0, 1, 0))
for x, y in BOOBY: companion(x, y, 139, tween_z(x))
def manhole(x, y, z0):
    z = tween_z(x); add('tween deck', 'open manholes', 'steel', B.prism(B.LineString([(x, y), (x+.01, y)]).buffer(R_HOLE+.7, 20).difference(B.LineString([(x, y), (x+.01, y)]).buffer(R_HOLE, 20)), z-1.6, z+.9))
    lid = rod((x, y, z), (x, y, z+.7), R_HOLE+.6, 20); lid.apply_translation((0, 0, .4)); turn(lid, 100, (x, y-R_HOLE-.9, z+.9), (1, 0, 0)); add('tween deck', 'open manholes', 'steel', lid)
    add('holds', 'hold ladders', 'steel', ladder(x, y+R_HOLE-.5, z0, z, (0, 1), w=4.6))
for x, y in hold_mh:
    zb0 = tz(x) if x < 700 else tank_top(x); zt0 = tween_z(x)-1.6; R = 5.8  # a 40-inch steel trunk round the ladder, open at the foot
    a = np.linspace(0, 2*math.pi, 21); add('holds', 'ladder trunks', 'steel', B.wall([(x+R*math.cos(q), y+R*math.sin(q)) for q in a], zb0+27, zt0, .4)); a = np.linspace(-.1*math.pi, 1.1*math.pi, 13); add('holds', 'ladder trunks', 'steel', B.wall([(x+R*math.cos(q), y+R*math.sin(q)) for q in a], zb0, zb0+27, .4))
    if x < 700:                                                           # lands on the tunnel, then a short ladder down its side
        manhole(x, y, tz(x)); add('holds', 'hold ladders', 'steel', ladder(x-12, 12.6, tank_top(x), tz(x), (0, -1), w=4.6))
    else: manhole(x, y, tank_top(x))
manhole(*low_store, 66.8)

# ---------------------------------------------------------------- engine and boiler room
FL = 9.0; A, C = 80.6+LIFT, 44.0+LIFT                                               # floor plates; cylinder and middle platforms
fl = B.outline(FL, 1.2, 706.4, 922.6); add('holds', 'engine room floor plates', 'plate', B.prism(fl, FL-.5, FL))
for z, holes in ((A, [(748, -44.8, 776.5, -36.2)]), (C, [(752, -33.8, 779, -25.2)])):
    n = 'cylinder platform' if z == A else 'middle platform'; yi = 20.2 if z == A else 17.5
    tread(712, 815, -46, -yi, z, 'machinery', n, holes); tread(712, 815, yi, 46, z, 'machinery', n); tread(706.4, 719.6, -46, 46, z, 'machinery', n)
    r = [(815, -20.5, z), (815, -46, z), (706.6, -46, z)]; add('machinery', 'platform rails', 'white', rail(r, 11, 11), rail([(706.6, 46, z), (815, 46, z), (815, 20.5, z)], 11, 11))
    for x in (712, 748, 782, 814):
        for s in (1, -1): add('machinery', 'platform rails', 'steel', rod((x, s*45.5, FL), (x, s*45.5, z-.5), .7, 8)) if z == A else None
    if z == C: add('machinery', 'platform rails', 'white', rail([(720, 18.2, z), (806, 18.2, z)], 11, 12), rail([(806, -18.2, z), (720, -18.2, z)], 11, 12))
add('machinery', 'platform rails', 'white', rail([(776.5, -44.8, A), (748, -44.8, A), (748, -36.2, A), (776.5, -36.2, A)], 11, 9), rail([(752, -25.2, C), (779, -25.2, C), (779, -33.8, C), (752, -33.8, C)], 11, 9))
add('machinery', 'engine room ladders', 'steel', stairs((752, 116.9), (776, A), (-33, -26), 17), stairs((776, A), (752, C), (-44, -37), 17), stairs((752, C), (777, FL+LIFT), (-33, -26), 16))
add('machinery', 'engine room ladders', 'white', rail([(752, -51.6, 116.9), (752, -34, 116.9)], 10, 9), rail([(752, -25, 116.9), (752, -7.2, 116.9), (722, -7.2, 116.9)], 10, 9))
_n = {k: len(v) for k, v in B.parts.items()}                              # from here to the condenser, heights are for the engine as drawn
# engine: triple expansion, over the drawn blocks. Cylinders HP, IP, LP from forward to aft
for k, (x, r) in enumerate(((793.9, 9.5), (766.2, 11.5), (738.5, 13))):
    for s in (1, -1): add('machinery', 'cylinder lagging', 'lagging', lathe([(0, 0), (r, 0), (r, 17.4), (0, 17.4)], (x, s*(22.6-r), 62.4), n=24)); add('machinery', 'cylinder lagging', 'brass', *[lathe([(r+.15, 0), (r+.15, .9)], (x, s*(22.6-r), z), n=24) for z in (66, 75.5)])
    r = (6.6, 8.6, 13)[k]                                                 # covers follow the bores in drive.py
    add('machinery', 'cylinder heads', 'engine', lathe([(r+1.5, 0), (r+1.5, 1.6), (r-1.5, 1.8), (r-2.5, 3.2), (0, 3.6)], (x, 0, 80.6), n=24)); add('machinery', 'cylinder heads', 'metal', *[rod((x+(r+.4)*math.cos(a), (r+.4)*math.sin(a), 82), (x+(r+.4)*math.cos(a), (r+.4)*math.sin(a), 83.1), .45, 6) for a in np.arange(14)*2*math.pi/14])
    add('machinery', 'crosshead guides', 'engine', *[bb(x-2.6, x+2.6, s*9.5, s*12.2, 30, 60) for s in (1, -1)])
    add('machinery', 'main bearings', 'brass', *[bb(x+q-2, x+q+2, -4.5, 4.5, 21, 27.4) for q in (-11.4, 11.4)])
add('machinery', 'valve gear', 'metal', rod((724, 18.6, 39), (802, 18.6, 39), 1, 8))
add('machinery', 'engine', 'copper', pipe([(752, -21, 70), (752, -24.5, 73), (766, -24.5, 73)], 1.6, 10), pipe([(780, 21, 70), (780, 25.5, 74), (766, 25.5, 74), (766, 22, 70)], 1.6, 10))
# starting platform, starboard side
add('machinery', 'starting platform', 'redlead', wheel((790, -23.5, 27), 5.4), wheel((772, -22.6, 24), 3.6)); add('machinery', 'starting platform', 'steel', rod((790, -23.5, 27), (790, -17, 27), .7, 8), rod((772, -22.6, 24), (772, -17, 24), .6, 8), *[rod((782+k*2.6, -20.4, 18), (782+k*2.6, -21.6+k*.5, 33), .4, 6) for k in range(3)], bb(780, 790, -21.6, -19.4, 14, 18))
add('machinery', 'gauge board', 'furniture', bb(745, 769, -20.7, -19.9, 32, 41.5)); add('machinery', 'gauge board', 'dials', *[dial((748.6+k*5.6, -20.85, 37), (0, -1, 0), 2.5, 'br') for k in range(4)]); add('machinery', 'gauge board', 'brass', *[pipe([(748.6+k*5.6, -20.3, 34.5), (748.6+k*5.6, -20.3, 27), (748.6+k*5.6, -17, 26)], .25, 5) for k in range(4)])
add('machinery', 'engine telegraph', 'brass', rod((800, -24.5, FL), (800, -24.5, 21), 1.3, 12), lathe([(0, -1.6), (4.4, -1.6), (4.4, 1.6), (0, 1.6)], (800, -24.5, 25.4), 'y', 20)); add('machinery', 'engine telegraph', 'dials', dial((800, -26.25, 25.4), (0, -1, 0), 4.1, 'tr')); add('machinery', 'engine telegraph', 'metal', rod((800, -24.5, 29.6), (800, -24.5, 60), .3, 6))
add('machinery', 'engine room clock', 'dials', dial((707, -35, 66), (1, 0, 0), 4.2, 'tl')); add('machinery', 'engine room clock', 'brass', lathe([(4.6, 0), (4.6, .8), (4.2, .9)], (706.1, -35, 66), 'x', 20))
for k_, v_ in B.parts.items():
    for m_ in v_[_n.get(k_, 0):]: m_.apply_translation((0, 0, LIFT))
add('machinery', 'engine seat', 'engine', bb(722, 803, -18.6, 18.6, FL-.5, 19.4), *[bb(x-.5, x+.5, s*18.6, s*24, FL-.2, 18.4) for x in range(724, 804, 13) for s in ((1, -1) if x < 742 or x > 806 else (1,))])
PL = FL+LIFT; tread(744, 808, -38, -19.9, PL, 'machinery', 'starting platform floor'); add('machinery', 'engine room ladders', 'steel', stairs((-38, PL), (-49, FL), (794, 804), 4, 'y'))
add('machinery', 'platform rails', 'white', rail([(744, -20.6, PL), (744, -38, PL), (794, -38, PL)], 11, 11), rail([(804, -38, PL), (808, -38, PL), (808, -20.6, PL)], 11, 9)); add('machinery', 'platform rails', 'steel', *[rod((x, -37.4, FL), (x, -37.4, PL-.5), .7, 8) for x in (745, 766, 787, 807)])
# condenser and pumps, port side
add('machinery', 'condenser', 'engine', lathe([(0, 0), (9.6, 0), (9.6, 2), (10.6, 2), (10.6, 3), (9.4, 3), (9.4, 63), (10.6, 63), (10.6, 64), (9.6, 64), (8, 67), (0, 68)], (730, 33, 25), 'x', 24), *[bb(x, x+3, 25, 41, FL, 18) for x in (740, 785)])
add('machinery', 'condenser', 'lagging', pipe([(748, 19, 66+LIFT), (748, 33, 64+LIFT), (748, 33, 34)], 4.2, 16))
for k, x in enumerate((742, 756, 770, 784)):
    add('machinery', 'pumps', 'engine', lathe([(3.4, 0), (3.4, 2), (2.6, 2.4), (2.6, 12), (3.2, 12), (3.2, 13.4), (1.2, 14), (1.2, 18), (2.7, 18.4), (2.7, 28), (3.1, 28), (3.1, 29.4), (0, 30)], (x, 58, FL), n=14)); add('machinery', 'pumps', 'steel', rod((x, 58, 23), (x, 58, 27), .5, 8), pipe([(x, 58, 14), (x, 64, 14), (x, 64, 30), (x, 68, 34)], .9, 8), rod((x-2.2, 58, 21), (x-2.2, 58, 28), .35, 5), rod((x+2.2, 58, 21), (x+2.2, 58, 28), .35, 5)); add('machinery', 'pumps', 'dials', dial((x, 54.9, 33), (0, -1, 0), 1.5, 'br'))
# dynamos and switchboard
for x in (786, 806):
    x += 6; add('machinery', 'dynamos', 'metal', bb(x-9, x+9, 60.5, 68, FL, 12.5)); add('machinery', 'dynamos', 'engine', lathe([(0, -7), (3.2, -7), (3.2, -5), (5.2, -4.4), (5.2, 3), (3.2, 4), (0, 4)], (x, 64, 18.4), 'x', 18)); add('machinery', 'dynamos', 'copper', lathe([(2, 4), (2, 7)], (x, 64, 18.4), 'x', 14)); add('machinery', 'dynamos', 'metal', lathe([(0, 7.2), (4.8, 7.2), (4.8, 8.6), (0, 8.6)], (x, 64, 18.4), 'x', 18))
add('machinery', 'switchboard', 'black', bb(707.6, 708.6, 28, 58, 13, 38)); add('machinery', 'switchboard', 'metal', *[bb(706.4, 708.2, y-.5, y+.5, FL, 40) for y in (28.5, 38, 48, 57.5)]); add('machinery', 'switchboard', 'dials', *[dial((708.75, y, 33.5), (1, 0, 0), 2.1, 'br') for y in (32, 38, 48, 54)])
add('machinery', 'switchboard', 'copper', *[bb(708.6, 709.6, y+q-.3, y+q+.3, 19, 26.5) for y in (33, 39.5, 46.5, 53) for q in (-1.1, 1.1)]); add('machinery', 'switchboard', 'black', *[rod((709.6, y, 26), (711.4, y, 27), .5, 6) for y in (33, 39.5, 46.5, 53)]); add('machinery', 'switchboard', 'brass', rail([(713.5, 28, FL), (713.5, 58, FL)], 11, 10))
# workbench, starboard
add('machinery', 'workbench', 'wood', bb(735, 795, -69, -60, 18.6, 20)); add('machinery', 'workbench', 'steel', *[bb(x, x+1.4, y, y+1.4, FL, 18.6) for x in (736, 764, 792) for y in (-68.5, -62)], bb(735, 795, -69.4, -69, 20, 34))
add('machinery', 'workbench', 'metal', bb(745, 749, -63, -58.6, 20, 23.5), bb(745, 749, -58.2, -56.6, 20.6, 23.5), rod((747, -61, 21.6), (747, -54.6, 21.6), .45, 8), rod((745, -54.9, 21.6), (749, -54.9, 21.6), .2, 5), *[rod((755+k*3.4, -68.7, 24), (755+k*3.4, -68.7, 31-(k % 3)*1.6), .3+.12*(k % 2), 6) for k in range(10)], *[bb(754.4+k*3.4, 755.8+k*3.4, -68.9, -68.2, 31-(k % 3)*1.6, 32-(k % 3)*1.6) for k in range(10)])
add('machinery', 'workbench', 'redlead', bb(770, 777, -67, -62.5, 20, 23), lathe([(1, 0), (1.7, 0), (1.5, 2.6), (.3, 4.6), (.2, 6.4)], (782, -65, 20), n=10)); add('machinery', 'workbench', 'brass', lathe([(1.4, 0), (1.4, 2), (.4, 3.4), (.25, 6)], (786, -64, 20), n=10))
# tunnel door
add('holds', 'tunnel door', 'steel', *[bb(706.2, 707.2, a, b, c, d) for a, b, c, d in ((2, 3.2, FL, 32.7), (11.4, 12.6, FL, 32.7), (2, 12.6, 31.5, 32.7))], bb(707.2, 708, 13, 21.6, FL, 31.4)); add('holds', 'tunnel door', 'metal', wheel((709, 17.2, 21), 2.4, 'x'))
# boilers, oil fired: the drawing has tanks and no bunkers. Each front has the four furnaces drawn, facing the middle aisle
for y, s in ((12, -1), (-16.1, 1)):
    f = lambda d: y+s*d
    add('machinery', 'boiler fronts', 'boiler', bb(826, 895, y, f(.8), 12, 72)); add('machinery', 'boiler fronts', 'metal', *[bb(826, 895, y, f(1.3), z, z+1.2) for z in (33, 49, 70)], bb(826, 895, f(.8), f(1.5), 58, 58.8), *[bb(x-6.5, x+6.5, f(.8), f(1.6), 52, 66) for x in (836.9, 852.5, 868.2, 883.8)], *[rod((x-5, f(2), 59), (x+5, f(2), 59), .3, 5) for x in (836.9, 852.5, 868.2, 883.8)])
    for x in (836.9, 852.5, 868.2, 883.8):
        add('machinery', 'furnace fronts', 'metal', lathe([(6.2, 0), (6.2, 1.2), (5, 1.5), (5, 2.4), (2.2, 3), (2.2, 4.4), (0, 4.4)] if s > 0 else [(6.2, 0), (6.2, -1.2), (5, -1.5), (5, -2.4), (2.2, -3), (2.2, -4.4), (0, -4.4)], (x, y, 22.9), 'y', 18), rod((x+4, f(1.6), 27), (x+5.4, f(3.6), 28), .3, 6)); add('machinery', 'furnace fronts', 'lampglass', rod((x-3.2, f(2.3), 26.2), (x-3.2, f(2.6), 26.2), .55, 10))
        add('machinery', 'fuel oil pipes', 'brass', pipe([(x, f(4.4), 22.9), (x, f(4.8), 15), (x, f(2.4), 13)], .35, 6), wheel((x+1.6, f(4.9), 17), .9, r=.16, spokes=2))
    add('machinery', 'fuel oil pipes', 'copper', pipe([(826, f(2.4), 13), (903, f(2.4), 13), (906, f(-14), 13), (908, f(-14), 20)], .8, 8))
    for x in (844.7, 876): add('machinery', 'gauge glasses', 'brass', rod((x, f(2), 38), (x, f(2), 40), .7, 8), rod((x, f(2), 46), (x, f(2), 48), .7, 8), rod((x, y, 39), (x, f(2), 39), .4, 6), rod((x, y, 47), (x, f(2), 47), .4, 6)); add('machinery', 'gauge glasses', 'glass', rod((x, f(2), 40), (x, f(2), 46), .4, 8))
    add('machinery', 'boiler gauges', 'dials', *[dial((x, f(1.7), 44), (0, s, 0), 2.6, 'br') for x in (860.3,)]); add('machinery', 'boiler gauges', 'brass', lathe([(2.9, 0), (2.9, s*1.6)], (860.3, y, 44), 'y', 18))
    add('machinery', 'oil burner pumps', 'engine', lathe([(3, 0), (3, 1.6), (2.2, 2), (2.2, 10), (2.8, 10.4), (2.8, 18), (0, 19)], (909, f(-16), FL), n=12), lathe([(4.5, 0), (4.5, 22), (3, 24), (0, 24.4)], (914, f(-30), FL), n=14)); add('machinery', 'oil burner pumps', 'lagging', lathe([(4.2, 2), (4.7, 2), (4.7, 20), (4.2, 20)], (914, f(-30), FL), n=14))
    # lagged crown and mountings
    yc = 35.2 if s < 0 else -37; add('machinery', 'boiler mountings', 'brass', lathe([(1.5, 0), (1.5, 3), (2.4, 3.4), (1.2, 7), (.4, 8)], (872, yc, 74.2), n=12), wheel((872, yc, 83), 2, 'z', .25)); add('machinery', 'boiler mountings', 'lagging', pipe([(860, yc, 74), (860, yc, 88), (812, yc*.9, 98), (806, yc*.55, 84+LIFT)], 2.4, 12))
add('machinery', 'main steam pipe', 'lagging', pipe([(806, -20, 95), (806, 19, 95)], 2.6, 12), pipe([(806, -9, 95), (800, -9, 95), (797, -9, 91)], 2.2, 12))
for y in (66, 63, -66): add('machinery', 'pipe runs', 'lagging', pipe([(708, y, 104), (920, y, 104)], 1.3, 10))
for y, m in ((69.5, 'copper'), (-69.5, 'steel'), (-63, 'redlead')): add('machinery', 'pipe runs', m, pipe([(708, y, 108), (900, y, 108), (906, y, 104), (906, y, 14)], .7, 8))
add('machinery', 'fire extinguishers and buckets', 'redlead', *[lathe([(1.5, 0), (2.2, 4.6), (2, 4.6)], (709 if k < 3 else 917, -50-6*k if k < 3 else 40-k*6, 24), n=10) for k in range(6)], lathe([(2, 0), (2, 8), (.6, 9.4), (.6, 10.4)], (709, -26, FL+4), n=12))
for x, y, z in ((733, -33, 51), (775, -52, 52), (733, 52, 52), (780, 52, 52), (712, 0, 52), (770, -33, 88), (770, 33, 88), (860, -2, 78), (836, -2, 78), (890, -2, 78), (910, 40, 60), (910, -40, 60), (735, -40, 113), (735, 60, 113), (880, 62, 113), (880, -62, 113)):
    cage_lamp('machinery', x, y, z, (0, 0, -1), 'engine')
    if (y, z) in ((-2, 78), (40, 60), (-40, 60)): add('machinery', 'lamp cords', 'wire', rod((x, y, z), (x, y, 138), .2, 5))
# shaft tunnel: bearings, lamps, a duckboard
for x in range(290, 700, 46):
    zc = SHAFT; zt = tank_top(x); add('holds', 'shaft bearings', 'engine', bb(x-4, x+4, -3.4, 3.4, zt, zc-1), lathe([(3, -3.6), (3, 3.6)], (x, 0, zc), 'x', 12), bb(x-3.6, x+3.6, -3.4, 3.4, zc-1.4, zc+.4)); add('holds', 'shaft bearings', 'brass', rod((x, 0, zc+2.6), (x, 0, zc+4.2), .7, 8))
for x in range(300, 700, 62): cage_lamp('holds', x, 11.3, min(33, tz(x)-5), (0, -1, 0), 'tunnel')
add('holds', 'tunnel duckboard', 'wood', *[B.prism(B.sbox(262+k*20, 5, 281.5+k*20, 10.5), 0, .5, lambda x: tank_top(x)+.05) for k in range(22)])

# ---------------------------------------------------------------- cargo
def free(x0, x1, y0, y1, keep):
    return all(x1 <= a or x0 >= b or y1 <= c or y0 >= d for a, b, c, d in keep)
def drum(x, y, z, mat, layer, name='fuel drums'):
    p = [(0, 9.7), (3.05, 9.7), (3.3, 10), (3.3, 6.8), (3.55, 6.6), (3.3, 6.4), (3.3, 0)] if layer == 'hatch covers' else [(0, 9.7), (3.05, 9.7), (3.3, 10), (3.3, 0)]
    add(layer, name, mat, lathe(p[::-1], (x, y, z), n=12))
def case(x0, x1, y0, y1, z0, z1, layer, name='packing cases', k=None):
    k = k or rnd.choice(['tl', 'tl', 'tr', 'bl', 'br']); add(layer, name, 'crates', crate(x0, x1, y0, y1, z0, z1, k, rnd.choice(['tl', 'br', k])))
def stow(x0, x1, y0, y1, zf, layer, size, tiers, keep, kind='case', prob=1.0, sides=(1, -1)):
    """Fill the floor between |y| = y0 and y1 with stacks, wherever they fit inside the hull and clear of ladders and aisles."""
    a, b, c = size; x = x0
    while x+a <= x1:
        for s in sides:
            y = y0
            while y+b <= y1:
                p, q = sorted((s*y, s*(y+b))); h = tiers if isinstance(tiers, int) else rnd.randint(*tiers); z = max(zf(x), zf(x+a))
                for t in range(h):
                    zz = z+t*c
                    if min(half(x, zz), half(x+a, zz)) < y+b+3.2 or not free(x, x+a, p, q, keep) or rnd.random() > prob: break
                    j = lambda: rnd.uniform(-.35, .35); u, w = x+j(), p+j()
                    if kind == 'case': case(u+.2, u+a-.3, w+.2, w+b-.3, zz, zz+c-.05, layer)
                    elif kind == 'drum': drum(x+a/2, (p+q)/2, zz, rnd.choice(['redlead', 'dado', 'metal', 'redlead']), layer)
                    elif kind == 'sack': add(layer, 'sacks', 'canvas', turn(soft(x, x+a, p, q, zz-.3, zz+c), rnd.uniform(-6, 6), (x+a/2, (p+q)/2, 0)))
                    elif kind == 'bale': add(layer, 'canvas bales', 'tarp', soft(x, x+a, p, q, zz, zz+c)); add(layer, 'canvas bales', 'rope', *[bb(x+f*a-.2, x+f*a+.2, p-.05, q+.05, zz+.1, zz+c+.05) for f in (.28, .72)])
                y += b
        x += a
def bigcase(x0, x1, y0, y1, z0, z1, layer, name, mark='tl', step=16):
    """Long timber case on bearers, battened, with the expedition's stencil on each side."""
    add(layer, name, 'wood', bb(x0, x1, y0, y1, z0+1, z1)); out = []
    for x in np.linspace(x0+.8, x1-.8, max(2, round((x1-x0)/step)+1)): out += [bb(x-.8, x+.8, y0-.5, y0, z0+1, z1), bb(x-.8, x+.8, y1, y1+.5, z0+1, z1), bb(x-.8, x+.8, y0-.5, y1+.5, z1, z1+.5), bb(x-1, x+1, y0, y1, z0, z0+1)]
    for z in (z0+1, z1-1.6): out += [bb(x0, x1, y0-.5, y0, z, z+1.6), bb(x0, x1, y1, y1+.5, z, z+1.6)]
    add(layer, name, 'wood', *out); h = min(z1-z0-4.5, 14); c = (x0+x1)/2
    add(layer, name, 'crates', panel((c-h/2, y0-.56, z0+2.8), (h, 0, 0), (0, 0, h), mark), panel((c+h/2, y1+.56, z0+2.8), (-h, 0, 0), (0, 0, h), mark))
def sledge(x, y, z, L=40, w=7, layer='tween deck', tilt=0):
    m, zt = [], z+3
    for s in (1, -1):
        p = [(x, y+s*w/2, z+.3), (x+L*.86, y+s*w/2, z+.3), (x+L*.94, y+s*w/2, z+1.6), (x+L, y+s*w/2, z+4.6)]; m += [bb(min(a[0], b[0]), max(a[0], b[0]), a[1]-.5, a[1]+.5, a[2]-.3, a[2]+.2) if a[2] == b[2] else rod(a, b, .4, 6) for a, b in zip(p, p[1:])]
        m += [rod((x+f*L, y+s*w/2, z), (x+f*L, y+s*w/2, zt), .3, 5) for f in (.05, .25, .45, .65, .83)]+[rod((x, y+s*w/2, zt), (x+L*.86, y+s*w/2, zt), .32, 5), rod((x+L*.86, y+s*w/2, zt), (x+L, y+s*w/2, z+4.6), .3, 5)]
    m += [bb(x+f*L, x+f*L+1.4, y-w/2, y+w/2, zt, zt+.35) for f in np.linspace(.02, .84, 11)]+[rod((x+L, y-w/2, z+4.6), (x+L, y+w/2, z+4.6), .35, 6)]
    m = trimesh.util.concatenate(m)
    if tilt: turn(m, tilt, (x, y-w/2, z), (1, 0, 0))
    add(layer, 'dog sledges', 'spar', m)
K = {k: [] for k in 'lt'}
lt = lambda x: tween_z(x)+.05                                            # the holds themselves are filled by cargo.py
for x in (844.7, 876):
    for y, s in ((10.9, -1), (-15, 1)): cage_lamp('machinery', x, y, 52, (0, s, 0), 'engine')

# ---------------------------------------------------------------- reefer space, refrigeration, stores, chain locker, steering flat
zr = tween_z(640)
def carcass(x, y, z): m = lathe([(0, 0), (1.1, -.4), (1.5, -4), (2.5, -9), (2.3, -13), (1.2, -16), (0, -17)], (x, y, z), n=8); m.vertices[:, 1] = y+(m.vertices[:, 1]-y)*.7; return turn(m, rnd.uniform(-20, 20), (x, y, 0))
for y in (-62, -50, -38, 38, 50, 62):
    add('tween deck', 'meat rails', 'steel', rod((600, y, 132), (696, y, 132), .6, 8), *[rod((x, y, 132), (x, y, 136), .4, 6) for x in (601, 632, 664, 695)])
    for x in np.arange(606, 692, 9.5):
        if rnd.random() < .82: add('tween deck', 'hanging carcasses', 'canvas', carcass(x, y, 130)); add('tween deck', 'meat rails', 'metal', rod((x, y, 129), (x, y, 132.6), .2, 5))
add('tween deck', 'cooling pipes', 'white', *[rod((592, s*(half(640, 120)-3.4), z), (701, s*(half(640, 120)-3.4), z), .7, 8) for s in (1, -1) for z in np.arange(108, 132, 3)])
for x, y in ((620, 30), (620, -30), (680, 44), (680, -44)): cage_lamp('main deck', x, y, 137.8, (0, 0, -1), 'hold')
rx = 688                                                                  # refrigeration room, 667 to 705 and 24 either side
add('tween deck', 'refrigeration machine', 'engine', bb(680, 702, -14, -2, zr, zr+4), lathe([(3.4, 0), (3.4, 11), (4, 11), (4, 12.4), (0, 13)], (686, -8, zr+4), n=14), lathe([(3.4, 0), (3.4, 11), (4, 11), (4, 12.4), (0, 13)], (695, -8, zr+4), n=14)); add('tween deck', 'refrigeration machine', 'redlead', wheel((690.5, 0.6, zr+11), 8, 'y', .7, 3)); add('tween deck', 'refrigeration machine', 'steel', rod((690.5, -8, zr+11), (690.5, .6, zr+11), .8, 8))
add('tween deck', 'refrigeration machine', 'white', *[pipe([(676, -23, zr+6+k*2.6), (703, -23, zr+6+k*2.6)], .6, 8) for k in range(9)], pipe([(686, -8, zr+17), (686, -8, zr+26), (703, -8, zr+26), (703, -23, zr+28)], .8, 8)); add('tween deck', 'refrigeration machine', 'dials', *[dial((704.9, y, zr+20), (-1, 0, 0), 2, 'br') for y in (6, 11, 16)]); add('tween deck', 'refrigeration machine', 'lagging', lathe([(0, 0), (5, 0), (5, 18), (3, 20), (0, 20)], (697, 16, zr), n=16)); cage_lamp('main deck', 686, 8, 137.8, (0, 0, -1), 'store')
# bosun's store, tween, 1432 to 1540
zb = tween_z(1480)
def shelves(x0, x1, y0, y1, z, layer, n=3):
    add(layer, 'store shelves', 'wood', *[bb(x0, x1, y0, y1, z+4+k*8, z+4.5+k*8) for k in range(n)], *[bb(x-.5, x+.5, y, y+1, z, z+6+8*(n-1)+6) for x in np.linspace(x0+.5, x1-.5, 3) for y in (y0, y1-1)])
def tins(x0, x1, y, z, layer):
    x = x0+1.8
    while x < x1-1.5: r = rnd.choice([1.1, 1.4, 1.7]); m = rnd.choice(['redlead', 'white', 'dado', 'metal', 'buff']); add(layer, 'paint tins', m, lathe([(0, 0), (r, 0), (r, r*2.1), (r*.85, r*2.2), (0, r*2.2)], (x, y+rnd.uniform(-.8, .8), z), n=10)); x += 2*r+rnd.uniform(.3, 1.6)
for s in (1, -1):
    x0, x1 = 1446, 1486; yo = min(half(x1, zb), half(x1, zb+4))-3.5; a, b = sorted((s*yo, s*(yo-7))); shelves(x0, x1, a, b, zb, 'tween deck')
    for k in range(3): tins(x0+1, x1-1, (a+b)/2, zb+4.5+8*k, 'tween deck')
for x, y in ((1450, -10), (1462, -12), (1450, 4), (1463, 3), (1522, -10), (1524, 8)): add('tween deck', 'rope coils', 'rope', coil(x, y, zb, rnd.uniform(4.6, 5.6), rnd.uniform(3, 7)))
for k in range(8): x = 1500+k*4.6; add('tween deck', 'cargo blocks', 'spar', lathe([(0, -.9), (1.7, -.7), (1.9, 0), (1.7, .7), (0, .9)], (x, -12+0, zb+24-(k % 2)*3), 'y', 12)); add('tween deck', 'cargo blocks', 'metal', rod((x, -12, zb+25.8-(k % 2)*3), (x, -12, 135.6), .25, 5), ring((x, -12, zb+26-(k % 2)*3), .8, .25, 8, axis='y', k=4))
add('tween deck', 'cargo blocks', 'steel', rod((1497, -12, 135.6), (1536, -12, 135.6), .5, 6))
for x, y in ((1470, 0), (1518, 2)): cage_lamp('main deck', x, y, 137.8, (0, 0, -1), 'store')
zl = 66.8; add('holds', 'rope coils', 'rope', *[coil(x, y, zl, 5.4, 6) for x, y in ((1450, -14), (1464, -16), (1478, -14), (1450, 0), (1462, 0))]); stow(1444, 1500, 16, 60, lambda x: zl, 'holds', (12, 11, 10), (1, 2), [(1490, 1512, 4, 24)], sides=(1,)); add('holds', 'spare anchor chain', 'metal', chain([(1512, -8, zl+.6), (1530, -6, zl+.6), (1530, 0, zl+.6), (1514, -1, zl+.6), (1514, 4, zl+.6), (1532, 6, zl+.6)])); cage_lamp('tween deck', 1486, 0, tween_z(1486)-1.2, (0, 0, -1), 'store')
# chain locker, between the bulkheads at 1540 and 1552.7
for s in (1, -1):
    zf = 67; ms = []
    for k in range(38): a, r = rnd.uniform(0, 6.28), rnd.uniform(0, 1); ms.append(link((1546.3+4*r*math.cos(a), s*(9+6*r*math.sin(a)), zf+2+9*(1-r)+rnd.uniform(0, 1)), (math.cos(3*a), math.sin(3*a), rnd.uniform(-.4, .4)), (.2, .1, 1)))
    add('holds', 'anchor chain', 'metal', *ms, chain([(1546.3, s*9.5, zf+10), (1546.3, s*9.5, 138)]))
# steering flat, 153 to 205
zs_ = 107.95; add('tween deck', 'steering gear', 'metal', rod((163.6, 0, 96), (163.6, 0, zs_+16), 2.6, 18), lathe([(3.6, 0), (3.6, 5)], (163.6, 0, zs_+7), n=16)); add('tween deck', 'steering gear', 'engine', B.prism(B.Polygon([(163.6, -3)]+[(163.6+17*math.cos(a), 17*math.sin(a)) for a in np.linspace(-.95, .95, 16)]+[(163.6, 3)]).difference(B.Polygon([(168, -1.2)]+[(163.6+13.6*math.cos(a), 13.6*math.sin(a)) for a in np.linspace(-.7, -.1, 6)])).difference(B.Polygon([(168, 1.2)]+[(163.6+13.6*math.cos(a), 13.6*math.sin(a)) for a in np.linspace(.7, .1, 6)])), zs_+8, zs_+11))
add('tween deck', 'steering gear', 'engine', bb(183, 194, -11, 11, zs_, zs_+5), *[lathe([(0, 0), (3, 0), (3, 10), (3.6, 10), (3.6, 11), (0, 11)], (188.5, s*15.5-5.5*0+(0 if s > 0 else -11)-(5.5 if s > 0 else -5.5), zs_+9), 'y', 14) for s in (1, -1)], bb(184.5, 192.5, -12, 12, zs_+4, zs_+7)); add('tween deck', 'steering gear', 'steel', rod((188.5, -10, zs_+9), (188.5, 10, zs_+9), 1, 10), lathe([(0, 0), (3.6, 0), (3.6, 3), (0, 3)], (181.6, 0, zs_+7.5), n=16), *[rod((181.6, 0, zs_+5), (181.6, 0, zs_+14), 1, 8)])
add('tween deck', 'steering gear', 'lagging', pipe([(188, 6, zs_+13), (188, 6, zs_+27), (204, 10, zs_+27)], 1.1, 8)); add('tween deck', 'emergency hand steering', 'spar', wheel((197.5, -7, zs_+13), 6.4, 'x', .5, 4)); add('tween deck', 'emergency hand steering', 'steel', bb(198, 200, -8.5, -5.5, zs_, zs_+13))
cage_lamp('main deck', 178, 0, 137.8, (0, 0, -1), 'store'); cage_lamp('main deck', 197, 14, 137.8, (0, 0, -1), 'store')

# ---------------------------------------------------------------- open decks
W = 139.0
def winch(x, y, z=W, layer='main deck'):
    n = 'cargo winches'; add(layer, n, 'metal', bb(x-7, x+7, y-7, y-6, z, z+1.6), bb(x-7, x+7, y+6, y+7, z, z+1.6), *[bb(x-6, x+6, y+s*5.6-.5, y+s*5.6+.5, z+1, z+5) for s in (1, -1)], lathe([(0, 0), (2.4, 0), (1.5, 2), (2.4, 4), (0, 4)], (x-1, y+7, z+6), 'y', 12), lathe([(0, -4), (2.4, -4), (1.5, -2), (2.4, 0), (0, 0)], (x-1, y-7, z+6), 'y', 12))
    add(layer, n, 'dado', *[bb(x-3.6, x+1.6, y+s*5.6-.55, y+s*5.6+.55, z+4, z+8.6) for s in (1, -1)], *[rod((x+1, y+s*7.3, z+3.6), (x+6.6, y+s*7.3, z+4.4), 1.4, 10) for s in (1, -1)]); add(layer, n, 'metal', lathe([(4.4, -5), (4.4, -4.3)], (x-1, y, z+6), 'y', 16), lathe([(0, 4.1), (4.6, 4.1), (4.6, 5), (0, 5)], (x-1, y, z+6), 'y', 18), rod((x-1, y-7, z+6), (x-1, y+7, z+6), .8, 8), lathe([(0, 3.9), (2, 3.9), (2, 5), (0, 5)], (x+5, y, z+4), 'y', 12)); add(layer, n, 'rope', lathe([(0, -4.4), (3.2, -4.4), (3.2, 4), (0, 4)], (x-1, y, z+6), 'y', 12))
    add(layer, n, 'brass', rod((x+5, y+3, z+5), (x+5.6, y+3, z+11), .3, 6))
for x, ys in ((421.5, (15, -15)), (577.5, (22, -22)), (1088, (15, -15)), (1258, (15, -15))):
    for y in ys: winch(x if x != 421.5 else 419.5, y)
def bollards(x, y, z, layer='main deck'): add(layer, 'bollards', 'metal', bb(x-6, x+6, y-2, y+2, z, z+.8), *[lathe([(1.6, .8), (1.5, 6), (2.1, 6.4), (2.1, 7), (0, 7.4)], (x+q, y, z), n=12) for q in (-3.4, 3.4)])
for x in (300, 480, 625, 965, 1150, 1320, 1430):
    for s in (1, -1): y = waterline(x, 139)-6.5; bollards(x, s*y, W); add('main deck', 'fairleads', 'metal', bb(x+12, x+20, s*(y+4.4), s*(y+6.2), 149.4, 150.3), *[lathe([(.9, 0), (.7, 1.4), (1, 2.2), (0, 2.4)], (x+q, s*(y+5.4), 150.2), n=8) for q in (13.5, 18.5)])
for s in (1, -1): bollards(172, s*(waterline(172, 139)-9), 158.6, 'castles'); bollards(1508, s*(waterline(1508, 139)-7), fc_deck(1508), 'castles')
add('castles', 'aft capstan', 'metal', lathe([(5, 0), (5, 1.4), (3, 2), (2.2, 5), (2.4, 7), (3.6, 9), (3.4, 10), (0, 10.4)], (205, 0, 158.6), n=18))
# windlass cables and bell
zf = fc_deck(1528.6)
for s in (1, -1):
    hx = 1563; hy = max(6, waterline(hx, 139)-7); zh = fc_deck(hx); top = [(1528.6+8.8*math.sin(a), s*9.5, zf+4.2+8.8*math.cos(a)) for a in np.linspace(-1.5, .9, 7)]
    add('castles', 'anchor cables', 'metal', chain([(1520, s*9.5, zf-.4)]+top+[(1545, s*(9.5*.4+hy*.6), fc_deck(1545)+1.2), (hx-3, s*hy, zh+1.2), (hx, s*hy, zh-.6)]), lathe([(3.6, 0), (3.6, 1), (2.6, 1.6), (2.6, 0)], (hx, s*hy, zh-.1), n=16), bb(1544, 1549, s*(hy*.62+3)-4, s*(hy*.62+3)+1, fc_deck(1546)-.2, fc_deck(1546)+.8)); add('castles', 'windlass gear', 'metal', *[rod((1528.6, s*y0, zf+4.2), (1528.6, s*(y0+1), zf+4.2), 6.6, 18) for y0 in (4.4,)], lathe([(0, 0), (3, 0), (1.9, 2.4), (3, 4.8), (0, 4.8)] if s > 0 else [(0, 0), (3, 0), (1.9, -2.4), (3, -4.8), (0, -4.8)], (1528.6, s*14.8, zf+4.2), 'y', 12)); add('castles', 'windlass gear', 'dado', rod((1516, s*4, zf+3), (1522.5, s*4, zf+3.4), 2, 12))
add('castles', "ship's bell", 'spar', *[bb(1501.4, 1502.6, y-.6, y+.6, fc_deck(1502), fc_deck(1502)+17) for y in (-3.6, 3.6)], bb(1501.2, 1502.8, -4.6, 4.6, fc_deck(1502)+17, fc_deck(1502)+18.4)); add('castles', "ship's bell", 'brass', lathe([(0, 0), (1, -.2), (1.5, -1), (1.7, -3), (2.5, -5), (2.3, -5), (1.4, -2.6), (0, -1.4)], (1502, 0, fc_deck(1502)+16.4), n=16), rod((1502, 0, fc_deck(1502)+16.2), (1502, 0, fc_deck(1502)+17), .4, 6)); add('castles', "ship's bell", 'rope', rod((1502, 0, fc_deck(1502)+7.6), (1502, 0, fc_deck(1502)+13), .28, 6))
add('castles', 'mooring ropes', 'rope', coil(1497, 26, fc_deck(1497), 6, 5), coil(1497, -26, fc_deck(1497), 6, 5), coil(222, 18, 158.6, 6, 5), coil(222, -18, 158.6, 6, 5))
# hatches: battens, wedges, lashing bars
for a, b in main_hatches+[(1442.9, 1468.1)]:
    h = HW if b-a > 30 else 12.6; o = .8; bat, wed = [], []
    for s in (1, -1): bat.append(bb(a-1, b+1, s*(h+o), s*(h+o+.5), 141.6, 143)); wed += [bb(x, x+1.4, s*(h+o+.5), s*(h+o+1.3), 141.4, 143.2) for x in np.arange(a+3, b-2, 9)]
    for x, d in ((a, -1), (b, 1)): bat.append(bb(x+d*o, x+d*(o+.5), -h, h, 141.6, 143)); wed += [bb(x+d*(o+.5), x+d*(o+1.3), y, y+1.4, 141.4, 143.2) for y in np.arange(-h+3, h-2, 9)]
    add('hatch covers', 'hatch battens and wedges', 'metal', *bat); add('hatch covers', 'hatch battens and wedges', 'wood', *wed)
    add('hatch covers', 'hatch lashing bars', 'metal', *[bb(x-.7, x+.7, -h-1, h+1, 145.3, 145.65) for x in np.linspace(a, b, 5 if h > 20 else 2+1)[1:-1]])
# house sides: fire buckets, hose boxes, coils, lamps
for s in (1, -1):
    y = s*48.3; add('main deck', 'fire buckets', 'redlead', *[lathe([(1.5, 0), (2.2, 4.4), (2, 4.4), (1.3, .4), (0, .4)], (636+k*5.4, y+s*2, 151), n=10) for k in range(5)]); add('main deck', 'fire buckets', 'spar', bb(632, 662, y, y+s*.5, 155.6, 156.8)); add('main deck', 'fire buckets', 'metal', *[rod((636+k*5.4, y+s*.3, 156), (636+k*5.4, y+s*2, 155.3), .2, 5) for k in range(5)])
    add('main deck', 'fire hose boxes', 'redlead', bb(692, 700, y, y+s*3, 148, 157), bb(876, 884, y, y+s*3, 148, 157)); add('main deck', 'fire hose boxes', 'brass', rod((696, y+s*3, 145), (696, y+s*4.6, 145), .9, 8), rod((880, y+s*3, 145), (880, y+s*4.6, 145), .9, 8)); add('main deck', 'fire hose boxes', 'canvas', ring((696, y+s*3.1, 152.5), 2.4, .45, 12))
    add('main deck', 'deck ropes', 'rope', coil(606, s*53, W, 4.6, 4), coil(938, s*20, W, 4.8, 4))
    for x in (600, 672, 712, 760, 850, 905): cage_lamp('main deck', x, y-s*.1, 158 if x < 790 else 157.4, (0, s, 0), 'deck')
    cage_lamp('main deck', 923.8, s*24, 157, (1, 0, 0), 'deck'); cage_lamp('main deck', 590.7, s*36, 158, (-1, 0, 0), 'deck')
    cage_lamp('main deck', 1481.6, s*30, 153, (-1, 0, 0), 'deck') if waterline(1482, 139) > 34 else None
    for x, q in ((880, 31.9), (815, 31.9)): cage_lamp('boat deck', x, s*q, 180, (0, s, 0), 'deck')
for x, r, d in ((421.5, 3.95, 1), (583.9, 2.55, -1), (1088.1, 2.55, 1), (1261.8, 3.95, 1), (1261.8, 3.95, -1)): cage_lamp('rigging', x+d*r, 0, 172, (d, 0, 0), 'mast', 'mast lamps')
# lifebuoys on the rails
def buoy(c, axis): 
    for k in range(8): add('castles' if c[0] < 300 or c[0] > 1480 else 'bridge deck', 'lifebuoys', 'redlead' if k % 2 else 'white', ring(c, 3.3, .95, 3 if k % 2 == 0 else 1, (k//2*math.pi/2+(0 if k % 2 == 0 else 1.17), k//2*math.pi/2+(1.17 if k % 2 == 0 else 1.571)), axis))
for s in (1, -1): buoy((830, s*31.9, 192), 'y'); buoy((870, s*31.9, 192), 'y'); buoy((257.8, s*24, 163), 'x'); buoy((1486, s*26, fc_deck(1487)+4), 'x')
# red mouths of the cowls: a lining just inside build.cowl's last rings
def mouth(x, y, ztop, face, r=3.5):
    R = 6.6; zc = ztop-R; rg = []
    for k in range(3, 9): t = k/8; a = t*math.pi/2; c = np.array([x+face*(1-math.cos(a))*5.5, y, zc-4+math.sin(a)*5.5+t*1.2]); rr = (r+(R-r)*t**1.3)*(.955 if k < 8 else .995); u = np.array([face*math.cos(a), 0, -math.sin(a)]); rg.append([c+rr*(math.cos(q)*u+math.sin(q)*np.array([0, 1, 0])) for q in np.linspace(0, 2*math.pi, 20, endpoint=False)])
    V = np.array(rg).reshape(-1, 3); F = []
    for i in range(5):
        for j in range(20): p, q = 20*i+j, 20*i+(j+1) % 20; F += [(p, q, p+20), (q, q+20, p+20)]
    add('fittings', 'ventilator mouths', 'redlead', trimesh.Trimesh(V, F, process=False))
for x in (734.4, 766.0):
    for y in (25.8, -25.8): mouth(x, y, 199.5, 1)
for y in (11.9, -12.3): mouth(138, y, 176.3, -1)
# skid beams carry the after pair, which hang outboard of the boat deck
add('boats', 'boat skids', 'white', *[bb(x-1.1, x+1.1, s*46.5, s*76, 159.4, 161.6) for x in (BOATS[0][0]+20, BOATS[0][1]-20) for s in (1, -1)])
# boats: canvas covers over a ridge, chocks, gripes, oars lashed outboard
for s in (1, -1):
    for x0, x1, z0, z1 in BOATS:
        L = x1-x0; V, F = [], []; n, m_ = 19, 6
        for t in (1-np.cos(np.linspace(0, math.pi, n)))/2:
            e = min(t, 1-t)*L; w = (BW+.25)*(1-(1-min(1, e/22))**1.9)+.05; zt = z1+2.0*(2*t-1)**4+.1; rg = 3.4*min(1, e/12)
            for q in np.linspace(-1, 1, m_+1): V.append((x0+t*L, s*BY+w*q, zt+rg*(1-abs(q))-(.9 if abs(q) == 1 else 0)+.12*math.sin(9*t*math.pi)*(1-abs(q))))
        for i in range(n-1):
            for k in range(m_): p = i*(m_+1)+k; F += [(p, p+m_+1, p+1), (p+1, p+m_+1, p+m_+2)]
        add('boats', 'boat covers', 'canvas', trimesh.Trimesh(V, F, process=False)); add('boats', 'boat chocks', 'wood', *[bb(x-1, x+1, s*BY-6, s*BY+6, 162, z0+1.6) for x in (x0+20, x1-20)] if x0 > 780 else [bb(x-1, x+1, s*BY-5, s*BY+5, z0-1.4, z0+1.6) for x in (x0+20, x1-20)])
        add('boats', 'boat gripes', 'rope', *[pipe([(x, s*BY-BW-.4, z1-1), (x, s*BY, z1+3.7), (x, s*BY+BW+.4, z1-1), (x, s*BY+BW-1.4, z0-.6)], .3, 5) for x in (x0+25, x1-25)]); add('boats', 'boat oars', 'spar', *[pipe([(x0+8, s*((BY-BW-.8)-k*.0), z1-2-k*1.1), (x1-14, s*(BY-BW-.8), z1-2-k*1.1)], .35, 6) for k in range(2)], *[bb(x1-14, x1-7, s*(BY-BW-.8)-.15, s*(BY-BW-.8)+.15, z1-2.8-k*1.1, z1-1.4-k*1.1) for k in range(2)])

# ---------------------------------------------------------------- places to look from
E_ = 18.5
camera('Deck', 'Foredeck from the forecastle', (1490, -30, 157.1+E_), (1120, -2, 146), 62)
camera('Deck', 'Cargo hatches, looking forward', (932, -58, W+E_), (1200, -30, 146), 65)
camera('Deck', 'Winches at the foremast', (1240, -46, W+17), (1266, 4, 146), 62)
camera('Deck', 'Windlass and bell', (1492, 19, fc_deck(1494)+E_+1), (1540, -4, fc_deck(1540)), 68)
camera('Deck', 'Lifeboats', (750, 43, 162+E_), (812, 61, 167), 66)
camera('Deck', 'Side deck under the boats', (590, 64, W+E_), (720, 58, 149), 65)
camera('Deck', 'Afterdeck', (568, 52, W+E_), (330, 8, 146), 62)
camera('Below', 'Engine from the top platform', (712, -40, A+E_), (775, 0, 85), 70)
camera('Below', 'Starting platform', (806, -36.6, PL+E_), (764, -25, 35), 74)
camera('Below', 'Boiler fronts', (820, -2, FL+E_), (880, -2.4, 24), 78)
camera('Below', 'Engine room from the gallery', (912, 58, 116.9+17.5), (780, -10, 50), 72)
camera('Below', 'Shaft tunnel', (698, 7.4, 7.6+E_-1), (480, 0, 25), 70)
camera('Below', "Bosun's store", (1526, 3, 103+E_), (1450, -8, 111), 66)
camera('Below', 'Meat store', (592, 4, 103+E_), (680, -44, 116), 72)
camera('Below', 'Steering gear', (200, 22, 108+E_+1), (172, -6, 113), 72)
