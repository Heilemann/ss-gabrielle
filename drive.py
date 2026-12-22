"""The moving parts from the engine to the screw: pistons, crossheads, connecting rods, valve eccentrics, crankshaft,
tunnel shafting and propeller. Each is modelled in its resting place with the cranks as if every throw stood straight up;
drive.js turns them. The shaft line is the drawing's; crank throw, rod lengths and valve gear are typical proportions.
Cylinder bores and stroke are those of the Ocean class (24.5, 37 and 70 in by 48 in) and the revolutions are the Liberty's 76:
both descend from the Sunderland tramp steamer, the kind of ship this is."""
import math, numpy as np, trimesh
import build as B
from build import add, rod, bx, prism, camera, nav, M, X0
from below import bb, lathe, ring
from materials import MAT
CZ = 19.0                                                             # crankshaft height, where the drawn shaft meets the engine
IN = 3.464/12; R, L = 24*IN, 24.0                                     # crank throw (48 in stroke), connecting rod
CYL = [(793.9, 12.25*IN, 0), (766.2, 18.5*IN, 120), (738.5, 35*IN, 240)]       # HP, IP, LP from forward: place, bore radius, crank angle
E_, VY, LV = 1.7, 15.6, 31.0                                          # eccentric throw, valve spindle's distance off centre, height of the link above the shaft
Q = 7.8                                                               # eccentrics either side of each crank

# Open the crankpits in the bedplate and the drawn casing, and hollow the cylinder block round the pistons.
pits = [bx(x-8.7, x+8.7, -21, 21, 14.0, 30) for x, _, _ in CYL]+[bx(x-8.7, x+8.7, -11, 11, 9.6, 15) for x, _, _ in CYL]
bores = [rod((x, 0, 62.6), (x, 0, 80.0), r+.7, 32) for x, r, _ in CYL]; glands = [rod((x, 0, 61), (x, 0, 63), 1.9, 16) for x, _, _ in CYL]
k = ('machinery', 'engine', 'engine')
def carve(m):
    if not m.is_volume: return m
    return trimesh.boolean.difference([m, trimesh.boolean.union(pits+bores+glands, engine='manifold')], engine='manifold')
B.parts[k] = [carve(m) for m in B.parts[k]]
for x, r, _ in CYL: add('machinery', 'cylinder liners', 'metal', lathe([(r+.05, 0), (r+.05, 17.2)], (x, 0, 62.7), n=32))

# ---- crankshaft: journals, webs, pins, eccentric sheaves, turning wheel, coupling
def at_angle(m, deg): m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(deg), (1, 0, 0), (0, 0, CZ))); return m   # deg clockwise from astern: +y is port, so a positive turn carries the top to starboard
ends = [722.1]+[q for x, _, _ in CYL[::-1] for q in (x-4.0, x+4.0)]+[808]
for a, b in zip(ends[::2], ends[1::2]): add('machinery', 'crankshaft', 'metal', rod((a, 0, CZ), (b, 0, CZ), 2.1, 18))
for x, _, ph in CYL:
    w = [prism(B.sbox(x+q-1.2, -3.4, x+q+1.2, 3.4), CZ-6.4, CZ+R+2.8) for q in (-5.2, 5.2)]
    add('machinery', 'crankshaft', 'metal', *[at_angle(m, ph) for m in w], at_angle(rod((x-5, 0, CZ+R), (x+5, 0, CZ+R), 2.0, 16), ph))
    for q, psi in ((-Q, 115), (Q, -115)):
        a = math.radians(ph+psi); add('machinery', 'crankshaft', 'brass', rod((x+q-.75, -E_*math.sin(a), CZ+E_*math.cos(a)), (x+q+.75, -E_*math.sin(a), CZ+E_*math.cos(a)), 3.3, 20))
add('machinery', 'crankshaft', 'redlead', lathe([(2, -1), (8.6, -1), (8.6, 1), (2, 1)], (812, 0, CZ), 'x', 36), *[bb(810.9, 813.1, -.45, .45, CZ+8.4, CZ+9.4).apply_transform(trimesh.transformations.rotation_matrix(a, (1, 0, 0), (0, 0, CZ))) for a in np.arange(36)*math.pi/18])
add('machinery', 'crankshaft', 'metal', rod((806, 0, CZ), (814, 0, CZ), 2.1, 16))

