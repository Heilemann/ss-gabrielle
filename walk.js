// Walking the ship. Everything is worked out in the ship's own frame (metres, keel y = 0), so the deck stays true underfoot
// while the ship group rolls; only the camera is carried out to the world, which is what tilts the horizon.
//
// The rules are few. A body is an upright capsule that is pushed out of whatever it touches, at chest and head height only.
// Its feet follow the floor beneath, and a move with no floor to land on is refused, so nobody falls down a hatch or overboard.
// Stairs and ladders are not collided with at all: walking at one takes you onto it, and it carries you to its other end.
import * as T from 'three';
import {MeshBVH} from 'three-mesh-bvh';

const R = .2, EYE = 1.62, TOP = 1.46, STEP = .32, HATCH = .62, DROP = .75;       // radius, eye, height that must be clear (the head stoops under low decks), step up, step up onto a hatch, step down
const LOW = STEP + .02 + R, HIGH = TOP - R;                                       // the capsule's two centres above the feet
const SKIP_MAT = /^(glass|wire|lampglass|ensign)$/, SKIP_NAME = /aerial|topping|ensign|wires?\b|\blamp/i, STAIR_NAME = /stair|ladder/i;
const hyp = Math.hypot, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), ease = t => t * t * (3 - 2 * t);
const pause = () => new Promise(r => setTimeout(r));

// ---------------------------------------------------------------- the solid ship
/** Sorts every solid triangle into slabs along the ship and builds a tree for each, a few milliseconds at a time. */
export async function buildWorld(meshes, ship, nav) {
  ship.updateWorldMatrix(true, true);
  const inv = ship.matrixWorld.clone().invert(), m4 = new T.Matrix4(), v = [new T.Vector3(), new T.Vector3(), new T.Vector3()];
  const LEN = 8, slabs = new Map(), names = []; let mark = performance.now();
  const flights = nav.stairs.map(flight), uprights = nav.ladders;
  for (const m of meshes) {
    const name = m.userData.n || m.userData.name || m.name, mat = (m.userData.m || m.material).name;
    if (SKIP_MAT.test(mat) || SKIP_NAME.test(name)) continue;
    const id = names.push(name) - 1, isStair = STAIR_NAME.test(name), pos = m.geometry.attributes.position, ix = m.geometry.index, n = ix ? ix.count : pos.count;
    m4.multiplyMatrices(inv, m.matrixWorld);
    for (let i = 0; i < n; i += 3) {
      for (let k = 0; k < 3; k++) v[k].fromBufferAttribute(pos, ix ? ix.getX(i + k) : i + k).applyMatrix4(m4);
      const [a, b, c] = v, x = (a.x + b.x + c.x) / 3;
      if (isStair && onFlight(flights, uprights, x, (a.y + b.y + c.y) / 3, (a.z + b.z + c.z) / 3)) continue;
      const s = Math.floor(x / LEN); let g = slabs.get(s); if (!g) slabs.set(s, g = {p: [], id: []});
      g.p.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z); g.id.push(id);
      if (!(i % 3000) && performance.now() - mark > 10) { await pause(); mark = performance.now() }
    }
  }
  const out = [];
  for (const g of slabs.values()) {
    const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.BufferAttribute(new Float32Array(g.p), 3)); geo.computeBoundingBox();
    const bvh = new MeshBVH(geo, {maxLeafSize: 8}); out.push({bvh, index: geo.index, id: Uint16Array.from(g.id), box: geo.boundingBox}); await pause();
  }
  return {slabs: out, names, door: names.map(n => /\bdoors?\b/i.test(n))};
}
function flight(s) {
  const dx = s.b[0] - s.a[0], dz = s.b[2] - s.a[2], run = hyp(dx, dz);
  return {...s, run, ux: dx / run, uz: dz / run, len: hyp(run, s.b[1] - s.a[1])};
}
function onFlight(flights, uprights, x, y, z) {
  for (const f of flights) {
    const dx = x - f.a[0], dz = z - f.a[2], t = dx * f.ux + dz * f.uz, h = f.a[1] + t / f.run * (f.b[1] - f.a[1]);
    if (t > -.12 && t < f.run + .12 && Math.abs(dz * f.ux - dx * f.uz) < f.w / 2 + .1 && y > h - .4 && y < h + 1.1) return true;
  }
  return uprights.some(l => hyp(x - l.a[0], z - l.a[2]) < .35 && y > l.a[1] - .1 && y < l.b[1] + .3);
}

