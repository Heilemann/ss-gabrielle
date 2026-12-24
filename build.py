"""SS Gabrielle: 3D model lofted from the vector blueprint (blueprint.ai).

Everything is worked out in blueprint points, in the frame of the profile view:
  x  along the ship, as printed (bow is +x)      z  height above the keel = KEEL - page_y
  y  off the centreline, port positive (the plans are drawn bow-right, so port is up)
and converted to metres on export. This file is the ship as drawn; make.py assembles and exports it.
"""
import math, os
import numpy as np, pymupdf, trimesh
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon, LineString, box as sbox
from shapely.ops import unary_union
from trimesh.creation import extrude_polygon, cylinder, icosphere

KEEL = 2357.3
PT_PER_FT = (274.4 - 101.2) / 50            # the drawing's own scale bar
M = 0.3048 / PT_PER_FT
X0 = (104.5 + 1601.1) / 2
HB = 77.27                                  # half beam
Z = dict(main=139.0, bulwark=149.5, boat=162.0, bridge=185.2, flying=209.2, water=KEEL - 2275.7)

# Corrections to the drawing. Its shaft climbs six feet from the engine to the screw; here the screw sits lower and the engine
# higher, so the shaft lies level and clears the tunnel roof. Its lifeboats are under 15 feet; these are 23, the size for 25 people.
SHAFT, LIFT = 30.0, 11.0                    # height of the shaft; how far the engine is raised to meet it
BOATS = [(632.0, 711.6, 163, 172.6), (764.4, 844.0, 163.2, 173.0)]; BY, BW = 61.4, 12.0       # ends, keel and gunwale; centreline and half-beam

from materials import CELL
page = pymupdf.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blueprint.ai'))[0]
drawings = page.get_drawings()

# ---------------------------------------------------------------- registration
# The plans don't sit exactly under the profile. Matching bulkheads give the shift.
WARP = {
    'main':  ([100, 140.7, 249.7, 591.3, 923, 1482.4, 1599.2], [104.5, 145.3, 254.9, 591.3, 923, 1486.5, 1601.1]),
    'super': ([100, 1600], [100, 1600]),
    'bridge': ([100, 1600], [100, 1600]),
    'tween': ([137.2, 244.8, 408.8, 575.3, 693.3, 910.5, 1077.8, 1245.1, 1416.5, 1522.9, 1537.6, 1587.2],
              [152.2, 259.8, 421, 587, 705.8, 923.2, 1093.8, 1261.8, 1431.9, 1540, 1552.7, 1601.1]),
    'holds': ([181.4, 256.8, 420.8, 587.2, 705.3, 922.2, 1089.8, 1257, 1428.5, 1496.1, 1585.7],
              [184.4, 259.8, 421, 587, 705.8, 923.2, 1093.8, 1261.8, 1431.9, 1498.4, 1601.1]),
}
CY = {'main': 1550.95, 'super': 1347.4, 'bridge': 1135.15, 'tween': 1770.2, 'holds': 1954.8}
def wx(view, x): return float(np.interp(x, *WARP[view]))
def P(view, x, y): return (wx(view, x), CY[view] - y)

def bez(p, n=24):
    p = np.array(p, float); t = np.linspace(0, 1, n)[:, None]
    return (1-t)**3*p[0] + 3*(1-t)**2*t*p[1] + 3*(1-t)*t*t*p[2] + t**3*p[3]

# ---------------------------------------------------------------- hull form
# Half-breadth outlines of the three plans, as run (aft) and entrance (fwd) shapes: u 0 at the end, 1 at full beam.
def shape(pts, end, full, view):
    x = np.array([wx(view, q) for q in pts[:, 0]]); e, f = wx(view, end), wx(view, full)
    u = (x - e) / (f - e); o = np.argsort(u)
    return u[o], np.clip(pts[o, 1] / HB, 0, 1), f
RUN = {
    'holds': shape(bez([(431.2, 77.27), (309.9, 77.27), (181.4, 6.1), (181.4, 0)], 60), 181.4, 431.2, 'holds'),
    'tween': shape(np.vstack([bez([(302.2, 77.27), (220.5, 77.27), (137.2, 6.1), (137.2, 0)], 60)]), 137.2, 302.2, 'tween'),
    'main':  shape(np.vstack([bez([(240.8, 77.27), (127.4, 77.27), (100, 42.2), (100, 0)], 60)]), 100, 240.8, 'main'),
}
ENT = {
    # As drawn, the holds outline is fuller forward than the deck above it, which would make the bow bulge past
    # its own deck. The deck's entrance is used here instead.
    'holds': shape(bez([(1345.1, 77.27), (1457.8, 77.27), (1599.2, 0), (1599.2, 0)], 60), 1599.2, 1345.1, 'main'),
    'tween': shape(bez([(1333.1, 77.27), (1445.8, 77.27), (1587.2, 0), (1587.2, 0)], 60), 1587.2, 1333.1, 'tween'),
    'main':  shape(bez([(1345.1, 77.27), (1457.8, 77.27), (1599.2, 0), (1599.2, 0)], 60), 1599.2, 1345.1, 'main'),
}
# Fair the three outlines into one surface: a monotone curve in height through each, vertical at the deck edge.
LEVELS = ['holds', 'holds', 'tween', 'main', 'main']; ZK = [0, 39, 106, 139, 165]
_w = {k: PchipInterpolator(ZK, [float(l == k) for l in LEVELS]) for k in ('holds', 'tween', 'main')}
_cache = {}
def blend(z):
    z = float(np.clip(z, 0, 165))
    if z not in _cache:
        w = [(k, float(f(z))) for k, f in _w.items()]; t = sum(v for _, v in w); _cache[z] = [(k, v/t) for k, v in w if v > 1e-6]
    return _cache[z]

# Ends of the waterline at height z, read off the profile.
stem = bez([(1601.1, KEEL-2290.1), (1601.1, KEEL-2335.4), (1570.6, 0), (1549.7, 0)], 40)[::-1]
counter = np.vstack([bez([(153.6, KEEL-2249.4), (153.6, KEEL-2249.4), (125.1, KEEL-2235), (114.8, KEEL-2227.3)], 20),
                     bez([(114.8, KEEL-2227.3), (104.5, KEEL-2219.6), (104.5, Z['bulwark']), (104.5, Z['bulwark'])], 20)[1:]])
body_aft = np.array([(188, 0), (188, 7.4), (188, 26), (184.6, 38), (185.5, 50), (184, 60), (180.4, 67.5), (174, 76), (163, 93)])
aft_line = np.vstack([body_aft, counter])
def e_aft(z): return float(np.interp(z, aft_line[:, 1], aft_line[:, 0]))
def e_fwd(z): return float(np.interp(z, stem[:, 1], stem[:, 0]))

def ends(z):
    b = blend(z)
    return e_aft(z), sum(w*RUN[k][2] for k, w in b), sum(w*ENT[k][2] for k, w in b), e_fwd(z)
def waterline(x, z):
    a, sa, sf, f = ends(z); b = blend(z)
    if x <= a or x >= f: return 0.0
    if x < sa: u = (x-a)/(sa-a); return HB*sum(w*np.interp(u, *RUN[k][:2]) for k, w in b)
    if x > sf: u = (f-x)/(f-sf); return HB*sum(w*np.interp(u, *ENT[k][:2]) for k, w in b)
    return HB
def half(x, z):
    """Half-breadth of the moulded hull. Under the holds outline the drawing gives no sections, so the
    bilge is the usual freighter form: flat floor, 6 ft turn amidships, easing to a V at the ends."""
    w = waterline(x, z); B = w/HB
    zt = 39 - 18*B**2
    if z >= zt or w <= 0: return w
    flat = min(w, 1.5 + (HB-22.5)*B**1.7)
    return flat + (w-flat)*math.sqrt(max(0, 1-((zt-z)/zt)**2))

def outline(z, inset=0.0, xmin=None, xmax=None):
    a, sa, sf, f = ends(z); t = np.linspace(0, 1, 40)
    xs = np.concatenate([a+(sa-a)*t**2, np.linspace(sa, sf, 8)[1:-1], f-(f-sf)*t[::-1]**2])
    p = Polygon([(x, half(x, z)) for x in xs] + [(x, -half(x, z)) for x in xs[::-1]]).buffer(0)
    if inset: p = p.buffer(-inset)
    if xmin is not None or xmax is not None: p = p.intersection(sbox(xmin or 0, -99, xmax or 1700, 99))
    return p

# ---------------------------------------------------------------- mesh helpers
parts = {}
nav = {'swings': [], 'stairs': [], 'ladders': [], 'lamps': [], 'cameras': [], 'wires': []}                      # for walking: see make.py
def add(layer, name, mat, *meshes):
    ms = [m for m in meshes if m is not None and len(m.faces)]
    parts.setdefault((layer, name, mat), []).extend(ms)
