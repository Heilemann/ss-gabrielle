"""Everything that is rope, wire or bunting. The lines themselves are only recorded in nav['wires'], in blueprint points,
and wires.js strings and moves them; the blocks, chainplates and other iron they hang from are modelled here.
  kind  standing  set up bar-tight between two pins: hums, and gives a little in a gale
        running   slack between two ends: swings
        hanging   pinned at the top, free below, with an optional weight
        ensign    a flag; pts is the hoist, top then bottom, and fly its length in metres
  join  ends sharing a name are tied together: {'a': name} for the first point, {'b': name} for the last
From the drawing: the aerial with its lead-in, and the topping lifts. The rest is the usual outfit for a freighter of this rig."""
import numpy as np
import build as B
from build import add, rod, bx, nav, M, waterline, HB, BY, BOOMS, DAVITS, AERIAL, LEAD_IN
from trimesh.creation import icosphere

def line(name, kind, pts, r, slack=0., layer='rigging', **k):
    nav['wires'].append(dict(name=name, kind=kind, layer=layer, pts=[[float(q) for q in p] for p in pts], r=float(r), slack=slack, **k))
def toward(a, b, d):
    a, b = np.array(a, float), np.array(b, float); return a+(b-a)*d/np.linalg.norm(b-a)
def turnbuckle(foot, up, name='Rigging screws', layer='rigging'):
    """Rigging screw at the foot of a tight wire; returns where the wire starts."""
    a, b, c = toward(foot, up, 1.2), toward(foot, up, 5), toward(foot, up, 6.2)
    add(layer, name, 'metal', rod(foot, c, .22, 6), rod(a, b, .5, 8)); return c
def block(p, r=1.0, name='Blocks', layer='rigging'):
    x, y, z = p; add(layer, name, 'metal', rod((x, y-.45, z-r), (x, y+.45, z-r), r, 12), rod((x, y, z-r), (x, y, z+.4), .2, 6))

# ---------------------------------------------------------------- shrouds and stays
MASTS = {'mainmast': (421.55, 3.85, 247), 'after kingpost': (583.85, 2.45, 228), 'forward kingpost': (1088.15, 2.45, 228), 'foremast': (1261.85, 3.85, 269)}
SPREAD = {'mainmast': (-13, 0, 13), 'after kingpost': (-13, -2), 'forward kingpost': (-8, 8), 'foremast': (-13, 0, 13)}
for n, (x, r, z) in MASTS.items():
    add('rigging', 'Mast bands', 'metal', rod((x, 0, z-1.1), (x, 0, z+1.1), r+.35, 24))
    for s in (1, -1):
        for d in SPREAD[n]:
            y = waterline(x+d, 139)-1.5; foot = (x+d, s*y, 149.5); top = (x+np.sign(d)*r*.5, s*r*.9, z)
            add('rigging', 'Chainplates', 'metal', bx(x+d-.7, x+d+.7, s*(y-.5), s*(y+.5), 146, 150.4))
            line(f'Shroud, {n}', 'standing', [turnbuckle(foot, top), top], .13)
def stay(name, a, b, r=.15, screw=True): line(name, 'standing', [turnbuckle(b, a) if screw else b, a], r)
stay('Forestay', (1265.5, 0, 270), (1586, 0, B.fc_deck(1586)+.4))
add('rigging', 'Chainplates', 'metal', bx(1584.6, 1587.4, -.8, .8, B.fc_deck(1586)-.2, B.fc_deck(1586)+1))
stay('Stay between foremast and kingpost', (1258.2, 0, 269), (1090.4, 0, 230), screw=False)
stay('Stay between mainmast and kingpost', (425.2, 0, 247), (581.6, 0, 230), screw=False)
for s in (1, -1):
    stay('Mainmast backstay', (418, s*2, 247), (249, s*24, 158.9)); add('rigging', 'Chainplates', 'metal', bx(247.8, 250.2, s*24-.7, s*24+.7, 158.4, 159.6))
    for x, y in ((768, 44.5), (872, 60)):                               # funnel guys, clear of the boats and cowls
        stay('Funnel guy', (826.3+np.sign(x-826)*6, s*8, 256), (x, s*y, 162.4), .14); add('rigging', 'Chainplates', 'metal', bx(x-.9, x+.9, s*y-.7, s*y+.7, 161.8, 163))
