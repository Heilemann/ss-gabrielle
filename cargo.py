"""What she carries south in 1933, hold by hold, from the equipment manifest and the notes on the ship in
Beyond the Mountains of Madness. Sizes are the book's where it gives them. The book allows twelve feet of headroom in the
tween decks and the drawing has ten, so the aeroplanes' fins are cut down to suit.
Same frame as build.py: points, x bow+, y port+, z up from the keel; 3.464 points to the foot."""
import math
import numpy as np, trimesh
import build as B
from build import add, rod, pipe, lamp, camera, panel, half, tank_top, tween_z, tz, PT_PER_FT as FT
from exterior import letters, wrap
from below import bb, lathe, ring, soft, turn, coil, case, bigcase, cloth, sledge, rope_over, rnd

TW, LO, MD = 'tween deck', 'holds', 'main deck'
lt = lambda x: tween_z(x)+.05
# ---------------------------------------------------------------- shapes
def loft(secs, n=22, p=2.5):
    """Skin over upright sections: (x, y, bottom, top, half width)."""
    t = np.linspace(0, 2*math.pi, n, endpoint=False); c, s = np.cos(t), np.sin(t); e = 2/p; f = lambda q: np.sign(q)*np.abs(q)**e; V, F = [], []
    for x, y, b, u, w in secs: V += [(x, y+w*a, (b+u)/2+(u-b)/2*h) for a, h in zip(f(c), f(s))]
    for i in range(len(secs)-1):
        for j in range(n): q, r = i*n+j, i*n+(j+1) % n; F += [(q, r, q+n), (r, r+n, q+n)]
    for i, d in ((0, 1), (len(secs)-1, -1)): k = len(V); q = secs[i]; V.append((q[0], q[1], (q[2]+q[3])/2)); F += [(k, i*n+(j+1) % n, i*n+j)[::d] for j in range(n)]
    m = trimesh.Trimesh(V, F, process=False); m.fix_normals(); return m
def words(text, h, xc, y, z, s, layer, name, mat='black'):
    """Lettering on an upright side, read from outboard: s = 1 for the port side."""
    g = letters(text, h); w = g.bounds[2]; fy = y if callable(y) else lambda x, z: y
    add(layer, name, mat, *wrap(g, lambda u, v: (xc-s*(u-w/2), fy(xc-s*(u-w/2), z+v), z+v)))
def cluster(x, y, layer, deck, along=0):
    """Portable cargo light: an 18-inch reflector with a guard and four bulbs, hooked to a beam, its cord looped away."""
    z = deck-4.2; up = 'main deck' if layer == TW else TW; n = 'cluster lights'
    add(up, n, 'white', lathe([(.7, 3), (1, 2.2), (2.6, 0), (2.5, 0), (.9, 2.1), (0, 2.6)], (x, y, z), n=16)); add(up, n, 'metal', rod((x, y, z+3), (x, y, deck-.2), .16, 5), ring((x, y, z), 2.55, .12, 16, axis='z', k=4), *[bb(x-2.5, x+2.5, y+q-.06, y+q+.06, z-.12, z) for q in (-1.3, 0, 1.3)], *[bb(x+q-.06, x+q+.06, y-2.5, y+2.5, z-.12, z) for q in (-1.3, 0, 1.3)])
    for a in range(4): m = trimesh.creation.icosphere(1); m.vertices *= .55; m.apply_translation((x+math.cos(a*math.pi/2+.8)*1.1, y+math.sin(a*math.pi/2+.8)*1.1, z+.9)); add(up, n, 'lampglass', m)
    add(up, n, 'wire', pipe([(x, y, z+3), (x+2, y+1, z+2.4), (x+7, y+along*5, z+3), (x+14, y+along*9, deck-.7), (x+24, y+along*12, deck-.7)], .2, 5)); lamp(x, y, z-1.6, 'hold')
def lash(pts, layer, name='lashings', r=.22, mat='rope'):
    add(layer, name, mat, pipe(pts, r, 5)); add(layer, name, 'metal', *[ring((p[0], p[1], p[2]+.5), .6, .16, 8, axis='x', k=4) for p in (pts[0], pts[-1])])
def pallet(x, y, z, layer, what='case', h=12, cell='tr', a=13.9):
    """A 48-inch pallet and its load, roped."""
    add(layer, 'pallets', 'wood', *[bb(x, x+a, y+q, y+q+1.4, z, z+.9) for q in (0, a/2-.7, a-1.4)], *[bb(x+k*a/6+.1, x+(k+1)*a/6-.35, y, y+a, z+.9, z+1.25) for k in range(6)]); z += 1.3
    if what == 'case':
        n = max(1, round(h/5)); q = h/n
        for k in range(n):
            for i in range(2):
                for j in range(3): j1, i1 = a/3, a/2; case(x+i*i1+.15, x+(i+1)*i1-.1, y+j*j1+.12, y+(j+1)*j1-.1, z+k*q, z+(k+1)*q-.06, layer, 'provisions and stores', cell if cell else None)
    elif what == 'soft': add(layer, 'tents and sleeping bags', rnd.choice(['canvas', 'tarp']), *[soft(x+.2, x+a-.2, y+j*a/3+.1, y+(j+1)*a/3-.1, z+k*4.1, z+k*4.1+4.4) for k in range(max(1, round(h/4.2))) for j in range(3)])
    elif what == 'rolls': add(layer, 'tar paper', 'black', *[lathe([(0, 0), (2, 0), (2, 10.4), (.6, 10.4), (.6, 9.6), (0, 9.6)], (x+2.5+i*4.4, y+4+j*5.6, z), n=14) for i in range(3) for j in range(2)])
    if what != 'rolls': add(layer, 'lashings', 'rope', *[bb(x+f*a-.14, x+f*a+.14, y-.12, y+a+.12, z-1, z+h+.12) for f in (.27, .73)])