# Edges are eased, as a joiner or a shipwright would leave them: 24 corners, no more than a sharp box needs once its faces are shaded apart.
_S = np.array([(x, y, z, k) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1) for k in range(3)]); _h = trimesh.convex.convex_hull(np.array([[s[i]*(1. if i == s[3] else .8) for i in range(3)] for s in _S]))
_F = np.array([[int(np.argmin(np.linalg.norm(np.array([[s[i]*(1. if i == s[3] else .8) for i in range(3)] for s in _S])-_h.vertices[v], axis=1))) for v in f] for f in _h.faces])
def block(x0, x1, y0, y1, z0, z1, ease=.11):
    lo, hi = np.minimum((x0, y0, z0), (x1, y1, z1)), np.maximum((x0, y0, z0), (x1, y1, z1)); d = (hi-lo)/2; c = min(ease, d.min()*.4)
    if d.min() < .06: return trimesh.creation.box(bounds=[lo, hi])
    m = trimesh.Trimesh((lo+hi)/2+_S[:, :3]*np.where(np.arange(3) == _S[:, 3:], d, d-c), _F, process=False); m.metadata['round'] = 'block'; return m
def sides(r, n): return max(n, 6 if r < .1 else 8 if r < .2 else 10 if r < .4 else 14 if r < .8 else 20 if r < 1.5 else 28)       # enough facets for its size
def polys(g): return [q for q in getattr(g, 'geoms', [g]) if isinstance(q, Polygon) and q.area > .05]
def prism(g, z0, z1, zf=None):
    out = []
    for q in polys(g):
        if zf is not None: q = q.segmentize(12)
        m = extrude_polygon(q, z1-z0); m.apply_translation((0, 0, z0))
        if zf is not None: m.vertices[:, 2] += np.array([zf(x) for x in m.vertices[:, 0]])
        out.append(m)
    return trimesh.util.concatenate(out) if out else None
def bx(x0, x1, y0, y1, z0, z1): return prism(sbox(min(x0,x1), min(y0,y1), max(x0,x1), max(y0,y1)), z0, z1)
def side(poly_xz, y0, y1):
    """A shape drawn in profile, given a width."""
    m = extrude_polygon(poly_xz if hasattr(poly_xz, 'exterior') else Polygon(poly_xz), y1-y0)
    v = m.vertices.copy(); m.vertices = np.c_[v[:, 0], y1-v[:, 2], v[:, 1]]; return m
def side_y(poly_yz, x0, x1):
    """A shape drawn athwartships, given a length along the ship."""
    m = extrude_polygon(Polygon(poly_yz), x1-x0); v = m.vertices.copy(); m.vertices = np.c_[x0+v[:, 2], v[:, 0], v[:, 1]]; m.fix_normals(); return m
def rod(a, b, r, n=8):
    a, b = np.array(a, float), np.array(b, float)
    return cylinder(radius=r, segment=[a, b], sections=n) if np.linalg.norm(b-a) > 1e-3 else None
def pipe(pts, r, n=8): return trimesh.util.concatenate([rod(a, b, r, n) for a, b in zip(pts, pts[1:])] + [icosphere(1, r).apply_translation(p) for p in pts[1:-1]])
def wall(pts, z0, z1, t=.7, zf=None): return prism(LineString(pts).buffer(t/2, cap_style=3, join_style=2), z0, z1, zf)
def rail(pts, h, step=6.9, r=.28):
    out = []
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a, float), np.array(b, float); n = max(1, round(np.linalg.norm(b-a)/step))
        for k in range(n+1):
            p = a+(b-a)*k/n; out.append(rod(p, p+(0, 0, h), r, 5))
        for f in (1, .5): out.append(rod(a+(0, 0, h*f), b+(0, 0, h*f), r, 5))
    return trimesh.util.concatenate(out)
def stairs(a, b, w, n, axis='x', rails=True):
    """Flight from a=(along,z) to b=(along,z), across=w=(lo,hi), running along x or y."""
    nav['stairs'].append(dict(axis=axis, a=[float(q) for q in a], b=[float(q) for q in b], w=[float(q) for q in w]))
    out = []; L = np.linspace(a[0], b[0], n+1); H = np.linspace(a[1], b[1], n+1)
    B = (lambda l0,l1,c0,c1,z0,z1: bx(l0,l1,c0,c1,z0,z1)) if axis == 'x' else (lambda l0,l1,c0,c1,z0,z1: bx(c0,c1,l0,l1,z0,z1))
    for k in range(n): out.append(B(L[k], L[k+1], w[0], w[1], max(H[k], H[k+1])-.6, max(H[k], H[k+1])-.1))
    for c in w:
        pt = (lambda l, z: (l, c, z)) if axis == 'x' else (lambda l, z: (c, l, z))
        out.append(rod(pt(*a), pt(*b), .45, 5))
        if rails:
            out.append(rod(pt(a[0], a[1]+9), pt(b[0], b[1]+9), .28, 5))
            for f in (0, .5, 1): l, z = a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f; out.append(rod(pt(l, z), pt(l, z+9), .25, 5))
    return trimesh.util.concatenate([o for o in out if o is not None])

def ladder(x, y, z0, z1, face, w=5.0, step=3.4, off=None):
    """Upright ladder standing at (x, y). face = (dx, dy), the way a climber on it looks. Recorded for walking.
    off = (x, y, z), where the climber stands after the top; by default just beyond the ladder, the way they face."""
    f = np.array(face, float); f /= np.linalg.norm(f); c = np.array([-f[1], f[0]])*w/2; out = []
    for s in (1, -1): out.append(rod((x+s*c[0], y+s*c[1], z0), (x+s*c[0], y+s*c[1], z1), .4, 6))
    for z in np.arange(z0+step, z1, step): out.append(rod((x+c[0], y+c[1], z), (x-c[0], y-c[1], z), .28, 5))
    nav['ladders'].append(dict(x=float(x), y=float(y), z0=float(z0), z1=float(z1), face=[float(q) for q in f], off=[float(q) for q in (off or (x+f[0]*6, y+f[1]*6, z1))])); return trimesh.util.concatenate(out)
def lamp(x, y, z, kind='bulkhead'):
    """Where a light shines from. Model its fitting separately; the glowing part uses the material 'lampglass'."""
    nav['lamps'].append(dict(x=float(x), y=float(y), z=float(z), kind=kind))
def camera(group, name, eye, target, fov=60, **more):
    """A place worth looking from, in blueprint points. Eye level standing on a deck at z is z+18.5."""
    nav['cameras'].append(dict(group=group, name=name, eye=[float(q) for q in eye], target=[float(q) for q in target], fov=fov, **more))
# Pictures from the atlas sheets. These carry their own mapping.
def _pic(V, F, uv): m = trimesh.Trimesh(V, F, process=False); m.metadata['uv'] = np.array(uv, float); return m
def panel(o, u, v, cell='all'):
    """Flat picture: o its bottom-left corner as seen, u the edge to the right, v the edge upward."""
    o, u, v = (np.array(q, float) for q in (o, u, v)); a, b, c, d = CELL[cell]
    return _pic([o, o+u, o+u+v, o+v], [(0, 1, 2), (0, 2, 3)], [(a, d), (c, d), (c, b), (a, b)])
def crate(x0, x1, y0, y1, z0, z1, side='tl', end='tr'):
    """Packing case: a picture on each long side and end, plain battens on top."""
    X, Y, H = x1-x0, y1-y0, z1-z0
    return trimesh_join([panel((x0, y0, z0), (X, 0, 0), (0, 0, H), side), panel((x1, y1, z0), (-X, 0, 0), (0, 0, H), side),
                         panel((x1, y0, z0), (0, Y, 0), (0, 0, H), end), panel((x0, y1, z0), (0, -Y, 0), (0, 0, H), end), panel((x0, y0, z1), (X, 0, 0), (0, Y, 0), side)])
def dial(c, n, r, cell, up=(0, 0, 1), k=28):
    """Round picture facing n."""
    c, n, up = (np.array(q, float) for q in (c, n, up)); n /= np.linalg.norm(n); R = np.cross(up, n); R /= np.linalg.norm(R); U = np.cross(n, R)
    a, b, e, d = CELL[cell]; t = np.linspace(0, 2*math.pi, k, endpoint=False)
    return _pic([c]+[c+r*(math.cos(q)*R+math.sin(q)*U) for q in t], [(0, i+1, (i+1) % k+1) for i in range(k)],
                [((a+e)/2, (b+d)/2)]+[((a+e)/2+math.cos(q)*(e-a)/2*.985, (b+d)/2-math.sin(q)*(d-b)/2*.985) for q in t])