add('rigging', 'Mast bands', 'metal', rod((826.3, 0, 254.8), (826.3, 0, 257.2), 10.35, 32))

# ---------------------------------------------------------------- cargo gear
REST = 10                                                             # how far in from its head a boom lies in its cradle
for i, (heel, head, lift, top) in enumerate(BOOMS):
    s = np.sign(head[1]); h = np.array(head); d = (h-heel)/np.linalg.norm(h-heel); tip = h-d*1.2
    line('Topping lift', 'standing', [lift, top], .16)
    add('rigging', 'Mast bands', 'metal', rod(tip-d*.9, tip+d*.9, 1.45, 14)); block(tip-(0, 0, 1.2)); block(np.array(heel)+d*4-(0, 0, 1.2))
    line('Cargo runner', 'running', [tip-(0, 0, 3), np.array(heel)+d*4-(0, 0, 3)], .11, .0035)
    # the guy is stowed: boom head to a cleat on the end of the gallows it lies in, clear of the covers and the side decks
    g = h-d*REST; cl = np.array((g[0], s*43.2, g[2]-1.15-6.2+.5)); add('rigging', 'Cleats', 'metal', bx(cl[0]-.3, cl[0]+.3, s*42.9, s*43.5, cl[2]-.6, cl[2]), bx(cl[0]-.25, cl[0]+.25, s*42, s*44.4, cl[2]-.1, cl[2]+.3))
    line('Boom guy', 'running', [tip+(0, s*1.2, 0), cl], .1, .03)
    if s > 0: line('Cargo hook', 'hanging', [tip-(0, 0, 3), tip-(0, 0, 9.2)], .11, 0., weight='hook', floor=145.3*M)

# At sea each pair lies lashed in a portable gallows across its hatch: posts outside the coaming, a beam over the covers, and a
# wood-lined crutch under each boom, open below so the runner passes through.
for heel, head, _, _ in BOOMS[::2]:                                    # the port one of each pair; the other mirrors it
    h, q = np.array(head), np.array(heel); d = (h-q)/np.linalg.norm(h-q); x, y, z = h-d*REST; r = 1.15; b = z-r-6.2; n = 'Cradles for cargo booms'
    add('rigging', n, 'mast', bx(x-1, x+1, -45.6, 45.6, b-2.4, b-2), bx(x-1, x+1, -45.6, 45.6, b-.4, b), bx(x-.2, x+.2, -45.6, 45.6, b-2.1, b-.3))
    for s in (1, -1):
        foot = 139 - .2
        add('rigging', n, 'mast', bx(x-1, x+1, s*43.6, s*45.6, foot, b-2.3), bx(x-2, x+2, s*42.8, s*46.4, foot, foot+.7), rod((x, s*44, b-6.2), (x, s*39.6, b-2.2), .45, 8),
            *[bx(x-.9, x+.9, s*y+k*2.1-.3, s*y+k*2.1+.3, b-.1, z+.5) for k in (1, -1)])
        add('rigging', n, 'wood', bx(x-.9, x+.9, s*y-1.8, s*y+1.8, z-r-.9, z-r-.02), *[bx(x-.9, x+.9, s*y+k*1.5-.3, s*y+k*1.5+.3, z-r-.1, z+.4) for k in (1, -1)])
        add('rigging', n, 'metal', bx(x-.45, x+.45, s*y-2.4, s*y+2.4, z+r, z+r+.22), *[bx(x-.45, x+.45, s*y+k*2.4-.12, s*y+k*2.4+.12, z-.8, z+r+.2) for k in (1, -1)])