# ---- one set of running gear for each cylinder, at top dead centre
for n, (x, r, ph) in enumerate(CYL):
    p, c = CZ+R, CZ+R+L; g = f'{n+1}'
    add('machinery', 'connecting rod '+g, 'steel', lathe([(1.15, 2.6), (.95, 14), (1.05, 21)], (x, 0, p), n=12), bb(x-2.6, x+2.6, -3.1, 3.1, p-2.7, p+2.7), *[rod((x, s*2.6, p-3.6), (x, s*2.6, p+3.6), .5, 8) for s in (1, -1)], *[bb(x+s*1.5-.7, x+s*1.5+.7, -1.7, 1.7, c-2.2, c+1.8) for s in (1, -1)], bb(x-2.2, x+2.2, -1.5, 1.5, c-3.6, c-2))
    add('machinery', 'connecting rod '+g, 'brass', bb(x-2.7, x+2.7, -2.1, 2.1, p-.9, p+.9))
    add('machinery', 'crosshead and piston '+g, 'metal', bb(x-1, x+1, -3, 3, c-1.6, c+2.6), rod((x-3, 0, c), (x+3, 0, c), 1.0, 12), *[bb(x-2.4, x+2.4, s*7.8, s*9.4, c-2.8, c+2.8) for s in (1, -1)], bb(x-.9, x+.9, -8, 8, c-.9, c+.9))
    add('machinery', 'crosshead and piston '+g, 'steel', rod((x, 0, c+2), (x, 0, c+27.2), 1.1, 14), lathe([(0, 26.8), (r, 26.8), (r, 29.7), (0, 29.7)], (x, 0, c), n=32))
    for q, s in ((-Q, 'ahead'), (Q, 'astern')):
        d = np.array((0, VY, LV)); d /= np.linalg.norm(d); o = np.array((x+q, 0, CZ))
        add('machinery', f'eccentric rod {g} {s}', 'steel', rod(o+d*3.9, (x+q, VY, CZ+LV), .6, 8), ring((x+q, 0, CZ), 3.65, .45, 20, axis='x'), rod((x+q-.9, VY, CZ+LV), (x+q+.9, VY, CZ+LV), 1.0, 10))
    add('machinery', 'valve link '+g, 'metal', bb(x-Q-.6, x+Q+.6, VY-.55, VY+.55, CZ+LV-.8, CZ+LV+.8)); add('machinery', 'valve spindle '+g, 'steel', rod((x, VY, CZ+LV), (x, VY, CZ+LV+14.5), .75, 10), bb(x-1.4, x+1.4, VY-1.2, VY+1.2, CZ+LV-1.4, CZ+LV+1.4))
    add('machinery', 'valve chests', 'engine', bb(x-4.5, x+4.5, VY-2.6, 21, 61.5, 64))

# ---- tunnel shafting: the drawn line, in lengths joined by bolted flanges
A0, A1 = np.array((172.2, 0, 39.2)), np.array((722.1, 0, CZ)); u = (A1-A0)/np.linalg.norm(A1-A0); on = lambda x: A0+u*((x-172.2)/u[0])
add('machinery', 'propeller shaft', 'metal', rod(A0, A1, 1.85, 20)); side_, top = np.array((0, 1., 0)), np.cross((0, 1., 0), u)*-1
def flange(x, r=4.2, t=1.5):                                             # none aft of 313, where the tunnel roof comes too close to the shaft
    c = on(x); out = [rod(c-u*t, c-u*.12, r, 22), rod(c+u*.12, c+u*t, r, 22)]
    for a in np.arange(8)*math.pi/4: o = c+(side_*math.cos(a)+top*math.sin(a))*3.15; out.append(rod(o-u*(t+.7), o+u*(t+.7), .42, 6))
    return out
for x in (313, 405, 497, 589, 681, 719): add('machinery', 'propeller shaft', 'steel', *flange(x))
for x in (313, 405, 497, 589, 681): c = on(x); add('machinery', 'propeller shaft', 'paint_white', bb(-9, 9, -.4, .4, 1.86, 1.98).apply_transform(trimesh.transformations.rotation_matrix(math.atan2(-u[2], u[0]), (0, 1, 0))).apply_translation(c+u*13))   # a painted stripe, to see her turning by
add('machinery', 'thrust block', 'engine', bb(700, 712, -3.6, 3.6, 8, 17)); add('machinery', 'propeller', 'brass', *B.PROPELLER)

p = lambda x, y, z: [round((x-X0)*M, 5), round(z*M, 5), round(-y*M, 5)]
nav['drive'] = dict(rpm=76, crank=p(722.1, 0, CZ), screw=p(*A0), shaft=[round(float(q), 6) for q in (u[0], u[2], 0)], throw=round(R*M, 5), rod=round(L*M, 5), ecc=round(E_*M, 5), ecch=round(LV*M, 5), eccz=round(-VY*M, 5), span=round(2*Q*M, 5),
                    cyl=[dict(x=p(x, 0, 0)[0], phase=ph) for x, _, ph in CYL], lead=115)
camera('Below', 'Engine to screw', (478, -820, 40), (478, 0, 36), 34, orbit=True, cut=48)
camera('Below', 'Cranks and rods', (752, -31, 24), (770, 2, 27), 70)
camera('Below', 'Shaft couplings turning', (600, 8.6, 33), (560, -2, 22), 62)