# ---------------------------------------------------------------- aeroplanes
def boeing(x0, z, layer, name, fin=32.0):
    """Boeing 247 as shipped: nose off ahead of the cockpit, engines, propellers and outer wings off. Cut end at x0, tail toward the bow."""
    G = f'Boeing 247 {name}'; X = lambda s: x0+(s-9)*FT*.965; Z = lambda h: z+2+h*FT
    P = [(9, .5, 5.7, 2.4), (10.6, .3, 6.95, 2.55), (13, .2, 7.1, 2.7), (20, .1, 7.15, 2.75), (29, .3, 7.1, 2.7), (36, 1.2, 6.8, 2.2), (43, 2.5, 6.3, 1.4), (49, 3.9, 5.95, .65), (51.6, 4.7, 5.5, .2)]
    A = np.array(P); at = lambda s: [np.interp(s, A[:, 0], A[:, k]) for k in (1, 2, 3)]
    add(layer, G, 'alloy', loft([(X(s), 0, Z(b), Z(t), w*FT) for s, b, t, w in P]))
    def skin(s, h): b, t, w = at(s); q = abs((h-(b+t)/2)/((t-b)/2)); return w*(1-min(1, q)**2.5)**.4*FT
    def patch(s0, s1, h0, h1, mat, out=.14):
        for q in (1, -1):
            V, F = [], []
            for i in range(4):
                for j in range(4): s, h = s0+(s1-s0)*i/3, h0+(h1-h0)*j/3; V.append((X(s), q*(skin(s, h)+out), Z(h)))
            for i in range(3):
                for j in range(3): k = i*4+j; F += [(k, k+1, k+4), (k+1, k+5, k+4)]
            add(layer, G, mat, trimesh.Trimesh(V, F))
    for k in range(5): patch(16.6+k*2.9, 18+k*2.9, 4.5, 5.6, 'glass')
    patch(10.9, 12.9, 4.9, 6.2, 'glass'); patch(31, 33.2, 2.2, 6, 'steel', .1); patch(31.1, 33.1, 2.3, 5.9, 'alloy', .16)
    for q in (1, -1): words(name.upper(), 2.1, X(14.2), lambda x, zz, q=q: q*(skin(9+(x-x0)/FT/.965, (zz-z-2)/FT)+.2), Z(3.1), q, layer, G)
    top = (fin-2)/FT
    add(layer, G, 'alloy', B.side([(X(43), Z(6.1)), (X(47), Z(top-.5)), (X(48), Z(top)), (X(50.6), Z(top)), (X(51.7), Z(top-1)), (X(51.7), Z(5)), (X(49), Z(5.6))], -.5, .5)); add(layer, G, 'black', B.side([(X(48.3), Z(6)), (X(48.45), Z(6)), (X(48.45), Z(top-.05)), (X(48.3), Z(top-.05))], -.56, .56))
    for q in (1, -1):
        t = B.Polygon([(X(43.6), q*3), (X(45.8), q*10.6*FT), (X(47), q*11.2*FT), (X(49.4), q*11.2*FT), (X(50), q*3)]); add(layer, G, 'alloy', B.prism(t, Z(5.1), Z(5.35)))
        w = B.side([(X(14.5), Z(1.3)), (X(15.3), Z(2)), (X(18), Z(2.4)), (X(21), Z(2.35)), (X(28), Z(1.35)), (X(21), Z(.55)), (X(16), Z(.6))], *sorted((q*1.6*FT, q*11*FT))); add(layer, G, 'alloy', w)
        add(layer, G, 'wood', B.side([(X(14.3), Z(1.2)), (X(15.3), Z(2.2)), (X(20), Z(2.6)), (X(28.2), Z(1.5)), (X(28.2), Z(1.2)), (X(20), Z(.4)), (X(15.6), Z(.4))], *sorted((q*11*FT, q*11.2*FT))))
        ym = q*7.6*FT; add(layer, G, 'alloy', lathe([(0, X(12)), (2.0*FT, X(12)), (2.1*FT, X(14)), (2.0*FT, X(18)), (1.5*FT, X(22.5)), (.3*FT, X(26.5)), (0, X(26.6))], (0, ym, Z(1.75)), 'x', 20)); add(layer, G, 'metal', lathe([(0, X(11.8)), (1.7*FT, X(11.8)), (1.7*FT, X(12))], (0, ym, Z(1.75)), 'x', 20), ring((X(10.6), ym, Z(1.75)), 1.1*FT, .35, 16, axis='x'), *[rod((X(10.6), ym+1.1*FT*math.cos(a), Z(1.75)+1.1*FT*math.sin(a)), (X(11.9), ym+1.6*FT*math.cos(a), Z(1.75)+1.6*FT*math.sin(a)), .25, 5) for a in np.arange(6)*math.pi/3+.3])
        add(layer, 'aeroplane cradles', 'wood', bb(X(16), X(18), q*8.8*FT-2, q*8.8*FT+2, z, Z(.55)), bb(X(22), X(24), q*9.6*FT-2, q*9.6*FT+2, z, Z(.6)))
        for s in (15, 26): lash([(X(s), q*(11*FT+9), z), (X(s), q*11.3*FT, Z(1.6)), (X(s), q*10*FT, Z(2.35 if s == 15 else 1.7))], layer, r=.26)
    add(layer, G, 'tarp', loft([(X(8.8), 0, Z(.3), Z(5.9), 2.5*FT), (X(9.4), 0, Z(.2), Z(6.35), 2.62*FT), (X(10.3), 0, Z(.1), Z(6.95), 2.7*FT)], 26))
    for s in (12.6, 30, 39):
        b, t, w = at(s); add(layer, 'aeroplane cradles', 'wood', bb(X(s)-1.4, X(s)+1.4, -w*FT-3, w*FT+3, z, z+1.6), bb(X(s)-1, X(s)+1, -w*FT*.75, w*FT*.75, z+1.5, Z(b+.25)), *[bb(X(s)-1, X(s)+1, q*w*FT*.75-1, q*w*FT*.75+1, z+1.5, Z(b+1)) for q in (1, -1)])
        a = np.linspace(-.1, math.pi+.1, 13); f = lambda v: np.sign(v)*abs(v)**.8; lash([(X(s), w*FT+8, z)]+[(X(s), (w*FT+.3)*f(math.cos(r)), Z((b+t)/2)+((t-b)/2*FT+.3)*f(math.sin(r))) for r in a]+[(X(s), -w*FT-8, z)], layer, r=.26)
