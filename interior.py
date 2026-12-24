"""Furnishes the accommodation: deckhouse, captain's deck, bridge, forecastle and aftcastle.

Rooms are found from the drawn walls (B.used) with each doorway closed by a chord, so floors, linings and ceilings follow
the plan. Furniture is built against a wall in its own frame (x along the wall, y out into the room) and placed with at().
The drawing names the rooms but shows no furniture: every fitting here is typical of a freighter of about 1930."""
import math, random
import numpy as np, trimesh
from shapely.geometry import LineString, Point, Polygon, box as sbox
from shapely.ops import unary_union, nearest_points
from trimesh.creation import revolve, triangulate_polygon, torus
import build as B
from build import add, prism, rod, pipe, panel, crate, dial, lamp, camera, outline, waterline, fc_deck, polys, CELL, M

rnd = random.Random(1933)
MAIN, BOAT, BRIDGE = 139.0, 162.0, 185.2
bag = {}
def keep(layer, name, mat, *ms):
    for m in ms:
        if m is not None: bag.setdefault((layer, name, mat, 'uv' in m.metadata), []).append(m)

# ---------------------------------------------------------------- shapes
box = B.block
def rod(a, b, r, n=8): return B.rod(a, b, r, B.sides(r, n))
def pipe(pts, r, n=8): return B.pipe(pts, r, B.sides(r, n))
def turn(prof, c=(0, 0, 0), n=16):
    prof = np.array(prof, float); m = revolve(prof, sections=B.sides(prof[:, 0].max(), n)); m.apply_translation(c); return m
def soft(x0, x1, y0, y1, z0, z1, p=3.2, n=12, k=6):
    """A cushion: a rounded block."""
    n, k = max(9, round(n*1.35)), max(5, round(k*1.35))
    a = np.linspace(0, 2*math.pi, n*2, endpoint=False); b = np.linspace(-math.pi/2, math.pi/2, k+1); e = 2/p; f = lambda q: np.sign(q)*np.abs(q)**e
    V = [((x0+x1)/2+(x1-x0)/2*f(math.cos(t))*f(math.cos(s)), (y0+y1)/2+(y1-y0)/2*f(math.cos(t))*f(math.sin(s)), (z0+z1)/2+(z1-z0)/2*f(math.sin(t))) for t in b for s in a]
    N = n*2; F = []
    for i in range(k):
        for j in range(N): q, r = i*N+j, i*N+(j+1) % N; F += [(q, r, q+N), (r, r+N, q+N)]
    m = trimesh.Trimesh(V, F, process=False); m.fix_normals(); m.metadata['round'] = True; return m
def cover(x0, x1, y0, y1, z0, z1, along='x'):
    """Blanket: a rounded block with the stripes running across it once."""
    m = soft(x0, x1, y0, y1, z0, z1, 7, 9, 5); m.metadata.clear(); v = m.vertices
    s, t = (v[:, 0]-x0, v[:, 1]) if along == 'x' else (v[:, 1]-y0, v[:, 0])
    m.metadata['uv'] = np.c_[(t+v[:, 2])*M, s/((x1-x0) if along == 'x' else (y1-y0))]; return m

class Piece:
    def __init__(s, w): s.w = w; s.i = []
    def __call__(s, name, mat, *ms): s.i += [(name, mat, m) for m in ms if m is not None]; return s
FLIP = [np.eye(4)]                                                       # mirror in force: starboard rooms repeat port ones
def at(p, layer, z, face, wall, c, tilt=None):
    """Stand a piece with its back to `wall`, centred at c along it, facing +x, -x, +y or -y (or an angle, with wall=(x, y) its centre)."""
    if isinstance(face, str):
        th = {'+y': 0, '-y': math.pi, '+x': -math.pi/2, '-x': math.pi/2}[face]
        o = {'+y': (c-p.w/2, wall), '-y': (c+p.w/2, wall), '+x': (wall, c+p.w/2), '-x': (wall, c-p.w/2)}[face]
    else: th = face; o = (wall[0]-math.cos(th)*p.w/2, wall[1]-math.sin(th)*p.w/2)
    T = trimesh.transformations.rotation_matrix(th, (0, 0, 1)); T[:3, 3] = (*o, z); T = FLIP[-1] @ T
    for name, mat, m in p.i:
        m = m.copy(); uv = m.metadata.get('uv'); m.apply_transform(T)
        if uv is not None: m.metadata['uv'] = uv
        keep(layer, name, mat, m)

# ---------------------------------------------------------------- furniture
def bunks(L=21.4, D=8.4, low=4.2, high=13.6, tidy=None, posts=None):
    p = Piece(L); top = posts or high+4.6
    for x in (.35, L-.35):
        for y in (.5, D-.3): p('Crew bunks', 'white', rod((x, y, 0), (x, y, top), .32, 8))
        for z in np.arange(low+3, high, 3.1): p('Crew bunks', 'white', rod((x, .5, z), (x, D-.3, z), .2, 6))
        p('Crew bunks', 'white', rod((x, .5, top), (x, D-.3, top), .25, 6))
    for z in (low, high):
        p('Crew bunks', 'white', box(.35, L-.35, .3, .7, z-.6, z+.2), box(.35, L-.35, D-.5, D-.15, z-.6, z+.2), box(.2, .55, .5, D-.3, z-.6, z+.2), box(L-.55, L-.2, .5, D-.3, z-.6, z+.2))
        p('Crew bunks', 'furniture', box(L*.3, L-1, D-.45, D-.1, z+.2, z+2.6))
        p('Mattresses and pillows', 'canvas', soft(.7, L-.7, .7, D-.7, z, z+1.7, 8, 5, 3), soft(1, 4.6, 1.3, D-1.3, z+1.4, z+2.8, 2.8, 6, 4))
        t = rnd.random()
        if t < .75: p('Wool blankets', 'wool', cover(5.4+rnd.random()*1.5, L-.6, .55, D-.6, z+.4, z+2.1))
        elif t < .9: p('Wool blankets', 'wool', cover(L-6.5, L-1, .9, D-.9, z+1.5, z+3.2))              # stripped and folded at the foot
        else: p('Wool blankets', 'wool', cover(6+rnd.random()*3, L-.6, 1.6, D-.5, z+.6, z+2.7))
    return p
def berth(L=22, D=8.8, h=5.6, curtain=True, H=20.6):
    """An officer's bunk: panelled, with drawers under and a curtain on a brass rail."""
    p = Piece(L)("Officers' berths", 'furniture', box(0, L, .2, D-.3, 0, h), box(0, .5, .2, D, 0, h+5), box(L-.5, L, .2, D, 0, h+3), box(L*.32, L-.5, D-.45, D, h-.4, h+2.8))
    n = 3
    for k in range(n):
        a, b = .8+(L-1.6)*k/n+.3, .8+(L-1.6)*(k+1)/n-.3
        for z in (.7, 3.2): p("Officers' berths", 'door', box(a, b, D-.35, D-.05, z, z+2.1)); p("Officers' berths", 'brass', rod(((a+b)/2, D-.1, z+1.05), ((a+b)/2, D+.3, z+1.05), .24, 8))
    p('Mattresses and pillows', 'canvas', soft(.6, L-.6, .4, D-.6, h, h+1.9, 8, 10, 4), soft(1, 5, 1.2, D-1.4, h+1.5, h+3.2, 2.8, 8, 5))
    p('Wool blankets', 'wool', cover(6, L-.6, .35, D-.5, h+.4, h+2.3))
    if curtain:
        p("Berth curtains", 'brass', rod((.2, D+.45, H-1.6), (L-.2, D+.45, H-1.6), .18, 6)); xs = np.linspace(L-4.2, L-.5, 26); ys = D+.45+.32*np.sin(np.arange(26)*1.35)
        p("Berth curtains", 'dado', B.wall(list(zip(xs, ys)), h+1.0, H-1.7, .1))
    return p
def lockers(n=2, w=4.6, d=5.0, h=19.4, mat='furniture'):
    p = Piece(n*w)('Clothes lockers', mat, box(0, n*w, .2, d-.25, .7, h), box(.3, n*w-.3, .4, d-.7, 0, .7))
    for k in range(n):
        a = k*w; p('Clothes lockers', 'door' if mat == 'furniture' else mat, box(a+.2, a+w-.2, d-.3, d, 1, h-.3)); p('Clothes lockers', 'brass', box(a+w-1, a+w-.6, d, d+.25, h*.5, h*.5+1.3))
        for z in (h-2.2, h-2.8, h-3.4): p('Clothes lockers', 'metal', box(a+1.3, a+w-1.3, d-.02, d+.05, z, z+.25))
    return p
def bunkside(p, x, y, z): pass
def basin(mirror=True):
    w = 6.2; p = Piece(w); c = (w/2, 2.7, 0)
    p('Washbasins', 'white_china', turn([(0, 8.0), (1.6, 8.05), (2.15, 9.0), (2.3, 9.7), (2.65, 9.75), (2.65, 9.4), (2.4, 8.4), (1.5, 7.3), (0, 7.2)], c, 16), box(.5, w-.5, .2, 1.1, 8.9, 9.75))
    p('Washbasins', 'white', rod((w/2, 2.4, 7.3), (w/2, 2.4, 5.6), .3, 8), rod((w/2, 2.4, 5.6), (w/2, .3, 5.2), .3, 8), box(1, 1.4, .2, 1.0, 7.2, 8.8), box(w-1.4, w-1, .2, 1.0, 7.2, 8.8))
    for x in (1.7, w-1.7): p('Washbasins', 'brass', rod((x, .7, 9.7), (x, .7, 10.7), .2, 8), rod((x, .7, 10.4), (x, 1.7, 10.3), .15, 6), rod((x-.35, .7, 10.8), (x+.35, .7, 10.8), .12, 6))
    if mirror:
        p('Shaving mirrors', 'furniture', box(1, w-1, .15, .45, 12.7, 18)); p('Shaving mirrors', 'glass', box(1.35, w-1.35, .4, .5, 13.05, 17.65))
        p('Shaving mirrors', 'furniture', box(.9, w-.9, .15, 1.5, 12.1, 12.4)); p('Shaving mirrors', 'white_china', turn([(0, 0), (.42, 0), (.45, 1), (.38, 1), (.36, .15), (0, .15)], (1.8, .9, 12.4), 10))
        p('Towels', 'brass', rod((w-.35, .2, 7.7), (w-.35, 3.9, 7.7), .13, 8), rod((w-.35, .2, 7.7), (w-.35, .32, 7.7), .4, 12))
        ys = np.linspace(.9, 3.5, 16); q = B.wall([(w-.15+.05*math.sin(y*4.2), y) for y in ys], 4.0, 7.75, .12); q2 = B.wall([(w-.55+.05*math.sin(y*3.7+1), y) for y in ys], 5.0, 7.75, .12); p('Towels', 'canvas', q, q2, rod((w-.35, .9, 7.74), (w-.35, 3.5, 7.74), .27, 12))
    return p
def chair():
    w = 4.8; p = Piece(w); f = lambda *m: p('Chairs', 'furniture', *m)                                  # sits facing +y; back at y=0
    for x in (.4, w-.4): f(rod((x, .4, 0), (x+(.1 if x < 1 else -.1), .1, 10.4), .24, 6), rod((x, 4.3, 0), (x, 4.2, 5.1), .24, 6), rod((x, .5, 2.4), (x, 4.2, 2.4), .15, 5))
    f(turn([(0, 5), (2.35, 5), (2.45, 5.25), (2.3, 5.5), (0, 5.45)], (w/2, 2.3, 0), 18)); f(box(.5, w-.5, .0, .3, 9.0, 10.4), box(.5, w-.5, .1, .35, 7.0, 7.8)); return p
def stool(): return Piece(4)('Chairs', 'furniture', turn([(0, 5), (1.8, 5), (1.8, 5.5), (0, 5.5)], (2, 2, 0), 16), *[rod((2+1.5*math.cos(a), 2+1.5*math.sin(a), 0), (2+1.1*math.cos(a), 2+1.1*math.sin(a), 5), .22, 6) for a in np.arange(4)*math.pi/2+.78])
def books(p, x0, x1, y, z, d=2.2):
    x = x0
    while x < x1-.4:
        t = .28+rnd.random()*.35; h = 2.1+rnd.random()*.9; p('Books and papers', rnd.choice(['leather', 'dado', 'redlead', 'metal', 'canvas', 'leather']), box(x, x+t, y, y+d*(.75+.2*rnd.random()), z, z+h)); x += t+.03
