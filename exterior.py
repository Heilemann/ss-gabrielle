"""Paint, lettering, marks and the climbing ladders on the outside of the ship. Ladders are not on the drawing: it leaves
no way up to the flying bridge, the aftcastle deck or the crow's nest. The colours and port of registry are assumptions too."""
import numpy as np, trimesh
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from shapely.geometry import Polygon, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from build import *

# ---- lettering, cut as thin shapes and wrapped onto the plating
def letters(text, h, face='Arial Narrow', bold=True):
    """The words as one shape, h points tall, starting at 0."""
    out = Polygon()
    for q in TextPath((0, 0), text, size=100, prop=FontProperties(family=[face, 'DejaVu Sans'], weight='bold' if bold else 'normal')).to_polygons(closed_only=True):
        if len(q) > 3: out = out.symmetric_difference(Polygon(q).buffer(0))
    cap = TextPath((0, 0), 'H', size=100, prop=FontProperties(family=[face, 'DejaVu Sans'], weight='bold')).get_extents().height
    out = affinity.scale(out, h/cap, h/cap, origin=(0, 0)); return affinity.translate(out, -out.bounds[0], 0)
def wrap(shape, place):
    """Lay a flat shape on the hull: place(u, v) -> (x, y, z)."""
    for q in polys(shape):
        v, f = trimesh.creation.triangulate_polygon(q.segmentize(1.2), engine='earcut'); m = trimesh.Trimesh([place(*p) for p in v], f); yield m
def on_side(x0, z0, s):
    """Words read left to right from outside: towards the bow to starboard, towards the stern to port."""
    def f(u, v): x = x0-s*u; z = z0+v; return x, s*(half(x, z)+.16), z
    return f
def on_stern(z0, w):
    def f(u, v):
        y, z = w/2-u, z0+v; lo, hi = e_aft(z), 235.
        for _ in range(26):
            c = (lo+hi)/2; lo, hi = (c, hi) if half(c, z) < abs(y) else (lo, c)
        return lo-.2, y, z
    return f
W = 'paint_white'
name = letters('GABRIELLE', 6.2); L = name.bounds[2]
for s, x in ((-1, 1497), (1, 1497+L)): add('hull', 'name on the bow', W, *wrap(name, on_side(x, 127.5, s)))
for t, h, z in (('GABRIELLE', 6.0, 130.5), ('GÖTEBORG', 4.2, 123.2)): g = letters(t, h); add('hull', 'name on the stern', W, *wrap(g, on_stern(z, g.bounds[2])))
for s in (1, -1):                                                     # draught marks at every second foot, six inches tall, and the load line
    for ft in range(8, 31, 2):
        g = letters(str(ft), 1.75); z = ft*PT_PER_FT; w = g.bounds[2]
        for x in (e_fwd(z)-9, 199): add('hull', 'draught marks', W, *wrap(g, on_side(x-s*-w/2, z, s)))
    disc = LineString([(5, 0), (5.01, 0)]).buffer(1.75, 20); ring = unary_union([disc.difference(disc.buffer(-.35)), sbox(2.2, -.17, 7.8, .17), sbox(14, -8, 14.35, 6)]+[sbox(14.3, z, 17.2, z+.3) for z in (6-.3, 3, 0, -3)]+[sbox(11, z, 14, z+.3) for z in (4.5, -8)])
    add('hull', 'load line', W, *wrap(ring, on_side(845+s*8, 90, s)))
    xs = np.linspace(e_aft(85)+.2, e_fwd(85)-.2, 260); V = [(x, s*(half(x, z)+.12), z) for x in xs for z in (84.2, 85.7)]; F = [q for i in range(259) for q in ((2*i, 2*i+2, 2*i+1), (2*i+1, 2*i+2, 2*i+3))]
    add('hull', 'boot-topping line', W, trimesh.Trimesh(V, F))
    for x in np.arange(284, 1470, 17.3):                              # bulwark stays
        if 755 < x < 782 or 590 < x < 924 and int(x/17.3) % 2: continue
        y = waterline(x, 139)-.9; add('hull', 'bulwark stays', 'white', prism(sbox(x-.25, min(s*y, s*(y-3.4)), x+.25, max(s*y, s*(y-3.4))), 139, 139.6), side([(x-.25, 139), (x+.25, 139), (x+.25, 148.8), (x-.25, 148.8)], *sorted((s*(y-.5), s*y))),
                                      trimesh.Trimesh([(x-.2, s*y, 139), (x-.2, s*(y-3.2), 139), (x-.2, s*y, 148), (x+.2, s*y, 139), (x+.2, s*(y-3.2), 139), (x+.2, s*y, 148)], [(0, 1, 2), (3, 5, 4), (0, 3, 1), (1, 3, 4), (1, 4, 2), (2, 4, 5)]))
    xs = np.linspace(270, 1470, 200); xs = xs[(xs < 760) | (xs > 777)]    # teak capping rail
    for seg in (xs[xs < 768], xs[xs > 768]):
        V = [(x, s*(waterline(x, 139)-a), z) for x in seg for a, z in ((-.5, 149.5), (-.5, 150.2), (1.6, 150.2), (1.6, 149.5))]; n = len(seg)
        F = [q for i in range(n-1) for j in range(4) for a, b in [(4*i+j, 4*i+(j+1) % 4)] for q in ((a, b, a+4), (b, b+4, a+4))]; m = trimesh.Trimesh(V, F); m.fix_normals(); add('hull', 'capping rail', 'furniture', m)