// ---------------------------------------------------------------- how a body moves
const cost = ([out, lat]) => Math.abs(out - .15) + Math.abs(lat) * 1.2;
export function makeRules(world, nav) {
  const seg = new T.Line3(), box = new T.Box3(), pt = new T.Vector3(), pc = new T.Vector3(), ray = new T.Ray(), o = {x: 0, z: 0}, hitName = (s, f) => world.names[s.id[Math.floor(s.index.getX(f * 3) / 3)]];
  const rules = {block: null};

  /** Pushes q sideways out of everything it touches. False if it is wedged. */
  function push(q, tries = 5) {
    for (let k = 0; k < tries; k++) {
      let deep = 0; o.x = o.z = 0;
      seg.start.set(q.x, q.y + LOW, q.z); seg.end.set(q.x, q.y + HIGH, q.z);
      box.min.set(q.x - R, q.y + LOW - R, q.z - R); box.max.set(q.x + R, q.y + TOP, q.z + R);
      for (const s of world.slabs) {
        if (!s.box.intersectsBox(box)) continue;
        s.bvh.shapecast({intersectsBounds: b => b.intersectsBox(box), intersectsTriangle: (tri, f) => {
          const d = tri.closestPointToSegment(seg, pt, pc); if (d >= R - 1e-4) return;
          const r = world.door[s.id[Math.floor(s.index.getX(f * 3) / 3)]] ? .04 : R; if (d >= r) return;            // an open door gives way
          const dx = pc.x - pt.x, dz = pc.z - pt.z, dy = pc.y - pt.y, h = hyp(dx, dz), need = Math.sqrt(Math.max(0, r * r - dy * dy)) - h;
          if (need <= deep) return;
          deep = need; rules.block = {mesh: hitName(s, f), at: [pt.x, pt.y, pt.z]};
          if (h > 1e-3) { o.x = dx / h; o.z = dz / h } else { tri.getNormal(pt); const n = hyp(pt.x, pt.z); if (n > .2) { o.x = pt.x / n; o.z = pt.z / n } else o.x = o.z = 0 }
        }});
      }
      if (deep < .004) return true;
      if (!o.x && !o.z) return false;
      q.x += o.x * (deep + .001); q.z += o.z * (deep + .001);
    }
    return false;
  }
  function cast(x, y, z, dx, dy, dz, far) {
    ray.origin.set(x, y, z); ray.direction.set(dx, dy, dz); let best = null;
    for (const s of world.slabs) { if (!ray.intersectsBox(s.box)) continue; const h = s.bvh.raycastFirst(ray, T.DoubleSide, 0, far); if (h && h.distance < far) { far = h.distance; best = {y: y + dy * far, d: far, mesh: hitName(s, h.faceIndex)} } }
    return best;
  }
  const see = (x0, y0, z0, x1, y1, z1) => { const dx = x1 - x0, dy = y1 - y0, dz = z1 - z0, L = Math.hypot(dx, dy, dz); return L < .02 || !cast(x0, y0, z0, dx / L, dy / L, dz / L, L) };
  /** The floor under a point, looking a little to each side when the middle falls in a crack. */
  function floor(x, y, z, up = .66, down = DROP) {
    const h = cast(x, y + up, z, 0, -1, 0, up + down); if (h) return h;
    let best = null, n = 0; for (const [a, b] of [[.13, 0], [-.13, 0], [0, .13], [0, -.13]]) { const q = cast(x + a, y + up, z + b, 0, -1, 0, up + down); if (q) { n++; if (!best || q.y > best.y) best = q } }
    return n > 1 ? best : null;
  }
  function attempt(p, dx, dz) {
    const q = {x: p.x + dx, y: p.y, z: p.z + dz}; if (!push(q) || hyp(q.x - p.x, q.z - p.z) > hyp(dx, dz) + .05) return null;
    const g = floor(q.x, q.y, q.z); if (!g) { rules.block = {mesh: 'no floor', at: [q.x, q.y, q.z]}; return null }
    const rise = g.y - p.y; if (rise > (/hatch/i.test(g.mesh) ? HATCH : STEP)) { rules.block = {mesh: g.mesh, at: [q.x, g.y, q.z]}; return null }
    q.y = g.y; if (Math.abs(rise) > .04) { const x = q.x, z = q.z; if (!push(q) || hyp(q.x - x, q.z - z) > (rise < 0 ? R + .08 : .12)) return null; const f = floor(q.x, q.y, q.z); if (!f || Math.abs(f.y - q.y) > .2) return null; q.y = f.y }
    return q;
  }
  /** One short step (keep it under 8 cm). Slides along walls and edges. Returns the new place, or null if stuck. */
  rules.step = (p, dx, dz) => {
    const q = attempt(p, dx, dz); if (q && hyp(q.x - p.x, q.z - p.z) > hyp(dx, dz) * .15) return q;
    const first = rules.block, ax = Math.abs(dx) > Math.abs(dz), a = Math.abs(dx) > 1e-4 && attempt(p, dx, 0), b = Math.abs(dz) > 1e-4 && attempt(p, 0, dz); rules.block = first;
    return (ax ? a || b : b || a) || q || null;
  };
  rules.clear = p => { const q = {...p}; return push(q, 3) && hyp(q.x - p.x, q.z - p.z) < .1 ? q : null };
  /** A place to stand near (x, y, z), searching outward. y is roughly the floor. */
  rules.place = (x, y, z, reach = 1.2, up = .5, down = 2.2, blind = false) => {
    for (let r = 0; r <= reach; r += .12) for (let k = 0, n = r ? Math.ceil(r * 40) : 1; k < n; k++) {
      const a = k / n * 2 * Math.PI, qx = x + r * Math.cos(a), qz = z + r * Math.sin(a), g = floor(qx, y, qz, up, down); if (!g) continue;
      const q = rules.clear({x: qx, y: g.y, z: qz}); if (q && (blind || see(x, y + Math.min(1.2, up + .5), z, q.x, g.y + 1.4, q.z))) return q;
    }
    return null;
  };
  rules.floor = floor; rules.cast = cast; rules.see = see;

  // ---- where each flight and ladder lets you off
  const SPOTS = [.12, .25, .4, .55, .7, 0, -.2, -.35].flatMap(o => [0, .15, .3, .5, .7, .9].flatMap(l => l ? [[o, l], [o, -l]] : [[o, 0]])).sort((a, b) => cost(a) - cost(b));
  const stairs = nav.stairs.map(flight).map((f, i) => ({...f, kind: 'stair', i, ends: [null, null]}));
  for (const f of stairs) for (const e of [0, 1]) {
    const E = e ? f.b : f.a, s = e ? 1 : -1, ox = f.ux * s, oz = f.uz * s; let got = null;
    for (const [out, lat] of SPOTS) {
      const x = E[0] + ox * out - oz * lat, z = E[2] + oz * out + ox * lat, g = floor(x, E[1], z, .4, .4); if (!g || Math.abs(g.y - E[1]) > .34) continue;
      const q = rules.clear({x, y: g.y, z}); if (q && see(E[0], E[1] + 1.1, E[2], q.x, g.y + 1.1, q.z)) { got = q; break }
    }
    f.ends[e] = got;
  }
  for (const f of stairs) for (const e of [0, 1]) if (!f.ends[e]) {                 // a landing too small to stand on: carry on up the next flight
    const E = e ? f.b : f.a; for (const g of stairs) if (g !== f) for (const k of [0, 1]) { const G = k ? g.b : g.a; if (hyp(G[0] - E[0], G[2] - E[2]) < 1.4 && Math.abs(G[1] - E[1]) < .3) f.ends[e] = {link: g, end: k} }
  }
  for (const f of stairs) f.ok = !!(f.ends[0] && f.ends[1]);
  const ladders = nav.ladders.map((l, i) => {
    const [x, y0, z] = l.a, y1 = l.b[1], fx = l.face[0], fz = l.face[1], sx = x - fx * .3, sz = z - fz * .3, spots = [];
    for (const [a, b] of [[0, -.45], [0, -.65], [0, .4], [0, .6], [.5, -.25], [-.5, -.25], [.55, .2], [-.55, .2], [0, .85], [.75, 0], [-.75, 0]]) {
      const qx = x + fx * b - fz * a, qz = z + fz * b + fx * a; let y = y1 + 1.0;
      while (y > y0 - .5) {
        const g = cast(qx, y, qz, 0, -1, 0, y - y0 + .6); if (!g) break; y = g.y - .05; if (g.y > y1 + .35) continue;
        if (spots.some(s => Math.abs(s.y - g.y) < .5)) continue; const q = rules.clear({x: qx, y: g.y, z: qz}); if (!q || /ladder|hatch cover/i.test(g.mesh) && g.y > y1) continue;
        if (see(sx, g.y + .9, sz, q.x, g.y + .9, q.z) || see(sx, g.y + 1.6, sz, q.x, g.y + 1.6, q.z)) spots.push({...q, y: g.y});
      }
    }
    spots.sort((a, b) => a.y - b.y); return {kind: 'ladder', i, x, z, fx, fz, sx, sz, y0, y1, spots, ok: spots.length > 1};
  });
  rules.stairs = stairs; rules.ladders = ladders;
  /** The flight or ladder a body at p would take if it kept going along (dx, dz), a unit vector. */
  rules.entry = (p, dx, dz) => {
    for (const f of stairs) { if (!f.ok) continue; for (const e of [0, 1]) {
      const E = e ? f.b : f.a, s = e ? 1 : -1; if (Math.abs(p.y - E[1]) > .36) continue;
      const rx = p.x - E[0], rz = p.z - E[2], out = (rx * f.ux + rz * f.uz) * s, lat = Math.abs(rz * f.ux - rx * f.uz);
      if (out > -.4 && out < .42 && lat < f.w / 2 + .12 && -(dx * f.ux + dz * f.uz) * s > .5) return {on: f, from: e};
      const q = f.ends[e]; if (!q.link && hyp(p.x - q.x, p.z - q.z) < .3) { const tx = E[0] - p.x - f.ux * s * .3, tz = E[2] - p.z - f.uz * s * .3, L = hyp(tx, tz); if (L > .05 && (dx * tx + dz * tz) / L > .8) return {on: f, from: e} }
    } }
    for (const l of ladders) { if (!l.ok) continue; const tx = l.x - p.x, tz = l.z - p.z, L = hyp(tx, tz); if (L > .72 || L > .05 && (dx * tx + dz * tz) / L < .75) continue;
      const k = l.spots.findIndex(s => Math.abs(s.y - p.y) < .3 && hyp(s.x - p.x, s.z - p.z) < .75); if (k >= 0) return {on: l, from: k} }
    return null;
  };
  return rules;
}