def ring_x(x, y, z, R=3.0, r=.8, n=14, k=7):
    t, q = np.linspace(0, 2*math.pi, n, endpoint=False), np.linspace(0, 2*math.pi, k, endpoint=False); V = [(x+r*math.sin(b), y+(R+r*math.cos(b))*math.cos(a), z+(R+r*math.cos(b))*math.sin(a)) for a in t for b in q]; F = []
    for i in range(n):
        for j in range(k): a, b, c, d = i*k+j, i*k+(j+1) % k, (i+1) % n*k+j, (i+1) % n*k+(j+1) % k; F += [(a, b, c), (b, d, c)]
    m = trimesh.Trimesh(V, F, process=False); m.fix_normals(); return m
def bookshelf(w=10, rows=1):
    p = Piece(w)
    for r in range(rows):
        z = r*3.7; p('Bookshelves', 'furniture', box(0, w, .15, 2.8, z, z+.3), box(0, w, 2.5, 2.75, z+1.1, z+1.4)); books(p, .4, w-.6-rnd.random()*2, .3, z+.3)
    p('Bookshelves', 'furniture', box(0, .3, .15, 2.8, 0, rows*3.7), box(w-.3, w, .15, 2.8, 0, rows*3.7)); return p
def desklamp(x, y, z): return [('Desk lamps', 'brass', turn([(0, 0), (1, 0), (1, .25), (.2, .4), (.15, 2.7), (0, 2.7)], (x, y, z), 14)), ('Desk lamps', 'dado', turn([(.25, 3.7), (1.35, 2.7), (1.4, 2.7), (.3, 3.8)], (x, y, z), 16)), ('Desk lamps', 'lampglass', turn([(0, 2.6), (.4, 2.75), (.4, 3.3), (0, 3.5)], (x, y, z), 10))]
def desk(w=13, d=6.6, fancy=False, light=True):
    p = Piece(w); F = lambda *m: p('Writing desks', 'furniture', *m); g = 4.0
    F(box(0, w, .2, d, 8.0, 8.5), box(0, g, .3, d-.3, .4, 8), box(w-g, w, .3, d-.3, .4, 8)) if w > 11 else F(box(0, w, .2, d, 8.0, 8.5), box(w-g, w, .3, d-.3, .4, 8), box(0, .5, .3, d-.3, 0, 8))
    for a in ((0, w-g) if w > 11 else (w-g,)):
        for z in (.8, 3.3, 5.7): p('Writing desks', 'door', box(a+.3, a+g-.3, d-.35, d-.1, z, z+2.1)); p('Writing desks', 'brass', rod((a+g/2, d-.2, z+1.1), (a+g/2, d+.2, z+1.1), .2, 8))
    p('Writing desks', 'leather', box(w*.28, w*.72, d-4.4, d-.7, 8.5, 8.58)); p('Books and papers', 'canvas', box(w*.36, w*.36+2.5, d-3.9, d-.9, 8.58, 8.64))
    p('Writing desks', 'black', turn([(0, 0), (.4, 0), (.4, .6), (.2, .7), (0, .7)], (w*.75, 1.6, 8.5), 10))
    if light: p.i += desklamp(1.8, 2, 8.5)
    books(p, w*.8, w-.3, .4, 8.5, 2); return p
def table(w=9, d=6, h=8.4): return Piece(w)('Cabin tables', 'furniture', box(0, w, .2, d, h-.45, h), box(0, w, d-.25, d, h, h+.35), rod((.7, d-.6, 0), (.7, d-.6, h-.4), .3, 8), rod((w-.7, d-.6, 0), (w-.7, d-.6, h-.4), .3, 8), box(.4, w-.4, .2, .6, h-1.4, h-.4))
def mug(p, x, y, z, m='white_china'): p('Mugs and plates', m, turn([(0, 0), (.46, 0), (.48, 1.05), (.41, 1.05), (.39, .12), (0, .12)], (x, y, z), 8), box(x+.42, x+.8, y-.06, y+.06, z+.2, z+.85))
def plate(p, x, y, z): p('Mugs and plates', 'white_china', turn([(0, .06), (.8, .06), (1.35, .28), (1.38, .24), (.8, 0), (0, 0)], (x, y, z), 11))
def settee(w=22, d=6.2, back=11):
    p = Piece(w)('Settees', 'furniture', box(0, w, .2, d-.5, 0, 3.7), box(0, .5, .2, d, 0, 7.2), box(w-.5, w, .2, d, 0, 7.2), box(0, w, .15, .5, 3.7, back)); n = max(2, round(w/7)); s = (w-1)/n
    for k in range(n): a = .5+k*s; p('Settees', 'leather', soft(a+.05, a+s-.05, .9, d-.2, 3.5, 5.3, 6, 8, 5), soft(a+.05, a+s-.05, .4, 1.6, 5.1, back-.3, 6, 8, 5))
    return p
def mess_table(w=26, d=7, seats=5, mugs=True):
    p = Piece(w); h = 8.4                                                                               # free-standing: y runs 0..d
    p('Mess tables', 'furniture', box(0, w, 0, d, h-.5, h), box(0, w, 0, .25, h, h+.45), box(0, w, d-.25, d, h, h+.45), box(0, .25, 0, d, h, h+.45), box(w-.25, w, 0, d, h, h+.45), box(1.5, w-1.5, d/2-.12, d/2+.12, h, h+.4))
    for x in (2.5, w-2.5): p('Mess tables', 'white', rod((x, 1.4, 0), (x, 1.4, h-.5), .35, 8), rod((x, d-1.4, 0), (x, d-1.4, h-.5), .35, 8), box(x-.3, x+.3, 1, d-1, h-1.3, h-.5), box(x-.5, x+.5, .8, 2, 0, .15), box(x-.5, x+.5, d-2, d-.8, 0, .15))
    for k in range(seats):
        x = w*(k+.5)/seats
        for y, s in ((1.75, 1), (d-1.75, -1)):
            if rnd.random() < .7: plate(p, x+rnd.uniform(-.4, .4), y, h+.02)
            if rnd.random() < .75 and mugs: mug(p, x+1.75, y+s*.4, h)
    p('Mugs and plates', 'white', turn([(0, 0), (.9, 0), (1.0, 1.4), (.62, 2.3), (.7, 2.5), (0, 2.5)], (w*.52, d/2+1.3, h), 14), rod((w*.52+.9, d/2+1.3, h+1), (w*.52+1.6, d/2+1.3, h+2.2), .14, 6))
    return p
def bench(w=24, d=2.8): return Piece(w)('Mess benches', 'furniture', box(0, w, 0, d, 4.7, 5.2), *[box(x-.3, x+.3, .3, d-.3, 0, 4.7) for x in (2, w/2, w-2)], box(2, w-2, d/2-.2, d/2+.2, 2.2, 2.7))
def closet(H=21.5):
    w = 6.4; c = (w/2, 3.6, 0)
    return (Piece(w)('Water closets', 'white_china', turn([(0, 0), (1.2, 0), (1.15, 1.2), (.9, 2.4), (1.4, 3.7), (1.75, 4.6), (1.75, 4.8), (1.3, 4.7), (1, 3.7), (0, 3.4)], c, 20), rod((w/2, 2.4, 2.6), (w/2, .3, 3.2), .55, 10))
            ('Water closets', 'furniture', turn([(1.0, 4.8), (1.95, 4.8), (1.95, 5.15), (1.0, 5.15), (1.0, 4.8)], c, 20)) ('Water closets', 'white', box(1, w-1, .2, 2.2, H-6, H-3), rod((w/2, .9, H-6), (w/2, .9, 4.4), .28, 8))
            ('Water closets', 'brass', rod((w-1.4, 1.2, H-6), (w-1.4, 1.2, H-10.5), .06, 5)) ('Water closets', 'furniture', turn([(0, 0), (.2, .1), (.25, .8), (0, .9)], (w-1.4, 1.2, H-11.4), 8)))
def partition(d, h, z=1.6): return Piece(.5)('Washroom partitions', 'white', box(0, .4, .2, d, z, h), rod((.2, d-.2, 0), (.2, d-.2, h), .25, 6))
def shower(w=8, d=7, H=21):
    p = Piece(w)('Showers', 'white', box(0, w, .2, d, 0, .5), rod((w/2, .7, 7), (w/2, .7, H-2.8), .22, 8), rod((w/2, .7, H-2.8), (w/2, 2.6, H-2.6), .22, 8), box(-.2, .2, .2, d, .5, H-3))
    p('Showers', 'brass', turn([(0, 0), (.9, -.05), (.95, .15), (.2, .7), (0, .7)], (w/2, 2.6, H-3.4), 14), rod((w/2-.8, .7, 8.4), (w/2+.8, .7, 8.4), .3, 8), rod((w/2-1, .9, 8.4), (w/2-1, 1.4, 8.4), .4, 8), rod((w/2+1, .9, 8.4), (w/2+1, 1.4, 8.4), .4, 8), rod((.2, d-.2, H-3.4), (w, d-.2, H-3.4), .14, 6))
    for y in np.arange(1, d-.6, 1.1): p('Showers', 'wood', box(.7, w-.7, y, y+.7, .55, .85))
    n = 22; xs = np.linspace(w*.55, w-.4, n); ys = d-.2+.35*np.sin(np.arange(n)*1.5); p('Shower curtains', 'canvas', B.wall(list(zip(xs, ys)), 1.2, H-3.5, .08)); return p