def trimesh_join(ms):
    V, F, U, n = [], [], [], 0
    for m in ms: V.append(m.vertices); F.append(m.faces+n); U.append(m.metadata['uv']); n += len(m.vertices)
    return _pic(np.vstack(V), np.vstack(F), np.vstack(U))

# ---------------------------------------------------------------- hull shell
def shell():
    zs = np.unique(np.concatenate([np.linspace(0, 21, 14), np.linspace(21, 39, 7), np.linspace(39, 139, 34), [67.2, 84.5]]))
    t = np.linspace(0, 1, 44); V, rows = [], []
    for z in zs:
        a, sa, sf, f = ends(z)
        xs = np.concatenate([a+(sa-a)*t**1.8, np.linspace(sa, sf, 16)[1:-1], f-(f-sf)*t[::-1]**1.8])
        rows.append(len(V)); V += [(x, half(x, z), z) for x in xs]
    n = len(xs); V = np.array(V); F = []
    for r0, r1 in zip(rows, rows[1:]):
        for i in range(n-1): F += [(r0+i, r1+i, r0+i+1), (r0+i+1, r1+i, r1+i+1)]
    k = len(V); F = np.array(F)
    W = np.vstack([V, V*(1, -1, 1)]); G = np.vstack([F, F[:, ::-1]+k])
    G = np.vstack([G] + [[(i, i+1, k+i), (i+1, k+i+1, k+i)] for i in range(n-1)])      # flat of bottom
    m = trimesh.Trimesh(W, G, process=True); m.merge_vertices(); m.update_faces(m.nondegenerate_faces())
    m.fix_normals(); return m
add('hull', 'shell', 'hull', shell())

# stern frame: the profile outline, less the propeller aperture
frame = Polygon([(153.6, 108)] + [(153.6, 16)] + [tuple(p) for p in bez([(153.6, 16), (153.6, 2.1), (172.6, 0), (181.4, 0)], 14)] + [(212, 0), (212, 108)]).buffer(0)
ap = np.vstack([[(157.1, KEEL-2289.1)], bez([(159.3, 2289.7), (160.8, 2288), (163.7, 2284.1), (170, 2284.4)], 10), bez([(170, 2284.4), (176.3, 2284.7), (179.2, 2288.5), (180.4, 2290.1)], 10),
                bez([(180.4, 2290.1), (186.8, 2299), (185.2, 2314.9), (181, 2314.9)], 12), bez([(181, 2321), (185.6, 2321), (187.6, 2333.1), (183.3, 2341.1)], 12),
                bez([(183.3, 2341.1), (181, 2345.5), (175.9, 2350.2), (169.2, 2349.9)], 10), bez([(169.2, 2349.9), (162.8, 2349.6), (158.9, 2345), (158.2, 2344.2)], 8), [(157.1, 2343)]])
ap[1:, 1] = KEEL - ap[1:, 1]
ap[:, 1] = np.interp(ap[:, 1], [0, 7.4, 36.3, 42.4, 73.2, 108], [0, 5.2, 27, 33, 66, 108])       # the opening follows the lowered screw
add('hull', 'stern frame', 'hull', side(polys(frame.difference(Polygon(ap).buffer(0)))[0], -1.7, 1.7), rod((172.2, 0, SHAFT), (192, 0, SHAFT), 3.05, 20))

# bulwark: top edge follows the heavy line in the profile
top_line = np.array([(104.5, 149.5), (133.1, 149.5), (143.7, 158.6), (257.2, 158.6), (266.7, 149.5), (763.5, 149.5), (763.6, 139), (773.6, 139), (773.7, 149.5), (1474.7, 149.5)]
                    + [(x, z) for x, z in np.c_[bez([(1474.7, 2207.8), (1484.6, 2207.8), (1486.1, 2200.2), (1486.1, 2200.2)], 8)] * (1, -1) + (0, KEEL)][1:] + [(1601.1, 163.2)])
fc_deck = lambda x: 157.1 + (x-1486.1)*(163.2-157.1)/(1601.1-1486.1)
def bulwark(s):
    a, sa, sf, f = ends(139); t = np.linspace(0, 1, 60)
    xs = np.unique(np.concatenate([a+(sa-a)*t**2, f-(f-sf)*t**1.5, np.linspace(sa, sf, 40), top_line[1:-1, 0]]))
    V, F = [], []
    for x in xs:
        y = waterline(x, 139); yi = max(0, y-.9); zt = np.interp(x, top_line[:, 0], top_line[:, 1]); zt = zt if zt > 139.6 else 138.8       # in the gaps it stops under the deck
        V += [(x, s*y, 138.6), (x, s*y, zt), (x, s*yi, zt), (x, s*yi, 138.6)]
    for i in range(len(xs)-1):
        for j in range(4):
            p, q = 4*i+j, 4*i+(j+1) % 4; F += [(p, q, p+4), (q, q+4, p+4)]
    e = 4*(len(xs)-1); F += [(0, 2, 1), (0, 3, 2), (e, e+1, e+2), (e, e+2, e+3)]
    m = trimesh.Trimesh(V, F); m.fix_normals()
    if m.volume < 0: m.invert()
    return m
add('hull', 'bulwark', 'hull', bulwark(1), bulwark(-1))

# rudder
rp = np.vstack([bez([(153.4, 2249.3), (138.3, 2272.6), (132, 2281.1), (129.4, 2287.8)], 10), bez([(129.4, 2287.8), (129, 2288.8), (126.4, 2294.5), (125.8, 2296.6)], 6),
                bez([(125.8, 2296.6), (123.8, 2304.5), (123.4, 2318.8), (130.5, 2329.8)], 12), bez([(130.5, 2329.8), (137.7, 2340.8), (151, 2345.4), (153.2, 2346.2)], 12)])
rp[:, 1] = KEEL-rp[:, 1]; rud = side(Polygon(rp).buffer(0), -1, 1).subdivide_to_size(5)
rud.vertices[:, 1] *= np.interp(rud.vertices[:, 0], [124, 153], [1.9, 4.0])
add('hull', 'rudder', 'metal', rud)

# propeller: four blades (two drawn face-on, one edge-on), hub, shaft
bl = np.vstack([[(169.7, 0)], [(163.9, 15.6)], bez([(163.9, 15.6), (163.1, 17.4), (161.3, 19.2), (159.7, 18.4)], 6), bez([(159.7, 18.4), (159.7, 18.4), (158.4, 17.7), (159, 14)], 6), [(161.1, 0)]])
def blade(ang):
    m = side(Polygon(bl).buffer(0), -.45, .45); v = m.vertices; r = v[:, 2]
    w = 3.6*np.sin(np.pi*np.clip((r+3)/23, 0, 1))+.6                      # developed width, not in the drawing
    c = 164.5-.16*r; dx = v[:, 0]-c; half_w = np.maximum(1, 4.3-.06*r)
    s = dx/half_w; m.vertices = np.c_[c+.55*w*s, w*1.25*s+v[:, 1], r+3.5]
    m.apply_transform(trimesh.transformations.rotation_matrix(ang, (1, 0, 0))); m.apply_translation((0, 0, SHAFT)); return m
bl = np.array(Polygon(bl).buffer(0).segmentize(2).exterior.coords)
PROPELLER = [*[blade(k*math.pi/2) for k in range(4)], rod((160.1, 0, SHAFT), (172.2, 0, SHAFT), 4.95, 20)]        # the moving parts are put together in drive.py

# ---------------------------------------------------------------- decks
tween_aft = lambda x: KEEL - np.interp(x, [153.2, 706.1], [2249.4, 2254.3])
tween_z = lambda x: tween_aft(x) if x < 710 else KEEL-2254.4
main_hatches = [(272.2, 400.1), (438.3, 566.2), (942.3, 1070.3), (1111.9, 1239.8), (1277.0, 1404.9)]
tween_hatches = main_hatches                                              # drawn a third shorter; cargo has to drop straight through both
HW = 41.2
cut = [sbox(a, -HW, b, HW).buffer(.4, join_style=2) for a, b in main_hatches] + [sbox(1442.9, -12.6, 1468.1, 12.6), sbox(727.9, -18.8, 752.8, 18.8), sbox(202.9, -5.4, 222, 5.4),
       LineString([(826.2, 0), (826.21, 0)]).buffer(10.2)]
add('main deck', 'main deck', 'deck', prism(outline(139, .3).difference(unary_union(cut)), 138.2, 139))
for a, b in main_hatches:
    add('main deck', 'hatch coamings', 'steel', prism(sbox(a, -HW, b, HW).buffer(.8, join_style=2).difference(sbox(a, -HW, b, HW)), 134, 144.1))
    n = 8; g = (b-a)/n
    add('hatch covers', 'hatch covers', 'tarp', *[bx(a+k*g+.25, a+(k+1)*g-.25, -HW-.5, HW+.5, 144.1, 145.3) for k in range(n)])