def fairchild(x0, z, layer):
    """Fairchild FC-2W on its skis, wings folded back along the fuselage, nose at x0 and tail toward the bow."""
    G = 'Fairchild monoplane R. F. Scott'; X = lambda s: x0+s*FT; Z = lambda h: z+h*FT
    P = [(3, 2.6, 5.4, 1.5), (5, 2.2, 6.2, 2.05), (7, 2.1, 7.6, 2.15), (13, 2.1, 7.6, 2.15), (15, 2.2, 7.2, 2.05), (22, 3, 6.2, 1.2), (30.6, 4.2, 5.2, .25)]
    add(layer, G, 'orange', loft([(X(s), 0, Z(b), Z(t), w*FT) for s, b, t, w in P], 24, 5)); c = Z(4)
    add(layer, G, 'metal', lathe([(0, X(1.2)), (.5*FT, X(1.3)), (.8*FT, X(2)), (1.2*FT, X(3)), (1.4*FT, X(3.2))], (0, 0, c), 'x', 16), *[lathe([(.0, .7*FT), (1.05, .7*FT), (1.15, 1*FT), (1.15, 1.95*FT), (.6, 2.1*FT), (0, 2.1*FT)], (0, 0, 0), 'y', 10).apply_transform(trimesh.transformations.translation_matrix((X(2.3), 0, c)) @ trimesh.transformations.rotation_matrix(a, (1, 0, 0))) for a in np.arange(9)*2*math.pi/9])
    for q in (1, -1):
        w = B.side([(X(9.4), Z(7.7)), (X(10), Z(8.1)), (X(12), Z(8.35)), (X(16), Z(7.85)), (X(12), Z(7.65))], 0, 1)      # aerofoil turned to run fore and aft: chord athwart, span along the ship
        ch = B.Polygon([(X(9.4), q*2.3*FT), (X(29.6), q*2.3*FT), (X(31), q*3.6*FT), (X(31), q*7.4*FT), (X(29.6), q*8.6*FT), (X(9.4), q*8.6*FT)]); add(layer, G, 'yellow', B.prism(ch, Z(7.75), Z(8.25))); add(layer, G, 'yellow', B.prism(ch.buffer(-2.6), Z(8.24), Z(8.42)))
        add(layer, G, 'steel', rod((X(10.5), q*2.1*FT, Z(3)), (X(13), q*6*FT, Z(7.8)), .3, 6), rod((X(28), q*.5*FT, Z(5)), (X(28), q*2.5*FT, Z(7.8)), .3, 6))
        add(layer, G, 'yellow', B.prism(B.Polygon([(X(26.4), q*.6), (X(27.4), q*5.4*FT), (X(30), q*5.4*FT), (X(30.6), q*.6)]), Z(4.95), Z(5.15)))
        add(layer, G, 'glass', *[bb(X(a), X(b), q*2.17*FT-.1, q*2.17*FT+.1, Z(5.5), Z(7.1)) for a, b in ((7.4, 9.6), (10, 12.6))]); words('R. F. SCOTT', 2.4, X(11), q*2.2*FT, Z(3.4), q, layer, G)
        y = q*3.4*FT; add(layer, G, 'steel', rod((X(6), q*1.9*FT, Z(2.4)), (X(5.6), y, Z(.7)), .45, 8), rod((X(9), q*1.9*FT, Z(2.3)), (X(5.6), y, Z(.7)), .4, 8), rod((X(5.8), q*2*FT, Z(5.6)), (X(5.6), y, Z(.7)), .4, 8), bb(X(5), X(6.2), y-.7, y+.7, Z(.15), Z(.8)))
        add(layer, G, 'wood', bb(X(2.6), X(9.4), y-2, y+2, z, z+.5), trimesh.convex.convex_hull([(X(2.6), y-2, z), (X(2.6), y+2, z), (X(2.6), y-2, z+.5), (X(2.6), y+2, z+.5), (X(1), y-1.4, z+3.4), (X(1), y+1.4, z+3.4)]))
        for s, h in ((4.5, 5.2), (9, 2.2), (15.5, 2.4), (27, 4.2)): lash([(X(s), q*30, z+.1), (X(s), q*1.6*FT, Z(h))], layer, 'cables and chains', .24, 'wire')
    add(layer, G, 'glass', B.side([(X(5.4), Z(6.3)), (X(5.6), Z(6.35)), (X(7), Z(7.6)), (X(6.8), Z(7.6))], -1.7*FT, 1.7*FT))
    add(layer, G, 'yellow', B.side([(X(27), Z(5)), (X(28.4), Z(8.1)), (X(30.2), Z(8.6)), (X(31), Z(8)), (X(31), Z(4.4))], -.35, .35)); add(layer, G, 'wood', bb(X(28.6), X(30.2), -.8, .8, z, z+.5)); add(layer, G, 'steel', rod((X(29.4), 0, z+.5), (X(29.4), 0, Z(4.4)), .35, 6))
def drums(xs, ys, z, layer, tiers=3):
    """55-gallon drums on end, dunnage boards between tiers. Only the outside ones are drawn whole."""
    full = [(0, 9.5), (3.0, 9.5), (3.25, 9.95), (3.25, 6.8), (3.45, 6.6), (3.25, 6.4), (3.25, 3.6), (3.45, 3.4), (3.25, 3.2), (3.25, 0)][::-1]; ms, lid = [], []
    for t in range(tiers):
        zz = z+t*10.45
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                edge = i in (0, len(xs)-1) or j in (0, len(ys)-1)
                if edge: ms.append(lathe(full, (x, y, zz), n=16, plain=True))
                elif t == tiers-1: ms.append(lathe([(0, 9.5), (3.0, 9.5), (3.25, 9.95), (3.25, 8)][::-1], (x, y, zz), n=12, plain=True))
                if t == tiers-1: lid.append(rod((x+1.9, y, zz+9.5), (x+1.9, y, zz+9.9), .45, 8))
        if t < tiers-1: add(layer, 'dunnage', 'wood', *[bb(xs[0]-4, xs[-1]+4, y-1.6, y+1.6, zz+10, zz+10.4) for y in np.arange(ys[0]-1, ys[-1]+3, 5.2)])
    add(layer, 'gasoline drums', 'yellow', *ms); add(layer, 'gasoline drums', 'metal', *lid)
    return z+tiers*10.45-.45