def hooks(w=8, coats=2):
    p = Piece(w)('Oilskins and coats', 'furniture', box(0, w, .1, .4, 15.2, 16.0)); n = int(w//2)
    for k in range(n): p('Oilskins and coats', 'brass', rod((1+2*k, .4, 15.6), (1+2*k, .95, 15.9), .12, 6))
    for k in rnd.sample(range(n), min(coats, n)):
        x = 1+2*k; m = rnd.choice(['black', 'leather', 'tarp', 'metal']); c = turn([(0, 5.4), (1.45, 5.4), (1.3, 8), (1.0, 11), (1.15, 13.4), (.9, 14.6), (.35, 15.2), (0, 15.6)], n=12); c.vertices *= (1, .42, 1); c.apply_translation((x, 1.05, 0))
        p('Oilskins and coats', m, c, *[rod((x+e*1.05, 1.05, 14), (x+e*1.5, 1.25, 8.6), .36, 7) for e in (1, -1)])
    return p
def boots(): return Piece(2.4)('Boots and sea bags', 'black', *[m for x in (.6, 1.7) for m in (soft(x-.45, x+.45, .5, 3.3, 0, 1.1, 4, 5, 3), rod((x, 1.0, .6), (x, 1.0, 3.6), .48, 8))])
def seabag(): return Piece(3)('Boots and sea bags', 'canvas', soft(.2, 2.8, .4, 3, 0, 7.6, 3.4, 8, 6), turn([(.35, 7.4), (.5, 8.2), (0, 8.2)], (1.5, 1.7, 0), 8))
def extinguisher(): return Piece(2.4)('Fire extinguishers', 'redlead', turn([(0, 0), (.95, 0), (.95, 5.4), (.5, 6.3), (0, 6.4)], (1.2, 1.3, 4.4), 16))('Fire extinguishers', 'brass', turn([(0, 0), (.4, 0), (.4, .8), (0, .9)], (1.2, 1.3, 10.7), 12), rod((1.2, 1.3, 11.2), (2.1, 1.9, 11), .12, 6))('Fire extinguishers', 'black', pipe([(1.7, 1.6, 11), (2.4, 2.1, 9.8), (2.3, 1.9, 6.6)], .17, 6), rod((2.3, 1.9, 6.8), (2.3, 1.9, 5.6), .32, 8))('Fire extinguishers', 'metal', box(.1, 2.3, .15, .4, 5.4, 8.6))
def phone(): return Piece(2.4)('Telephones', 'furniture', box(0, 2.4, .2, 1.5, 11.4, 15.6))('Telephones', 'brass', *[turn([(0, 0), (.45, 0), (.2, .4), (0, .4)], (x, 1.7, 15.2), 10) for x in (.7, 1.7)])('Telephones', 'black', rod((1.2, 1.5, 13.8), (1.2, 2.4, 14), .14, 6), turn([(.1, 0), (.42, .5), (.3, .5), (0, .1)], (1.2, 2.3, 13.9), 10), rod((-.35, 1, 12.4), (-.35, 1, 14.6), .2, 8), turn([(0, 0), (.4, 0), (.2, .5), (0, .5)], (-.35, 1, 12.1), 10), pipe([(-.35, 1, 12.2), (-.2, 1.1, 10.6), (.6, 1, 11.4)], .07, 5))
def radiator(n=8): return Piece(n*.95)('Steam radiators', 'white', *[soft(k*.95+.08, k*.95+.87, .7, 2.7, .7, 8.4, 5, 5, 4) for k in range(n)], rod((-.4, 1.7, 1.5), (n*.95, 1.7, 1.5), .3, 8), rod((-.4, 1.7, 0), (-.4, 1.7, 1.6), .3, 8))('Steam radiators', 'brass', turn([(0, 0), (.45, 0), (.45, .5), (0, .5)], (-.4, 1.7, 2.0), 10))
def picture(w, h, cell, sheet='papers', frame=None, z=10):
    p = Piece(w)("Notices and pictures", sheet, panel((w, .36, z), (-w, 0, 0), (0, 0, h), cell))
    if frame: p('Notices and pictures', frame, box(-.35, w+.35, .05, .28, z-.35, z+h+.35))
    return p
def clock(r=1.5, z=16, cell='tl', what='Clocks'): return Piece(2*r)(what, 'dials', dial((r, .75, z), (0, 1, 0), r, cell))(what, 'brass', turn([(0, 0), (r+.12, 0), (r+.12, .7), (r*.98, .72), (r*.98, .6)], (0, 0, 0), 26).apply_transform(trimesh.transformations.translation_matrix((r, 0, z)) @ trimesh.transformations.rotation_matrix(-math.pi/2, (1, 0, 0))))
def jacket(): return Piece(4)('Lifebelts', 'canvas', *[soft(x, x+.95, .3, 1.5, 0, 4.4, 5, 4, 3) for x in (0, 1, 2, 3)])('Lifebelts', 'rope', box(0, 4, .25, 1.55, 2, 2.35))
def rug(x0, x1, y0, y1, z, layer, mat='wool'): keep(layer, 'Rugs', mat, FLIPPED(box(x0, x1, y0, y1, z+.12, z+.24)))
def FLIPPED(m): m = m.copy(); m.apply_transform(FLIP[-1]); return m
def fixture(x, y, zc, above, low=False):
    """Caged electric lamp on the deckhead. Hangs from the deck above, so it lifts away with it."""
    c = (x, y, zc); q = FLIP[-1] @ np.array((x, y, zc-1.9, 1)); r = .95
    ms = [('white', turn([(0, 0), (1.3, 0), (1.3, -.45), (1.05, -.6), (0, -.6)][::-1], c, 12)), ('lampglass', turn([(0, -.5), (.8, -.6), (.85, -1.3), (.55, -1.9), (0, -2.05)][::-1], c, 10)),
          ('brass', torus(1.0, .07, 12, 3).apply_translation((x, y, zc-1.2)))]
    for a in np.arange(2)*math.pi/2:
        pts = [(x+r*1.05*math.cos(a)*math.cos(t), y+r*1.05*math.sin(a)*math.cos(t), zc-.6-1.6*math.sin(t)) for t in np.linspace(0, math.pi, 5)]; ms += [('brass', rod(u, v, .07, 3)) for u, v in zip(pts, pts[1:])]
    for mat, m in ms: keep(above, 'Cage lamps', mat, FLIPPED(m))
    lamp(q[0], q[1], q[2]-.6, 'ceiling')

# ---------------------------------------------------------------- rooms, from the walls
def flip_y(): FLIP.append(np.diag((1., -1, 1, 1)))
def flip_x(c): T = np.diag((-1., 1, 1, 1)); T[0, 3] = 2*c; FLIP.append(FLIP[-1] @ T)
def unflip(): FLIP.pop()
def doorways(wl, dl):
    """The opening each door serves: from its hinge to the jamb a leaf's length away."""
    W = unary_union(wl); out = []
    for d in dl:
        a, b = np.array(d.coords[0]), np.array(d.coords[-1]); h, t = (a, b) if W.distance(Point(a)) < W.distance(Point(b)) else (b, a); L = np.linalg.norm(t-h); best = None
        for w in wl:
            for e in (w.coords[0], w.coords[-1]):
                e = np.array(e); g = np.linalg.norm(e-h)
                if .72*L < g < 1.3*L:
                    ang = math.degrees(math.acos(np.clip(np.dot(e-h, t-h)/g/L, -1, 1))); s = abs(ang-45)+abs(g-L)*3
                    if ang < 100 and LineString([h+(e-h)*.12, h+(e-h)*.88]).distance(W) > .3 and (best is None or s < best[0]): best = (s, e)
        if best: out.append((h, best[1]))
        else:                                                              # the far jamb is a crossing wall rather than a wall's end
            for a in (45, -45):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); e = h+np.array(((t-h) @ (c, -s), (t-h) @ (s, c)))
                if W.distance(Point(e)) < 1.6 and LineString([h+(e-h)*.2, h+(e-h)*.8]).distance(W) > .3: out.append((h, np.array(nearest_points(W, Point(e))[0].coords[0]))); break
            # (the companion to the steering gear has none: it stands open to the lobby)
    return out
PORTS = [(x, s*47.75, 153.2) for s in (1, -1) for x in (614.6, 680.4, 866.4, 916.7)] + [(916.7, s*31.4, 173.1) for s in (1, -1)] + [(916.7, s*16.15, 196.4) for s in (1, -1)] + \
        [(x, s*(waterline(x, 139)-.1), z) for s in (1, -1) for x, z in ((1519.6, 149.5), (1559.3, 149.5), (1581.8, 150.2))]
def lining(room, gaps, z0, h, mat, layer, name, tile=1.0, pan=False, zf=None):
    """Thin lining on the room's walls, doorways and portholes left open. Panelling is fitted: whole panels to each wall."""
    ring = room.buffer(-.1, join_style=2)
    for q in polys(ring):
        for co in [q.exterior.coords]+[i.coords for i in q.interiors]:
            for a, b in zip(co, co[1:]):
                l = LineString([a, b]).difference(gaps)
                for g in getattr(l, 'geoms', [l]):
                    if g.is_empty or g.length < .3: continue
                    p0, p1 = np.array(g.coords[0]), np.array(g.coords[-1]); L = g.length; d = (p1-p0)/L
                    f = sbox(0, 0, L, h)
                    for x, y, z in PORTS:
                        r = np.array((x, y))-p0
                        if abs(np.cross(np.append(d, 0), np.append(r, 0))[2]) < 1.6 and -3 < r @ d < L+3 and z0-3 < z < z0+h+3: f = f.difference(Point(r @ d, z-z0).buffer(3.0, 10))
                    for k in polys(f):
                        v, F = triangulate_polygon(k, engine='earcut'); P = np.c_[p0[0]+d[0]*v[:, 0], p0[1]+d[1]*v[:, 0], z0+v[:, 1]]
                        u = v[:, 0]/L*max(1, round(L/11.4))/2 if pan else v[:, 0]*M/tile
                        m = trimesh.Trimesh(P, F, process=False); m.metadata['uv'] = np.c_[u, 1-v[:, 1]/h if pan else -v[:, 1]*M/tile]; keep(layer, name, mat, m)
    rail = room.buffer(-.02, join_style=2).difference(room.buffer(-.38, join_style=2)).difference(gaps)
    for x, y, z in PORTS:
        if abs(z-z0-h) < 3.4 and z0 < z < z0+20: rail = rail.difference(Point(x, y).buffer(3.2))
    keep(layer, name, 'furniture' if pan else 'white', prism(rail, z0+h, z0+h+.45)); keep(layer, 'Skirtings', 'furniture' if pan else 'metal', prism(room.buffer(-.02, join_style=2).difference(room.buffer(-.3, join_style=2)).difference(gaps), z0, z0+1.0))
def deckhead(region, zc, layer, step=8.66, depth=1.15, zf=None):
    a, _, b, _ = region.bounds; keep(layer, 'Deckheads', 'ceiling', prism(region, zc-.22, zc-.04, zf))
    for x in np.arange(a+step/2, b, step): keep(layer, 'Deck beams', 'white', prism(region.intersection(sbox(x-.18, -90, x+.18, 90)), zc-depth, zc-.2, zf), prism(region.intersection(sbox(x-.7, -90, x+.7, 90)), zc-depth-.12, zc-depth+.05, zf))
def rooms(view, region, z0, height, layer, head):
    wl, dl = B.used[view]; wl = [w for w in wl if w.intersects(region.buffer(1))]; dl = [d for d in dl if d.intersects(region)]
    gates = doorways(wl, dl)
    if view == 'bridge': wl.append(LineString([(923, -16.15), (923, 16.15)])); gates += [(np.array((903., s*16.15)), np.array((914., s*16.15))) for s in (1, -1)]
    if view == 'super': gates.append((np.array((872., 16.6)), np.array((872., 26.2))))       # office to bath, drawn without a door
    if view == 'main' and region.bounds[0] > 1480: gates.append((np.array((1486.5, -5.)), np.array((1486.5, -16.2))))
    solid = unary_union([w.buffer(.5, cap_style=3, join_style=2) for w in wl]+[LineString(g).buffer(.5, cap_style=3) for g in gates])
    out = [q.buffer(.13, join_style=2) for q in polys(region.difference(solid)) if q.area > 12]
    for h, j in gates:                                                    # door heads and frames
        t = (j-h)/np.linalg.norm(j-h)
        if height-head > .3: keep(layer, 'Door heads', 'wall', prism(LineString([h, j]).buffer(.35, cap_style=2), z0+head+.1, z0+height))
        for e in (h+t*.25, j-t*.25): keep(layer, 'Door frames', 'furniture', prism(LineString([e-t*.25, e+t*.25]).buffer(.6, cap_style=2), z0, z0+head+.1))
        keep(layer, 'Door frames', 'furniture', prism(LineString([h, j]).buffer(.6, cap_style=2), z0+head, z0+head+.5) if height-head > .6 else None); keep(layer, 'Door frames', 'brass', prism(LineString([h, j]).buffer(.4, cap_style=2), z0, z0+.2))
    B.swing(gates, dl, z0)
    for d in dl:                                                          # door furniture: panels and knobs
        a, b = np.array(d.coords[0]), np.array(d.coords[-1]); W = unary_union(wl); h, t = (a, b) if W.distance(Point(a)) < W.distance(Point(b)) else (b, a); u = (t-h)/np.linalg.norm(t-h); n = np.array((-u[1], u[0])); k = t-u*.9
        for s in (1, -1): keep(layer, 'Door handles', 'brass', *door_brass(k, n*s, u, h, z0, s))
        tall = min(height, head)-.4; w = np.linalg.norm(t-h)                                        # rails and stiles stand proud of the leaf, so that it shows two panels
        for s in (1, -1):
            R = np.eye(4); R[:2, 0] = u; R[:2, 1] = n*s; R[:2, 3] = h; R[2, 3] = z0; R[:3, 2] = (0, 0, 1)
            if s < 0: R[:2, 1] = n; R[:2, 3] = h-n*.76
            for a0, a1, b0, b1 in ((.15, 1.35, .5, tall), (w-1.35, w-.15, .5, tall), (1.35, w-1.35, .5, 2.5), (1.35, w-1.35, 8.2, 9.8), (1.35, w-1.35, tall-1.5, tall)): m = B.block(a0, a1, .2, .56, b0, b1, .17); m.apply_transform(R); keep(layer, 'Door panels', 'door', m)
    return out, unary_union([LineString(g).buffer(1.0, cap_style=2) for g in gates])
def door_brass(k, n, u, h, z0, s):
    """A turned knob on its rose, a keyhole plate and, on one side, three hinge knuckles."""
    T = trimesh.geometry.align_vectors((0, 0, 1), (*n, 0)); T[:3, 3] = (*(k+n*.54), z0+9); knob = turn([(.5, 0), (.5, .09), (.17, .16), (.17, .42), (.4, .56), (.42, .8), (.24, .97), (0, 1.0)], n=12); knob.apply_transform(T); out = [knob, rod((*(k+n*.5), z0+7.6), (*(k+n*.62), z0+7.6), .26, 12)]
    return out+([rod((*(h+n*.3), z0+q), (*(h+n*.3), z0+q+1.1), .2, 10) for q in (2.4, 10, 17.4)] if s > 0 else [])
def room_at(rs, x, y): return next(r for r in rs if r.contains(Point(x, y)))
def floor(region, z, mat, layer, name): keep(layer, name, mat, prism(region, z, z+.12))