add('main deck', 'hatch coamings', 'steel', prism(sbox(1442.9, -12.6, 1468.1, 12.6).exterior.buffer(.8, join_style=2), 134, 144.1))
add('hatch covers', 'hatch covers', 'tarp', bx(1442.4, 1468.6, -13, 13, 144.1, 145.3))

manholes = [(wx('tween', x), CY['tween']-y) for x, y in [(399.6, 1770.9), (565.1, 1770.9), (918.6, 1770.9), (1086.8, 1770.9), (1254, 1770.9), (1485.9, 1784), (1485.9, 1756.4), (1567.1, 1770.2)]]
th = [sbox(a, -HW, b, HW) for a, b in tween_hatches]
for x0, x1 in ((153, 705.8), (923.2, 1601)):
    g = outline(tween_z((x0+x1)/2), .6, x0, x1).difference(unary_union(th))
    if x0 < 200: g = g.difference(sbox(215, -5.4, 231, 5.4))
    add('tween deck', 'tween deck', 'plate', prism(g, -.8, 0, tween_z))
for a, b in tween_hatches:
    n = 6; g = (b-a)/n; z = tween_z((a+b)/2)
    add('tween deck', 'tween hatch coamings', 'steel', prism(sbox(a, -HW, b, HW).exterior.buffer(.6, join_style=2), z-3, z+.9))      # flush, so cargo can be worked across it
    add('hatch covers', 'tween hatch covers', 'wood', *[bx(a+k*g+.25, a+(k+1)*g-.25, -HW, HW, z+.2, z+1.2) for k in range(n)])
for x, y in manholes: z = tween_z(x); add('tween deck', 'manholes', 'steel', rod((x, y, z), (x, y, z+1.2), 4.4, 20))
# engine room gallery, at the dashed line under the main deck
gal = outline(116.9, .6, 706.2, 922.8); add('tween deck', 'engine room gallery', 'steel', prism(gal.difference(sbox(722, -52, 908, 52)), 116.3, 116.9))
add('tween deck', 'engine room gallery', 'steel', rail([(752, -52, 116.9), (908, -52, 116.9), (908, 52, 116.9), (722, 52, 116.9), (722, -7.2, 116.9)], 9, 14))

tank_top = lambda x: np.interp(x, [183.7, 301.7, 365.3, 404.9, 924.8, 1093.8, 1500, 1545, 1590], [27.2, 15.4, 10, 7.6, 7.9, 5.9, 5.9, 16, 24])
def clipped_floor(z_of, x0, x1, n=60):
    xs = np.linspace(x0, x1, n); V, F = [], []
    for x in xs: z = z_of(x); h = max(.05, half(x, z)-.6); V += [(x, h, z), (x, -h, z)]
    for i in range(n-1): p = 2*i; F += [(p, p+1, p+2), (p+1, p+3, p+2)]
    m = trimesh.Trimesh(V, F)
    return trimesh.util.concatenate([m, trimesh.Trimesh(m.vertices-(0, 0, .5), m.faces[:, ::-1])])
add('holds', 'tank top', 'plate', clipped_floor(tank_top, 262, 1530))
add('holds', 'deep tank top', 'plate', prism(outline(66.8, .6, 1432, 1594.8), 66.2, 66.8))
# shaft tunnel, holds #3 tank to engine room
tz = lambda x: np.interp(x, [259.8, 706.3], [KEEL-2317.1, KEEL-2320.2])
tun = [side([(259.8, tank_top(259.8)), (404.9, 7.6), (705.8, 7.8), (705.8, tz(705.8)), (259.8, tz(259.8))], y-.35, y+.35) for y in (12, -12)]
add('holds', 'shaft tunnel', 'bulkhead', *tun, prism(sbox(259.8, -12.35, 705.8, 12.35), -.6, 0, tz))

def bulkhead(x, z0, z1, t=.8):
    zs = np.linspace(z0, z1, 40); h = [max(.05, half(x, z)-.5) for z in zs]
    m = extrude_polygon(Polygon(list(zip(h, zs)) + [(-a, z) for a, z in zip(h[::-1], zs[::-1])]).buffer(0), t)
    v = m.vertices.copy(); m.vertices = np.c_[x-t/2+v[:, 2], v[:, 0], v[:, 1]]; m.fix_normals(); return m
for x in (259.8, 421, 587, 705.8, 923.2, 1093.8, 1261.8, 1431.9): add('holds', 'watertight bulkheads', 'bulkhead', bulkhead(x, tank_top(x), 138.2))
add('holds', 'watertight bulkheads', 'bulkhead', bulkhead(1498.4, 5.9, 66.2), bulkhead(1540, 66.8, 138.2), bulkhead(1552.7, 66.8, 138.2))
add('holds', 'watertight bulkheads', 'bulkhead', wall([(1540, 0), (1552.7, 0)], 102.9, 138.2))

# boat deck, bridge deck, flying bridge, castles
side_ladder = [sbox(904, s*77-7 if s > 0 else -77, 917.6, 77 if s > 0 else -70) for s in (1, -1)]
well = sbox(795.7, -10.2, 816, 10.2); stackhole = LineString([(826.2, 0), (826.21, 0)]).buffer(10.2)
bd = unary_union([sbox(591.3, -47.7, 791.1, 47.7), sbox(791.1, -HB, 923, HB)]).difference(unary_union([sbox(706.5, -18.8, 752.8, 18.8), well, stackhole]+side_ladder))
add('boat deck', 'boat deck', 'deck', prism(bd, 161.2, 162))
add('boat deck', 'boat deck', 'deck', *[bx(715.4, 723.8, s*47.7, s*57, 161.2, 162) for s in (1, -1)])
brd = unary_union([sbox(802.7, -31.35, 902.5, 31.35), sbox(902.5, -HB, 923, HB), sbox(795.3, -31.35, 802.7, 31.35)]).difference(unary_union([stackhole]+side_ladder))
add('bridge deck', 'bridge deck', 'deck', prism(brd, 184.4, 185.2))
add('flying bridge', 'flying bridge deck', 'deck', bx(861.2, 923, -16.15, 16.15, 208.4, 209.2))
ac = outline(139, .5, 143.7, 257.2); add('castles', 'aftcastle deck', 'deck', prism(ac, 157.8, 158.6))
fc = outline(139, .5, 1486.1, 1601); add('castles', 'forecastle deck', 'deck', prism(fc, -.8, 0, fc_deck))

# ---------------------------------------------------------------- walls, straight from the plan lines
def segs(view, region):
    x0, y0, x1, y1 = region
    for d in drawings:
        r = d['rect']
        if d['type'] != 's' or d['width'] != .5 or d.get('dashes') not in ('[] 0', None, ''): continue
        if not (r.x0 >= x0-.6 and r.x1 <= x1+.6 and r.y0 >= y0-.6 and r.y1 <= y1+.6): continue
        if {i[0] for i in d['items']} == {'c'} and len(d['items']) >= 3: continue          # circles: vents, stack
        for i in d['items']:
            if i[0] == 'l': yield [(i[1].x, i[1].y), (i[2].x, i[2].y)]
            elif i[0] == 'c': yield [tuple(p) for p in bez([(q.x, q.y) for q in i[1:]], 6)]
            elif i[0] == 're': q = i[1]; yield [(q.x0, q.y0), (q.x1, q.y0), (q.x1, q.y1), (q.x0, q.y1), (q.x0, q.y0)]
def swing(gates, dl, z):
    """Each leaf's sweep, as the drawing dots it: hinge, tip of the open leaf, far jamb."""
    for h, j in gates:
        for d in dl:
            a, b = np.array(d.coords[0]), np.array(d.coords[-1])
            for p, t in ((a, b), (b, a)):
                if np.linalg.norm(p-h) < 1.2: nav['swings'].append([float(q) for q in (*p, *t, *j, z)])
def is_door(p):
    (a, b), (c, d) = p[0], p[-1]; dx, dy = abs(a-c), abs(b-d)
    return len(p) == 2 and 6.5 < math.hypot(dx, dy) < 12.5 and abs(dx-dy) < .06*max(dx, dy)
