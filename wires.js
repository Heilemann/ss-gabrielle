// Every line on the ship, moving. rigging.py lists them in nav.json; this strings, blows about and draws them.
// All of it lives in the ship's own frame (metres), so rolling arrives simply as gravity that leans.
//   standing         bar-tight wire: its first three vibration modes, each a damped spring
//   running, hanging ropes with slack: points joined by fixed lengths (position-based, 240 steps a second)
//   ensign, flags    the same, as a woven grid that catches the wind face-on
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

const H = 1 / 240, ITER = 3, SIDES = 5, MODES = 3, FLAGS = 'SHPW', MIN_PX = 1.15;
// k: how hard the air pulls for the line's weight (half rho Cd d / mass per metre). damp: per second.
const STUFF = {wire: {k: .017, damp: .5, color: 0x23252a}, manila: {k: .05, damp: .7, color: 0x9a7c4e}, copper: {k: .03, damp: .4, color: 0x5a4a3a}, cotton: {k: .09, damp: .8, color: 0xb9ae97}};
const stuffOf = n => STUFF[/^Aerial/.test(n) ? 'copper' : /halyard|Ensign|flag/i.test(n) ? 'cotton' : /Boat|guy$|Cargo hook/.test(n) && !/Funnel/.test(n) ? (n === 'Cargo hook' ? 'wire' : 'manila') : 'wire'];

