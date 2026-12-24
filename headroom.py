"""Headroom. The drawing gives the deckhouse 6.6 to 6.9 feet from deck to deck and the forecastle and aftcastle under 6. Here each
tier of the house is 8 feet, as in a Liberty, and the castles gain nearly 2. Everything is modelled at the drawn heights and moved at the end:
what stands on a deck goes up with it, what hangs from a deckhead goes up with that, and walls stretch between the two."""
import re, numpy as np
import build as B
HOUSE = [(139.0, 160.4, 0.0), (162.0, 183.6, 4.7), (185.2, 207.6, 9.2), (209.2, 240.0, 12.9)]       # floor, where the next tier starts, rise
CASTLE = [(139.0, 155.3, 0.0), (157.1, 190.0, 6.0)]
def tiers(x, y=0): return HOUSE if 590 < x < 924.5 else CASTLE if 143 < x < 268 or 1474 < x < 1600.5 else None
def at(t, z):
    """How far a point at this height rises, floor by floor."""
    if z > t[-1][1]: return 0.0
    for f, top, up in t:
        if z < top: return up
    return t[-1][2]
def slope(t, z): return np.interp(z, [f for f, _, _ in t], [u for _, _, u in t]) if np.max(z) <= t[-1][1] else 0*z      # for stairs, which climb evenly
def floor_of(t, z):
    k = [i for i, (f, top, _) in enumerate(t) if z < top] or [len(t)-1]; return k[0]
def point(x, y, z, hang=15):
    t = tiers(x)
    if not t or z > t[-1][1]: return z
    k = floor_of(t, z)
    return z+(t[k+1][2] if k+1 < len(t) and z > t[k][0]+hang else t[k][2])
DECK = {'boat deck': 1, 'bridge deck': 2, 'flying bridge': 3, 'castles': 1}                          # deckheads, beams and lamps belong to the deck above
def move(m, name, layer):
    b = m.bounds
    if b[1][2] < 149 or not (tiers(b[0][0]) or tiers(b[1][0]) or tiers((b[0][0]+b[1][0])/2)): return
    v = m.vertices.view(np.ndarray).copy(); _, inv = np.unique(np.round(v, 4), axis=0, return_inverse=True); inv = inv.ravel()
    lab = np.arange(inv.max()+1); f = inv[m.faces]
    while True:                                                           # loose pieces, by spreading the lowest label over each face
        lo = lab[f].min(1); new = lab.copy(); [np.minimum.at(new, f[:, i], lo) for i in range(3)]; new = new[new]
        if (new == lab).all(): break
        lab = new
    lab = lab[inv]; order = np.argsort(lab, kind='stable'); cuts = np.flatnonzero(np.diff(lab[order]))+1
    for idx in np.split(order, cuts):
        q = v[idx]; x = (q[:, 0].min()+q[:, 0].max())/2; t = tiers(x); z = q[:, 2]; lo, hi = z.min(), z.max()
        if not t or hi < 149 or lo > t[-1][1]: continue
        if name == 'Cage lamps': v[idx, 2] = z+point(x, 0, (b[0][2]+b[1][2])/2, 13)-(b[0][2]+b[1][2])/2; continue      # with the light they give
        if re.search(r'stairs|ladder|companion', name): v[idx, 2] = z+slope(t, z); continue
        k = floor_of(t, lo+.05); fl, up = t[k][0], t[k][2]
        if k+1 == len(t): v[idx, 2] = z+up; continue
        ce, cu = t[k+1][0], t[k+1][2]; tall = hi-lo > .75*(ce-fl); sheet = re.search(r'wall|panel|lining|paint|tile|curtain|dado', name, re.I)
        if tall or 'Door ' in name or sheet and hi > ce-4 and lo < fl+16: v[idx, 2] = z+np.array([at(t, h) for h in z])
        else: v[idx, 2] = z+(cu if lo > fl+9 and (hi > ce-1.7 or DECK.get(layer, 0) > k) else up)
    m.vertices = v
def apply():
    for (layer, name, mat), ms in B.parts.items():
        if layer in ('machinery', 'holds', 'tween deck', 'stack', 'rigging') or layer == 'hull' and name != 'bulwark' and 'castle' not in name: continue
        for m in ms:
            if (layer, name) == ('hull', 'bulwark'):
                v = m.vertices.view(np.ndarray).copy(); e = (v[:, 0] < 262) | (v[:, 0] > 1474); v[:, 2] += e*6*np.clip((v[:, 2]-151)/6.1, 0, 1); m.vertices = v
            else: move(m, name, layer)
    B.open_up({'main deck': 0, 'hull': 0, 'boat deck': HOUSE[1][2], 'bridge deck': HOUSE[2][2]})
    n = B.nav
    for q in n['stairs']:
        c = sum(q['w'])/2
        for e in ('a', 'b'):
            x = q[e][0] if q['axis'] == 'x' else c; t = tiers(x)
            if t: q[e][1] = float(q[e][1]+slope(t, np.array(q[e][1])))
    for q in n['ladders']:
        t = tiers(q['x'])
        if not t: continue
        for e in ('z0', 'z1'): q[e] = float(q[e]+slope(t, np.array(q[e])))
        q['off'][2] = float(q['off'][2]+slope(t, np.array(q['off'][2])))
    for q in n['lamps']: q['z'] = float(point(q['x'], q['y'], q['z'], 13))
    for q in n['cameras']:
        for e in ('eye', 'target'): q[e] = [*q[e][:2], float(point(*q[e], hang=99))]
    for q in n['wires']: q['pts'] = [[a[0], a[1], float(point(*a, hang=99))] for a in q['pts']]