def inside(p, rs): m = np.mean(p, 0); return any(r[0] <= m[0] <= r[2] and r[1] <= m[1] <= r[3] for r in rs)
def walls(view, regions, z0, z1, layer, skip=(), doors=(), zf=None, open_=()):
    wl, dl = [], []
    for reg in regions:
        for p in segs(view, reg):
            if inside(p, skip): continue
            q = [P(view, *a) for a in p]
            (dl if is_door(p) or inside(p, doors) else wl).append(LineString(q))
    g = unary_union([l.buffer(.35, cap_style=3, join_style=2) for l in wl]).intersection(outline(139 if view != 'tween' else 107, .6))
    if open_: g = g.difference(unary_union([sbox(*q) for q in open_]))
    if view == 'tween': g = g.difference(sbox(259.86, -99, 262, 99))       # ends inside the bulkhead
    add(layer, 'walls', 'wall', prism(g, z0, z1, zf))
    if dl: add(layer, 'doors', 'door', *[prism(l.buffer(.25, cap_style=2), z0, z0+(17.2 if view == 'main' and not 580 < l.centroid.x < 930 else 20.8), zf) for l in dl])
    return wl, dl
used = {}
used['main'] = walls('main', [(140, 1503, 250, 1599), (591, 1503, 923.2, 1599), (1482.3, 1495, 1600, 1607), (922.5, 1473, 923.5, 1629)], 139, 161.2, 'main deck',
    skip=[(195, 1545, 212.5, 1555.9), (728, 1557.5, 749.5, 1566), (795.7, 1540.8, 805.6, 1561), (806.2, 1540.8, 815.8, 1561), (817, 1541.2, 835.8, 1560.6)],
    doors=[(1518, 1529, 1523.5, 1539.5), (1518, 1562, 1523.5, 1573), (1528, 1537, 1539.5, 1541.8), (1528, 1560, 1539.5, 1564.5), (770, 1531, 772, 1541), (770, 1561, 772, 1571)], open_=[(198.5, -4.5, 201.2, 5.9), (726.5, -14.9, 728.8, -7.2), (796.6, 9.4, 805.1, 11.2), (806.6, -11.2, 815.3, -9.4)])
# castle walls stop at their own (lower) decks
for k in list(parts):
    if k[0] == 'main deck' and k[1] in ('walls',):
        for m in parts[k]:
            v = m.vertices; hi = v[:, 2] > 150; aft = v[:, 0] < 300; fwd = v[:, 0] > 1480
            v[hi & aft, 2] = 157.8; v[hi & fwd, 2] = [fc_deck(x)-.8 for x in v[hi & fwd, 0]]
used['super'] = walls('super', [(795, 1316.5, 923.2, 1380), (922.5, 1269, 923.5, 1425.5)], 162, 184.4, 'boat deck',
    skip=[(796.5, 1337.8, 805, 1357), (807, 1337.8, 816, 1357)], open_=[(806.7, 9.2, 815.2, 11.4), (796.7, -11.4, 805.2, -9.2)])
used['bridge'] = walls('bridge', [(861, 1118, 923.2, 1151.2)], 185.2, 208.4, 'bridge deck')
add('bridge deck', 'walls', 'wall', wall([(923, -16.15), (923, 16.15)], 185.2, 208.4))
used['tween'] = walls('tween', [(190.8, 1700, 245, 1840), (655, 1746, 693.6, 1795.2)], -.0, 31.0, 'tween deck', zf=tween_z,
    skip=[(203.6, 1765.2, 223, 1775.2), (188, 1801, 235, 1832), (244.5, 1700, 245.2, 1840), (693, 1693, 694, 1849)],
    doors=[(207, 1745, 220, 1750), (223.5, 1737, 228.3, 1748), (207, 1791.5, 220, 1796), (223.5, 1793.5, 228.3, 1804)], open_=[(236.5, -2.6, 240, 2.6)])
for s in (1, -1):                                                     # wing screens and dodgers
    add('bridge deck', 'dodgers', 'wall', wall([(902.5, s*31.35), (902.5, s*76.9), (923, s*76.9), (923, s*16.15)], 185.2, 198.2))
    add('boat deck', 'walls', 'wall', wall([(902.5, s*77), (902.5, s*62)], 162, 184.4))
add('flying bridge', 'dodgers', 'wall', wall([(902.6, -16), (923, -16), (923, 16), (902.6, 16)], 209.2, 222.2))
add('flying bridge', 'rails', 'white', rail([(902.6, 16, 209.2), (861.4, 16, 209.2), (861.4, -4, 209.2)], 13, 4.6), rail([(861.4, -12, 209.2), (861.4, -16, 209.2), (902.6, -16, 209.2)], 13, 4.6))
add('bridge deck', 'rails', 'white', rail([(902.5, 31, 185.2), (802.9, 31, 185.2), (802.9, -31, 185.2), (902.5, -31, 185.2)], 13, 4.6))

# Boat deck: open rails all round, with a chained gap abreast of each boat for boarding and one at the head of each side ladder.
def fence(pts, gaps=(), h=13):
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b-a); cuts = [0]
        for g0, g1 in gaps:
            q = sorted(((g-a[0])/(b[0]-a[0])*L) for g in (g0, g1)) if a[1] == b[1] else (-1, -1)
            if 0 < q[0] and q[1] < L: cuts += list(q)
        cuts = sorted(cuts)+[L]; at = lambda d: tuple(a+(b-a)*d/L)+(162.,)
        for p, q in zip(cuts[::2], cuts[1::2]): add('boat deck', 'rails', 'white', rail([at(p), at(q)], h, 6.9))
        for p, q in zip(cuts[1::2], cuts[2::2]):
            if q-p < 12: continue
            for f in (1, .5):
                P = [np.array(at(p+(q-p)*t))+(0, 0, h*f-2.2*4*t*(1-t)) for t in np.linspace(0, 1, 9)]; add('boat deck', 'boarding chains', 'metal', pipe(P, .2, 5))
for s in (1, -1):
    fence([(591.9, s*47.1), (790.5, s*47.1)], [(664, 680), (714.6, 724.6)]); fence([(791.7, s*47.1), (791.7, s*76.7), (902, s*76.7)], [(808, 824)])
fence([(591.9, -47.1), (591.9, 47.1)])
for s in (1, -1):                                                         # in the wing screens: the open side of the boat deck, and round the well of each stair
    add('boat deck', 'rails', 'white', rail([(903.2, s*76.7, 162), (922.4, s*76.7, 162)], 13, 6.4), rail([(905.5, s*69.4, 162), (914.6, s*69.4, 162)], 13, 4.6))
    add('bridge deck', 'rails', 'white', rail([(903.4, s*76.4, 185.2), (903.4, s*69.4, 185.2), (914.6, s*69.4, 185.2)], 13, 4.8))
for s in (1, -1): fence([(715.8, s*47.7), (715.8, s*56.6), (723.4, s*56.6)])                # the ladder landings

# Real openings: the portholes the profile shows, and a row of wheelhouse windows. The drawing has no front view, so the windows are assumed.
WINDOWS = [(y-2.4, y+2.4) for y in (-12.4, -6.2, 0, 6.2, 12.4)]
pierced = []                                                              # cut only once headroom.py has stretched the walls: stretching a wall with holes folds it over itself
def pierce(layer, *tools): pierced.append((layer, tools))
def sealed(m):
    if m.is_volume: return m
    m = m.copy(); m.merge_vertices(); m.update_faces(m.nondegenerate_faces()); trimesh.repair.fill_holes(m); m.fix_normals(); return m
def open_up(rise):
    for layer, tools in pierced:
        t = trimesh.boolean.union(list(tools)); t.apply_translation((0, 0, rise[layer]))
        for k in parts:
            if k[0] == layer and k[1] == ('bulwark' if layer == 'hull' else 'walls'): parts[k] = [trimesh.boolean.difference([sealed(m), t], engine='manifold', check_volume=False) if (m.bounds[0] < t.bounds[1]).all() and (m.bounds[1] > t.bounds[0]).all() else m for m in parts[k]]
hole = lambda x, z, y0, y1: rod((x, y0, z), (x, y1, z), 2.35, 20)              # a little wider than the rim's bore, so the two never share a surface
pierce('main deck', *[hole(x, 153.2, s*45, s*50) for s in (1, -1) for x in (614.6, 680.4, 866.4, 916.7)])
pierce('boat deck', *[hole(916.7, 173.1, s*29, s*34) for s in (1, -1)])
pierce('bridge deck', *[hole(916.7, 196.4, s*14, s*18) for s in (1, -1)], *[bx(920, 926, a, b, 197, 206) for a, b in WINDOWS])
for a, b in WINDOWS:
    add('bridge deck', 'wheelhouse windows', 'glass', bx(922.9, 923.1, a, b, 197, 206))
    add('bridge deck', 'window frames', 'door', trimesh.util.concatenate([bx(922.3, 923.9, a-.5, b+.5, z-.5, z) for z in (197.06, 206.44)]+[bx(922.3, 923.9, q-.25, q+.25, 197, 206) for q in (a-.2, b+.2, (a+b)/2)]))

# castle rails
def edge(poly, x0, x1, zf, s):
    xs = np.linspace(x0, x1, max(2, round(abs(x1-x0)/13)+1)); return [(x, s*max(0, waterline(x, 139)-1), zf(x)) for x in xs]