# ================================================================ deckhouse, main deck
L, UP = 'main deck', 'boat deck'
house = sbox(591.3, -47.7, 923, 47.7)
keep(L, 'walls', 'wall', B.wall([(777.2, 33), (777.2, 47.7)], MAIN, 161.2))       # cabin 11's end wall: drawn to starboard, missing to port
B.used['main'][0].append(LineString([(777.2, 33), (777.2, 47.7)]))
rs, gaps = rooms('main', house, MAIN, 22.2, L, 20.8)
openings = unary_union([sbox(706.5, -18.8, 752.8, 18.8), sbox(795.7, -10.2, 816, 10.2), LineString([(826.2, 0), (826.21, 0)]).buffer(10.6)])
wet = [(716, 42), (745, 42), (716, -42), (745, -42), (762, 0)]
for r in rs:
    c = r.representative_point(); xy = [w for w in wet if r.contains(Point(w))]; engine = r.contains(Point(710, 12)) or r.contains(Point(745, 0))
    if r.contains(Point(772, 44)) or r.contains(Point(772, -44)): continue           # the open recesses outside the side doors
    if engine: continue
    g = r.difference(openings) if not xy else r
    floor(g, MAIN, 'tile' if xy else 'lino', L, 'Tiled floors' if xy else 'Linoleum floors')
    if r.contains(Point(890, 0)): lining(r, gaps, MAIN, 15.6, 'panel', L, 'Mahogany panelling', pan=True)
    elif r.contains(Point(762, 0)): lining(r, gaps, MAIN, 12, 'white', L, 'Painted dado')
    else: lining(r, gaps, MAIN, 11, 'dado' if not xy else 'white', L, 'Painted dado', 1.5)
deckhead(sbox(591.8, -47.3, 922.6, 47.3).difference(openings).difference(sbox(705, -19.5, 754.2, 19.5)), 161.2, UP)
for y in (22.4, -22.4): keep(UP, 'Conduit and pipes', 'white', rod((692, y, 159.3), (922, y, 159.3), .28, 6), rod((692, y+.9, 159.4), (922, y+.9, 159.4), .16, 5))
keep(UP, 'Conduit and pipes', 'white', rod((609, 23.4, 159.3), (690, 23.4, 159.3), .28, 6), rod((609, -23.4, 159.3), (690, -23.4, 159.3), .28, 6))

def crew_cabin(x0, x1, right, side, officer=False, slant=False):
    """Two or four men. Built as a port cabin with its door by the forward partition, then mirrored to suit."""
    if side < 0: flip_y()
    if not right: flip_x((x0+x1)/2)
    z = MAIN; a, b = x0+.55, x1-.55; mid = (a+b)/2
    if officer:
        at(berth(21.2, 8.8), L, z, '+x', a, 36.4); at(lockers(2, 4.6), L, z, '-x', b, 39)
        at(desk(12), L, z, '-y', 47.2, a+17.2); at(chair(), L, z, .35+math.pi, (a+17, 41-3.2+5.0), 0); at(basin(), L, z, '+y', 25.55, a+15)
        at(bookshelf(9, 2), L, z+12.2, '-y', 47.2, a+15.4)
        rug(a+10.5, a+20, 29, 37.5, z, L, 'leather')
    else:
        at(bunks(), L, z, '+x', a, 36.4); at(lockers(2), L, z, '-x', b, 42.2)
        at(table(9), L, z, '-y', 47.2, a+20.6); at(stool(), L, z, 0, (a+16.4+rnd.random()*1.4, 37.6), 0); at(basin(), L, z, '-y', 47.2, a+12.4)
        p = Piece(1); mug(p, 0, 0, 0); at(p, L, z+8.4, 0, (a+18.6, 44), 0)
        at(hooks(8, rnd.choice((1, 2, 3))), L, z, '+y', 25.55, a+14.6); at(boots(), L, z, '+y', 25.6, a+14.6); at(jacket(), L, z+19.5, '-x', b, 42)
        if rnd.random() < .6: at(seabag(), L, z, '+y', 25.6, a+10.6)
    fixture(mid, 36, 161.2, UP); unflip() if not right else None; unflip() if side < 0 else None
for s in (1, -1):
    crew_cabin(591.6, 626.7, True, s); crew_cabin(626.7, 661.9, False, s); crew_cabin(815.7, 851.4, False, s); crew_cabin(851.4, 887.2, False, s); crew_cabin(887.2, 922.9, True, s, officer=True)
    if s < 0: flip_y()
    # the two cabins cut by the slanting passage walls
    at(berth(21.6, 8.6), L, MAIN, '-y', 47.2, 688.6); at(lockers(2, 4.8), L, MAIN, '+x', 662.5, 41.8); at(table(9, 5.4), L, MAIN, '+y', 25.6, 684.8); at(stool(), L, MAIN, 0, (685, 27.8), 0); at(hooks(6, 1), L, MAIN, '-x', 699.9, 36.7); fixture(679, 36, 161.2, UP)
    at(bunks(), L, MAIN, '-x', 815.1, 36.4); at(lockers(2, 5), L, MAIN, '+x', 777.8, 41.8); at(table(9), L, MAIN, '-y', 47.2, 799.8); at(stool(), L, MAIN, 0, (799, 38), 0); at(basin(), L, MAIN, '-y', 47.2, 789.5); at(boots(), L, MAIN, '+y', 25.6, 802.5); fixture(797, 37, 161.2, UP)
    # showers and WCs
    for x in (705.2, 713.6): at(shower(), L, MAIN, '-y', 47.2, x)
    at(partition(7, 18, .5), L, MAIN, '-y', 47.2, 718); at(bench(12, 2.6), L, MAIN, '+y', 33.7, 708); at(hooks(8, 1), L, MAIN, '+y', 33.6, 707); fixture(716, 38.5, 161.2, UP)
    for x in (738, 745.2): at(closet(), L, MAIN, '-y', 47.2, x)
    for x in (741.6, 749): at(partition(8, 17), L, MAIN, '-y', 47.2, x)
    for x in (738.5, 746.5): at(basin(), L, MAIN, '+y', 33.6, x)
    fixture(746, 40, 161.2, UP)
    for x in (700, 737, 770, 811, 843): fixture(x, 25.5 if 700 < x < 790 else 20 if x > 790 else 22, 161.2, UP)
    if s < 0: unflip()
at(basin(), L, MAIN, '+x', 662.5, 32) if False else None

# crew's mess
for y in (8.7, -8.7):
    for x in (632.5, 662.5):
        at(mess_table(25, 7), L, MAIN, 0, (x, y-3.5), 0); at(bench(), L, MAIN, 0, (x, y+4.6), 0); at(bench(), L, MAIN, 0, (x, y-7.4), 0)
        fixture(x, y, 161.2, UP)
p = Piece(18)('Sideboards', 'furniture', box(0, 18, .2, 3.8, .3, 9), box(-.2, 18.2, .2, 4, 9, 9.4), *[box(.5+k*4.4, 4.5+k*4.4, 3.8, 3.95, .8, 8.6) for k in range(4)])('Sideboards', 'brass', *[rod((4+k*4.4, 3.9, 5), (4+k*4.4, 4.3, 5), .2, 8) for k in range(4)])
p('Tea urn', 'copper', turn([(0, 0), (1.2, 0), (1.3, .3), (1.5, .6), (1.5, 3.4), (1.2, 3.9), (.3, 4.3), (.3, 4.7), (0, 4.8)], (9, 2.1, 9.4), 18))('Tea urn', 'brass', rod((9, 3.5, 10.3), (9, 4.3, 10.3), .18, 6), rod((9, 4.1, 10.3), (9, 4.1, 9.9), .15, 6))
for k in range(8): mug(p, 1.2+(k % 4)*1.3, 1.3+(k//4)*1.3, 9.4)
for k in range(5): plate(p, 14.5, 2, 9.4+k*.13)
at(p, L, MAIN, '+x', 608.6, 0); at(clock(1.6, 17.5), L, MAIN, '+x', 608.6, 0)
at(picture(4.6, 4.6, 'tr', z=12.4), L, MAIN, '-x', 689.5, -5.4); at(picture(4.6, 4.6, 'br', z=12.4), L, MAIN, '-x', 689.5, 0); at(picture(4.6, 4.6, 'tl', z=12.4), L, MAIN, '-x', 689.5, 5.4)
at(Piece(10)('Gramophone', 'furniture', box(0, 10, .2, 3.8, 6.6, 7.0), box(3, 7.4, .4, 3.7, 7, 8.8), box(3, 7.4, .4, .8, 8.8, 12))('Gramophone', 'black', turn([(0, 0), (1.45, 0), (1.45, .1), (0, .1)], (5, 2.1, 8.85), 22))('Gramophone', 'brass', rod((7, 3.2, 8.9), (5.6, 2.6, 9.2), .12, 6), rod((7.4, 2, 7.8), (8.1, 2, 7.8), .12, 6))('Gramophone', 'white', rod((1, .4, 6.6), (1, 3, 3.6), .2, 6)), L, MAIN, '-x', 689.5, 0)
at(extinguisher(), L, MAIN, '-x', 689.5, 10.5); at(radiator(9), L, MAIN, '-x', 689.5, -14); fixture(599, 0, 161.2, UP); at(hooks(10, 4), L, MAIN, '-x', 607.4, 0)

# galley
z = MAIN; w = 25; p = Piece(w)
p('Galley range', 'metal', box(0, w, .3, 8.6, .8, 8.6), box(.3, w-.3, .6, 8.2, 0, .8), box(-.2, w+.2, .2, 8.9, 8.6, 9.0))
for k in range(4):
    a = .6+k*6.1; p('Galley range', 'black', box(a, a+5.4, 8.55, 8.8, 1.5, 6.4)); p('Galley range', 'steel', rod((a+.6, 9.1, 5.4), (a+4.8, 9.1, 5.4), .15, 6), box(a+.5, a+.8, 8.7, 9.1, 5.25, 5.55), box(a+4.6, a+4.9, 8.7, 9.1, 5.25, 5.55), box(a+.6, a+4.8, 8.6, 8.85, 6.8, 8))
    for y in (2.6, 6.3): p('Galley range', 'black', turn([(0, 0), (1.5, 0), (1.5, .12), (0, .12)], (a+2.7, y, 9.0), 20), turn([(.7, .1), (.8, .16), (.7, .2)], (a+2.7, y, 9.0), 18))
p('Galley range', 'brass', rod((-.2, 9.8, 9.2), (w+.2, 9.8, 9.2), .2, 8), *[rod((x, 8.8, 8.8), (x, 9.8, 9.2), .16, 6) for x in (.4, w/2, w-.4)]); p('Galley range', 'steel', *[box(x-.1, x+.1, .3, 8.8, 9, 9.7) for x in (6.4, 12.5, 18.6)])
hood = B.side([(0, 0), (w, 0), (w-4, 3.4), (4, 3.4)], 0, 7.6); hood.apply_translation((0, .3, 17.2)); p('Galley range', 'white', hood, rod((w/2, 2.5, 20), (w/2, 2.5, 22.1), 1.4, 14))
def pot(x, y, z, r, h, lid=True, mat='copper'):
    p('Pots and pans', mat, turn([(0, 0), (r*.94, 0), (r, .15), (r, h), (r-.12, h), (r-.12, .2), (0, .2)], (x, y, z), 20)); p('Pots and pans', 'brass', rod((x-r-.35, y, z+h*.75), (x-r+.05, y, z+h*.75), .16, 6), rod((x+r-.05, y, z+h*.75), (x+r+.35, y, z+h*.75), .16, 6))
    if lid: p('Pots and pans', mat, turn([(0, .45), (.3, .4), (r*.6, .3), (r+.08, 0), (r+.08, -.08), (0, -.05)][::-1], (x, y, z+h), 20), turn([(0, 0), (.3, .1), (.3, .4), (0, .5)], (x, y, z+h+.4), 8))
pot(3.3, 6.3, 9.12, 1.7, 2.6); pot(9.3, 2.7, 9.12, 1.9, 3.2); pot(9.4, 6.4, 9.12, 1.2, 1.6, False); pot(15.4, 6.2, 9.12, 1.5, 2.1); pot(21.6, 2.8, 9.12, 1.7, 2.9)
p('Pots and pans', 'white', turn([(0, 0), (1, 0), (1.15, .8), (.7, 2), (.75, 2.2), (0, 2.3)], (21.6, 6.3, 9.12), 16), rod((22.6, 6.3, 10), (23.6, 6.3, 11.2), .15, 6))
at(p, L, z, '+x', 754.3, 0)
p = Piece(15.4); p('Galley benches', 'furniture', box(0, 15.4, .2, 5, 7.9, 8.5), *[rod((x, y, 0), (x, y, 7.9), .28, 6) for x in (.5, 14.9) for y in (.6, 4.6)], box(.3, 15.1, .4, 4.7, 2.6, 2.9)); p('Shelves and stores', 'furniture', box(0, 15.4, .2, 2.4, 14, 14.3), box(0, 15.4, .2, 2.4, 17, 17.3), box(0, 15.4, 2.2, 2.4, 14.3, 14.9), box(0, 15.4, 2.2, 2.4, 17.3, 17.9))
for k in range(9): r = .45+rnd.random()*.3; p('Shelves and stores', rnd.choice(['copper', 'white', 'white_china', 'redlead', 'dado', 'brass']), turn([(0, 0), (r, 0), (r, 1.5), (r*.8, 1.7), (0, 1.75)], (1+k*1.6, 1.3, 14.3), 12)); p('Shelves and stores', rnd.choice(['white_china', 'white', 'copper']), turn([(0, 0), (r, 0), (r, 1.2), (0, 1.25)], (1.2+k*1.6, 1.3, 17.3), 12))
p('Shelves and stores', 'canvas', soft(1, 4.6, .8, 4.2, 2.9, 7, 3, 8, 6), soft(5, 8.6, .8, 4.2, 2.9, 6.8, 3, 8, 6))
p('Galley benches', 'leather', *[soft(3+k*2.4, 5+k*2.4, 1.6, 3.4, 8.5, 9.9, 2.6, 8, 5) for k in range(3)]); p('Galley benches', 'steel', box(11.4, 14.4, 1.4, 1.7, 8.5, 8.6), box(12, 14, 2.4, 2.9, 8.5, 8.58))
at(p, L, z, '-y', 19.2, 762.5)
p = Piece(15.4); p('Galley sinks', 'white', box(0, 15.4, .2, 5, 8.1, 8.6), rod((.5, 4.6, 0), (.5, 4.6, 8), .28, 6), rod((14.9, 4.6, 0), (14.9, 4.6, 8), .28, 6))
for a in (1.2, 6.6):
    p('Galley sinks', 'steel', box(a, a+4.6, .7, 4.7, 5.4, 5.6), box(a, a+.2, .7, 4.7, 5.4, 8.9), box(a+4.4, a+4.6, .7, 4.7, 5.4, 8.9), box(a, a+4.6, 4.5, 4.7, 5.4, 8.9), box(a, a+4.6, .7, .9, 5.4, 8.9)); p('Galley sinks', 'black', box(a+.2, a+4.4, .9, 4.5, 8.62, 8.66))
    p('Galley sinks', 'brass', rod((a+2.3, .6, 8.9), (a+2.3, .6, 11), .2, 8), rod((a+2.3, .6, 11), (a+2.3, 2.6, 10.8), .2, 8), rod((a+1.9, .6, 11.3), (a+2.7, .6, 11.3), .14, 6))
p('Pots and pans', 'steel', *[box(x, x+.9, .3, .5, 15.5-h, 15.5) for x, h in ((2, 3), (3.4, 2.4), (4.8, 3.4))]); p('Pots and pans', 'furniture', box(1, 14.4, .15, .4, 15.6, 16.3))
for k, r in enumerate((1.5, 1.25, 1.0, .8)): c = turn([(0, 0), (r, 0), (r+.1, .7), (r, .7), (r-.1, .12), (0, .12)], (0, 0, 0), 18); c.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2, (1, 0, 0))); c.apply_translation((6.8+k*2.4, .4, 13.6)); p('Pots and pans', 'copper', c, rod((6.8+k*2.4, .5, 13.6+r), (6.8+k*2.4, .5, 15.9), .13, 6))
at(p, L, z, '+y', -19.2, 762.5)
at(Piece(7)("Butcher's block", 'wood', box(0, 7, 0, 7, 5.2, 8.4))("Butcher's block", 'furniture', *[box(x-.6, x+.6, y-.6, y+.6, 0, 5.2) for x in (.8, 6.2) for y in (.8, 6.2)])("Butcher's block", 'steel', box(1.5, 4.1, 2.4, 4.0, 8.4, 8.5), rod((4.1, 3.2, 8.55), (5.8, 3.2, 8.55), .18, 6)), L, z, 0, (786, -5), 0)
p = lockers(3, 5.4, 4.4, 18); p.i = [('Provision cupboards', 'white' if m in ('furniture', 'door') else m, q) for _, m, q in p.i]; at(p, L, z, '-x', 795.0, 0); at(extinguisher(), L, z, '-x', 795.0, 11)
fixture(768, 7, 161.2, UP); fixture(768, -7, 161.2, UP); fixture(787, 0, 161.2, UP); at(clock(1.3, 17), L, z, '-x', 753.2+41.8, 0) if False else None