# ---------------------------------------------------------------- vehicles, dogs, small gear
def tractor(x, y, z, layer):
    """Ford snow tractor: 14 feet by 7 and a half, 9 to the roof of its cab; engine and tank at the back."""
    G = 'snow tractors'; L, W = 48, 25
    for s in (1, -1):
        c = y+s*(W/2-3); a = np.linspace(math.pi/2, 3*math.pi/2, 9); loop = [(x+5+4.6*math.cos(q), z+4.8+4.6*math.sin(q)) for q in a]+[(x+L-5-4.6*math.cos(q), z+4.8-4.6*math.sin(q)) for q in a]
        add(layer, G, 'black', B.side(loop, c-2.9, c+2.9).difference(B.side([((u-x-L/2)*.965+x+L/2, (v-z-4.8)*.84+z+4.8) for u, v in loop], c-4, c+4), engine='manifold')); add(layer, G, 'metal', *[rod((x+u, c-2.3, z+4.8-(0 if u in (5, L-5) else 1.6)), (x+u, c+2.3, z+4.8-(0 if u in (5, L-5) else 1.6)), 3.5 if u in (5, L-5) else 2, 14) for u in (5, 12.6, 18.6, 24, 29.4, 35.4, L-5)])
        add(layer, G, 'black', *[bb(x+4+k*2.5, x+4.7+k*2.5, c-3, c+3, z-.0, z+.4) for k in range(17)], *[bb(x+4+k*2.5, x+4.7+k*2.5, c-3, c+3, z+9.2, z+9.7) for k in range(17)])
    r = y-W/2+6.4, y+W/2-6.4; add(layer, G, 'redlead', bb(x+2, x+L-2, *r, z+3.4, z+11)); add(layer, G, 'redlead', bb(x+15, x+L-3, y-9.8, y+9.8, z+10.4, z+19), bb(x+14.6, x+L-2.6, y-10.2, y+10.2, z+28.8, z+29.8), bb(x+1.5, x+15, y-8, y+8, z+10.4, z+20.4))
    add(layer, G, 'redlead', *[bb(x+u, x+u+1.3, y+s*9.8-.65, y+s*9.8+.65, z+19, z+28.8) for u in (15, 24, 33, L-4.3) for s in (1, -1)]); add(layer, G, 'glass', *[bb(x+16.3, x+L-4.3, y+s*9.6-.1, y+s*9.6+.1, z+19, z+28.8) for s in (1, -1)], *[bb(x+u-.1, x+u+.1, y-9.2, y+9.2, z+19, z+28.8) for u in (15.6, L-3.6)])
    add(layer, G, 'metal', *[bb(x+3.4+k*1.5, x+4.2+k*1.5, y+s*8.02-.1, y+s*8.02+.1, z+12.4, z+18.6) for k in range(7) for s in (1, -1)], rod((x+4, y+5, z+20), (x+4, y+5, z+27), .5, 8), *[bb(x+24.2+.8, x+24.2+1.6+.8, y+s*9.9-.3, y+s*9.9+.3, z+16.4, z+16.9) for s in (1, -1)]); add(layer, G, 'brass', *[lathe([(0, 0), (1.5, 0), (1.7, 1.4), (0, 1.5)], (x+L-3.2, y+s*6.4, z+14), 'x', 12) for s in (1, -1)])
    for s in (1, -1):
        for u in (8, 40): lash([(x+u, y+s*(W/2+1.6), z), (x+u+(4 if u < 20 else -4), y+s*8.4, z+11.4)], layer, 'cables and chains', .26, 'metal')
def generator(x, y, z, layer):
    G = 'gasoline generators'; add(layer, G, 'wood', *[bb(x-1, x+12, y+q, y+q+1.3, z, z+1.4) for q in (0, 5.6)]); add(layer, G, 'engine', bb(x+.6, x+6, y+1, y+6, z+1.4, z+5.6), bb(x+1.4, x+4.6, y+2, y+5, z+5.6, z+8)); add(layer, G, 'metal', rod((x+6.2, y+3.5, z+3.8), (x+11, y+3.5, z+3.8), 2.2, 16), rod((x+3, y+3.5, z+8), (x+3, y+3.5, z+9), 1.3, 12)); add(layer, G, 'redlead', soft(x+5, x+10, y+1.4, y+5.6, z+6.4, z+8.6))
def sub(r, c, k=1):
    m = trimesh.creation.icosphere(k); m.vertices *= r; m.apply_translation(c); return m
def dog(x, y, z, yaw, layer, lying=False):
    """A malamute, 25 inches at the shoulder, nose along +x before turning."""
    fur, pale, dark = [], [], []; h = 2.0 if lying else 5.5; j = lambda a: rnd.uniform(-a, a)
    fur += [sub((2.3, 1.45, 1.6), (2, 0, h)), sub((2.2, 1.3, 1.45), (-1.4, 0, h-.05)), sub((1.4, 1.15, 1.5), (3.6, 0, h+1.2)), sub((1.25, 1.05, 1.0), (4.9, 0, h+2.2))]; pale += [sub((1.0, .52, .5), (6.0, 0, h+1.9)), sub((1.7, 1.15, 1.2), (2.4, 0, h-.45)), sub((.62, .8, .6), (5.35, 0, h+2.0))]
    dark += [sub((.24, .28, .2), (6.95, 0, h+2.05)), *[sub((.14, .14, .14), (5.72, s*.52, h+2.55), 0) for s in (1, -1)]]; fur += [trimesh.convex.convex_hull([(4.4, s*.35, h+2.9), (4.4, s*1.0, h+2.7), (5.0, s*.65, h+2.9), (4.5, s*.8, h+4.1)]) for s in (1, -1)]
    a = np.linspace(-.6, 3.7, 8); fur.append(pipe([(-3.4-.1+1.25*-math.cos(q)*.9+1, 0, h+1.5+1.35*math.sin(q)) for q in a], .55, 7))
    if lying: pale += [rod((2.6, s*.9, .45), (6.0, s*1.0, .4), .42, 6) for s in (1, -1)]; fur += [sub((1.7, .7, 1.1), (-2.2, s*1.3, 1.2)) for s in (1, -1)]
    else:
        for u, s in ((2.9, 1), (2.9, -1), (-2.3, 1), (-2.3, -1)): fur.append(rod((u, s*.75, h), (u-(.5 if u < 0 else 0), s*.8, 2.6), .62, 7)); pale += [rod((u-(.5 if u < 0 else 0), s*.8, 2.8), (u, s*.8, .3), .4, 6), sub((.7, .45, .35), (u+.3, s*.8, .33), 0)]
    T = trimesh.transformations.translation_matrix((x, y, z)) @ trimesh.transformations.rotation_matrix(yaw+j(.25), (0, 0, 1))
    for mat, ms in ((rnd.choice(['fur', 'fur', 'furdark']), fur), ('furpale', pale), ('black', dark)): add(layer, 'sled dogs', mat, *[m.apply_transform(T) for m in ms])
    neck = T @ np.array((3.7, 0, h+.6, 1)); return tuple(neck[:3])