flat = lambda x: 158.6
r = edge(0, 145, 256.9, flat, 1); add('castles', 'rails', 'white', rail(edge(0, 256.9, 145, flat, -1)[::-1][:1] + r + [(256.9, -31, 158.6)], 8), rail([(256.9, -40, 158.6)] + edge(0, 256.9, 145, flat, -1), 8))
r = edge(0, 1487, 1599, fc_deck, 1); add('castles', 'rails', 'white', rail(r + edge(0, 1599, 1487, fc_deck, -1), 7.8, 6.6))
add('castles', 'rails', 'white', rail([(1487, waterline(1487, 139)-1, 157.1), (1487, 21.5, 157.1)], 7.8, 6.6), rail([(1487, 12, 157.1), (1487, 1-waterline(1487, 139), 157.1)], 7.8, 6.6))

# portholes and the galley doors, from the profile
def port(x, z, y, s):
    t = trimesh.creation.annulus(2.05, 2.75, 1.0, sections=20); d = cylinder(2.1, .12, sections=20); g = []
    for m in (t, d): m.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, (1, 0, 0))); m.apply_translation((x, s*(y+.4), z)); g.append(m)
    return g
for s in (1, -1):
    for x in (614.6, 680.4, 866.4, 916.7): a, b = port(x, 153.2, 47.75, s); add('main deck', 'porthole rims', 'brass', a); add('main deck', 'porthole glass', 'glass', b)
    a, b = port(916.7, 173.1, 31.4, s); add('boat deck', 'porthole rims', 'brass', a); add('boat deck', 'porthole glass', 'glass', b)
    a, b = port(916.7, 196.4, 16.15, s); add('bridge deck', 'porthole rims', 'brass', a); add('bridge deck', 'porthole glass', 'glass', b)
    for x, z in ((1519.6, 149.5), (1559.3, 149.5), (1581.8, 150.2)):
        y = waterline(x, 139); a, b = port(x, z, y-.1, s); th_ = math.atan2(waterline(x-3, 139)-waterline(x+3, 139), 6)
        for m in (a, b): m.apply_transform(trimesh.transformations.rotation_matrix(-s*th_, (0, 0, 1), (x, s*y, z)))
        c_ = rod((x, s*(y-4), z), (x, s*(y+3), z), 2.35, 20); c_.apply_transform(trimesh.transformations.rotation_matrix(-s*th_, (0, 0, 1), (x, s*y, z))); pierce('hull', c_)
        add('hull', 'porthole rims', 'brass', a); add('hull', 'porthole glass', 'glass', b)

# ---------------------------------------------------------------- stairs and ladders
add('main deck', 'stairs', 'steel', stairs((10, 139), (-10, 162), (796.5, 805.2), 11, 'y'), stairs((-10, 139), (10, 162), (807, 815.7), 11, 'y'))
for s in (1, -1):
    lo, hi = sorted((s*48.4, s*56.6)); add('main deck', 'stairs', 'steel', stairs((744.6, 139), (723.8, 162), (lo, hi), 11))
    lo, hi = sorted((s*70.6, s*76)); add('main deck', 'stairs', 'steel', stairs((904, 139), (917.4, 162), (lo, hi), 11)); add('boat deck', 'stairs', 'steel', stairs((904, 162), (917.4, 185.2), (lo, hi), 11))
add('tween deck', 'stairs', 'steel', stairs((202.9, 139), (230.2, 107.3), (-4.6, 4.6), 13))
add('tween deck', 'stairs', 'steel', stairs((728, 139), (749.5, 116.9), (-14.6, -8), 11), bx(722, 752, -16, -7, 116.3, 116.9), bx(722, 752, -52, -16, 116.3, 116.9))
add('castles', 'stairs', 'steel', stairs((-6.1, 139), (12.9, 157.1), (1478.6, 1485.6), 9, 'y'), bx(1478.4, 1486.5, 12.9, 21.4, 156.5, 157.1))
# accommodation ladder at the bulwark gap, on the side the profile shows. Drawn lowered; the viewer shows that one with the ship
# out of the water, and the stowed one at sea: hoisted level about its upper end, turned on edge, handrails folded, lashed to the side.
yl = -HB-1; hinge = (781.9, KEEL-2221); foot = (718.7, KEEL-2257.1); add('fittings', 'accommodation ladder, lowered', 'steel', stairs(foot, hinge, (yl-6.5, yl), 24)); nav['stairs'].pop()
xd, yd = 721.0, -HB+3.2                                                   # its davit
add('fittings', 'accommodation ladder davit', 'white', pipe([(xd, yd, 139), (xd, yd, 155), (xd, yd-1.6, 158.4), (xd, yd-4.6, 160), (xd, yd-8.2, 159.4)], .75, 10), rod((xd, yd, 139), (xd, yd, 141), 1.5, 12)); add('fittings', 'accommodation ladder davit', 'metal', rod((xd-.8, yd-8.2, 158.2), (xd+.8, yd-8.2, 158.2), 1.1, 12), rod((xd, yd-1.2, 145), (xd, yd+1.2, 145), .8, 10))
add('fittings', 'accommodation ladder tackle, lowered', 'rope', *[rod((xd+q, yd-8.2, 157.6), (xd+q*4, yl-3.2-q*7, foot[1]+2.6), .16, 5) for q in (-.45, .45)])
n = 'accommodation ladder, stowed'; L = math.hypot(hinge[0]-foot[0], hinge[1]-foot[1]); x1, x0 = hinge[0], hinge[0]-L; z1 = hinge[1]-.3; z0 = z1-6.5; y = -HB-2.0; tr = math.atan2(hinge[1]-foot[1], hinge[0]-foot[0])
def on_edge(x):
    m = bx(-1.3, 1.3, -.22, .22, z0, z1); m.apply_transform(trimesh.transformations.rotation_matrix(tr, (0, 0, 1))); m.apply_translation((x, y, 0)); return m
add('fittings', n, 'steel', *[on_edge(x0+(k+.5)*L/24) for k in range(24)], *[rod((x0, y, z), (x1, y, z), .45, 6) for z in (z0, z1)], *[rod((x0+2, y-1.5, z), (x1-2, y-1.5, z), .28, 5) for z in (z0+1.2, z1-1.2)], *[rod((x, y, z), (x, y-1.5, z+d), .24, 5) for x in (x0+2, (x0+x1)/2, x1-2) for z, d in ((z0, 1.2), (z1, -1.2))])
add('fittings', n, 'metal', *[bx(x-.7, x+.7, y-.6, -HB+.3, z0-1.3, z0-.4) for x in (x0+8, (x0+x1)/2, x1-8)]); add('fittings', n, 'rope', *[pipe([(x, -HB+.4, z1+3), (x, y-1.6, z1+.6), (x, y-1.9, (z0+z1)/2), (x, y-1.6, z0-.4), (x, -HB+.4, z0-1.6)], .22, 5) for x in (x0+14, x1-22)], *[rod((xd+q, yd-8.2, 157.6), (xd+q*3, y-.2, z1), .16, 5) for q in (-.45, .45)])
for s_ in (1, -1):                                                       # chains across the gangways at sea
    for z in (142.5, 146.2, 149): t = np.linspace(0, 1, 9); add('fittings', 'gangway chains, stowed', 'metal', pipe([(763.5+10.2*q, s_*(HB-.5), z-1.1*4*q*(1-q)) for q in t], .16, 5))