# officers' mess
at(mess_table(37, 10, 5), L, z, 0, (886.5, -5), 0); keep(L, 'Mess tables', 'canvas', box(868.6, 904.4, -4.6, 4.6, MAIN+8.4, MAIN+8.46))
for k in range(5):
    x = 871.7+k*7.4; at(chair(), L, z, math.pi+rnd.uniform(-.12, .12), (x, 10.4), 0); at(chair(), L, z, rnd.uniform(-.12, .12), (x, -10.4), 0)
for f, y in (('-y', 24.5), ('+y', -24.5)): at(settee(34, 5.6), L, z, f, y, 887)
p = Piece(20)('Sideboards', 'furniture', box(0, 20, .2, 4.8, .4, 9), box(-.3, 20.3, .2, 5.1, 9, 9.5), box(0, 20, .15, .5, 9.5, 12))('Sideboards', 'door', *[box(.5+k*4.9, 4.9+k*4.9, 4.75, 5, 1, 8.5) for k in range(4)])('Sideboards', 'brass', *[rod((4.3+k*4.9, 4.9, 5), (4.3+k*4.9, 5.3, 5), .2, 8) for k in range(4)])
for x in (4, 6): p('Decanters', 'glass', turn([(0, 0), (.9, 0), (.95, .9), (.35, 1.7), (.4, 2.3), (0, 2.4)], (x, 2.4, 9.5), 14))
for k in range(4): p('Decanters', 'glass', turn([(0, 0), (.35, 0), (.4, .9), (0, .9)], (8+k, 2.2, 9.5), 10))
p('Decanters', 'brass', turn([(0, 0), (1.6, 0), (1.7, .2), (0, .15)], (14.5, 2.6, 9.5), 18), turn([(0, 0), (.7, 0), (1, 1), (.6, 1.9), (.7, 2.1), (0, 2.2)], (14.5, 2.6, 9.65), 14)); at(p, L, z, '-x', 922.3, 0)
at(picture(5.6, 5.6, 'bl', frame='furniture', z=13), L, z, '-x', 922.3, 0); at(clock(1.5, 17), L, z, '-x', 922.3, 7.2); at(clock(1.3, 17, 'br', 'Barometers'), L, z, '-x', 922.3, -7.2)
at(extinguisher(), L, z, '-x', 922.3, 13); at(phone(), L, z, '-x', 922.3, -13); at(bookshelf(12, 2), L, z+9.6, '+x', 852.1, -15); 
for x in (872, 901): fixture(x, 0, 161.2, UP); fixture(x, 18, 161.2, UP); fixture(x, -18, 161.2, UP)

# ================================================================ captain's deck
L, UP, z = 'boat deck', 'bridge deck', BOAT
rs, gaps = rooms('super', sbox(795.3, -32.1, 923, 30.7), z, 22.4, L, 20.8)
stackhole = LineString([(826.2, 0), (826.21, 0)]).buffer(10.6); well = sbox(795.7, -10.2, 816, 10.2)
for r in rs:
    wetp = any(r.contains(Point(q)) for q in ((818, 26), (840, 26), (860, 22), (855, -20))); fine = any(r.contains(Point(q)) for q in ((910, -20), (890, 15), (890, -20)))
    g = r.difference(stackhole).difference(well)
    if r.representative_point().within(well.buffer(1)) and r.area < 260: continue
    floor(g, z, 'tile' if wetp else 'lino', L, 'Tiled floors' if wetp else 'Linoleum floors')
    if fine: lining(r, gaps, z, 15.6, 'panel', L, 'Mahogany panelling', pan=True)
    else: lining(r, gaps, z, 11, 'white' if wetp else 'dado', L, 'Painted dado', 1.5)
deckhead(sbox(803, -31.2, 922.6, 30.3).difference(stackhole).difference(well), 184.4, UP)
# captain's cabin
at(berth(22, 9.2, H=21), L, z, '-y', 30.2, 910.8)
at(desk(15, 7.4, light=True), L, z, '-x', 922.3, 1); at(chair(), L, z, -math.pi/2+.15, (912, 1.4), 0)
at(settee(17, 6.4), L, z, '+y', -31.6, 913.4); at(lockers(2, 5.4, 5.4), L, z, '+x', 898.3, -15)
at(Piece(6)("Captain's safe", 'metal', box(0, 6, .3, 5.4, .5, 7.6), *[box(x, x+1, 1, 5, 0, .5) for x in (.4, 4.6)], box(.4, 5.6, 5.3, 5.6, .9, 7.2))("Captain's safe", 'brass', turn([(0, 0), (.55, 0), (.55, .35), (0, .4)], (0, 0, 0), 16).apply_transform(trimesh.transformations.translation_matrix((3, 5.6, 4.6)) @ trimesh.transformations.rotation_matrix(-math.pi/2, (1, 0, 0))), rod((1.4, 6, 3.2), (1.4, 6, 5), .14, 6), rod((1.4, 5.5, 4.1), (1.4, 6, 4.1), .14, 6), box(1.8, 4.2, 5.58, 5.66, 6.3, 6.8)), L, z, '+x', 898.3, -24)
at(clock(1.4, 16.9), L, z, '-x', 922.3, 5.5); at(clock(1.4, 16.9, 'br', 'Barometers'), L, z, '-x', 922.3, -3.5); at(picture(7, 7, 'all', 'chart', 'furniture', 11.6), L, z, '-x', 922.3, -14); at(bookshelf(10, 1), L, z+11.5, '-x', 922.3, 13.6)
at(picture(5.4, 5.4, 'bl', frame='furniture', z=12), L, z, '+y', -31.6, 908.4); at(hooks(5, 1), L, z, '-x', 922.3, -24)
rug(902, 914, -23, -9, z, L, 'leather'); fixture(909, 9, 184.4, UP); fixture(909, -17, 184.4, UP)
# captain's office
at(desk(7.8, 6), L, z, '+y', 8.8, 879.2); at(chair(), L, z, math.pi-.15, (879, 18.4), 0)
at(Piece(4.6)('Filing cabinets', 'furniture', box(0, 4.6, .2, 3.6, .3, 10))('Filing cabinets', 'door', *[box(.3+a*4.4, 4.3+a*4.4, 3.5, 3.8, .8+k*3, 3.5+k*3) for a in (0,) for k in range(3)])('Filing cabinets', 'brass', *[box(1.8+a*4.4, 2.8+a*4.4, 3.8, 3.95, 2+k*3, 2.4+k*3) for a in (0,) for k in range(3)]), L, z, '-y', 22.2, 894.4)
at(bookshelf(7.6, 1), L, z+12.4, '+y', 8.8, 879.2); fixture(884, 17, 184.4, UP)
# captain's bath
for x in (858.5, 866): at(shower(7.2, 6), L, z, '-y', 30.2, x)
at(basin(), L, z, '+y', 15.9, 853); at(closet(), L, z, '+x', 833.6, 26); fixture(860, 20.5, 184.4, UP)
at(closet(), L, z, '-y', 30.2, 818); at(basin(False), L, z, '+x', 813.5, 24.6) if False else None; fixture(820, 25, 184.4, UP)
# owner's suite and bath
w = 24; p = Piece(w)('Laboratory bench', 'furniture', box(0, w, .2, 7.6, 8.6, 9.2), *[box(x, x+.5, .4, 7.2, 0, 8.6) for x in (0, 11.7, w-.5)], box(.4, 11.8, .4, 7, 4.2, 4.6), box(0, w, .2, 2.2, 14.6, 14.9), box(0, w, .2, 2.2, 17.6, 17.9), *[box(x, x+.35, .2, 2.2, 13.8, 20) for x in (0, 11.8, w-.35)])
p('Laboratory glassware', 'glass', *[turn([(0, 0), (.8, 0), (.85, .3), (.28, 1.5), (.28, 2.1), (0, 2.1)], (x, y, 9.2), 14) for x, y in ((9, 3), (11, 2.6), (12.8, 3.4))], *[turn([(0, 0), (.55, 0), (.55, 1.5), (0, 1.5)], (x, y, 9.2), 12) for x, y in ((14.4, 2.6), (15.8, 3.4), (7.4, 2.4))], *[rod((17.4+k*.5, 2.4, 9.8), (17.4+k*.5, 2.4, 11.6), .16, 7) for k in range(8)])
p('Laboratory glassware', 'furniture', box(17, 21.4, 2, 2.8, 10.9, 11.1), box(17, 21.4, 2, 2.8, 9.2, 9.8), box(17, 17.2, 2, 2.8, 9.2, 11.1), box(21.2, 21.4, 2, 2.8, 9.2, 11.1))
for r, h in ((0, 14.9), (1, 17.9)):
    for k in range(17): p('Reagent bottles', rnd.choice(['leather', 'leather', 'glass', 'white_china']), turn([(0, 0), (.42, 0), (.42, 1.2), (.17, 1.5), (.17, 1.9), (0, 1.9)], (.9+k*1.36, 1.2, h), 10))