export function createWires({ship, nav}) {
  const group = new T.Group(); group.name = 'wires'; ship.add(group);
  const X = [], W = [], K = [], D = [], PH = [], joints = {}, C = [], B = [], reach = [], floors = [], ropes = [], cloths = [];
  const node = (p, w, k, d, ph) => { X.push(p.x, p.y, p.z); W.push(w); K.push(k); D.push(d); PH.push(ph); return W.length - 1 };
  const along = (pts, n) => { // n + 1 points evenly along a polyline
    const L = [0]; for (let i = 1; i < pts.length; i++) L.push(L[i - 1] + pts[i].distanceTo(pts[i - 1]));
    return {len: L.at(-1), at: Array.from({length: n + 1}, (_, i) => { const s = L.at(-1) * i / n; let j = 1; while (j < L.length - 1 && L[j] < s) j++; return pts[j - 1].clone().lerp(pts[j], (s - L[j - 1]) / (L[j] - L[j - 1] || 1)) })};
  };
  const V = p => new T.Vector3(...p), rest = (i, j, l) => C.push(i, j, l);

  // ---------------------------------------------------------------- string the lines
  const list = [...nav.wires].sort((a, b) => !!b.ties - !!a.ties);              // lines that others hang from go first
  list.forEach((q, r) => {
    const pts = q.pts.map(V), m = stuffOf(q.name), ph = r * 2.399;
    if (q.kind === 'ensign') return cloths.push({q, ph, top: pts[0], down: pts[1].clone().sub(pts[0])});
    if (q.kind === 'standing') {
      const a = pts[0], b = pts.at(-1), L = a.distanceTo(b), n = Math.min(16, Math.max(6, Math.round(L / 1.5)));
      return ropes.push({q, m, ph, a, b, L, n, dir: b.clone().sub(a).normalize(), w0: 2 * Math.PI * T.MathUtils.clamp(55 / L, 1.6, 5), z: new Float64Array(MODES * 6)});
    }
    const {len} = along(pts, 1), seg = q.flags ? .16 : q.kind === 'hanging' ? Math.max(.09, len / 9) : len > 25 ? 1.1 : Math.max(.22, len / 14), n = Math.max(3, Math.round(len / seg)), s = along(pts, n), l = s.len * (1 + q.slack) / n, idx = [];
    for (let i = 0; i <= n; i++) {
      const j = i === 0 ? q.join?.a : i === n ? q.join?.b : null, tie = q.ties?.find(t => Math.round(t[0] * n) === i)?.[1];
      let w = i === 0 || (i === n && q.kind !== 'hanging') ? 0 : 1, k = m.k;
      if (i === n && q.weight) { w = q.weight === 'hook' ? .04 : .25; k *= w }
      if (j) w = .6;
      if (j && joints[j] !== undefined) { idx.push(joints[j]); continue }
      const id = node(s.at[i], w, k, m.damp, ph + i * .13); idx.push(id); if (j) joints[j] = id; if (tie) joints[tie] = id;
      if (q.floor && i === n) floors.push(id, q.floor + .28);
    }
    for (let i = 0; i < n; i++) rest(idx[i], idx[i + 1], l);
    for (let i = 0; i < n - 1; i++) B.push(idx[i], idx[i + 2], l * 1.7);         // resists kinking
    if (q.kind === 'hanging') reach.push(idx[0], idx[n], l * n);
    if (q.flags) for (let i = 1; i < n; i++) { W[idx[i]] = .45; reach.push(idx[0], idx[i], l * i * 1.01, idx[n], idx[i], l * (n - i) * 1.01) } // bunting hauls hard: hold the halyard to its length from both ends
    ropes.push({q, m, ph, idx, n, seg: l});
    if (q.flags) { let i = Math.max(1, Math.round(q.flagsAt * n)); for (const f of q.flags) { cloths.push({q, ph: ph + i, hoist: idx.slice(i, i + 6), seg: l, fly: 1, cell: FLAGS.indexOf(f)}); i += 6 } }
  });
  for (const c of cloths) {
    const R = c.hoist ? 6 : 10, N = c.hoist ? 8 : 17, fly = c.hoist ? c.fly : c.q.fly, du = fly / (N - 1), dv = c.hoist ? c.seg : c.down.length() / (R - 1);
    Object.assign(c, {R, N, id: []});
    for (let i = 0; i < R; i++) for (let j = 0; j < N; j++) {
      if (c.hoist && !j) { c.id.push(c.hoist[i]); continue }
      const top = c.hoist ? new T.Vector3().fromArray(X, 3 * c.hoist[0]) : c.top, p = top.clone().add(new T.Vector3(-j * du * .96, -i * dv - j * du * .2, .03 * Math.sin(j)));
      c.id.push(node(p, !j ? 0 : 1, 0, .35, c.ph + j * .1));
    }
    const at = (i, j) => c.id[i * N + j];
    if (!c.hoist) for (let i = 0; i < R; i++) for (let j = 2; j < N; j++) reach.push(at(i, 0), at(i, j), du * j * 1.02);
    for (let j = 0; j < N; j++) for (let i = 0; i < R; i++) {
      if (j < N - 1) rest(at(i, j), at(i, j + 1), du); if (i < R - 1 && (j || !c.hoist)) rest(at(i, j), at(i + 1, j), dv);
      if (i < R - 1 && j < N - 1) { rest(at(i, j), at(i + 1, j + 1), Math.hypot(du, dv)); rest(at(i + 1, j), at(i, j + 1), Math.hypot(du, dv)) }
      if (j < N - 2) B.push(at(i, j), at(i, j + 2), du * 1.25); if (i < R - 2) B.push(at(i, j), at(i + 2, j), dv * 1.7);
    }
  }
  const N = W.length, x = new Float64Array(X), home = x.slice(), old = x.slice(), v = new Float64Array(3 * N), air = new Float64Array(3 * N), w = new Float64Array(W), k = new Float64Array(K), keep = new Float64Array(D.map(d => Math.exp(-d * H)));
  const ci = new Int32Array(C.length / 3), cj = ci.slice(), cl = new Float64Array(ci.length), bi = new Int32Array(B.length / 3), bj = bi.slice(), bl = new Float64Array(bi.length);
  for (let i = 0; i < ci.length; i++) { ci[i] = C[3 * i] * 3; cj[i] = C[3 * i + 1] * 3; cl[i] = C[3 * i + 2] }
  for (let i = 0; i < bi.length; i++) { bi[i] = B[3 * i] * 3; bj[i] = B[3 * i + 1] * 3; bl[i] = B[3 * i + 2] }

  // ---------------------------------------------------------------- one step
  // Joins two points at length l. mode 0: exactly; 1: no nearer; 2: no farther.
  function pull(a, b, l, mode) {
    const dx = x[b] - x[a], dy = x[b + 1] - x[a + 1], dz = x[b + 2] - x[a + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1e-9;
    if (mode === 1 ? d >= l : mode === 2 && d <= l) return; const wa = w[a / 3], wb = w[b / 3], s = wa + wb; if (!s) return;
    const f = (d - l) / d / s * (mode === 1 ? .35 : 1), fa = f * wa, fb = f * wb;
    x[a] += dx * fa; x[a + 1] += dy * fa; x[a + 2] += dz * fa; x[b] -= dx * fb; x[b + 1] -= dy * fb; x[b + 2] -= dz * fb;
  }
  function step(g) {
    // air on the ropes: only the part blowing across the line pushes it
    for (const r of ropes) if (r.idx) for (let i = 1; i <= r.n; i++) {
      const p = r.idx[i], c = 3 * p, a = 3 * r.idx[i - 1], b = 3 * r.idx[Math.min(i + 1, r.n)]; if (!w[p]) continue;
      let tx = x[b] - x[a], ty = x[b + 1] - x[a + 1], tz = x[b + 2] - x[a + 2]; const tl = Math.sqrt(tx * tx + ty * ty + tz * tz) || 1; tx /= tl; ty /= tl; tz /= tl;
      let ux = air[c] - v[c], uy = air[c + 1] - v[c + 1], uz = air[c + 2] - v[c + 2]; const dot = ux * tx + uy * ty + uz * tz; ux -= dot * tx; uy -= dot * ty; uz -= dot * tz;
      const f = 1 - Math.exp(-k[p] * Math.sqrt(ux * ux + uy * uy + uz * uz) * H); v[c] += ux * f; v[c + 1] += uy * f; v[c + 2] += uz * f;
    }
    for (const c of cloths) for (let i = 0; i < c.R - 1; i++) for (let j = 0; j < c.N - 1; j++) {
      const a = 3 * c.id[i * c.N + j], b = 3 * c.id[i * c.N + j + 1], d = 3 * c.id[(i + 1) * c.N + j], e = 3 * c.id[(i + 1) * c.N + j + 1];
      const px = x[e] - x[a], py = x[e + 1] - x[a + 1], pz = x[e + 2] - x[a + 2], qx = x[d] - x[b], qy = x[d + 1] - x[b + 1], qz = x[d + 2] - x[b + 2];
      let nx = py * qz - pz * qy, ny = pz * qx - px * qz, nz = px * qy - py * qx; const nl = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1; nx /= nl; ny /= nl; nz /= nl;
      const ux = air[e] - (v[a] + v[b] + v[d] + v[e]) / 4, uy = air[e + 1] - (v[a + 1] + v[b + 1] + v[d + 1] + v[e + 1]) / 4, uz = air[e + 2] - (v[a + 2] + v[b + 2] + v[d + 2] + v[e + 2]) / 4;
      const un = ux * nx + uy * ny + uz * nz, f = un * Math.min(.22, 1.1 * Math.abs(un) * H), t = .012 * H * Math.sqrt(ux * ux + uy * uy + uz * uz);  // face-on, and a little skin drag
      for (const o of [a, b, d, e]) if (w[o / 3]) { v[o] += f * nx + t * ux; v[o + 1] += f * ny + t * uy; v[o + 2] += f * nz + t * uz }
    }
    const gx = g.x * H, gy = g.y * H, gz = g.z * H; old.set(x);
    for (let i = 0; i < N; i++) if (w[i]) { const c = 3 * i; x[c] += (v[c] + gx) * H; x[c + 1] += (v[c + 1] + gy) * H; x[c + 2] += (v[c + 2] + gz) * H }
    for (let it = 0; it < ITER; it++) {
      if (it & 1) for (let i = ci.length - 1; i >= 0; i--) pull(ci[i], cj[i], cl[i], 0); else for (let i = 0; i < ci.length; i++) pull(ci[i], cj[i], cl[i], 0);
      if (!it) for (let i = 0; i < bi.length; i++) pull(bi[i], bj[i], bl[i], 1);
      for (let i = 0; i < reach.length; i += 3) pull(3 * reach[i], 3 * reach[i + 1], reach[i + 2], 2);
    }
    for (let i = 0; i < floors.length; i += 2) { const c = 3 * floors[i]; if (x[c + 1] < floors[i + 1]) { x[c + 1] = floors[i + 1]; old[c] += (x[c] - old[c]) * .3; old[c + 2] += (x[c + 2] - old[c + 2]) * .3 } }
    for (let i = 0; i < N; i++) if (w[i]) for (let c = 3 * i; c < 3 * i + 3; c++) { const q = (x[c] - old[c]) / H * keep[i]; v[c] = q > 40 ? 40 : q < -40 ? -40 : q }
  }
  function hum(r, wind, g, t, dt) { // tight wires
    const U = wind.length(), s = 1 + .35 * Math.sin(t * .9 + r.ph) + .2 * Math.sin(t * 2.3 + r.ph * 1.7), along = wind.dot(r.dir), cross = Math.sqrt(Math.max(0, U * U - along * along)), f = r.m.k * cross * s;
    const fx = (wind.x - along * r.dir.x) * f, fy = (wind.y - along * r.dir.y) * f, fz = (wind.z - along * r.dir.z) * f, lx = r.dir.y * wind.z - r.dir.z * wind.y, ly = r.dir.z * wind.x - r.dir.x * wind.z, lz = r.dir.x * wind.y - r.dir.y * wind.x;
    for (let m = 1; m <= MODES; m++) {
      const o = (m - 1) * 6, om = r.w0 * m, z = r.z, odd = m & 1 ? 1.27 / m : 0, shed = f * .16 * Math.sin(om * t + r.ph * m), n = Math.ceil(dt * 240), h = dt / n;
      const F = [fx * odd + lx * shed + g.x * odd, fy * odd + ly * shed + g.y * odd, fz * odd + lz * shed + g.z * odd];
      for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) { z[o + c + 3] += (F[c] - om * om * z[o + c] - .07 * om * z[o + c + 3]) * h; z[o + c] += z[o + c + 3] * h }
    }
  }

  // ---------------------------------------------------------------- drawing: one mesh for all lines, bent in the vertex shader from a small table of points
  let total = 0; for (const r of ropes) { r.first = total; total += r.n + 1 }
  const TW = 512, TH = Math.ceil(total / TW), table = new T.DataTexture(new Float32Array(TW * TH * 4), TW, TH, T.RGBAFormat, T.FloatType); table.needsUpdate = true;
  const pos = [], nor = [], col = [], tri = [], c3 = new T.Color();
  for (const r of ropes) {
    c3.set(r.m.color); const d = r.idx ? new T.Vector3().fromArray(x, 3 * r.idx[r.n]).sub(new T.Vector3().fromArray(x, 3 * r.idx[0])) : r.dir, flat = Math.abs(d.y) < .7 * d.length() ? 1 : 0;
    for (let i = 0; i <= r.n; i++) for (let s = 0; s < SIDES; s++) {
      const a = 2 * Math.PI * s / SIDES, q = r.first + i, b = pos.length / 3; pos.push(q, Math.max(r.first, q - 1), Math.min(r.first + r.n, q + 1)); nor.push(Math.cos(a), Math.sin(a), flat); col.push(c3.r, c3.g, c3.b);
      if (i < r.n) { const n = b - s + (s + 1) % SIDES; tri.push(b, b + SIDES, n, n, b + SIDES, n + SIDES) }
    }
  }
  const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); geo.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); geo.setAttribute('color', new T.Float32BufferAttribute(col, 3)); geo.setIndex(tri);
  const uni = {tPts: {value: table}, uHigh: {value: 800}}, rope = new T.MeshStandardMaterial({vertexColors: true, roughness: .8, side: T.DoubleSide});
  rope.onBeforeCompile = s => {
    Object.assign(s.uniforms, uni);
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
      uniform sampler2D tPts; uniform float uHigh; vec4 ptAt(float i){ return texelFetch(tPts, ivec2(int(mod(i, ${TW}.)), int(i / ${TW}.)), 0); }`)
      .replace('#include <beginnormal_vertex>', `vec4 P = ptAt(position.x); vec3 dir = normalize(ptAt(position.z).xyz - ptAt(position.y).xyz + vec3(0., 1e-7, 0.));
      vec3 e1 = normalize(cross(dir, normal.z > .5 ? vec3(0., 1., 0.) : vec3(.6, 0., .8))), e2 = cross(e1, dir); vec3 objectNormal = e1 * normal.x + e2 * normal.y;`)
      .replace('#include <begin_vertex>', `float far = -(modelViewMatrix * vec4(P.xyz, 1.)).z; float rr = P.w <= 0. ? 0. : max(P.w, ${(MIN_PX / 2).toFixed(3)} * 2. * far / (projectionMatrix[1][1] * uHigh)); vec3 transformed = P.xyz + objectNormal * rr;`);
  };
  const lines = new T.Mesh(geo, rope); lines.name = 'rigging / lines'; lines.frustumCulled = false; group.add(lines);
  const size = new T.Vector2(); lines.onBeforeRender = gl => { uni.uHigh.value = gl.getSize(size).y };

  // bunting: one mesh, one painted sheet. Ensign across the top third, signal flags in the middle, the expedition's flag below.
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 1536; const cx = cv.getContext('2d'), sheet = new T.CanvasTexture(cv); sheet.colorSpace = T.SRGBColorSpace; sheet.anisotropy = 8;
  const box = (c, a, b, e, f) => { cx.fillStyle = c; cx.fillRect(a, b, e, f) }, Q = 256, Y = '#d9a92c', BL = '#23366f', WH = '#e4dfcf', RD = '#a32a2a';
  box('#8d3a3a', 0, 0, 1024, 512); box(WH, 0, 512, Q, Q); box(BL, 80, 592, 96, 96); box(WH, Q, 512, Q / 2, Q); box(RD, Q * 1.5, 512, Q / 2, Q);
  box(BL, 2 * Q, 512, Q, Q); box(WH, 2 * Q + 85, 597, 86, 86); box(BL, 3 * Q, 512, Q, Q); box(WH, 3 * Q + 48, 560, 160, 160); box(RD, 3 * Q + 98, 610, 60, 60);
  const im = new Image(); im.onload = () => { cx.drawImage(im, 0, 0, 1024, 512); sheet.needsUpdate = true }; im.src = 'textures/ensign.jpg';
  const ex = new Image(); ex.onload = () => { cx.drawImage(ex, 0, 1024, 1024, 512); sheet.needsUpdate = true }; ex.src = 'textures/expedition.jpg'; box(BL, 0, 1024, 1024, 512);
  const fuv = [], fi = []; let fn = 0;
  for (const c of cloths) { c.first = fn; for (let i = 0; i < c.R; i++) for (let j = 0; j < c.N; j++) {
    const u = j / (c.N - 1), t = i / (c.R - 1), e = .006; fuv.push(c.hoist ? (c.cell + e + u * (1 - 2 * e)) / 4 : u, 1 - (c.hoist ? .5 + (e + t * (1 - 2 * e)) / 4 : (/^Exp/.test(c.q.name) ? 1.002 : .001) + t * .496) / 1.5);
    if (i < c.R - 1 && j < c.N - 1) { const a = fn + i * c.N + j; fi.push(a, a + c.N, a + 1, a + 1, a + c.N, a + c.N + 1) } } fn += c.R * c.N }
  const fg = new T.BufferGeometry(), fp = new T.BufferAttribute(new Float32Array(fn * 3), 3).setUsage(T.DynamicDrawUsage); fg.setAttribute('position', fp); fg.setAttribute('uv', new T.Float32BufferAttribute(fuv, 2)); fg.setIndex(fi);
  const bunting = new T.MeshStandardMaterial({map: sheet, roughness: .95, side: T.DoubleSide}), flags = new T.Mesh(fg, bunting); flags.name = 'rigging / flags'; flags.frustumCulled = false; flags.receiveShadow = false; group.add(flags);

  // cargo hooks and the knots on the lifelines
  const iron = new T.MeshStandardMaterial({color: 0x34363a, metalness: .5, roughness: .5}), hemp = new T.MeshStandardMaterial({color: 0x9a7c4e, roughness: 1});
  const arc = new T.CatmullRomCurve3([[0, -.1, 0], [0, -.17, 0], [.055, -.23, 0], [.06, -.3, 0], [0, -.35, 0], [-.065, -.31, 0], [-.07, -.25, 0]].map(V));
  const hookGeo = mergeGeometries([new T.SphereGeometry(.075, 14, 10).scale(1, 1.25, 1), new T.TubeGeometry(arc, 16, .022, 7), new T.CylinderGeometry(.03, .03, .1, 8).translate(0, .1, 0)].map(g => g.toNonIndexed()));
  const hung = (kind, g, m) => { const rs = ropes.filter(r => r.q.weight === kind), me = new T.InstancedMesh(g, m, rs.length || 1); me.count = rs.length; me.frustumCulled = false; me.name = `rigging / ${kind}s`; group.add(me); return {rs, me} };
  const hang = [hung('hook', hookGeo, iron), hung('knot', new T.SphereGeometry(.05, 10, 8).scale(1, 1.4, 1), hemp)];
  const M4 = new T.Matrix4(), qt = new T.Quaternion(), va = new T.Vector3(), vb = new T.Vector3(), one = new T.Vector3(1, 1, 1), none = new T.Vector3(), UP = new T.Vector3(0, 1, 0);

  let hidden = [], t = 0, spare = 0, warm = false; const off = q => hidden.some(h => q.layer.startsWith(h));
  function draw() {
    const d = table.image.data;
    for (const r of ropes) { const rr = off(r.q) ? 0 : r.q.r; for (let i = 0; i <= r.n; i++) {
      const o = 4 * (r.first + i); d[o + 3] = rr;
      if (r.idx) { const c = 3 * r.idx[i]; d[o] = x[c]; d[o + 1] = x[c + 1]; d[o + 2] = x[c + 2] }
      else { const s = i / r.n, z = r.z, s1 = Math.sin(Math.PI * s), s2 = Math.sin(2 * Math.PI * s), s3 = Math.sin(3 * Math.PI * s);
        d[o] = r.a.x + (r.b.x - r.a.x) * s + z[0] * s1 + z[6] * s2 + z[12] * s3; d[o + 1] = r.a.y + (r.b.y - r.a.y) * s + z[1] * s1 + z[7] * s2 + z[13] * s3; d[o + 2] = r.a.z + (r.b.z - r.a.z) * s + z[2] * s1 + z[8] * s2 + z[14] * s3 }
    } }
    table.needsUpdate = true;
    for (const c of cloths) { const no = off(c.q); for (let i = 0; i < c.id.length; i++) { const p = 3 * c.id[no ? 0 : i], o = 3 * (c.first + i); fp.array[o] = x[p]; fp.array[o + 1] = x[p + 1]; fp.array[o + 2] = x[p + 2] } }
    fp.needsUpdate = true; fg.computeVertexNormals();
    for (const {rs, me} of hang) { rs.forEach((r, i) => { va.fromArray(x, 3 * r.idx[r.n]); vb.fromArray(x, 3 * r.idx[r.n - 1]).sub(va).normalize(); qt.setFromUnitVectors(UP, vb); me.setMatrixAt(i, M4.compose(va, qt, off(r.q) ? none : one)) }); me.instanceMatrix.needsUpdate = true }
  }
  function blow(wind) { // gusts drift down the wind: long ones, short ones, and eddies off the hoist of each flag
    const U = wind.length(), ux = U ? wind.x / U : 0, uy = U ? wind.y / U : 0, uz = U ? wind.z / U : 0;
    for (let i = 0; i < N; i++) { if (!w[i]) continue; const c = 3 * i, s = x[c] * ux + x[c + 1] * uy + x[c + 2] * uz - U * .8 * t, p = PH[i];
      const g = 1 + .22 * Math.sin(s * .27 + x[c + 1] * .1) + .16 * Math.sin(s * .71 + p) + .08 * Math.sin(s * 1.9 + p * 2), e = U * (.13 * Math.sin(s * .53 + p * 1.3) + .09 * Math.sin(s * 1.37 + x[c + 1]));
      air[c] = wind.x * g - uz * e; air[c + 1] = wind.y * g + U * .06 * Math.sin(s * .9 + p); air[c + 2] = wind.z * g + ux * e }
    for (const c of cloths) for (let i = 0; i < c.R; i++) for (let j = 1; j < c.N; j++) { const o = 3 * c.id[i * c.N + j], r = j / (c.N - 1), e = U * .42 * r * Math.sin(5.2 * r * (c.hoist ? 1 : 1.6) - U * 1.5 * t / (c.hoist ? 1 : 1.5) + c.ph + i * .22); air[o] -= uz * e; air[o + 2] += ux * e }
  }
  function update(dt, {wind, gravity}) {
    if (!group.visible || !(dt > 0)) return; dt = Math.min(dt, .1);
    if (!warm) { warm = true; blow(wind); for (let i = 0; i < 360; i++) step(gravity); for (let i = 0; i < 30; i++) for (const r of ropes) if (!r.idx) hum(r, wind, gravity, i / 30, 1 / 30) }
    t += dt; blow(wind); spare += dt; while (spare >= H) { step(gravity); spare -= H }
    for (const r of ropes) if (!r.idx) hum(r, wind, gravity, t, dt);
    let ok = true; for (let i = 0; i < x.length; i += 7) if (!(Math.abs(x[i] - home[i]) < 60)) ok = false; if (!ok) { x.set(home); v.fill(0); for (const r of ropes) r.z?.fill(0) }
    draw();
  }

  // ---------------------------------------------------------------- touching one
  const ray = new T.Ray(), inv = new T.Matrix4(), p0 = new T.Vector3(), p1 = new T.Vector3(), onRay = new T.Vector3(), onRope = new T.Vector3();
  /** Nearest line to a world-space T.Ray or T.Raycaster, or null. */
  function pick(r, push) {
    ray.copy(r.ray || r).applyMatrix4(inv.copy(ship.matrixWorld).invert()); const d = table.image.data; let best = null;
    for (const q of ropes) if (!off(q.q)) for (let i = 0; i < q.n; i++) {
      p0.fromArray(d, 4 * (q.first + i)); p1.fromArray(d, 4 * (q.first + i + 1)); const gap = Math.sqrt(ray.distanceSqToSegment(p0, p1, onRay, onRope)), far = onRay.distanceTo(ray.origin), s = gap / (.04 + .009 * far);
      if (s < 1 && (!best || s + far * .01 < best.s)) best = {s: s + far * .01, q, i, distance: far, point: onRope.clone()} }
    for (const c of cloths) if (!off(c.q)) for (let i = 0; i < c.id.length; i++) { p0.fromArray(x, 3 * c.id[i]); const gap = ray.distanceToPoint(p0), far = p0.distanceTo(ray.origin); if (gap < .13 && (!best || far < best.distance)) best = {s: 0, c, i, distance: far, point: p0.clone()} }
    if (!best) return null; const {q, c, i, point} = best;
    if (push) {
      if (c) for (const id of c.id) { p0.fromArray(x, 3 * id); const f = 5 * Math.exp(-p0.distanceToSquared(point) / .2); if (w[id]) { v[3 * id] += ray.direction.x * f; v[3 * id + 1] += ray.direction.y * f; v[3 * id + 2] += ray.direction.z * f } }
      else if (q.idx) q.idx.forEach((id, j) => { const f = 4.5 * Math.exp(-(((j - i) * q.seg) ** 2) / .6) + 1.2; if (w[id]) for (let a = 0; a < 3; a++) v[3 * id + a] += ray.direction.getComponent(a) * f });
      else { const s = (i + .5) / q.n; va.copy(ray.direction).addScaledVector(q.dir, -ray.direction.dot(q.dir)); for (let m = 1; m <= MODES; m++) for (let a = 0; a < 3; a++) q.z[(m - 1) * 6 + 3 + a] += va.getComponent(a) * 2.4 / m * Math.sin(m * Math.PI * s) }
    }
    const ends = !c && q.q.pts, long = ends ? Math.hypot(...ends[0].map((a, k) => a - ends.at(-1)[k])) : 0;
    return {name: (c?.hoist ? 'Signal flags' : (q || c).q.name), long, distance: best.distance, point: point.applyMatrix4(ship.matrixWorld)};
  }
  return {update, group, setVisible(on) { group.visible = on }, pick: r => pick(r, false), poke: r => pick(r, true),
    /** Hide the lines belonging to these layers, as the deck opener does with meshes: ['rigging', 'boats', 'fittings']. */
    setHidden(layers) { hidden = layers; draw() }, materials: [rope, bunting, iron, hemp], stats: {points: N, joints: ci.length + bi.length, lines: ropes.length},
    /** Where every line's points are now, for testing: [name, kind, [x, y, z] of its middle]. */
    middles() { return ropes.map(r => { const o = 4 * (r.first + (r.q.kind === 'hanging' ? r.n : r.n >> 1)); return [r.q.name, r.q.kind, [...table.image.data.slice(o, o + 3)]] }) },
    /** Largest stretch of any segment, for testing. */
    strain() { let m = 0, at = 0; for (let i = 0; i < ci.length; i++) { const q = Math.hypot(x[ci[i]] - x[cj[i]], x[ci[i] + 1] - x[cj[i] + 1], x[ci[i] + 2] - x[cj[i] + 2]) / cl[i]; if (q > m) { m = q; at = ci[i] / 3 } }
      const o = ropes.find(r => r.idx?.includes(at)) || cloths.find(c => c.id.includes(at)); return {max: m, name: o.q.name + (o.id ? ' (cloth)' : '')} }};
}