# ---------------------------------------------------------------- stack, vents, skylight
sx = 826.3
ann = LineString([(sx, 0), (sx+.01, 0)]).buffer(10, 24)
flue = LineString([(sx, 0), (sx+.01, 0)]).buffer(6.3, 16); cape = LineString([(sx, 0), (sx+.01, 0)]).buffer(16.15, 20)      # an open flue inside the casing, with the drawing's wide cape round its mouth
add('stack', 'stack', 'stack', prism(ann.difference(ann.buffer(-.8)), KEEL-2254.6, 273), prism(flue.difference(flue.buffer(-.5)), KEEL-2254.6, 276.9), prism(cape.difference(flue.buffer(-.2)), 275.3, 276))
add('stack', 'flue', 'black', prism(flue.buffer(-.5).difference(flue.buffer(-.62)), 178, 276.7), rod((sx, 0, 178), (sx, 0, 178.4), 5.8, 24))
COWLS = []                                                            # the throat of each, for its red lining
def cowl(x, y, z0, ztop, face, r=3.5):
    """An open horn: straight stem, an easy bend that never pinches, then the flare to a rolled lip."""
    R, B = 6.6, 7.2; zc = ztop-R; path = [((x, y, z), 0., r) for z in (z0, zc-B-6, zc-B)]
    path += [((x+face*B*(1-math.cos(a)), y, zc-B+B*math.sin(a)), a, r+1.3*(a/(math.pi/2))**1.5) for a in np.linspace(0, math.pi/2, 13)[1:]]
    path += [((x+face*(B+d), y, zc), math.pi/2, r+1.3+(R-r-1.3)*(d/3.4)**1.7) for d in (.9, 1.8, 2.6, 3.4)]
    def skin(rows, t):
        V = np.array([[np.array(c)+(q-t)*(math.cos(w)*np.array((face*math.cos(a), 0, -math.sin(a)))+math.sin(w)*np.array((0, 1, 0))) for w in np.linspace(math.pi, 3*math.pi, 33)] for c, a, q in rows]).reshape(-1, 3)      # sewn up the back, with the paint wrapped round it
        m = trimesh.Trimesh(V, [f for i in range(len(rows)-1) for j in range(32) for p, q in [(33*i+j, 33*i+j+1)] for f in ((p, q, p+33), (q, q+33, p+33))], process=False)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff([c for c, _, _ in rows], axis=0), axis=1))]; m.metadata['uv'] = np.array([(w*r, x) for x in run for w in np.linspace(math.pi, 3*math.pi, 33)])*M/1.5; return m
    lip = trimesh.creation.torus(R-.12, .3, major_sections=40, minor_sections=8); lip.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, (0, 1, 0))); lip.apply_translation(path[-1][0])
    out = skin(path, 0); lining = skin(path[1:], .28); lining.invert(); COWLS.append((lining, rod((x, y, zc-B-5.9), (x, y, zc-B-5.5), r-.3, 20))); return [out, lip]
for x, y in ((734.4, 25.8), (766.0, 25.8), (734.4, -25.8), (766.0, -25.8)): add('fittings', 'cowl ventilators', 'buff', *cowl(x, y, 162, 199.5, 1))
for y in (11.9, -12.3): add('fittings', 'cowl ventilators', 'buff', *cowl(138, y, 139, 176.3, -1))
def mushroom(x, y, q):
    m = trimesh.creation.revolve(np.array([(0, 0), (q*1.05, 0), (q*1.05, .5), (q*.72, .7), (q*.72, 4.6), (q*.95, 4.9), (q*1.42, 4.7), (q*1.5, 5), (q*1.42, 5.7), (q*1.1, 6.4), (q*.6, 6.9), (0, 7.05)]), sections=28); m.apply_translation((x, y, 162)); return m
for x, y, q in ((847.4, 50, 2.8), (847.4, -48, 2.8), (787.6, 38.6, 2.2), (787.6, -38.6, 2.2)):      # circles on the plan, unnamed: taken for mushroom ventilators. Drawn right in front of the two doors; stood clear of them here
    add('fittings', 'deck vents', 'buff', mushroom(x, y, q))
add('boat deck', 'skylight', 'wall', *[side([(705.8, 162), (753.3, 162), (753.3, 165.6), (705.8, 165.6)], y-.4, y+.4) for y in (18.6, -18.6)],
    *[(lambda m: m)(bx(x-.4, x+.4, -19, 19, 162, 165.6)) for x in (706.2, 752.9)])
for x in (705.8, 752.5): add('boat deck', 'skylight', 'wall', trimesh.Trimesh([(x+d, y, z) for d in (0, .8) for y, z in ((-19, 165.4), (19, 165.4), (0, 172.1))], [(0, 2, 1), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)]))
for s in (1, -1):
    n = np.array((0, s*6.6, 19.)); n /= np.linalg.norm(n); spots = [np.array((x, s*9.7, 172.2-6.6*9.7/19)) for x in (713, 723.6, 734, 744.5)]
    leaf = side_y([(0, 172.2), (s*19.6, 172.2-6.6*19.6/19), (s*19.6, 171.5-6.6*19.6/19), (0, 171.5)], 705.4, 753.7)                      # each leaf is a plate with four lights cut through it, over the open engine casing
    add('boat deck', 'skylight', 'wall', trimesh.boolean.difference([leaf, trimesh.boolean.union([rod(a-n*3, a+n*3, 2.42, 28) for a in spots], engine='manifold')], engine='manifold'))
    for a in spots:
        rim = trimesh.creation.annulus(2.3, 3.0, .75, sections=28); rim.apply_transform(trimesh.geometry.align_vectors((0, 0, 1), n)); rim.apply_translation(a+n*.1); add('boat deck', 'skylight rims', 'brass', rim); add('boat deck', 'skylight glass', 'glass', rod(a-n*.25, a-n*.12, 2.4, 28))
add('boat deck', 'skylight', 'wall', rod((705.4, 0, 172.3), (753.7, 0, 172.3), .5, 10))
add('fittings', 'life raft', 'wood', *[bx(598.1, 653.8, y0, y0+3.4, 162+(0 if k % 2 else .0), 167.7) for k, y0 in enumerate(np.arange(-13.9, 12, 4.05))])

# ---------------------------------------------------------------- boats and davits
# Every rope, wire and flag moves, so none is modelled here: rigging.py strings them from these fixed points.
DAVITS, BOOMS = [], []
def boat(x0, x1, y, z0, z1):
    L = x1-x0; n = 25; V, F = [], []; ts = (1-np.cos(np.linspace(0, math.pi, n)))/2; m_ = 8
    for t in ts:
        e = min(t, 1-t)*L; w = BW*(1-(1-min(1, e/22))**1.9)
        zt = z1+2.0*(2*t-1)**4; zb = z0+(z1-z0)*.62*(1-min(1, e/14))**2
        for k in range(m_+1):
            a = math.pi*k/m_; c, s = math.cos(a), math.sin(a); V.append((x0+t*L, y+w*np.sign(c)*abs(c)**.6, zt-(zt-zb)*s**.7))
    q = m_+1
    for i in range(n-1):
        for k in range(m_): p = i*q+k; F += [(p, p+1, p+q), (p+1, p+q+1, p+q)]
        F += [(i*q, (i+1)*q, i*q+m_), ((i+1)*q, (i+1)*q+m_, i*q+m_)]
    m = trimesh.Trimesh(V, F, process=True); m.update_faces(m.nondegenerate_faces()); m.fix_normals(); return m
for s in (1, -1):
    for x0, x1, z0, z1 in BOATS:
        add('boats', 'lifeboats', 'boat', boat(x0, x1, s*BY, z0, z1))
        for x in (x0+16, x1-16):
            ztop = 183.5; arc = [(x, s*(75.8-(75.8-BY)*(1-math.cos(a))), ztop-9+9*math.sin(a)) for a in np.linspace(0, math.pi/2, 7)]
            add('boats', 'davits', 'white', pipe([(x, s*75.8, 139)]+arc, .75, 8)); DAVITS.append((x, s, arc[-1][1], arc[-1][2], z1))

# ---------------------------------------------------------------- masts, booms, aerial
def mast(x0, x1, top, pole=None, px=None):
    c, q = (x0+x1)/2, (x1-x0)/2; add('rigging', 'masts', 'mast', rod((c, 0, 139), (c, 0, top), q, 20))
    if pole: add('rigging', 'masts', 'mast', rod((px, 0, top-1), (px, 0, pole), .55, 8))
mast(417.7, 425.4, 253.6, KEEL-2080.1, 422.9); mast(581.4, 586.3, 232.4, KEEL-2091.9, 581.8)
mast(1085.7, 1090.6, 232.4, KEEL-2091.9, 1090.2); mast(1258, 1265.7, 277.2, KEEL-2052.4, 1264)
# Seven booms in profile, fourteen in the particulars (6 x 1 ton, 6 x 10, 2 x 30): each is a pair, spread over its hatch.
for (hx, hz), (tx, tz_), (lx, lz), (mx, mz), r in [
    ((417.7, 155.6), (332.1, 160.7), (337.4, 160.4), (417.7, 241.6), .95), ((425.5, 155.3), (511.5, 160.4), (506.2, 160.1), (425.5, 241.3), .95),
    ((581.4, 153.7), (514.2, 157.8), (518.4, 157.5), (581.4, 222.2), .95), ((1085.6, 153.5), (1018.5, 157.6), (1023.5, 157.3), (1085.6, 222.2), 1.15),
    ((1090.6, 153.7), (1157.8, 157.8), (1152.8, 157.5), (1090.6, 222.4), 1.15), ((1258, 155.1), (1172.4, 161), (1174.4, 160.8), (1258, 263.1), 1.15),
    ((1265.7, 154.9), (1351.3, 160.8), (1349.3, 160.6), (1265.7, 262.9), 1.15)]:
    for s in (1, -1):
        f = (lx-hx)/(tx-hx); add('rigging', 'cargo booms', 'mast', rod((hx, s*3, hz), (tx, s*24, tz_), r, 10))
        BOOMS.append(((hx, s*3, hz), (tx, s*24, tz_), (lx, s*(3+21*f), lz), (mx, s*1.5, mz)))