p('Microscope', 'black', box(3.4, 5.4, 4.2, 5.6, 9.2, 9.5), rod((4.4, 4.4, 9.5), (4.4, 4.0, 11.4), .22, 8), box(3.8, 5, 4.4, 5.6, 10.3, 10.45))('Microscope', 'brass', rod((4.4, 5, 10.9), (4.4, 4.3, 13.2), .27, 10), rod((4.4, 5.05, 10.7), (4.4, 4.95, 11), .16, 8), turn([(0, 0), (.45, 0), (0, .1)], (4.4, 5, 9.6), 12))
p('Bunsen burner', 'brass', rod((13.8, 5.4, 9.2), (13.8, 5.4, 11), .16, 8), turn([(0, 0), (.6, 0), (.3, .3), (0, .3)], (13.8, 5.4, 9.2), 12))('Laboratory balance', 'brass', rod((20, 5, 9.6), (20, 5, 12.6), .14, 6), rod((18.6, 5, 12.4), (21.4, 5, 12.4), .1, 6), *[turn([(.1, 0), (.7, .2), (.6, .25), (0, .08)], (x, 5, 10.3), 12) for x in (18.6, 21.4)], *[rod((x, 5, 10.4), (x, 5, 12.4), .04, 4) for x in (18.6, 21.4)])('Laboratory balance', 'furniture', box(18, 22, 3.8, 6.2, 9.2, 9.6))
for x0, x1, h in ((12.6, 17.4, 3.8), (17.8, 22.8, 3.8), (12.8, 17.2, 0), (17.8, 22.6, 0)): p('Instrument chests', 'crates', *[m for m in [crate(x0, x1, 1, 6.2, h+.05, h+3.7, 'bl', 'bl')]])
p('Instrument chests', 'furniture', box(1, 5.4, 1, 6, 4.6, 7.6), box(6.2, 10.8, 1, 6, 4.6, 7), box(1, 6, 1, 6.4, .1, 3.8), box(6.6, 11, 1, 6.4, .1, 3.8)); at(p, L, z, '+y', -31.6, 879.4); at(stool(), L, z, 0, (876, -20.6), 0); at(radiator(7), L, z, '+x', 866.8, -18.6)
at(desk(11.6, 6.4), L, z, '-x', 896.8, -13.4); at(chair(), L, z, -math.pi/2-.3, (885.6, -15), 0); p = Piece(3.4)('Typewriter', 'black', box(0, 3.4, 2.6, 5.6, 8.9, 9.5), box(.3, 3.1, 2.4, 4, 9.5, 10.6), rod((-.2, 2.9, 10.9), (3.6, 2.9, 10.9), .3, 10))('Typewriter', 'white_china', *[rod((.5+k*.27, 4.3+r*.35, 9.5), (.5+k*.27, 4.3+r*.35, 9.75-r*.06), .1, 6) for k in range(10) for r in range(3)])('Typewriter', 'papers', panel((3, 2.75, 11), (-2.6, 0, 0), (0, 0, 2.2), 'tr')); at(p, L, z, '-x', 896.8, -15.4)
at(bookshelf(9, 2), L, z+9, '-x', 896.8, -25.6); at(phone(), L, z, '-x', 896.8, -7.6) if False else None
at(picture(5.4, 5.4, 'bl', frame='furniture', z=12), L, z, '-x', 896.8, -13); rug(872, 886, -20.4, -12.5, z, L, 'leather'); fixture(881, -17, 184.4, UP); at(settee(8.6, 5.4), L, z, '+x', 866.8, -26) if False else None
tub = Piece(17)('Bath', 'white_china', box(.8, 16.2, .6, 7.2, 1.2, 1.7), box(0, 17, .3, 1, 1.4, 6.2), box(0, 17, 6.8, 7.5, 1.4, 6.2), box(0, .8, .3, 7.5, 1.4, 6.2), box(16.2, 17, .3, 7.5, 1.4, 6.2), soft(-.3, 17.3, 7.0, 7.9, 5.9, 6.6, 3, 8, 5))('Bath', 'brass', *[rod((2.4+k*1.6, .8, 6.2), (2.4+k*1.6, .8, 7.6), .22, 8) for k in (0, 1)], rod((3.2, .8, 7), (3.2, 2.2, 6.8), .24, 8))('Bath', 'brass', *[turn([(0, 0), (.5, 0), (.4, .8), (.6, 1.4), (0, 1.4)], (x, y, 0), 10) for x in (1.4, 15.6) for y in (1.4, 6.4)])
at(tub, L, z, '+y', -31.6, 856.6); at(closet(), L, z, '+x', 847.8, -17.4); at(basin(), L, z, '+x', 847.8, -10.4); fixture(857, -16, 184.4, UP)
# radio room
w = 9.6; p = Piece(2*w+1)
for a in (0, w+1): p('Radio transmitter', 'black', box(a, a+w, .4, 5.6, .8, 19.5)); p('Radio transmitter', 'radio', panel((a+w, 5.66, 5.6), (-w, 0, 0), (0, 0, 13.6), 'all')); p('Radio transmitter', 'metal', box(a-.1, a+.25, .4, 5.8, 0, 19.8), box(a+w-.25, a+w+.1, .4, 5.8, 0, 19.8), box(a, a+w, .4, 5.8, 19.5, 19.8)); p('Radio transmitter', 'metal', *[box(a+.8, a+w-.8, 5.55, 5.7, 1.4+k*.7, 1.7+k*.7) for k in range(5)])
at(p, L, z, '+x', 806.9, -20.7)
p = Piece(22)("Operator's desk", 'furniture', box(0, 22, .2, 7, 7.9, 8.4), box(0, 4.6, .4, 6.7, .3, 7.9), box(21.5, 22, .4, 6.7, 0, 7.9), box(0, 22, .2, 3, 15.6, 15.9))
p('Radio receiver', 'furniture', box(5, 11.6, .5, 4, 8.4, 13), box(12.6, 18, .5, 3.6, 8.4, 12))('Radio receiver', 'radio', panel((11.4, 4.05, 8.6), (-6.2, 0, 0), (0, 0, 4.2), 'all'), panel((17.8, 3.65, 8.6), (-5, 0, 0), (0, 0, 3.2), 'all'))
p('Morse key', 'furniture', box(8.4, 10.2, 4.8, 6.4, 8.4, 8.6))('Morse key', 'brass', rod((9.3, 4.9, 8.9), (9.3, 6.2, 8.95), .12, 6), rod((8.9, 5.4, 8.8), (9.7, 5.4, 8.8), .16, 6))('Morse key', 'black', turn([(0, 0), (.4, 0), (.35, .3), (0, .35)], (9.3, 6.2, 8.95), 10))
band = [(13.6+1.0*math.cos(t), 5.6, 8.9+1.5*math.sin(t)) for t in np.linspace(0, math.pi, 9)]; p('Headphones', 'metal', pipe(band, .08, 5))('Headphones', 'black', *[rod((x-.16, 5.6, 8.95), (x+.16, 5.6, 8.95), .5, 12) for x in (12.6, 14.6)])
p('Books and papers', 'canvas', box(3.6, 6.6, 4.4, 6.6, 8.4, 8.5), box(10.6, 12, 4.8, 6.6, 8.4, 8.46)); books(p, .6, 9, .4, 15.9); p.i += desklamp(20, 2.2, 8.4); at(p, L, z, '+y', -31.7, 827)
at(chair(), L, z, math.pi+.2, (828, -19.6), 0); at(clock(1.7, 18), L, z, '+y', -31.7, 836) if False else None; at(clock(1.6, 13.8), L, z, '+y', -31.7, 841.5)
at(settee(19, 5), L, z, '-y', -10.6, 823) ; at(jacket(), L, z+3.4+2, '-y', -10.6, 814)
p = Piece(6)('Radio batteries', 'black', *[box(.2+k*1.9, 1.9+k*1.9, .4, 3.2, 1.6, 4.4) for k in range(3)])('Radio batteries', 'furniture', box(0, 6, .2, 3.6, 0, 1.6), box(0, 6, 3.4, 3.6, 1.6, 2.4))('Radio batteries', 'brass', *[rod((.6+k*1.9+e, 1.8, 4.4), (.6+k*1.9+e, 1.8, 4.8), .12, 6) for k in range(3) for e in (0, .9)]); at(p, L, z, '-x', 846.6, -26)
keep(L, 'Aerial lead-in', 'white_china', *[turn([(0, 0), (.35, .1), (.6, .5), (.35, .9), (.6, 1.3), (.35, 1.7), (0, 1.8)], (812.6, -28+k*3, 182.2), 12) for k in range(2)]); keep(L, 'Aerial lead-in', 'copper', *[pipe([(812.6, -28+k*3, 182.3), (811.6, -27.6+k*2.6, 181.9)], .1, 5) for k in range(2)])
fixture(827, -21, 184.4, UP)
for x, y in ((842, 0), (868, -.6), (840, 15.5), (800.6, 25)): fixture(x, y, 184.4, UP)

# ================================================================ bridge
L, UP, z = 'bridge deck', 'flying bridge', BRIDGE
rs, gaps = rooms('bridge', sbox(861.3, -16.15, 922.9, 16.15), z, 23.2, L, 20.8)
for r in rs:
    wh = r.contains(Point(905, 0)); lining(r, gaps, z, 11, 'dado' if not wh else 'furniture', L, 'Painted dado' if not wh else 'Varnished dado', 1.2)
    if not wh: floor(r, z, 'lino', L, 'Linoleum floors')
deckhead(sbox(861.7, -15.8, 922.6, 15.8), 208.4, UP)
c = (917.4, 0)
def block_at(c, a, r, w, d, z0, z1, z):
    m = box(r-d/2, r+d/2, -w/2, w/2, z0, z1); m.apply_transform(trimesh.transformations.rotation_matrix(a, (0, 0, 1))); m.apply_translation((*c, z)); return m