# ================================================================ number 1: heavy gear above, oxygen below
z = lt(1320)
tractor(1284, 60.2, z, TW); tractor(1284, -60.2, z, TW)
for k in range(3): generator(1342+k*17, 58, z, TW)
bigcase(1340, 1398, -66, -52, z, z+14, TW, 'drill derrick crate'); bigcase(1310, 1334, -30, -12, z+1.2, z+19, TW, 'drill head and motors crate', 'bl'); bigcase(1310, 1332, 8, 26, z+1.2, z+19, TW, 'ice-melting gear crate', 'bl')
for k in range(2): bigcase(1388, 1430-k*2, 14+k*12, 23+k*12, z, z+8, TW, 'windmill generator crates')
f = 'jointed drill pipe'; x0, x1, y0 = 1342, 1386, -12
add(TW, f, 'wood', *[bb(x, x+1.6, y0-1, y0+15, z+1.2+k, z+2.6+k) for x in (x0+4, x0+21, x0+37) for k in (0, 11.4)], *[bb(x, x+1.6, y0+q, y0+q+1.4, z+1.2, z+14) for x in (x0+4, x0+21, x0+37) for q in (-1, 13.6)]); add(TW, f, 'metal', *[rod((x0, y0+1.6+i*1.75, z+3.5+j*1.75), (x1-2, y0+1.6+i*1.75, z+3.5+j*1.75), .72, 8) for i in range(7) for j in range(5)])
cluster(1292, 0, TW, 138, 1); cluster(1396, 0, TW, 138, -1); cluster(1310, 0, LO, tween_z(1310)-1, 1)
z = tank_top(1330)                                                       # eighty tanks of oxygen, boarded over
for k in range(20):
    for t in range(4): x = 1318+k*2.55+(1.27 if t % 2 else 0); add(LO, 'oxygen tanks', 'dado', lathe([(0, 0), (1.15, 0), (1.15, 9), (.8, 10), (.35, 10.4), (.35, 11.2), (0, 11.2)], (x, 14, z+1.9+t*2.15), 'y', 11, True))
add(LO, 'dunnage', 'wood', *[bb(1314, 1372, y, y+1.6, z, z+.8) for y in (15, 22)], *[bb(1315+k*4.6, 1319+k*4.6, 12.6, 26.4, z+10.4, z+11) for k in range(9)], *[bb(x, x+1.6, y, y+1.4, z, z+12) for x in (1314.6, 1371) for y in (13.6, 24)])
add(LO, 'lashings', 'rope', rope_over(1326, 1362, 13, 26, z, z+11.1))
for k in range(6): add(LO, 'dunnage', 'wood', bb(1300, 1350, -52+k*4.4, -48.4+k*4.4, z, z+.7), bb(1306, 1356, -50+k*4, -46.6+k*4, z+.75, z+1.4))

# ================================================================ number 2: the Shackleton above, gasoline and the Fairchild below
z = lt(1180); boeing(1114, z+.6, TW, 'Shackleton')
for s in (1, -1): bigcase(1172, 1260, *sorted((s*24, s*76)), z, z+8, TW, 'aeroplane wing crates')
for s, w in ((1, 'aeroplane engine crates'), (-1, 'aeroplane engine crates')):
    for k in range(2): bigcase(1116+k*20, 1133+k*20, *sorted((s*52, s*70)), z, z+17, TW, w, 'bl')