add('rigging', "crow's nest", 'steel', prism(LineString([(1271.4, 0), (1271.41, 0)]).buffer(5.15, 16).difference(LineString([(1271.4, 0), (1271.41, 0)]).buffer(4.5, 16)).difference(sbox(1264, -2.7, 1269, 2.7)), 230.3, 246.5), prism(LineString([(1271.4, 0), (1271.41, 0)]).buffer(5.1, 16).difference(sbox(1265, -2.7, 1270, 2.7)), 230.3, 231))
add('rigging', 'aerial mast', 'mast', rod((836, 0, 270), (836.3, 0, KEEL-2053.3), .45, 6))
AERIAL = [[(x, 0, KEEL-y) for x, y in bez(c, 18)] for c in ([(581.4, 2091.9), (673.2, 2091.9), (836.3, 2053.3), (836.3, 2053.3)], [(836.3, 2053.3), (836.3, 2053.3), (1012.7, 2091.9), (1090.6, 2091.9)],
          [(581.4, 2091.9), (581.4, 2091.9), (774.8, 2079), (845.3, 2068.8)], [(1090.6, 2091.9), (1090.6, 2091.9), (929.5, 2088.1), (845.3, 2068.8)])]
LEAD_IN = [(845.3, 0, KEEL-2068.8), (865.8, 0, 209.2)]

# ---------------------------------------------------------------- ends of the ship
add('fittings', 'ensign staff', 'mast', rod((106.2, 0, 146), (99.4, 0, 184.3), .5, 8)); add('fittings', 'jackstaff', 'mast', rod((1598.6, 0, 163), (1598.6, 0, 176.8), .35, 8))
zf = fc_deck(1528.6); add('fittings', 'windlass', 'metal', rod((1528.6, -13, zf+4.2), (1528.6, 13, zf+4.2), 4.2, 20), *[trimesh.boolean.difference([rod((1528.6, s*8, zf+4.2), (1528.6, s*11, zf+4.2), 8.3, 24), bx(1500, 1550, -30, 30, zf-20, zf-.1)], engine='manifold') for s in (1, -1)], *[bx(1524, 1533, s*14-.8, s*14+.8, zf-1, zf+7) for s in (1, -1)])
def on_hull(m, s, lift=0):                                            # shape modelled as (x, outward, z), laid against the plating
    v = m.vertices.copy(); m.vertices = np.c_[v[:, 0], [s*(half(x, z)+w+lift) for x, w, z in v], v[:, 2]]; m.fix_normals(); return m
for s in (1, -1):                                                     # stockless bower anchors housed where the profile shows them
    xa, za = 1572, 126
    hawse = trimesh.creation.annulus(3.4, 4.8, 1.4, sections=24); hawse.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, (1, 0, 0))); hawse.apply_translation((xa, .5, za))
    add('fittings', 'hawse pipes', 'metal', on_hull(hawse, s)); hub = cylinder(3.4, .3, sections=24); hub.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, (1, 0, 0))); hub.apply_translation((xa, .2, za)); add('fittings', 'hawse pipes', 'black', on_hull(hub, s))
    fluke = lambda k: side([(xa+k*2.2, za-17), (xa+k*8.5, za-17.5), (xa+k*8.8, za-12), (xa+k*6.0, za-3), (xa+k*4.4, za-11)], .6, 2.2)
    add('fittings', 'bower anchors', 'metal', on_hull(bx(xa-1.1, xa+1.1, .4, 2.4, za-17, za+1).subdivide_to_size(4), s), on_hull(side([(xa-6.5, za-17), (xa+6.5, za-17), (xa+4.5, za-20.5), (xa-4.5, za-20.5)], .2, 3.4), s), *[on_hull(fluke(k), s) for k in (1, -1)])
for z, layer in ((185.2, 'bridge deck'), (209.2, 'flying bridge')):    # wheel and pedestal
    w = trimesh.creation.torus(3.6, .35, 24, 8); w.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, (0, 1, 0))); w.apply_translation((911.2, 0, z+11.4))
    hub = (911.2, 0, z+11.4); X = trimesh.geometry.align_vectors((0, 0, 1), (1, 0, 0)); face = lambda m, dx=0: m.apply_transform(X).apply_translation((hub[0]+dx, 0, hub[2]))
    spin = lambda prof, n=16: trimesh.creation.revolve(np.array(prof, float), sections=n)
    felloe = spin([(2.75, -.34), (3.4, -.34), (3.52, -.2), (3.52, .2), (3.4, .34), (2.75, .34), (2.63, .2), (2.63, -.2), (2.75, -.34)], 48)      # rim, turned spokes with handles, brass boss and inlay
    spokes = []
    for a in np.arange(8)*math.pi/4: q = spin([(0, .5), (.3, .5), (.17, 1.0), (.26, 1.5), (.17, 2.1), (.24, 2.6), (.24, 3.5), (.13, 3.62), (.24, 3.95), (.27, 4.3), (.18, 4.7), (0, 4.8)], 12); q.apply_transform(trimesh.geometry.align_vectors((0, 0, 1), (0, math.cos(a), math.sin(a)))); q.apply_translation(hub); spokes.append(q)
    add(layer, 'wheel', 'furniture', face(felloe), *spokes); add(layer, 'wheel fittings', 'brass', face(spin([(0, -.5), (.62, -.5), (.72, -.36), (.72, .36), (.62, .5), (.3, .62), (0, .66)], 28)), *[face(spin([(2.95, 0), (3.2, 0), (3.2, .03), (2.95, .03), (2.95, 0)], 48), d) for d in (.335, -.365)], rod((911.4, 0, z+11.4), (912.1, 0, z+11.4), .42, 18), block(911.7, 914, -.9, .9, z+12.75, z+12.85), block(912.3, 913.4, -1.36, 1.36, z+7, z+8.6, .05))
    add(layer, 'wheel', 'furniture', block(911.9, 913.7, -1.2, 1.2, z+.9, z+12.3, .2), block(911.4, 914.2, -1.6, 1.6, z, z+.95, .22), block(911.6, 914, -1.45, 1.45, z+12.2, z+12.75, .16))

# ---------------------------------------------------------------- engine and boilers
ez = lambda y: KEEL-y
add('machinery', 'engine', 'engine', bx(721.1, 804.9, -19.8, 19.8, ez(2295.4)+LIFT, ez(2276.7)+LIFT), bx(722.1, 802, -17, 17, ez(2343.2)+LIFT, ez(2331.1)+LIFT), bx(720.4, 804.9, -19.8, 19.8, ez(2349.1)+LIFT, ez(2343.2)+LIFT))
for a, b in ((723.4, 732.6), (749.7, 759.1), (776.3, 785.4)): add('machinery', 'engine', 'engine', bx(a, b, -15, -9, ez(2334.4)+LIFT, ez(2295.4)+LIFT), bx(a, b, 9, 15, ez(2334.4)+LIFT, ez(2295.4)+LIFT))
bs = [(821.1, 2349.4), (821.1, 2346.9), (824, 2344.1), (823.8, 2327.6), (824.3, 2327.6), (824.3, 2309.1), (822.8, 2309.1), (822.8, 2304.3), (823.8, 2304.3), (823.8, 2288), (828, 2283.1), (890, 2283.1), (894.5, 2285.5), (896.3, 2289.5),
      (896.3, 2304.3), (897.8, 2304.3), (897.8, 2309.1), (896.4, 2309.1), (896.4, 2327.6), (896.9, 2327.6), (896.9, 2344.1), (899.6, 2346.9), (899.6, 2349.4)]
for y0, y1, n in ((12, 58.5, 'port boiler'), (-58, -16.1, 'starboard boiler')):
    add('machinery', n, 'boiler', side([(x, ez(y)) for x, y in bs], y0, y1))
    for x in (836.9, 852.5, 868.2, 883.8):
        for y, s in ((y0, -1), (y1, 1)): add('machinery', n, 'brass', rod((x, y-.2*s, ez(2334.4)), (x, y+.8*s, ez(2334.4)), 1.8, 14))
    yc = (y0+y1)/2; add('machinery', 'uptakes', 'stack', pipe([(840, yc, ez(2284)), (838, yc*.8, 84), (828, yc*.12, 104)], 5.2, 16))
    add('machinery', 'steam pipes', 'brass', pipe([(804, yc*.3, ez(2286)+LIFT), (811, yc*.4, ez(2286)+LIFT), (814, yc*.55, ez(2278)+LIFT*.6), (818, yc*.7, ez(2292)), (826, yc*.8, ez(2292))], 1.7, 10))