# ---------------------------------------------------------------- lifeboats
for x, s, y, z, zb in DAVITS:
    add('boats', 'Davit blocks', 'metal', *[rod((x-1.1, s*BY, q), (x+1.1, s*BY, q), .85, 12) for q in (z-1.3, zb+2.2)], rod((x, s*BY, zb-1), (x, s*BY, zb+1.5), .3, 6))
    for d in (-.65, .65): line('Boat falls', 'running', [(x+d, s*BY, z-1.8), (x+d, s*BY, zb+2.8)], .09, .004, 'boats')
    add('boats', 'Cleats', 'metal', bx(x-1.3, x+1.3, s*74.6, s*75.2, 152.2, 153))
    line('Boat fall, hauling part', 'running', [(x+.9, s*BY, z-1), (x+.9, s*74.4, z-13), (x+.2, s*74.6, 153)], .09, .012, 'boats')
for (x0, s, y, z, zb), (x1, *_) in zip(DAVITS[::2], DAVITS[1::2]):
    n = f'span{x0:.0f}{s}'; a, b = (x0, s*BY, z+.6), (x1, s*BY, z+.6)
    line('Davit span', 'running', [a, b], .09, .004, 'boats', ties=[[1/3, n+'a'], [2/3, n+'b']])
    for t, q in ((1/3, 'a'), (2/3, 'b')):
        p = np.array(a)+(np.array(b)-a)*t; line('Boat lifeline', 'hanging', [p, p-(0, 0, z-zb-1.5)], .12, 0., 'boats', join={'a': n+q}, weight='knot')

# ---------------------------------------------------------------- aerial, signal halyards, ensign
line('Aerial', 'running', AERIAL[0], .07, .001); line('Aerial', 'running', AERIAL[1], .07, .001)
jx = LEAD_IN[0]                                                          # the lower wires and the lead-in meet at a loose joint below the masthead
line('Aerial', 'running', AERIAL[2], .07, .001, join={'b': 'lead'}); line('Aerial', 'running', AERIAL[3], .07, .001, join={'b': 'lead'})
line('Aerial insulator', 'running', [AERIAL[0][-1], jx], .1, 0., join={'b': 'lead'}); line('Aerial lead-in to the radio room', 'running', LEAD_IN, .07, .004, join={'a': 'lead'})
add('rigging', 'Signal yard', 'mast', rod((836.2, -24, 295), (836.2, 24, 295), .4, 8))
for s in (1, -1):
    top, foot = (836.2, s*23, 294), (884, s*31, 198.6); block((top[0], top[1], top[2]+.6), .6); add('bridge deck', 'Cleats', 'metal', bx(883, 885, s*31-.4, s*31+.4, 198, 198.8))
    line('Signal halyard', 'running', [top, foot], .06, .012, **({'flags': ['S', 'H', 'P', 'W'], 'flagsAt': .06} if s > 0 else {}))
a, b = np.array((106.2, 0, 146.)), np.array((99.4, 0, 184.3)); u = (b-a)/np.linalg.norm(b-a); aft = np.array((-.62, 0, -.1))
add('fittings', 'Ensign staff truck', 'brass', icosphere(2, .95).apply_translation(b+u*.5)); add('fittings', 'Cleats', 'metal', bx(104.6, 105.6, -.9, .9, 152, 152.8))
line('Ensign halyard', 'running', [b-u*.8+aft, a+u*6.5+aft], .05, .006, 'fittings')
top = B.KEEL-2052.4                                                      # the expedition's own flag, at the foremast truck
line('Expedition flag', 'ensign', [(1262.9, 0, top-1.2), (1262.9, 0, top-1.2-1.35/M)], .05, 0., 'rigging', fly=2.6)
line('Ensign', 'ensign', [b-u*1.6+aft, b-u*(1.6+1.15/M)+aft], .05, 0., 'fittings', fly=2.18)