// ---------------------------------------------------------------- the walker
const DECKS = [[16.7, 'Bridge deck'], [19.1, 'Flying bridge'], [14.3, 'Boat deck'], [11.9, 'Main deck'], [8.9, 'Tween deck'], [-1, 'Hold']].sort((a, b) => b[0] - a[0]);
export function createWalker({camera, dom, ship, meshes, nav, ui = {}}) {
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, keys = new Set(), pad = {x: 0, y: 0};
  const p = {x: 0, y: 0, z: 0}, safe = {x: 0, y: 0, z: 0}, eye = new T.Vector3(), quat = new T.Quaternion(), eul = new T.Euler(0, 0, 0, 'YXZ'), q0 = new T.Quaternion();
  let trod = -1, stoop = EYE, rules = null, making = null, yaw = -Math.PI / 2, pitch = 0, eyeY = 0, bob = 0, pace = 0, on = null, move = null, press = 0, place = '', tick = 0, looking = null, lockBad = false, saved = null, ready = false, latch = 0, side = 0, inside = 0;

  const torch = new T.SpotLight(0xffe2b0, 0, 16, .52, .6, 1.4); torch.name = 'torch'; ship.add(torch, torch.target);
  const W = {
    active: false, onexit: null, onstep: null, sheltered: false, eye,
    /** Builds the collision trees ahead of time. Call it when the page is idle and the first step aboard is instant. */
    prepare() { return making ||= buildWorld(meshes, ship, nav).then(w => { return pause().then(() => W.rules = rules = makeRules(w, nav)) }) },
    async enter(at, target) {
      const fresh = !W.active; W.active = true; ready = false;
      if (fresh) { saved = {near: camera.near, fov: camera.fov}; keys.clear(); document.activeElement?.blur?.(); listen(true); hud(true); lock() }
      say(rules ? '' : 'Going aboard'); await W.prepare(); if (!W.active) return;
      const a = at ? toArr(at) : [9.4, 12.23 + EYE, 5.1]; let q = rules.place(a[0], a[1] - EYE, a[2], 1, .45, .45) || rules.place(a[0], a[1] - EYE, a[2], 2, .45, .45, true); const g = !q && rules.cast(a[0], a[1], a[2], 0, -1, 0, 30);
      if (g) q = rules.place(a[0], g.y, a[2], 1.6, .5, .6);
      Object.assign(p, q || rules.place(9.4, 12.23, 5.1)); Object.assign(safe, p); on = move = null; press = latch = 0; eyeY = p.y; stoop = EYE;
      const t = target ? toArr(target) : at ? null : [60, 13.5, 3]; if (t) { const o = at ? a : [p.x, p.y + EYE, p.z], dx = t[0] - o[0], dy = t[1] - o[1], dz = t[2] - o[2]; yaw = Math.atan2(-dx, -dz); pitch = clamp(Math.atan2(dy, hyp(dx, dz)), -.5, .5) }
      camera.fov = 68; camera.near = .05; camera.updateProjectionMatrix(); ready = true; tick = 0; say(''); hint(); W.update(0);
    },
    exit() {
      if (!W.active) return; W.active = ready = false; listen(false); hud(false); torch.intensity = 0; if (document.pointerLockElement === dom) document.exitPointerLock();
      Object.assign(camera, saved); camera.updateProjectionMatrix(); W.onexit?.();
    },
    where: () => place,
    get torch() { return W.lit }, set torch(v) { W.lit = !!v; el?.torch.setAttribute('aria-pressed', W.lit) }, lit: false,
    /** For tests and the record: where the body is, and what it is on. */
    get state() { return {...p, yaw, pitch, on: on && on.kind || (move ? 'moving' : 'floor')} },
    update(dt) {
      if (!W.active || !ready) return; dt = Math.min(dt, .1);
      const k = c => keys.has(c) ? 1 : 0; let f = k('KeyW') + k('ArrowUp') - k('KeyS') - k('ArrowDown') - pad.y, s = k('KeyD') + k('ArrowRight') - k('KeyA') - k('ArrowLeft') + pad.x; const fast = k('ShiftLeft') || k('ShiftRight');
      yaw += (k('KeyQ') - k('KeyE')) * 1.9 * dt; const L = hyp(f, s); if (L > 1) { f /= L; s /= L } const go = Math.min(1, L);
      const sn = Math.sin(yaw), cs = Math.cos(yaw), dx = -sn * f + cs * s, dz = -cs * f - sn * s;                   // wish, in the ship's frame
      if (go < .1) latch = 0;
      if (move) carry(dt); else if (on?.kind === 'stair') climbStair(dt, dx, dz, fast); else if (on) climbLadder(dt, f, s, fast);
      else if (go > .1) {
        const v = (fast ? 4.4 : 2.2), n = Math.max(1, Math.ceil(v * dt / .06)); let gone = 0;
        for (let i = 0; i < n; i++) { const q = rules.step(p, dx * v * dt / n, dz * v * dt / n); if (!q) break; gone += hyp(q.x - p.x, q.z - p.z); Object.assign(p, q) }
        pace += (Math.min(1, gone / (v * dt + 1e-6)) - pace) * Math.min(1, dt * 9); bob += gone;
        const l = hyp(dx, dz), e = rules.entry(p, dx / l, dz / l); press = e ? press + dt : 0;
        if (e && press > (e.on.kind === 'stair' ? .04 : .15)) board(e);
      } else { pace *= 1 - Math.min(1, dt * 9); press = 0 }
      if (!on && !move) { if (!isFinite(p.x + p.y + p.z) || p.y < -.5 || Math.abs(p.z) > 9 || Math.abs(p.x) > 68) Object.assign(p, safe); else Object.assign(safe, p) }
      eyeY += (p.y - eyeY) * (Math.abs(p.y - eyeY) > 1.2 ? 1 : 1 - Math.exp(-dt * (on || move ? 40 : 13)));
      const tread = Math.floor((bob * 4.1 - 4.71) / 6.2832); if (tread !== trod) { trod = tread; W.onstep?.(on?.kind === 'stair' ? 'stairs' : rules.cast(p.x, p.y + .4, p.z, 0, -1, 0, .9)?.mesh, {climbing: on?.kind === 'ladder', fast}) }         // a foot comes down as the head dips
      let roof = EYE; if (!on) for (const a of [0, .3]) { const h = rules.cast(p.x + (go > .1 ? dx * a : 0), p.y + 1.2, p.z + (go > .1 ? dz * a : 0), 0, 1, 0, .62); if (h) roof = Math.min(roof, 1.2 + h.d - .13) }
      stoop += (roof - stoop) * (1 - Math.exp(-dt * 12));
      if ((tick -= dt) <= 0) { tick = .25; const up = rules.cast(p.x, p.y + 1.5, p.z, 0, 1, 0, 9); W.sheltered = !!up && !/boom|masts|rails|davit|lifeboat|ventilator/i.test(up.mesh); place = name(); say(place) }
      view(dt);
    }
  };
  const toArr = v => v.isVector3 ? v.toArray() : v;

  function board({on: o, from}) {
    press = 0;
    if (o.kind === 'stair') { on = o; o.t = from; const E = from ? o.b : o.a; o.lat = clamp((p.z - E[2]) * o.ux - (p.x - E[0]) * o.uz, -(o.w / 2 - .18), Math.max(0, o.w / 2 - .18)); if (o.w < .36) o.lat = 0; glide(spot(o), .14); return }
    on = o; latch = from === o.spots.length - 1 ? -1 : 1; glide({x: o.sx, y: p.y + latch * .15, z: o.sz}, .35, Math.atan2(-o.fx, -o.fz));
  }
  const spot = o => ({x: o.a[0] + o.ux * o.run * o.t - o.uz * o.lat, y: o.a[1] + (o.b[1] - o.a[1]) * o.t, z: o.a[2] + o.uz * o.run * o.t + o.ux * o.lat});
  function glide(to, secs, face, then) { move = {a: {...p}, b: to, t: 0, secs, then, y0: yaw, dy: face === undefined ? 0 : Math.atan2(Math.sin(face - yaw), Math.cos(face - yaw))} }
  function carry(dt) {
    move.t = Math.min(1, move.t + dt / move.secs); const e = ease(move.t), {a, b} = move; for (const c of 'xyz') p[c] = a[c] + (b[c] - a[c]) * e;
    if (move.dy) { const k = ease(Math.min(1, move.t)) - (move.e || 0); move.e = (move.e || 0) + k; yaw += move.dy * k }
    if (move.t >= 1) { const t = move.then; move = null; t?.() }
  }
  function climbStair(dt, dx, dz, fast) {
    const o = on; let v = dx * o.ux + dz * o.uz; const l = dz * o.ux - dx * o.uz; if (Math.abs(v) < .2) v = 0; else v = Math.sign(v) * Math.max(.7, Math.abs(v));
    o.t += v * (fast ? 2.6 : 1.5) * dt / o.len; const m = Math.max(0, o.w / 2 - .18); o.lat = clamp(o.lat + l * .8 * dt, -m, m); bob += Math.abs(v) * dt * 1.4; pace += ((v ? .6 : 0) - pace) * Math.min(1, dt * 9);
    const e = o.t >= 1 ? 1 : o.t <= 0 ? 0 : -1; if (e < 0) { Object.assign(p, spot(o)); return }
    o.t = e; const q = o.ends[e];
    if (!q.link) { glide(q, .18); on = null; return }
    const g = q.link, k = q.end; g.t = k; g.lat = 0; on = g; glide(spot(g), .7, Math.atan2(-(k ? -g.ux : g.ux), -(k ? -g.uz : g.uz)));     // round the landing and up the next flight
  }
  function climbLadder(dt, f, s, fast) {
    const o = on, top = o.spots.at(-1), bot = o.spots[0], up = latch && f > .1 ? latch : f * (pitch < -.7 ? -1 : 1); p.x = o.sx; p.z = o.sz; p.y += up * (fast ? 3.4 : 1.9) * dt; bob += Math.abs(up) * dt; pace = Math.abs(up) * .5;
    const off = q => { on = null; latch = 0; glide({...q}, .4) };
    if (p.y >= top.y && up > 0) return off(top); if (p.y <= bot.y && up < 0) return off(bot); p.y = clamp(p.y, bot.y, top.y);
    side = Math.abs(s) > .5 ? side + dt : 0; if (side > .25) { const q = o.spots.find(q => Math.abs(q.y - p.y) < .45); if (q) { side = 0; off(q) } }
  }
  function view(dt) {
    const b = calm ? 0 : pace * .022, w = bob * 4.1; pitch = clamp(pitch, -1.45, 1.45);
    eye.set(p.x + Math.cos(yaw) * Math.cos(w / 2) * b * .6, eyeY + stoop + Math.sin(w) * b, p.z - Math.sin(yaw) * Math.cos(w / 2) * b * .6); quat.setFromEuler(eul.set(pitch, yaw, 0));
    torch.intensity = W.lit ? 20 : 0; if (W.lit) { torch.position.set(.18, -.22, 0).applyQuaternion(quat).add(eye); torch.target.position.set(0, -.05, -4).applyQuaternion(quat).add(eye) }
    ship.updateWorldMatrix(true, false); camera.position.copy(eye).applyMatrix4(ship.matrixWorld); camera.quaternion.copy(ship.getWorldQuaternion(q0)).multiply(quat);
  }
  /** The room you can see the middle of, or else the deck you are on. */
  function name() {
    let best = null, d = 7; const y = p.y + 1.1;
    for (const l of ui.labels || []) {
      if (l.layer === 'whole' || /^(superstructure|bridge deck|hatch)/i.test(l.name)) continue; const dy = l.p.y - y, h = hyp(l.p.x - p.x, l.p.z - p.z);
      if (h < d && dy > -1.4 && dy < (l.layer === 'holds' ? 4 : 1.4) && rules.see(p.x, y + .4, p.z, l.p.x, Math.max(y + .3, l.p.y), l.p.z)) { best = l.name; d = h }
    }
    if (p.x < -12.9 && p.x > -53 && p.y < 3.4 && Math.abs(p.z) < 1.15) return 'Shaft tunnel';
    if (p.x > -12.9 && p.x < 6.1 && p.y < 12) return p.x > -2 && p.y < 8 ? 'Boiler room' : p.y > 9 ? 'Engine room gallery' : 'Engine room';
    if (best && (W.sheltered || p.y < 11.5)) return best;
    if (on?.kind === 'ladder' && p.x > 20 && p.y > 13) return 'Foremast ladder';
    const a = p.x > 55.5 && p.y > 13.5 ? 'Forecastle' : p.x < -52 && p.y > 13.5 ? 'Aftcastle' : p.y > 19 ? "Crow's nest" : DECKS.find(q => p.y > q[0])[1];
    if (/castle|nest|Flying/.test(a)) return a; return `${a}, ${Math.abs(p.z) < 1.5 ? '' : p.z > 0 ? 'starboard ' : 'port '}${p.x > 25 ? 'forward' : p.x < -25 ? 'aft' : 'amidships'}`;
  }

  // ---------------------------------------------------------------- hands on the controls
  const lock = () => { if (lockBad || matchMedia('(pointer:coarse)').matches) return; try { const r = dom.requestPointerLock?.(); r?.catch?.(() => { lockBad = true; hint() }) } catch { lockBad = true } };
  const locked = () => document.pointerLockElement === dom, turn = (x, y, k) => { yaw -= x * k; pitch -= y * k };
  const typing = e => /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) && !/range|checkbox|radio|button/.test(e.target.type), USED = /^(Key[WASDQEF]|Arrow|Shift|Space)/;
  const H = {
    keydown(e) { if (typing(e) || e.metaKey || e.ctrlKey || e.altKey) return; if (e.code === 'Escape') { W.exit(); return } if (!USED.test(e.code)) return; if (e.code === 'KeyF' && !e.repeat) W.torch = !W.lit; keys.add(e.code); e.preventDefault() },
    keyup(e) { keys.delete(e.code) }, blur() { keys.clear(); pad.x = pad.y = 0 },
    pointerdown(e) { e.stopImmediatePropagation(); if (looking !== null) return; looking = e.pointerId; H.last = [e.clientX, e.clientY]; try { dom.setPointerCapture(e.pointerId) } catch {} if (e.pointerType === 'mouse' && !locked()) lock() },
    pointermove(e) { e.stopImmediatePropagation(); if (locked()) { turn(clamp(e.movementX, -200, 200), clamp(e.movementY, -200, 200), .0021); return } if (e.pointerId !== looking) return; turn(e.clientX - H.last[0], e.clientY - H.last[1], e.pointerType === 'touch' ? -.006 : -.0042); H.last = [e.clientX, e.clientY] },
    pointerup(e) { e.stopImmediatePropagation(); if (e.pointerId === looking) looking = null }, wheel(e) { e.stopImmediatePropagation(); e.preventDefault() }, contextmenu(e) { e.preventDefault() }
  };
  H.pointercancel = H.pointerup;
  const change = () => hint();
  function listen(yes) {
    const f = yes ? 'addEventListener' : 'removeEventListener'; for (const k of ['keydown', 'keyup', 'blur']) window[f](k, H[k]);
    for (const k of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'wheel', 'contextmenu']) dom[f](k, H[k], {capture: true, passive: false}); document[f]('pointerlockchange', change); looking = null; pad.x = pad.y = 0;
  }

  // ---------------------------------------------------------------- caption, thumb pad and two buttons
  let el = null, fade = 0;
  function make() {
    const st = document.createElement('style'); st.textContent = `.walk{position:absolute;inset:0;pointer-events:none;z-index:3;font:16px/1.3 "Courier Prime",Courier,monospace;color:#fff}
.walk p{position:absolute;left:0;right:0;bottom:18px;margin:0 auto;text-align:center;padding:0 150px;text-shadow:0 0 4px #1a2c6e,0 0 9px #1a2c6e}.walk p b{display:block;font-weight:700}.walk p i{font-style:normal;transition:opacity .8s}
.walk nav{position:absolute;right:16px;bottom:14px;display:flex}.walk button{pointer-events:auto;min-height:44px;padding:0 13px;font:inherit;color:#fff;background:#1a2c6edd;border:1px solid #ffffff88;cursor:pointer}.walk button+button{border-left:0}
.walk button:hover{background:#2d4290}.walk button[aria-pressed=true]{background:#fff;color:#1a2c6e;font-weight:700}.walk button:focus-visible{outline:3px solid #9fb6ff;outline-offset:-4px}
.walk .pad{pointer-events:auto;touch-action:none;position:absolute;left:18px;bottom:18px;width:124px;height:124px;border-radius:50%;border:1px solid #ffffffaa;background:#1a2c6e77;display:none}.walk .pad u{position:absolute;left:37px;top:37px;width:48px;height:48px;border-radius:50%;background:#ffffffcc}
.walk.touch .pad{display:block}.walk.touch p{bottom:auto;top:84px;padding:0 16px}@media(prefers-reduced-motion:reduce){.walk p i{transition:none}}`;
    const root = document.createElement('div'); root.className = 'walk'; root.innerHTML = '<p><b role="status"></b><i></i></p><div class="pad" aria-hidden="true"><u></u></div><nav><button type="button" aria-pressed="false">Torch</button><button type="button">Leave</button></nav>';
    root.append(st); (ui.root || dom.parentElement).append(root); const [torchB, leave] = root.querySelectorAll('button'), P = root.querySelector('.pad'), knob = P.firstChild;
    torchB.onclick = () => { W.torch = !W.lit; torchB.blur() }; leave.onclick = () => W.exit();
    const at = e => { const r = P.getBoundingClientRect(); let x = (e.clientX - r.left - r.width / 2) / 46, y = (e.clientY - r.top - r.height / 2) / 46; const L = Math.max(1, hyp(x, y)); x /= L; y /= L; pad.x = x; pad.y = y; knob.style.transform = `translate(${x * 40}px,${y * 40}px)` }, off = () => { pad.x = pad.y = 0; knob.style.transform = '' };
    P.onpointerdown = e => { P.setPointerCapture(e.pointerId); at(e) }; P.onpointermove = e => { if (P.hasPointerCapture(e.pointerId)) at(e) }; P.onpointerup = P.onpointercancel = off;
    if (matchMedia('(pointer:coarse)').matches) root.classList.add('touch'); addEventListener('pointerdown', e => { if (e.pointerType === 'touch') { root.classList.add('touch'); if (W.active) hint() } }, true);
    return {root, torch: torchB, name: root.querySelector('b'), hint: root.querySelector('i')};
  }
  function hud(yes) { if (ui.hud === false) return; el ||= make(); el.root.hidden = !yes; el.root.style.display = yes ? '' : 'none' }
  function say(t) { if (el && el.name.textContent !== t) el.name.textContent = t }
  function hint() {
    if (!el) return; el.hint.textContent = el.root.classList.contains('touch') ? 'Left thumb walks, drag to look' : locked() ? 'WASD to walk, Shift to hurry, F for the torch. Esc frees the mouse' : `WASD to walk, drag to look, F for the torch. Esc to leave`;
    el.hint.style.opacity = 1; clearTimeout(fade); fade = setTimeout(() => { el.hint.style.opacity = 0 }, 9000);
  }
  return W;
}