bigcase(1096, 1112, -62, -38, z, z+22, TW, 'aeroplane nose crate', 'bl'); bigcase(1156, 1170, 46, 76, z, z+10, TW, 'propeller crates'); bigcase(1156, 1170, -76, -46, z, z+10, TW, 'propeller crates')
pallet(1096, 57, z, TW, 'case', 9, 'br'); add(TW, 'rope coils', 'rope', *[coil(1100+k*1, -20-k*9.6, z, 4.4, 4+k) for k in range(2)])
cluster(1120, 34, TW, 138, 1); cluster(1120, -36, TW, 138, -1); cluster(1216, 34, TW, 138, 1); cluster(1216, -36, TW, 138, -1)
z = tank_top(1170); xs = 1119+np.arange(15)*6.95; ys = (np.arange(9)-4)*6.95; ztop = drums(xs, ys, z, LO)
add(LO, 'dunnage', 'wood', *[bb(xs[0]-4, xs[-1]+4, y-1.6, y+1.6, ztop, ztop+.4) for y in (-24, -13.5, -10.5, 0, 10.5, 13.5, 24)]); fairchild(1117, ztop+.45, LO)
add(LO, 'shoring', 'wood', *[bb(x-1.4, x+1.4, *sorted((s*31.6, s*33)), z, ztop+1) for x in xs[::3] for s in (1, -1)], *[bb(xs[0]-5, xs[-1]+5, *sorted((s*33, s*35)), z+h, z+h+2.4) for h in (4, 24) for s in (1, -1)], *[rod((x, s*34.6, z+25), (x, s*66, z+1), 1.2, 4) for x in xs[1::4] for s in (1, -1)], *[bb(x-2, x+2, *sorted((s*64, s*68.6)), z, z+2) for x in xs[1::4] for s in (1, -1)])
for k in range(6): add(LO, 'lubricating oil drums', 'redlead' if k < 5 else 'white', lathe([(0, 9.5), (3, 9.5), (3.25, 9.95), (3.25, 6.8), (3.45, 6.6), (3.25, 6.4), (3.25, 3.6), (3.45, 3.4), (3.25, 3.2), (3.25, 0)][::-1], (1232+(k % 3)*7, 14+(k//3)*7, z), n=14))
cluster(1112, 34, LO, tween_z(1112)-1, 1); cluster(1170, -40, LO, tween_z(1170)-1, -1); cluster(1236, 0, LO, tween_z(1236)-1, 1); cluster(1170, 40, LO, tween_z(1170)-1, 1)

# ================================================================ number 3: camp and sledging stores above, the unloading ramp below
z = lt(1000); n = 0
for k in range(8):
    for j in range(2): what = 'soft' if (k, j) in ((5, 0), (5, 1), (6, 0)) else 'rolls' if (k, j) == (6, 1) else 'case'; pallet(944+k*14.6, 46+j*14.6, z, TW, what, 15 if n < 9 else 10, ('tr', 'br', 'br', 'tl')[n % 4]); n += 1
for k in range(4):
    for t in range(2): sledge(1024, -48-k*7.6, z+t*5.2, 41.6, 6.9)
for k in range(2):                                                        # sledge-loads of sawn timber for the base
    y = -62+k*0-(0 if k == 0 else 0); x = 928+k*48; sledge(x, -61, z, 46, 14); add(TW, 'sawn timber', 'wood', *[bb(x+1, x+41, -68+i*2.4, -65.8+i*2.4, z+3.5+j*.8, z+4.2+j*.8) for i in range(6) for j in range(9)]); add(TW, 'lashings', 'rope', rope_over(x+8, x+34, -68, -53.6, z+3, z+10.8))
for k, (x, y) in enumerate(((1052, -30), (1052, -20))): add(TW, 'camp stoves', 'metal', bb(x, x+7, y, y+8, z+1.6, z+9), *[rod((x+a, y+b, z), (x+a, y+b, z+1.8), .3, 5) for a in (.8, 6.2) for b in (.8, 7.2)], rod((x+3.5, y+4, z+9), (x+3.5, y+4, z+13), 1.1, 10))
for k, y in enumerate((-6, 4)): case(1052, 1060, y, y+8.4, z, z+9, TW, 'camp radios', 'bl'); case(1052.6, 1059, y+.6, y+7.4, z+9, z+14, TW, 'camp radios', 'bl')
add(TW, 'chalkboards', 'black', B.side([(1066, z+4), (1080, z+4), (1080, z+18), (1066, z+18)], -31, -30.6)); add(TW, 'chalkboards', 'furniture', *[rod((x, -31, z), (x, -31, z+19), .4, 5) for x in (1065.6, 1080.4)], bb(1065, 1081, -31.4, -30.2, z+3.4, z+4))
for k in range(6): add(TW, 'alpine rope', 'rope', coil(948+(k % 3)*7.4, -16-(k//3)*7.6-12, z, 3.2, 3.4))
for k in range(10):                                                       # skis and snowshoes against the after bulkhead
    y = 20+k*1.5; add(TW, 'skis', 'spar', *[pipe([(925.4+d, y, z), (924.6+d, y, z+20), (925.2+d, y, z+23.4)], .32, 4) for d in (0, .7)])
for k in range(7): add(TW, 'snowshoes', 'spar', ring((925, 38.6+k*.01, z+4+k*2.6), 1.9, .2, 12, axis='x', k=4), rod((925, 38.6, z+2+k*2.6), (925, 38.6, z+6+k*2.6), .14, 4)); add(TW, 'snowshoes', 'spar', ring((925, 42.8, z+4+k*2.6), 1.9, .2, 12, axis='x', k=4))
for k in range(12): add(TW, 'buckets', 'metal', lathe([(0, .1), (1.3, .1), (1.8, 3.4), (1.7, 3.4)], (1066+(k % 4)*4.2, -22+(k//4)*4.2, z), n=12))
add(TW, 'telephone wire', 'wood', *[lathe([(0, q), (3, q), (3, q+.5), (0, q+.5)], (1064, 6, z+3), 'y', 16) for q in (0, 4.4)]); add(TW, 'telephone wire', 'wire', lathe([(2.2, .5), (2.2, 4.4)], (1064, 6, z+3), 'y', 16))
cluster(953, 0, TW, 138, 1); cluster(1056, 30, TW, 138, 1); cluster(1056, -40, TW, 138, -1)
z = tank_top(1010); G = 'unloading ramp'; x0, x1 = 956, 1078              # two bolted lengths, battened for hooves and boots, laid flat
add(LO, G, 'wood', *[bb(x, x+3, -26, 26, z, z+2.4) for x in np.linspace(x0+4, x1-8, 6)])
for t in range(2):
    q = z+2.4+t*8; add(LO, G, 'deck', *[bb(x0, x1, y, y+3, q, q+4.6) for y in (-24, -8.6, 5.6, 21)]); add(LO, G, 'wood', *[bb(x0+k*4.1, x0+k*4.1+3.8, -24, 24, q+4.6, q+5.4) for k in range(30)], *[bb(x0+k*8.2+1, x0+k*8.2+2.2, -22, 22, q+5.4, q+6.1) for k in range(15)]); add(LO, G, 'metal', *[bb(x-1.6, x+1.6, *sorted((s*24, s*24.4)), q+.4, q+4.2) for x in (x0+4, (x0+x1)/2, x1-4) for s in (1, -1)])
for x in (980, 1054): lash([(x, 36, z), (x, 24.6, z+16.8), (x, -24.6, z+16.8), (x, -36, z)], LO, 'cables and chains', .3, 'metal')
cluster(946, 20, LO, tween_z(946)-1, 1); cluster(1016, 0, LO, tween_z(1016)-1, 1); cluster(1070, -20, LO, tween_z(1070)-1, -1)

# ================================================================ number 4: Enderby above, Weddell below; the dynamite
z = lt(470); boeing(424, z, TW, 'Enderby', 31.4)
G = 'explosives room'; x0, x1, y0, y1 = 423.2, 450.4, 53, 76; H = 25      # eight feet square, against the after bulkhead to port
add(TW, G, 'wood', *[bb(x0+k*4.55, x0+k*4.55+4.4, y0, y0+1.2, z, z+H) for k in range(6)], *[bb(x1-1.2, x1, y0+1.2+k*3.62, y0+1.2+k*3.62+3.5, z, z+H) for k in range(6)], bb(x0, x1, y0, y1, z+H, z+H+1.2), *[bb(x0+4, x0+16, y0-.6, y0, h, h+1.6) for h in (z+4, z+17.4)], *[bb(x, x+1.6, y0-.6, y0, z, z+H) for x in (x0+3, x0+15.4)]); add(TW, G, 'metal', bb(x0+14, x0+20, y0-1, y0-.6, z+11.4, z+12.6), bb(x0+18, x0+20, y0-1.7, y0-1, z+9.6, z+11.6), ring((x0+19, y0-1.3, z+11.8), .7, .2, 10))
words('DANGER', 2.6, x0+9.8, y0-.7, z+20.4, -1, TW, G, 'redlead'); words('EXPLOSIVES', 1.7, x0+9.8, y0-.7, z+14.6, -1, TW, G, 'redlead')
for k in range(40):                                                       # forty bags of cement around it
    c, r = k % 8, k//8
    if c < 3: q = (x1+.6, x1+7.4, y0+1+c*7.4, y0+8.2+c*7.4)
    elif c < 6: q = (x1+7.6, x1+14.4, y0+1+(c-3)*7.4, y0+8.2+(c-3)*7.4)
    else: q = (x0+17.5+(c-6)*7.4-1, x0+24.5+(c-6)*7.4-1.4, y0-7.4-.6, y0-.8)
    add(TW, 'cement bags', 'sacking', soft(*q, z+r*2.3, z+r*2.3+2.7))
for s in (1, -1): bigcase(500, 517, *sorted((s*50, s*68)), z, z+17, TW, 'aeroplane engine crates', 'bl'); bigcase(520, 537, *sorted((s*50, s*68)), z, z+17, TW, 'aeroplane engine crates', 'bl'); bigcase(541, 551, *sorted((s*46, s*76)), z, z+10, TW, 'propeller crates')
pallet(470, -72, z, TW, 'case', 12, 'tl'); pallet(485, -72, z, TW, 'case', 7, 'tl')
cluster(446, 36, TW, 138, 1); cluster(446, -36, TW, 138, -1); cluster(556, 24, TW, 138, 1); cluster(530, -36, TW, 138, -1)
zt = tz(500)+.1; z = tank_top(490); G = 'aeroplane platform'              # planked across the top of the shaft tunnel
add(LO, G, 'wood', *[bb(x, x+2.6, -44, 44, zt, zt+2.2) for x in (428, 446, 466, 486, 506, 526, 545)], *[bb(425, 550, y, y+3.6, zt+2.2, zt+3) for y in np.arange(-44, 41, 4)], *[bb(x, x+2.6, *sorted((s*41, s*43.6)), z, zt) for x in (428, 466, 506, 545) for s in (1, -1)]); boeing(426, zt+3.05, LO, 'Weddell', 33)
for s in (1, -1):
    bigcase(432, 532, *sorted((s*46, s*72)), z, z+8, LO, 'aeroplane wing crates'); bigcase(432, 532, *sorted((s*46, s*72)), z+9, z+17, LO, 'aeroplane wing crates')
cluster(440, 52, LO, tween_z(440)-1, 1); cluster(440, -52, LO, tween_z(440)-1, -1); cluster(540, 50, LO, tween_z(540)-1, 1); cluster(540, -50, LO, tween_z(540)-1, -1)

# ================================================================ number 5: the dogs above, timber for the base below
def kennels(x, face, ys, z):
    """Two rows of crates on a steel frame against a bulkhead, doors off, a dog on a strap in each. face = 1 looks toward the bow."""
    G, a, b, h, st = 'dog crates', 12.4, 11.6, 10.6, []
    for t in range(2):
        q = z+2.6+t*(h+2)
        for y in ys:
            back, front = x, x+face*a; add(TW, G, 'wood', bb(back, front, y+.2, y+.8, q, q+h), bb(back, front, y+b-.8, y+b-.2, q, q+h), bb(back, front, y+.2, y+b-.2, q, q+.6), bb(back, back+face*.6, y+.2, y+b-.2, q, q+h), *[bb(back+face*(1+k*3), back+face*(3.6+k*3), y+.2, y+b-.2, q+h-.5, q+h) for k in range(4)], bb(front-face*.7, front, y+.2, y+b-.2, q, q+2.2), bb(front-face*.7, front, y+.2, y+b-.2, q+h-1.2, q+h))
            add(TW, 'straw', 'canvas', soft(back+face*.8, front-face*.9, y+1, y+b-1, q+.3, q+1.3)); n = dog(back+face*(5.0 if t else 5.4), y+b/2, q+.9, 0 if face > 0 else math.pi, TW, True) if (y, t) not in out else None
            if n: add(TW, 'dog straps', 'leather', pipe([n, (n[0]-face*1.6, n[1]+2.6, q+1.6), (back+face*.9, y+b-1.4, q+3)], .16, 4))
        for u in (.8, a-.8): st.append(bb(x+face*u-.5, x+face*u+.5, ys[0]-.4, ys[-1]+b+.4, q-1, q))
    for y in [ys[0]-.4]+[y+b for y in ys[1::2]]:
        for u in (.8, a-.8): st.append(bb(x+face*u-.5, x+face*u+.5, y-.4, y+.6, z, z+2.6+2*(h+2)-1))
    add(TW, G, 'steel', *st)
z = lt(340); fwd = [-72.5+k*11.8 for k in range(5)]; aft = [-60+k*11.8 for k in range(5)]+[2+k*11.8 for k in range(5)]; out = {(aft[2], 0), (aft[6], 0), (fwd[4], 0), (fwd[2], 0), (aft[9], 0)}
kennels(420.4, -1, fwd, lt(412)); kennels(420.4, -1, [54.4], lt(412)); kennels(262.8, 1, aft[:5], lt(268)); kennels(262.8, 1, aft[5:], lt(268))

for (x, y, yaw), (hx, hy) in zip(((288, -30, .4), (286, 16, -.5), (396, -22, 2.8), (394, -46, 3.5), (287, 54, .2)), ((276, -34), (276, 14), (407.4, -22), (407.4, -46), (276, 54))):
    zz = lt(x)+(1.2 if 299 < x < 379 and abs(y) < 41 else 0); n = dog(x, y, zz, yaw, TW); add(TW, 'dog straps', 'leather', pipe([n, ((n[0]+hx)/2, (n[1]+hy)/2, zz+1.4), (hx, hy, zz+4)], .18, 4))
for x, y in ((300, -58), (302, 47), (384, -56)): add(TW, 'water bowls', 'metal', lathe([(0, .2), (1.6, .2), (2.1, 1.4), (1.9, 1.4), (1.5, .5), (0, .5)], (x, y, lt(x)), n=16))
for k in range(7): add(TW, 'straw', 'canvas', soft(330+(k % 4)*12, 341+(k % 4)*12, 56, 63.5+rnd.uniform(-.3, .3), z+(k//4)*6, z+(k//4)*6+6.2))
for k in range(4): sledge(318, -49.5-k*7.4, z, 41.6, 6.9)
cluster(292, 0, TW, 138, 1); cluster(388, 14, TW, 138, 1); cluster(392, -40, TW, 138, -1); cluster(292, 40, TW, 138, 1); cluster(292, -40, TW, 138, -1)
z = tank_top(345); wd = lambda *b: bb(*b)
for x in (336, 360, 386): add(LO, 'dunnage', 'wood', bb(x, x+2, 15.5, 36, z-1, z+1), bb(x, x+2, -36, -15.5, z-1, z+1))
add(LO, 'shelter timbers', 'deck', *[bb(330+rnd.uniform(-1, 1), 392, 16.5+i*3.7, 20+i*3.7, z+1+j*3.6, z+4.5+j*3.6) for i in range(5) for j in range(4)]); add(LO, 'lashings', 'rope', rope_over(340, 382, 16.4, 35, z, z+15.6))
p = [(i, j) for j in range(4) for i in range(4-j)]; add(LO, 'telephone poles', 'wood', *[rod((312+rnd.uniform(-1, 1), -18.4-i*3.5-j*1.75, z+2.4+j*3.05), (394, -18.4-i*3.5-j*1.75, z+2.4+j*3.05), 1.7, 10) for i, j in p]); add(LO, 'dunnage', 'wood', *[bb(x, x+1.6, y, y+1.6, z, z+9) for x in (322, 380) for y in (-16.4, -34.8)])
for k in range(3):
    x = 334+k*19; a = min(half(x, z+3), half(x+15, z+3))-4; y = max(37.4, a-27)
    if a-y > 13: add(LO, 'hut panels', 'wood', *[bb(x+rnd.uniform(-.25, .25), x+14+rnd.uniform(-.2, .2), y, y+a-y, z+1+j*.86, z+1.72+j*.86) for j in range(34)]); add(LO, 'hut panels', 'canvas', *[bb(x+.2, x+13.8, y+.2, a-.2, z+1.7+j*.86, z+1.88+j*.86) for j in range(33)])
add(LO, 'bamboo poles', 'buff', *[rod((340+rnd.uniform(-1, 1), -40-rnd.random()*6, z+1+rnd.random()*4.4), (368+rnd.uniform(-1, 1), -40-rnd.random()*6, z+1+rnd.random()*4.4), .32, 5) for _ in range(70)]); add(LO, 'lashings', 'rope', *[ring((x, -43, z+3.2), 4.2, .3, 12, axis='x') for x in (346, 362)])
for k in range(2): bigcase(374, 393, -60+k*13, -49+k*13, z-1.2, z+11, LO, 'bunks and benches for the base', 'tl')
cluster(330, 26, LO, tween_z(330)-1, 1); cluster(390, 20, LO, tween_z(390)-1, 1); cluster(330, -26, LO, tween_z(330)-1, -1); cluster(390, -26, LO, tween_z(390)-1, -1)
add(TW, 'steam line to the steering engine', 'lagging', pipe([(705, 66, 131), (290, 66, 131), (240, 44, 131), (204, 10, 134.8)], 1.1, 8)); add(TW, 'steam line to the steering engine', 'metal', *[rod((x, 66, 131), (x, 66, 138), .2, 5) for x in range(280, 700, 28)])

# ================================================================ refrigerated space: eight pallets of pemmican
for k in range(4):
    for y in (14, -28): pallet(605.5+k*14.4, y, lt(620), TW, 'case', 14, 'tr')

# ================================================================ lashed down on the after deck, for ice work
W = 139.05; G = 'spare rudder'
pl = B.Polygon([(300, 52), (358, 52), (364, 56), (364, 72), (352, 74), (308, 74), (300, 66)]); add(MD, G, 'redlead', B.prism(pl, W+2, W+4.2)); add(MD, G, 'metal', rod((288, 53, W+3.1), (372, 53, W+3.1), 1.7, 14), *[bb(x, x+3, 53, 73, W+1.7, W+4.5) for x in (308, 330, 350)]); add(MD, G, 'wood', *[bb(x, x+3, 50.5, 75, W, W+2) for x in (302, 328, 356)])
G = 'spare propeller'; c = (419.5, -60, W+3.4); add(MD, G, 'brass', lathe([(1.2, -2.4), (2.8, -2.4), (2.3, 2.4), (1.2, 2.4)], c, n=18))
for a in np.arange(4)*math.pi/2+.5:
    o = [(2, -.9), (5, -2.4), (9, -3), (12.4, -2.2), (14, 0), (12.8, 2.2), (9, 2.6), (5, 1.8), (2, .9)]; m = B.prism(B.Polygon(o), -.4, .4); v = m.vertices; t = .55-.028*v[:, 0]; y, zz = v[:, 1].copy(), v[:, 2].copy(); v[:, 1] = y*np.cos(t)-zz*np.sin(t); v[:, 2] = y*np.sin(t)+zz*np.cos(t); m.apply_transform(trimesh.transformations.rotation_matrix(a, (0, 0, 1))); m.apply_translation(c); add(MD, G, 'brass', m)
add(MD, G, 'wood', bb(411, 413.6, -72, -48, W, W+1.6), bb(425.4, 428, -72, -48, W, W+1.6)); lash([(404, -60, W), (415, -60, W+5.6), (424, -60, W+5.6), (435, -60, W)], MD, 'deck lashings', .3, 'metal')
G = 'unloading raft'; x0, x1, y0, y1 = 306, 354, -75, -51                 # planked over oil drums
add(MD, G, 'metal', *[lathe([(0, 0), (3.2, 0), (3.2, 10), (0, 10)], (x0+4+k*7.9, y, W+3.6), 'y', 14) for k in range(6) for y in (y0+1.6, y0+12.6)]); add(MD, G, 'wood', *[bb(x0, x1, y, y+2.4, W+6.9, W+8.6) for y in (y0+.4, y0+10.8, y1-2.8)], *[bb(x0+k*4, x0+k*4+3.7, y0, y1, W+8.6, W+9.4) for k in range(12)])
for x in (x0+8, x1-8): lash([(x, y1+4, W), (x, y1+.4, W+9.8), (x, y0-.2, W+9.8), (x, y0-.6, W+4)], MD, 'deck lashings', .3)
for x in (312, 346): lash([(x, 47, W), (x, 50, W+4.8), (x, 73.6, W+4.9), (x, 75.4, W)], MD, 'deck lashings', .3)

# ---------------------------------------------------------------- places to look from
E = 18.5
camera('Deck', 'Spare rudder, propeller and raft', (247, 4, 158.6+E+1), (318, 0, 136), 82)
camera('Holds', 'Hold 1: tractors and drill', (1274, 10, 103+E), (1330, 30, 112), 76)
camera('Holds', 'Hold 1, lower: oxygen tanks', (1290, -14, 6+E), (1344, 16, 12), 70)
camera('Holds', 'Hold 2: the Shackleton', (1109, 40, 103+E), (1180, -6, 114), 78)
camera('Holds', 'Hold 2, lower: gasoline and the Fairchild', (1240, 52, 58), (1164, -4, 34), 72)
camera('Holds', 'Hold 3: camp and sledging stores', (1066, 14, 103+E), (990, 6, 108), 78)
camera('Holds', 'Hold 3, lower: unloading ramp', (940, -30, 6+E), (1010, 4, 16), 74)
camera('Holds', 'Hold 4: the Enderby and the explosives room', (462, 20, 104.8+E+4), (438, 58, 115), 84)
camera('Holds', 'Hold 4, lower: the Weddell', (561, 34, 92), (476, -2, 48), 72)
camera('Holds', 'Hold 5: the dogs', (322, 12, 106+E), (266, -20, 115), 66)
camera('Holds', 'Hold 5, lower: timber for the base', (306, -1, 66), (366, 3, 12), 82)