keep(L, 'Binnacle', 'furniture', turn([(0, 0), (2.1, 0), (2.1, .5), (1.6, .9), (1.45, 7.6), (1.8, 8.2), (1.8, 8.6), (0, 8.6)], (*c, z), 24))
keep(L, 'Binnacle', 'brass', turn([(1.75, 8.5), (1.98, 8.6), (2.02, 8.8), (1.9, 8.95), (1.9, 9.8), (2.02, 9.95), (1.98, 10.12), (1.8, 10.12), (1.7, 9.6)], (*c, z), 36), turn([(1.62, .5), (2.16, .5), (2.16, .72), (1.62, .8)], (*c, z), 32), turn([(1.46, 7.3), (1.62, 7.36), (1.62, 7.6), (1.5, 7.7)], (*c, z), 32), rod((c[0]-1.56, 0, z+4.6), (c[0]-1.75, 0, z+4.6), .5, 16))
keep(L, 'Binnacle', 'furniture', *[block_at(c, a, 1.42, .3, .5, 1.1, 7.2, z) for a in np.arange(8)*math.pi/4+math.pi/8]); keep(L, 'Binnacle', 'dials', dial((c[0], 0, z+9.65), (0, 0, 1), 1.7, 'bl', (1, 0, 0)))
for s in (1, -1): keep(L, 'Binnacle', 'redlead' if s > 0 else 'dado', trimesh.creation.icosphere(3, 1.0).apply_translation((c[0], s*2.95, z+9.2))); keep(L, 'Binnacle', 'brass', rod((c[0], s*1.8, z+8.8), (c[0], s*3, z+8.4), .2, 8))
keep(L, 'Helmsman\'s grating', 'wood', *[box(901.8, 909.8, y, y+.55, z+.3, z+.6) for y in np.arange(-3.8, 3.6, 1.05)], *[box(x, x+.5, -3.8, 3.8, z, z+.3) for x in (902, 905.6, 909.2)])
for y in (7.2,):                                                          # engine telegraph, dial faces aft toward the officer
    t = (916.2, y); keep(L, 'Engine telegraph', 'brass', turn([(0, 0), (1.5, 0), (1.5, .4), (.8, .8), (.62, 1.6), (.62, 8.6), (.9, 9.2), (0, 9.2)], (*t, z), 20), rod((t[0]-.75, y, z+11.4), (t[0]+.75, y, z+11.4), 2.35, 30), rod((t[0]-1.0, y, z+11.4), (t[0]-.98, y+1.5, z+14.6), .2, 8)); keep(L, 'Engine telegraph', 'furniture', rod((t[0]-1.0, y+1.45, z+14.3), (t[0]-1.0, y+1.75, z+15.2), .32, 10))
    H = trimesh.geometry.align_vectors((0, 0, 1), (1, 0, 0))
    for s in (1, -1): q = torus(2.32, .15, major_sections=40, minor_sections=8); q.apply_transform(H); q.apply_translation((t[0]+s*.78, y, z+11.4)); keep(L, 'Engine telegraph', 'brass', q, rod((t[0]+s*.8, y, z+11.4), (t[0]+s*1.06, y, z+11.4), .3, 14))
    keep(L, 'Engine telegraph', 'brass', turn([(1.5, .4), (1.62, .3), (1.62, .1), (1.5, 0)], (*t, z), 32), turn([(.6, 5), (.78, 5.1), (.78, 5.4), (.6, 5.5)], (*t, z), 24))
    for s in (1, -1): keep(L, 'Engine telegraph', 'dials', dial((t[0]+s*.8, y, z+11.4), (s, 0, 0), 2.2, 'tr'))
for k, y in enumerate((-6.2, -7.8, -9.4)):                                # voice pipes: engine room, captain, flying bridge
    keep(L, 'Voice pipes', 'brass', pipe([(921.9, y, z), (921.9, y, z+9.4), (920.9, y, z+10.6)], .32, 8), turn([(.32, 0), (.36, .35), (.5, .7), (.74, .98), (.84, 1.04), (.86, .98), (.78, .88), (.56, .62), (.42, .3), (.38, 0)], (0, 0, 0), 28).apply_transform(trimesh.transformations.translation_matrix((920.9, y, z+10.6)) @ trimesh.transformations.rotation_matrix(-math.pi/4, (0, 1, 0))))
keep(L, 'Wheelhouse shelf', 'furniture', box(919.9, 922.5, 9.6, 15.4, z+10.6, z+11), box(919.9, 920.2, 9.6, 15.4, z+11, z+11.4)); keep(L, 'Binoculars', 'black', *[rod((920.9, 12+d, z+11.3), (920.9, 12+d, z+12.9), .42, 10) for d in (0, .95)], *[rod((920.9, 12+d, z+12.9), (920.9, 12+d, z+13.6), .28, 10) for d in (0, .95)])
at(clock(1.4, 17), L, z, '+x', 887.5, -12); at(clock(1.2, 13.4, 'br', 'Barometers'), L, z, '+x', 887.5, -12); at(stool(), L, z, 0, (917.5, -13.6), 0); at(picture(3.6, 3.6, 'tr', z=12), L, z, '+y', -15.7, 895)
def rolled(p, x, z, a, b):
    """A signal flag rolled up and pushed into its hole: the turns show at the end, with the toggle and its bit of line."""
    t = np.linspace(0, 5.2*math.pi, 46); r = .16+.62*t/t[-1]; path = [(x+q*math.cos(u), z+q*.94*math.sin(u)) for q, u in zip(r, t)]
    m = prism(LineString(path).buffer(.05, cap_style=2), 0, 1); V = m.vertices.copy(); m.vertices = np.c_[V[:, 0], .9+V[:, 2]*2.1, V[:, 1]]; m.fix_normals(); p('Signal flag locker', a, m)
    p('Signal flag locker', b, rod((x, .9, z), (x, 1.3, z), .74, 18), rod((x, 1.9, z), (x, 2.5, z), .815, 20)); p('Signal flag locker', 'wood', rod((x-.3, 3.08, z+.1), (x+.3, 3.12, z-.12), .09, 8))
p = Piece(9)('Signal flag locker', 'furniture', box(0, 9, .2, 3.4, .4, .7), box(0, 9, .2, .4, .4, 9), *[box(.05+k*2.2, .25+k*2.2, .2, 3.4, .4, 9) for k in range(5)], *[box(0, 9, .2, 3.4, h, h+.25) for h in (3.2, 6, 8.8)])
for i in range(4):
    for j in range(3): rolled(p, 1.25+i*2.2, 1.55+j*2.75, rnd.choice(['redlead', 'canvas', 'dado', 'buff', 'white', 'metal']), rnd.choice(['white', 'canvas', 'redlead', 'metal']))
at(p, L, z, '-y', 15.7, 897)
for y in (-14.2, -10.4): at(extinguisher(), L, z, '+x', 887.5, y)
fixture(905, -7, 208.4, UP); fixture(905, 8, 208.4, UP)
# chart room
w = 20; p = Piece(w)('Chart table', 'furniture', box(0, w, .2, 10, 8.8, 9.4), box(.4, w-.4, .3, 9.6, .4, 8.8), box(0, w, 9.8, 10.05, 9.4, 9.7))('Chart table', 'door', *[box(.8+a*9.4, 9.6+a*9.4, 9.5, 9.75, .9+k*1.5, 2.2+k*1.5) for a in (0, 1) for k in range(5)])('Chart table', 'brass', *[box(4.4+a*9.4, 5.8+a*9.4, 9.75, 9.95, 1.4+k*1.5, 1.7+k*1.5) for a in (0, 1) for k in range(5)])
p('Ross Sea chart', 'chart', panel((14.6, 9.4, 9.44), (-9.6, 0, 0), (0, -8.6, 0), 'all'))('Chart instruments', 'black', box(6, 11, 5.0, 5.7, 9.46, 9.6), box(6.4, 11.4, 6.1, 6.8, 9.46, 9.6))('Chart instruments', 'brass', rod((12, 5, 9.55), (13.2, 7, 9.55), .07, 5), rod((12, 5, 9.55), (12.9, 7.3, 9.55), .07, 5), rod((7.3, 5.3, 9.6), (7.8, 6.5, 9.65), .1, 5), rod((9.8, 5.3, 9.6), (10.3, 6.5, 9.65), .1, 5))
p('Chronometer', 'furniture', box(16, 18.6, 1.2, 3.8, 9.4, 11.4), box(16, 18.6, 1, 1.25, 11.4, 13.8))('Chronometer', 'dials', dial((17.3, 2.5, 11.5), (0, 0, 1), 1.05, 'tl', (0, -1, 0)))('Chronometer', 'brass', turn([(1.05, 0), (1.2, 0), (1.2, .2), (1.05, .2)], (17.3, 2.5, 11.4), 22)); p.i += desklamp(1.8, 2, 9.4)
at(p, L, z, '+y', -15.7, 874.4); at(bookshelf(12, 2), L, z+12.6, '+y', -15.7, 874.4); at(clock(1.3, 18.9), L, z, '+x', 861.9, 0); at(clock(1.2, 13, 'br', 'Barometers'), L, z, '-y', 3.6, 884.6); at(picture(4.4, 4.4, 'tl', z=12.4), L, z, '-y', 3.6, 879); at(picture(6.4, 6.4, 'all', 'chart', 'furniture', 11.6), L, z, '-y', 3.6, 870)
w = 7; p = Piece(w)('Rifle rack', 'furniture', box(0, w, .2, 1.9, 4.3, 4.8), box(0, w, .2, .5, 4.8, 17), box(0, w, .5, 1.6, 11.2, 11.7), box(0, .3, .2, 1.9, 4.3, 17), box(w-.3, w, .2, 1.9, 4.3, 17))      # six bolt-action rifles, a chain through the trigger guards
for k in range(6): x = .85+k*1.06; p('Rifles', 'furniture', box(x-.16, x+.16, .8, 1.5, 4.8, 8.2), box(x-.13, x+.13, .8, 1.2, 8.2, 14.4))('Rifles', 'metal', rod((x, 1.0, 9), (x, 1.0, 17), .11, 7), box(x-.12, x+.12, 1.2, 1.45, 8.3, 10), rod((x, 1.3, 9.8), (x+.5, 1.7, 9.5), .08, 5))
p('Rifles', 'metal', pipe([(.2, 1.62, 8.7), (1.9, 1.7, 8.45), (3.5, 1.66, 8.62), (5.2, 1.7, 8.45), (6.8, 1.62, 8.7)], .1, 5), box(6.2, 6.8, 1.6, 1.9, 7.8, 8.5)); at(p, L, z, '+x', 861.9, -.2)
at(Piece(4.4)('Ammunition safe', 'metal', box(0, 4.4, .3, 3.2, .3, 4.1), box(.3, 4.1, 3.2, 3.4, .5, 3.9))('Ammunition safe', 'brass', turn([(0, 0), (.45, 0), (.45, .25), (0, .3)], (0, 0, 0), 14).apply_transform(trimesh.transformations.translation_matrix((1.6, 3.4, 2.3)) @ trimesh.transformations.rotation_matrix(-math.pi/2, (1, 0, 0))), box(2.9, 3.1, 3.4, 3.8, 1.8, 2.8)), L, z, '+x', 861.9, -.4)
at(phone(), L, z, '-y', 3.6, 865.4)
at(stool(), L, z, 0, (872, -4.4), 0); at(settee(19, 6, 9.5), L, z, '-y', 15.7, 872.4); at(hooks(8, 2), L, z, '+y', 4.7, 872); at(boots(), L, z, '+x', 861.9, 8)
fixture(874, -5, 208.4, UP); fixture(875, 10, 208.4, UP)