# ---- funnel livery
o = LineString([(826.3, 0), (826.31, 0)]).buffer(10.12, 24); add('stack', 'funnel band', 'buff', prism(o.difference(o.buffer(-.1)), 240, 256))
for z in (212, 238.5, 257.5, 271.5): add('stack', 'funnel hoops', 'stack', prism(o.buffer(.35).difference(o.buffer(-.1)), z, z+.8))
add('stack', 'steam pipe', 'copper', rod((815.2, 0, 186), (815.2, 0, 266), .9, 10)); add('stack', 'whistle', 'brass', rod((815.2, 0, 262), (812.6, 0, 262), .5, 8), rod((812.6, 0, 261), (812.6, 0, 267), 1.0, 12))

# ---- ladders the drawing leaves out
add('bridge deck', 'flying bridge ladder', 'metal', ladder(860.2, -8, 185.2, 209.2, (1, 0), off=(866, -8, 209.2)), *[rod((860.9, -8+d, 209.2), (860.9, -8+d, 221), .3, 6) for d in (3.4, -3.4)])
add('main deck', 'aftcastle ladder', 'metal', ladder(258.3, -35.5, 139, 158.6, (-1, 0), off=(251, -35.5, 158.6)), *[rod((257.3, -35.5+d, 158.6), (257.3, -35.5+d, 166.6), .3, 6) for d in (3.4, -3.4)])
add('rigging', "crow's nest ladder", 'steel', ladder(1266.4, 0, 139, 231, (-1, 0), w=4, off=(1273, 0, 231)))

# ---- where to look from
E_ = 18.5
for n, e, t, f in [
    ('Off the starboard bow', (2060, -560, 330), (900, 0, 110), 34), ('Under the bow', (1720, -95, 100), (1480, 10, 150), 58), ('At the waterline', (1050, -230, 92), (1010, 0, 150), 60),
    ('Following in the wake', (-190, -40, 175), (420, 0, 165), 50), ('Low on the port quarter', (-60, 240, 105), (420, 0, 150), 52), ('Rudder and propeller', (60, -105, 34), (165, 0, 44), 55), ('Gull over the funnel', (560, -190, 400), (880, 0, 165), 52)]: camera('Outside', n, e, t, f)
for n, e, t, f in [("Crow's nest, looking ahead", (1274, 0, 231+E_), (1560, 0, 175), 70), ('Foremast, looking aft', (1258, -10, 268), (850, 6, 175), 60), ('Foremast truck', (1264, -8, 300), (1500, 0, 150), 68), ('Funnel top', (800, -28, 292), (1150, 10, 150), 66), ('Flying bridge', (876, 0, 209.2+E_), (1240, 0, 185), 66)]: camera('Aloft', n, e, t, f)