# ================================================================ flying bridge
L, z = 'flying bridge', 209.2; c = (914.6, 0)
keep(L, 'Standard compass', 'furniture', turn([(0, 0), (2.1, 0), (2.1, .5), (1.6, .9), (1.45, 7.6), (1.8, 8.2), (1.8, 8.6), (0, 8.6)], (*c, z), 20)); keep(L, 'Standard compass', 'brass', turn([(1.75, 8.6), (1.9, 8.7), (1.9, 10), (1.7, 11), (1, 11.7), (0, 11.9)], (*c, z), 24)); keep(L, 'Standard compass', 'redlead', trimesh.creation.icosphere(2, 1.0).apply_translation((c[0], 2.95, z+9.2))); keep(L, 'Standard compass', 'dado', trimesh.creation.icosphere(2, 1.0).apply_translation((c[0], -2.95, z+9.2)))
t = (914, 7); keep(L, 'Flying bridge telegraph', 'brass', turn([(0, 0), (1.5, 0), (1.5, .4), (.8, .8), (.62, 1.6), (.62, 8.6), (.9, 9.2), (0, 9.2)], (*t, z), 18), rod((t[0]-.75, t[1], z+11.4), (t[0]+.75, t[1], z+11.4), 2.35, 28), rod((t[0]-1.0, t[1], z+11.4), (t[0]-.98, t[1]+1.5, z+14.6), .2, 8)); keep(L, 'Flying bridge telegraph', 'dials', *[dial((t[0]+s*.8, t[1], z+11.4), (s, 0, 0), 2.2, 'tr') for s in (1, -1)])
keep(L, 'Telephone chest', 'white', box(918.6, 922, -11, -5, z+6, z+11), box(918.3, 922, -11.3, -4.7, z+11, z+11.4)); keep(L, 'Signal flag chest', 'furniture', box(862.4, 866, 1.4, 11, z+.4, z+6.2), box(862.2, 866.3, 1.2, 11.2, z+6.2, z+6.7)); keep(L, 'Signal flag chest', 'brass', *[box(866, 866.2, y, y+.9, z+4.6, z+6.4) for y in (3.4, 8.2)])
keep(L, 'Signal lamp', 'metal', rod((909, 12.6, z), (909, 12.6, z+11), .4, 10), rod((907.4, 12.6, z+13), (910.6, 12.6, z+13), 2.0, 20), rod((909, 10.4, z+13), (909, 14.8, z+13), .25, 6)); keep(L, 'Signal lamp', 'glass', rod((910.6, 12.6, z+13), (910.7, 12.6, z+13), 1.8, 20)); keep(L, 'Signal lamp', 'brass', turn([(1.8, 0), (2.1, 0), (2.1, .3), (1.8, .3)], (0, 0, 0), 20).apply_transform(trimesh.transformations.translation_matrix((910.5, 12.6, z+13)) @ trimesh.transformations.rotation_matrix(math.pi/2, (0, 1, 0))))
for s in (1, -1): keep(L, 'Pelorus', 'metal', rod((898, s*14, z), (898, s*14, z+10.6), .5, 10)); keep(L, 'Pelorus', 'brass', turn([(0, 0), (1.5, 0), (1.5, .4), (0, .4)], (898, s*14, z+10.6), 20), rod((896.8, s*14, z+11), (896.8, s*14, z+12.4), .1, 5), rod((899.2, s*14, z+11), (899.2, s*14, z+12.4), .1, 5)); keep(L, 'Pelorus', 'dials', dial((898, s*14, z+11.05), (0, 0, 1), 1.3, 'bl', (1, 0, 0)))
for s in (1, -1):                                                         # eighteen life rings in two racks
    y = s*12.8; keep(L, 'Life ring racks', 'white', *[box(x, x+.6, y-3.4, y+3.4, z, z+.6) for x in (873, 890.4)], rod((873, y-2.6, z+.9), (891, y-2.6, z+.9), .3, 6), rod((873, y+2.6, z+.9), (891, y+2.6, z+.9), .3, 6), *[rod((x+.3, y+q, z), (x+.3, y+q, z+6), .3, 6) for x in (873, 890.4) for q in (-3.3, 3.3)])
    for k in range(9): keep(L, 'Life rings', 'white' if k % 2 else 'redlead', ring_x(875+k*1.8, y, z+4.1))
g = (869.6, -13); keep(L, 'Line-throwing gun', 'wood', box(867, 873, -14.6, -11.4, z, z+1.5)); keep(L, 'Line-throwing gun', 'brass', rod((869, -12.2, z+2.4), (870.4, -17+1.2, z+5.2), 1.05, 16), rod((869.2, -14.2, z+3), (869.2, -11.8, z+3), .4, 8)); keep(L, 'Line-throwing gun', 'black', rod((870.35, -15.7, z+5.1), (870.42, -15.85, z+5.25), .7, 12))
keep(L, 'Powder and projectile chests', 'dado', box(868, 873, -10.6, -7.6, z+.3, z+3.6)) if False else None
for k in range(4): keep(L, 'Line tubs', 'wood', turn([(0, .3), (1.6, .3), (1.9, 3.6), (1.7, 3.6), (1.5, .6)], (869+4.2*(k % 2), 5.6+4.2*(k//2), z), 14)); keep(L, 'Line tubs', 'rope', turn([(.4, 2.6), (1.6, 2.6), (1.6, 3.2), (.4, 3.2)], (869+4.2*(k % 2), 5.6+4.2*(k//2), z), 14))

for d in [doorways(*B.used['tween'])]: B.swing(d, B.used['tween'][1], 107.3)

# ================================================================ aftcastle
L, UP, z = 'main deck', 'castles', MAIN; H = 18.8
aft = sbox(145.3, -47.7, 254.9, 47.7).intersection(outline(139, 1.1))
rs, gaps = rooms('main', aft, z, H, L, 17.2)
gaps = gaps.union(sbox(198.3, -4.5, 201.4, 5.9))                          # doorway to the stair down to the steering gear
comp = sbox(202.9, -5.4, 222, 5.4)
keep(L, 'Stair casing', 'white', prism(sbox(217.8, -6, 222.6, 6), z+5.4, z+5.9), prism(sbox(222.1, -6, 222.6, 6), z, z+5.4), *[prism(sbox(217.8, min(s*5.5, s*6), 222.6, max(s*5.5, s*6)), z, z+5.4) for s in (1, -1)])   # headroom over the lower steps, boxed in under the bunk ends
for r in rs:
    if r.contains(Point(188, 42)) or r.contains(Point(188, -42)): continue
    wetp = r.contains(Point(209, 42)) or r.contains(Point(208, -42)); floor(r.difference(comp), z, 'tile' if wetp else 'lino', L, 'Tiled floors' if wetp else 'Linoleum floors')
    if not r.contains(Point(208, 0)): lining(r, gaps, z, 9.5, 'white' if wetp else 'dado', L, 'Painted dado', 1.5)
deckhead(aft.buffer(-.3), 157.8, UP, depth=.75)
def castle_cabin(xe, face, hinge, far):
    """Four men: bunks on the end wall and the wall away from the door, lockers by the hinge."""
    d = 1 if face == '+x' else -1; e = xe+.55*d; k = 1 if far > hinge else -1; hw, fw = hinge+.55*k, far-.55*k; inward, back = ('+y', '-y') if k > 0 else ('-y', '+y')
    b = dict(low=3.4, high=10.7, posts=14.4); at(bunks(min(21.4, abs(fw-hw)-.4), **b), L, z, face, e, (hw+fw)/2); at(bunks(20.5, 8, **b), L, z, back, fw, e+d*19.6)
    at(lockers(2, 4.6, 4.8, 15.6), L, z, inward, hw, e+d*14.2); at(boots(), L, z, inward, hw, e+d*20.6); at(hooks(5, 1), L, z-2.4, inward, hw, e+d*22.4) if rnd.random() < .7 else None
    if rnd.random() < .7 and not (d < 0 and far == .9): at(seabag(), L, z, back, fw, e+d*32.6)
    fixture(e+d*19, (hw+fw)/2, 157.8, UP)
for xe, f in ((145.3, '+x'), (254.9, '-x')):
    for hinge, far in ((24.6, 47.7), (24.6, .9), (-23.3, .9), (-23.3, -47.7)): castle_cabin(xe, f, hinge, far)
for x in (209.4, 215.8): at(closet(17.8), L, z, '-y', 47.2, x)
at(partition(7, 14), L, z, '-y', 47.2, 212.6); at(basin(), L, z, '-y', 47.2, 200.5); fixture(205, 41, 157.8, UP)
for x in (204, 212.4): at(shower(7.8, 6.4, 17.6), L, z, '+y', -47.2, x)
fixture(205, -40, 157.8, UP); fixture(191, 12, 157.8, UP); fixture(191, -12, 157.8, UP); fixture(209, 16, 157.8, UP); fixture(209, -16, 157.8, UP)
at(picture(4, 4, 'br', z=10.5), L, z, '-x', 217.2, 9) if False else None

# ================================================================ forecastle
H = 17.3; fz = lambda x: fc_deck(x)-157.1
fwd = sbox(1486.6, -60, 1597, 60).intersection(outline(139, 1.2))
rs, gaps = rooms('main', fwd, z, H, L, 17.2)
for r in rs:
    wetp = r.contains(Point(1493, 38)) or r.contains(Point(1493, -38)); floor(r, z, 'tile' if wetp else 'planks' if 0 else 'lino', L, 'Tiled floors' if wetp else 'Linoleum floors'); lining(r, gaps, z, 9, 'white' if wetp else 'dado', L, 'Painted dado', 1.5)
keep(UP, 'Deckheads', 'ceiling', prism(fwd.buffer(-.2), 156.1, 156.26, fz))
for x in np.arange(1492, 1594, 8.66): g = fwd.buffer(-.2).intersection(sbox(x-.18, -60, x+.18, 60)); keep(UP, 'Deck beams', 'white', prism(g, 155.5, 156.2, fz))
low = dict(low=3.2, high=9.8, posts=13.2)
def hull_bunk(x0, length, gap=.6, **kw):
    """Bunks laid along the ship's side: placed on the chord of the hull inside the frames."""
    a = np.array((x0, waterline(x0, 139)-1.4)); x1 = x0
    while math.hypot(x1-a[0], waterline(x1, 139)-1.4-a[1]) < length: x1 += .1
    b = np.array((x1, waterline(x1, 139)-1.4)); th = math.atan2(*(a-b)[::-1]); n = np.array((-math.sin(th), math.cos(th))); m = (a+b)/2+n*gap
    at(bunks(length-.6, **kw), L, z, th, tuple(m), 0)
for s in (1, -1):
    if s < 0: flip_y()
    at(bunks(18.4, 7.2, **low), L, z, math.atan2(-7.7, 16.9), (1509.8, 20.7), 0);          # back to the slanting partition
    hull_bunk(1511.4, 21, D=7.6, **low); at(lockers(2, 4.4, 4.4, 14.6), L, z, math.atan2(-7.5, 17), (1507.8+.3, 21.1+.6), 0) if False else None
    fixture(1518, 26, 156.3+fz(1518), UP)
    at(bunks(20.4, 7.4, **low), L, z, '+y', .65, 1563.4); at(lockers(2, 4.2, 3.8, 14.4), L, z, '+y', .65, 1579.4); hull_bunk(1541.6, 20, D=6.6, **low)
    at(seabag(), L, z, '+y', .7, 1586.6); fixture(1552, 11.5, 156.3+fz(1552), UP)
    if s < 0: unflip()
hy = waterline(1493, 139)-1.4
for x in (1493.2,): at(closet(16.4), L, z, '-y', waterline(1497, 139)-1.6, 1492.9)
at(basin(), L, z, '-x', 1499.3, 34.6); fixture(1493, 36, 156.3, UP)
at(shower(9, 7, 16.4), L, z, '+y', -(waterline(1498, 139)-1.6), 1492.6); at(hooks(6, 1), L, z-2.6, '-x', 1499.3, -31); fixture(1493, -33, 156.3, UP)
fixture(1493, 0, 156.3, UP); fixture(1514, 0, 156.3+fz(1514), UP); fixture(1532, 0, 156.3+fz(1532), UP)
t = table(14, 6.6, 8.2); at(t, L, z, '+x', 1500.5, -4.6) if False else None

# ---------------------------------------------------------------- hand over to the ship
for (layer, name, mat, uv), ms in bag.items(): add(layer, name, mat, B.trimesh_join(ms) if uv else trimesh.util.concatenate(ms))

ez = lambda deck: deck+18
camera('Bridge', 'At the wheel', (897, -2.6, BRIDGE+18.2), (930, 1.6, BRIDGE+12), 74)
camera('Bridge', 'Wheelhouse from the wing', (911.4, -17.4, BRIDGE+17.6), (908.4, 6, BRIDGE+10), 80)
camera('Bridge', 'Engine telegraph', (907.4, 11.6, BRIDGE+15.6), (917, 4.4, BRIDGE+10.8), 50)
camera('Bridge', 'Chart table', (884.6, 1.6, BRIDGE+18), (871, -13.6, BRIDGE+9.4), 66)
camera('Accommodation', 'Radio room', (842.6, -16.6, BOAT+17.4), (816, -26.4, BOAT+9.4), 72)
camera('Accommodation', "Captain's cabin", (908.6, 17.6, BOAT+17.8), (912, -20, BOAT+7), 74)
camera('Accommodation', "Captain's desk", (904.6, 9.8, BOAT+16.6), (921, -3.4, BOAT+10), 62)
camera('Accommodation', 'Expedition office and laboratory', (893.4, -13.6, BOAT+18), (873, -30, BOAT+9), 80)
camera('Accommodation', "Officers' mess", (857.4, 10.4, MAIN+18), (900, -4.4, MAIN+7.6), 72)
camera('Accommodation', "First mate's cabin", (912.8, 35, MAIN+17.4), (893, 38, MAIN+7), 76)
camera('Accommodation', "Galley", (782.6, 2.8, MAIN+17.8), (757, -1.4, MAIN+9.2), 72)
camera('Accommodation', "Crew's mess", (680.4, 19.6, MAIN+18.2), (632, -7, MAIN+6.6), 72)
camera('Accommodation', 'Crew cabin', (617.2, 28, MAIN+18), (602, 45, MAIN+8), 80)
camera('Accommodation', 'Forecastle berths', (1521.4, 17.6, MAIN+14.4), (1503, 36, MAIN+5.6), 82)
