// The water: waves, foam, the ship's own wash, spray, ice, and how she rides.
import * as T from 'three';
import {SPEED, TAU, G, FAR, clamp, mix, smooth, turn, rng, OUT, puffs} from './sea-common.js';

import {SKY} from './weather.js';

const N = 18;

// ------------------------------------------------------------------ waves
// Eighteen fixed wavelengths. Their heights follow the spectrum of the sea state, their headings the wind.
const WAVES = (() => {
  const r = rng(7), out = [];
  for (let i = 0; i < N; i++) {
    const len = 7.5 * Math.pow(250 / 7.5, (i + .35 * (r() - .5)) / (N - 1)), k = TAU / len, w = Math.sqrt(G * k);
    out.push({len, k, w, spread: (r() + r() + r() - 1.5) * mix(1.25, .5, i / (N - 1)), phase: r() * TAU, a: 0, q: 0, dx: 1, dz: 0});
  }
  for (let i = 0; i < N; i++) { const lo = WAVEw(out, i - .5), hi = WAVEw(out, i + .5); out[i].dw = Math.abs(hi - lo) }
  return out;
  function WAVEw(o, i) { const a = clamp(Math.floor(i), 0, N - 2), t = i - a; return o[a].w + (o[a + 1].w - o[a].w) * t }
})();

const WAVE_GLSL = /* glsl */`
uniform vec4 uW[${N}];   // direction x, z, wavenumber, amplitude
uniform vec2 uP[${N}];   // phase, sharpness`;

export function createWater(kit) {
  const {ship, renderer, camera, nav, group, tex, rand, V, LEVEL, calm, sky, shared, weather, iceMat} = kit;
  const wave = {uW: {value: WAVES.map(() => new T.Vector4(1, 0, .1, 0))}, uP: {value: WAVES.map(() => new T.Vector2())}};

  // ---------------------------------------------------------------- hull table: half-breadth at every (length, height), read from the model itself
  const HX = 512, HY = 64, X0 = -68, X1 = 68, Y1 = 15.5;
  const hull = new Float32Array(HX * HY), hullHalf = new Uint16Array(HX * HY);
  const hullTex = new T.DataTexture(hullHalf, HX, HY, T.RedFormat, T.HalfFloatType); hullTex.minFilter = hullTex.magFilter = T.LinearFilter;
  function hullUpload() { for (let i = 0; i < hull.length; i++) hullHalf[i] = T.DataUtils.toHalfFloat(hull[i]); hullTex.needsUpdate = true }
  { const h = nav?.waterline?.half ?? []; for (let i = 0; i < HX && h.length; i++) { const x = X0 + (i + .5) / HX * (X1 - X0); let v = 0; for (let j = 1; j < h.length; j++) if (x >= h[j - 1][0] && x <= h[j][0]) v = mix(h[j - 1][1], h[j][1], (x - h[j - 1][0]) / (h[j][0] - h[j - 1][0])); for (let y = 0; y < HY; y++) hull[y * HX + i] = v } hullUpload() }
  let hullRead = false;
  const nameOf = o => o.userData.n ?? o.userData.name ?? o.name ?? '';
  function readHull() {
    const ms = []; ship.traverse(o => { if (o.isMesh && /^hull ?\/ ?(shell|bulwark)|^hull_+(shell|bulwark)/.test(nameOf(o))) ms.push(o) }); if (!ms.length) return;
    hullRead = true; hull.fill(0); ship.updateMatrixWorld(true); const inv = ship.matrixWorld.clone().invert(), p = [V(), V(), V()];
    const gx = x => (x - X0) / (X1 - X0) * HX - .5, gy = y => y / Y1 * HY - .5;
    for (const o of ms) {
      const pos = o.geometry.attributes.position, ix = o.geometry.index, n = ix ? ix.count : pos.count, M = inv.clone().multiply(o.matrixWorld);
      for (let t = 0; t < n; t += 3) {
        for (let j = 0; j < 3; j++) p[j].fromBufferAttribute(pos, ix ? ix.getX(t + j) : t + j).applyMatrix4(M);
        const x = p.map(q => gx(q.x)), y = p.map(q => gy(q.y)), z = p.map(q => Math.abs(q.z)), d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2]); if (Math.abs(d) < 1e-7) continue;
        for (let j = Math.max(0, Math.ceil(Math.min(...y))); j <= Math.min(HY - 1, Math.floor(Math.max(...y))); j++) for (let i = Math.max(0, Math.ceil(Math.min(...x))); i <= Math.min(HX - 1, Math.floor(Math.max(...x))); i++) {
          const a = ((y[1] - y[2]) * (i - x[2]) + (x[2] - x[1]) * (j - y[2])) / d, b = ((y[2] - y[0]) * (i - x[2]) + (x[0] - x[2]) * (j - y[2])) / d, c = 1 - a - b; if (a < -1e-4 || b < -1e-4 || c < -1e-4) continue;
          const o2 = j * HX + i; hull[o2] = Math.max(hull[o2], a * z[0] + b * z[1] + c * z[2]);
        }
      }
    }
    for (let i = 0; i < HX; i++) for (let j = 1; j < HY; j++) if (j / HY * Y1 > 12 && hull[j * HX + i] < hull[(j - 1) * HX + i]) hull[j * HX + i] = hull[(j - 1) * HX + i];   // over the deck edge the outline carries straight up
    hullUpload();
  }
  function hullAt(x, y) { const i = Math.round((x - X0) / (X1 - X0) * HX - .5), j = clamp(Math.round(y / Y1 * HY - .5), 0, HY - 1); return i < 0 || i >= HX ? 0 : hull[j * HX + i] }

  // ---------------------------------------------------------------- water: rings about the camera, close together near it and out to the horizon
  const RINGS = 300, SEG = 400;
  const water = new T.Mesh((() => {
    const P = new Float32Array((RINGS + 1) * SEG * 3), I = []; let o = 0;
    for (let i = 0; i <= RINGS; i++) { const r = i === 0 ? 0 : .35 * Math.pow(FAR / .35, Math.pow(i / RINGS, .82)); for (let j = 0; j < SEG; j++) { const a = (j + (i % 2) / 2) / SEG * TAU; P[o++] = Math.cos(a) * r; P[o++] = r; P[o++] = Math.sin(a) * r } }
    for (let i = 0; i < RINGS; i++) for (let j = 0; j < SEG; j++) { const a = i * SEG + j, b = i * SEG + (j + 1) % SEG, c = a + SEG, d = b + SEG; i % 2 ? I.push(a, d, c, a, b, d) : I.push(a, b, c, b, d, c) }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setIndex(I); return g;
  })(), new T.ShaderMaterial({side: T.DoubleSide, fog: false,
    uniforms: {...sky, ...wave, ...shared, uHull: {value: hullTex}, uCentre: {value: new T.Vector2()}, uLevel: {value: LEVEL}, uInset: {value: .03}, uWind: {value: 0}, uFlow: {value: new T.Vector2()}, uBlow: {value: new T.Vector2(1, 0)}, uTravel: {value: 0}},
    vertexShader: WAVE_GLSL + /* glsl */`
      uniform vec2 uCentre; uniform float uLevel; varying vec2 vP; varying vec3 vW; varying float vH;
      // the ship's own waves: a crest thrown off each bow, trailing away at Kelvin's angle, and a stern rise
      float own(vec2 p){ float s = 63. - p.x; if (s < -6.) return 0.; float w = 6.8 * (1. - exp(-max(s, 0.) / 8.)), d = abs(p.y) - w - max(s, 0.) * .20;
        float y = 1.15 * smoothstep(-6., 5., s) * exp(-max(s, 0.) / 42.) * exp(-d * d / pow(1.6 + max(s, 0.) * .075, 2.)); d += 9. + s * .05; y += .4 * smoothstep(14., 40., s) * exp(-s / 90.) * exp(-d * d / pow(2.5 + s * .06, 2.));
        float a = s - 128.; if (a > 0.) y += .45 * exp(-a / 130.) * cos(a * .40) * exp(-p.y * p.y / pow(9. + a * .22, 2.)); return y; }
      void main(){ vec2 p = position.xz + uCentre; float r = position.y; vec3 d = vec3(0.);
        for (int i = 0; i < ${N}; i++) { vec4 w = uW[i]; float f = smoothstep(2.2, 5., 6.28318 / w.z / (r * .024 + .01)); if (f <= 0.) continue; float t = w.z * dot(w.xy, p) + uP[i].x; d.y += f * w.w * sin(t); d.xz += f * uP[i].y * w.w * w.xy * cos(t); }
        d.y += own(p); vP = p; vH = d.y; vW = vec3(p.x + d.x, uLevel + d.y, p.y + d.z); gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.); }`,
    fragmentShader: SKY + WAVE_GLSL + /* glsl */`
      uniform mat4 uShipInv; uniform sampler2D uHull; uniform float uInset, uWind, uTravel, uUnder, uLevel; uniform vec2 uFlow, uBlow; uniform vec3 uAmb, uDeep, uKey, uKeyCol; varying vec2 vP; varying vec3 vW; varying float vH;
      float halfAt(vec3 q){ vec2 u = vec2((q.x - ${X0.toFixed(1)}) / ${(X1 - X0).toFixed(1)}, clamp(q.y / ${Y1.toFixed(1)}, .01, .99)); return u.x < 0. || u.x > 1. ? 0. : texture2D(uHull, u).r; }
      void main(){
        vec3 q = (uShipInv * vec4(vW, 1.)).xyz; float hb = halfAt(q), off = abs(q.z) - hb; if (hb > .06 && off < -uInset) discard;
        vec3 v = cameraPosition - vW; float dist = length(v); v /= dist; float fw = max(length(dFdx(vP)), length(dFdy(vP)));
        // slope and crowding of the surface, wave by wave, dropping those too fine for a pixel
        float sx = 0., sz = 0., jac = 1., lost = 0.;
        for (int i = 0; i < ${N}; i++) { vec4 w = uW[i]; float t = w.z * dot(w.xy, vP) + uP[i].x, f = smoothstep(2., 6., 6.28318 / w.z / fw), ka = w.z * w.w; lost += (1. - f) * ka * ka * .5; float c = ka * cos(t) * f; sx += c * w.x; sz += c * w.y; jac -= uP[i].y * ka * sin(t) * f; }
        vec2 m = vP + vec2(uTravel, 0.), b = uBlow, l = vec2(-b.y, b.x); vec2 wp = vec2(dot(m, b), dot(m, l));
        float rip = .05 + .012 * min(uWind, 16.), f1 = smoothstep(9., 2., fw), f2 = smoothstep(2.6, .6, fw), f3 = smoothstep(.7, .12, fw);
        vec2 s1 = texture2D(uTex, wp / 47. - uFlow * .021).rg - .5, s2 = texture2D(uTex, mat2(.8, .6, -.6, .8) * wp / 15.3 - uFlow * .055 + .3).rg - .5, s3 = texture2D(uTex, mat2(.35, -.94, .94, .35) * wp / 4.1 + uFlow * .12).rg - .5;
        vec2 rr = (s1 * f1 * 1.2 + mat2(.8, -.6, .6, .8) * s2 * f2 * 1.3 + mat2(.35, .94, -.94, .35) * s3 * f3 * .9) * rip * 2.4; rr = b * rr.x + l * rr.y; sx += rr.x; sz += rr.y;
        lost += rip * rip * (3. - f1 - f2 - f3) * .35;
        vec3 n = normalize(vec3(-sx, max(jac, .25), -sz)); bool below = !gl_FrontFacing; if (cameraPosition.y < vW.y && below) n = -n;
        if (uUnder > .5) { float up = pow(max(dot(-v, -n), 0.), 2.); gl_FragColor = vec4(mix(uDeep, uDeep * 3. + uAmb * .25 * up, exp(-dist * .012)), 1.); ${OUT} return; }

        // foam: breaking crests, wind streaks, the wash along the hull, the bow wave and the wake
        float cell = texture2D(uTex, m / 6.3 + rr * .1).a, cell2 = texture2D(uTex, m / 2.1 + .4).a, br = texture2D(uTex, m / 61.).b, lace = 1. - smoothstep(.12, .75, cell * .65 + cell2 * .35), far = smoothstep(.5, 5., fw); lace = mix(lace, .42, far);
        float wf = smoothstep(5., 24., uWind), crest = smoothstep(mix(.55, .97, wf), mix(.25, .55, wf), jac + (br - .5) * .3) * smoothstep(5., 9., uWind), foam = mix(smoothstep(1. - crest * 1.05, 1.28 - crest * .75, lace + (br - .5) * .3) * step(.01, crest), crest * .5, far) + crest * crest * .25;
        vec2 ws = wp + (texture2D(uTex, wp / 83.).ba - .5) * vec2(0., 14.) + (br - .5) * vec2(0., 20.); float st = texture2D(uTex, vec2(ws.x / 210., ws.y / 23.)).b * .6 + texture2D(uTex, vec2(ws.x / 71., ws.y / 7.3) + .5).b * .4; foam += smoothstep(14., 26., uWind) * smoothstep(.58, .78, st) * .45 * (.25 + lace) * (1. - .6 * far);
        float s = 63. - vP.x, az = abs(vP.y), edge = max(off, 0.);
        if (hb > .06 || (s > -4. && s < 135.)) { float d2 = hb > .06 ? edge : max(az - .5, 0.) + max(-s, 0.); float wash = exp(-d2 / (.35 + .5 * smoothstep(0., 30., s) + .010 * max(s, 0.))) * (.75 + .25 * sin(vP.x * .35 + uTime * 1.3)); foam += wash * (.45 + 1.1 * smoothstep(.3, .7, br)) * (.15 + 1.1 * lace) * smoothstep(-3., 2., s); }
        if (s > 0.) { float w = 6.8 * (1. - exp(-s / 8.)), d = az - w - s * .20, arm = exp(-d * d / pow(1.1 + s * .035, 2.)) * exp(-s / 40.) * 1.3; float inn = smoothstep(1., -2. - s * .1, d) * smoothstep(-.2, 1., az - w) * exp(-s / 34.) * .5; foam += (arm + inn * smoothstep(.25, .75, br) * 1.5) * (.1 + 1.25 * lace);
          float a = s - 127.; if (a > -3.) { float ww = 6.2 + max(a, 0.) * .045, bd = smoothstep(ww, ww * .55, az + (br - .5) * 5.); foam += bd * (exp(-max(a, 0.) / 26.) * 1.2 + .42 * exp(-a / 230.)) * (.2 + 1.1 * lace); } }
        foam = clamp(foam, 0., 1.);

        float nv = max(dot(n, v), 0.), rough = sqrt(lost) , fr = .02 + .98 * pow(1. - max(nv, rough * .55), 5.) / (1. + 9. * rough); fr = min(fr, 1.);
        vec3 r = reflect(-v, n); r.y = abs(r.y) + rough * .35; r = normalize(r); vec3 refl = sky(r, 0.);
        // the ship herself, mirrored and shading the water: a slab of black side and white house is enough
        float toShip = -sign(vP.y); float sd = az - 6.8;
        if (sd > -1. && dist < 900.) { vec2 rj = r.xz + (s1 + s2) * .12; float tz = toShip * rj.y; if (tz > .01) { float t = max(sd, .0) / tz, hx = vW.x + rj.x * t, hy = vW.y - uLevel + r.y * t; float e = .5 + t * .10, near = smoothstep(55., 12., sd); float on = smoothstep(-64. - e, -64. + e, hx) * smoothstep(63. + e, 63. - e, hx) * smoothstep(5.3 + e, 5.3 - e, hy), hs = smoothstep(-22. - e, -22. + e, hx) * smoothstep(6. + e, 6. - e, hx) * smoothstep(11. + e, 11. - e, hy); refl = mix(refl, uAmb * .75, hs * .8 * near); refl = mix(refl, uAmb * .035, on * .92 * near); } }
        float shade = 1.; { float tz = toShip * uKey.z; if (sd > -1. && tz > .02 && uKey.y > .02) { float t = max(sd, 0.) / tz, hx = vW.x + uKey.x * t, hy = uKey.y * t + vW.y - uLevel; shade = 1. - smoothstep(-65., -62., hx) * smoothstep(65., 61., hx) * smoothstep(6.4, 5.2, hy) * .9; } }

        float lift = clamp(vH * .16 + .35, 0., 1.4), back = pow(max(dot(-v, uKey), 0.), 3.);
        vec3 body = uDeep * (1. + .9 * lift) + (uAmb * .06 + uKeyCol * shade * (.012 + .10 * back * max(uKey.y + .15, 0.))) * vec3(.16, .72, .62) * lift * (1. - .5 * uCloud);
        body += uAmb * vec3(.10, .22, .21) * clamp(foam * 1.5, 0., 1.) * .5;
        vec3 c = mix(body, refl, fr);
        vec3 h = normalize(v + uKey); float al = .012 + rough * rough * 1.6 + .0008 * uWind, nh = max(dot(n, h), 0.), dn = nh * nh * (al * al - 1.) + 1.; c += uKeyCol * shade * min(al * al / (3.1416 * dn * dn), 60.) * (.02 + .98 * pow(1. - max(dot(v, h), 0.), 5.)) * .25 * max(uKey.y, 0.) / max(.12, max(nv, uKey.y));
        vec3 fc = (uAmb * .82 + uKeyCol * shade * max(dot(n, uKey), 0.) * .3) * (.72 + .28 * lace); c = mix(c, fc, foam * .93);
        float k = dist * uDens; k = 1. - exp(-k * k); k = max(k, smoothstep(6000., 26000., dist)); c = mix(c, haze(-v), k);
        gl_FragColor = vec4(c, 1.); ${OUT} }`}));
  water.frustumCulled = false; water.renderOrder = 5; group.add(water); const W = water.material.uniforms;

  // The ship's own wave pattern, as in the vertex shader.
  function own(x, z) {
    const s = 63 - x, p = Math.max(s, 0); if (s < -6 || s > 700 || Math.abs(z) > 160) return 0; const w = 6.8 * (1 - Math.exp(-p / 8)); let d = Math.abs(z) - w - p * .2;
    let y = 1.15 * smooth(-6, 5, s) * Math.exp(-p / 42) * Math.exp(-d * d / (1.6 + p * .075) ** 2); d += 9 + s * .05; y += .4 * smooth(14, 40, s) * Math.exp(-s / 90) * Math.exp(-d * d / (2.5 + s * .06) ** 2);
    const a = s - 128; return a > 0 ? y + .45 * Math.exp(-a / 130) * Math.cos(a * .4) * Math.exp(-z * z / (9 + a * .22) ** 2) : y;
  }
  // Same sum on the CPU: the surface height at a world point.
  function heightAt(x, z) {
    let px = x, pz = z, y = 0;
    for (let it = 0; it < 3; it++) { let dx = 0, dz = 0; y = 0; for (const w of WAVES) { if (w.a < 1e-4) continue; const t = w.k * (w.dx * px + w.dz * pz) + w.phase; y += w.a * Math.sin(t); const c = w.q * w.a * Math.cos(t); dx += w.dx * c; dz += w.dz * c } px = x - dx; pz = z - dz }
    return LEVEL + y + own(px, pz);
  }
  const rough = (x, z) => { let y = 0; for (const w of WAVES) if (w.len > 18) y += w.a * Math.sin(w.k * (w.dx * x + w.dz * z) + w.phase); return y };

  const spray = puffs(kit, 420, 2.6);

  // ---------------------------------------------------------------- ice
  function bergGeometry(r, h, seed, tabular) {
    const R = rng(seed), S = 72, rows = [-14, -1.5, 1.2, h * .35, h * .7, h - 1, h], P = [], C = [], I = [], lob = Array.from({length: 7}, (_, i) => [R() * .30 / (1 + i * .55), R() * TAU]), crack = Array.from({length: S}, () => R());
    const c1 = new T.Color(.80, .86, .90), c2 = new T.Color(.30, .55, .66), c3 = new T.Color(.93, .95, .96), top = a => tabular ? 0 : (Math.sin(a + lob[0][1]) * .28 + Math.sin(2 * a + lob[1][1]) * .18 - .1) * h;
    rows.forEach((y, k) => { for (let j = 0; j < S; j++) { const a = j / S * TAU; let q = 1; lob.forEach(([m, p], i) => q += m * Math.sin((i + 1) * a + p)); q += (crack[j] - .5) * .05; const inset = k === 2 ? .985 : k === 6 ? .985 : 1, u = clamp(y / h); P.push(Math.cos(a) * q * r * inset * (tabular ? 1 : 1 - .35 * u), y + (y > 2 ? top(a) * u : 0) + (k > 2 && k < 6 ? (crack[(j * 3) % S] - .5) * 2 : 0), Math.sin(a) * q * r * .62 * inset * (tabular ? 1 : 1 - .35 * u)); const c = c1.clone().lerp(k < 3 ? c2 : k > 4 ? c3 : c2, k < 3 ? .8 : k > 4 ? .8 : crack[j] > .8 ? .6 : crack[j] * .22); C.push(c.r, c.g, c.b) } });
    for (let k = 0; k < rows.length - 1; k++) for (let j = 0; j < S; j++) { const a = k * S + j, b = k * S + (j + 1) % S; I.push(a, a + S, b, b, a + S, b + S) }
    const n = P.length / 3; P.push(0, h + (tabular ? 1.5 : h * .05), 0); C.push(c3.r, c3.g, c3.b); const l = (rows.length - 1) * S; for (let j = 0; j < S; j++) I.push(l + j, n, l + (j + 1) % S);
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('color', new T.Float32BufferAttribute(C, 3)); g.setIndex(I); g.computeVertexNormals(); return g;
  }
  const bergs = [[190, 34, 1, 900, 760], [320, 42, 1, 2600, -1500], [95, 38, 0, 1500, -620], [140, 27, 1, -1200, 1100], [420, 46, 1, 5200, 2600], [70, 30, 0, 3400, 900], [250, 36, 1, -2600, -2100], [60, 22, 0, -500, -520]].map(([r, h, tab, x, z], i) => {
    const m = new T.Mesh(bergGeometry(r, h, 40 + i, tab), iceMat); m.position.set(x, LEVEL, z); m.rotation.y = i * 1.3; group.add(m); return {m, r, h, p: i * 2}; });
  const FLOES = 220, floes = new T.InstancedMesh((() => { const R = rng(5), S = 9, P = [], C = [], I = [], a = Array.from({length: S}, () => .75 + R() * .4); for (const [y, k, c] of [[-.5, .9, [.28, .52, .6]], [.12, 1, [.55, .72, .78]], [.42, .93, [.9, .93, .95]]]) for (let j = 0; j < S; j++) { const t = j / S * TAU; P.push(Math.cos(t) * a[j] * k, y, Math.sin(t) * a[j] * k); C.push(...c) }
    for (let k = 0; k < 2; k++) for (let j = 0; j < S; j++) { const p = k * S + j, q = k * S + (j + 1) % S; I.push(p, p + S, q, q, p + S, q + S) } P.push(0, .46, 0); C.push(.93, .95, .97); for (let j = 0; j < S; j++) I.push(2 * S + j, 3 * S, 2 * S + (j + 1) % S);
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('color', new T.Float32BufferAttribute(C, 3)); g.setIndex(I); g.computeVertexNormals(); return g })(), iceMat, FLOES);
  floes.frustumCulled = false; group.add(floes);
  const field = Array.from({length: FLOES}, (_, i) => { const c = Math.floor(i / 22), s = Math.pow(rand(), 2) * 6 + .8, side = c % 2 ? 1 : -1; return {x: c * 190 - 950 + (rand() - .5) * 170, z: side * (70 + (c * 53 % 190) + rand() * 120 + s), s, r: rand() * 6, y: 0} });
  const mtx = new T.Matrix4(), qt = new T.Quaternion(), eu = new T.Euler(), sc = V();

  function waves(dt) {
    const wind = Math.sqrt(Math.max(.02, weather.sea ** 2 - weather.swell ** 2)), wp = TAU / (3.6 * Math.sqrt(wind) + 1.4); let e = 0;
    for (const w of WAVES) { const r = w.w / wp, s = Math.pow(w.w, -5) * Math.exp(-1.25 * r ** -4) * Math.pow(2.2, Math.exp(-((r - 1) ** 2) / .0128)); w.s = s * w.dw; e += w.s }
    const k = wind * wind / 16 / e; let steep = 0;
    WAVES.forEach((w, i) => {
      const old = i >= N - 5, sw = old ? weather.swell * weather.swell / 16 * [.18, .27, .27, .18, .10][i - N + 5] : 0, wa = w.s * k; let a = Math.sqrt(2 * (wa + sw)); a = Math.min(a, .17 / w.k); w.a += (a - w.a) * (dt ? 1 - Math.exp(-dt / 2) : 1);
      const th = old ? 2.0 + turn(weather.waveDir - 2.0) * wa / (wa + sw + 1e-9) + w.spread * .5 : weather.waveDir + w.spread; w.dx = Math.cos(th); w.dz = Math.sin(th);
      w.phase = (w.phase + (w.k * w.dx * SPEED - w.w) * dt) % TAU; steep += w.k * w.a;
    });
    const q = Math.min(1, .85 / Math.max(steep, .01)); WAVES.forEach((w, i) => { w.q = q; wave.uW.value[i].set(w.dx, w.dz, w.k, w.a); wave.uP.value[i].set(w.phase, q) });
  }

  // ---------------------------------------------------------------- how she rides: three damped springs chasing the water under the hull
  const ride = {heave: 0, pitch: 0, roll: 0, vh: 0, vp: 0, vr: 0, ar: 0, ah: 0, ap: 0}, XS = [-56, -42, -28, -14, 0, 14, 28, 42, 56], pivot = V(0, LEVEL, 0), frame = new T.Euler(0, 0, 0, 'ZXY');
  function motion(dt) {
    let sum = 0, px = 0, xx = 0, rz = 0, wt = 0;
    for (const x of XS) { const b = Math.max(.5, hullAt(x, LEVEL)), l = rough(x, -b), r = rough(x, b), m = (l + r + rough(x, 0)) / 3; sum += m * b; px += m * x * b; xx += x * x * b; rz += (r - l) / 2; wt += b }
    const h = sum / wt * .92, p = Math.atan(px / xx) * .95, r = -Math.atan(rz / XS.length / 6.6) * 1.7, step = (x, v, goal, T0, z) => { const w = TAU / T0; return w * w * (goal - x) - 2 * z * w * v };
    const n = Math.max(1, Math.ceil(dt / .02)), s = dt / n, lean = clamp(Math.sin(weather.windDir) * weather.gust ** 2 * .00012, -.09, .09), R = ride;
    for (let i = 0; i < n; i++) { R.ah = step(R.heave, R.vh, h, 7.4, .38); R.vh += R.ah * s; R.heave += R.vh * s; R.ap = step(R.pitch, R.vp, p, 7.0, .36); R.vp += R.ap * s; R.pitch += R.vp * s; R.ar = step(R.roll, R.vr, r + lean, 12.2, .10) - 1.6 * R.vr * Math.abs(R.vr); R.vr += R.ar * s; R.roll = clamp(R.roll + R.vr * s, -.42, .42) }
    frame.set(R.roll * calm, 0, R.pitch * calm); ship.quaternion.setFromEuler(frame); ship.position.copy(pivot).applyQuaternion(ship.quaternion).negate().add(pivot); ship.position.y += R.heave * calm; ship.updateMatrixWorld();
  }
  const settle = () => { for (let i = 0; i < 700; i++) { waves(.05); motion(.05) } };

  // ---------------------------------------------------------------- frame
  const bow = V(), prev = {y: 0, set: false}, tmp = V(); let bowDue = 0;
  /** Moves the waves, then the ship on them. */
  function before(dt) { if (!hullRead) readHull(); waves(dt); motion(dt) }
  /** Whether the camera is below the surface, once the ship has moved. Needs kit.eye. */
  function look() {
    const cp = kit.eye, lc = tmp.copy(cp).applyMatrix4(shared.uShipInv.value), hb = hullAt(lc.x, lc.y), inside = Math.abs(lc.z) < hb && lc.y > -.2 && lc.y < 14;
    W.uInset.value = inside ? -.06 : .03; const under = !inside && cp.y < heightAt(cp.x, cp.z) - .05; shared.uUnder.value = under ? 1 : 0; W.uCentre.value.set(cp.x, cp.z); return under;
  }
  function after(dt, {app, time}) {
    W.uWind.value = weather.wind; W.uTravel.value = (W.uTravel.value + SPEED * dt) % 4e5; W.uBlow.value.set(Math.cos(weather.waveDir), Math.sin(weather.waveDir)); W.uFlow.value.x += dt * (1 + weather.wind * .05); W.uFlow.value.y += dt * .13;
    // spray when the stem drives into a rising sea
    bow.set(63, LEVEL, 0).applyMatrix4(ship.matrixWorld); const dip = heightAt(65, 0) - bow.y, rise = prev.set ? (dip - prev.y) / Math.max(dt, .001) : 0; prev.y = dip; prev.set = true; bowDue -= dt;
    if (dt > 0 && bowDue <= 0 && rise > 1.7 && dip > .5) { bowDue = .05; const f = clamp((rise - 1.3) / 4); for (let i = 0; i < 5 + f * 12; i++) { const s = rand() < .5 ? -1 : 1, x = 63.6 - rand() * 7, p = V(x, 0, s * (hullAt(x, LEVEL + dip) + .6)); p.y = heightAt(p.x, p.z) + .3; spray.emit({p, v: V(-2 + rand() * 3, 4 + f * 9 * rand() + 2 * rand(), s * (2.5 + rand() * 4)), t: 0, life: 1.6 + rand() * 1.3, size: .7, shade: 1.75, alpha: 0, seed: rand(), g: .7 + rand() * 1.5}) } }
    spray.step(dt, (p, d) => { p.v.y -= 8.2 * d; const k = d * .9; p.v.x += (app.x - p.v.x) * k; p.v.z += (app.z - p.v.z) * k; p.p.addScaledVector(p.v, d); const u = p.t / p.life; p.size = .6 + p.g * Math.sqrt(u) * 1.7; p.alpha = .5 * Math.min(1, p.t * 9) * (1 - u) ** 1.3; return p.p.y > LEVEL - 3 });
    // ice
    for (const o of bergs) { const m = o.m; m.position.x -= SPEED * dt; m.position.y = LEVEL + Math.sin(time * .12 + o.p) * .3; if (m.position.x < -5200) { m.position.x += 11000 + rand() * 1500; m.position.z = (rand() < .5 ? -1 : 1) * (o.r * 1.4 + 330 + rand() * 2300) } }
    field.forEach((o, i) => { o.x -= SPEED * dt; if (o.x < -950) o.x += 1900; const h = heightAt(o.x, o.z), e = Math.max(2, o.s); eu.set(Math.atan((rough(o.x, o.z + e) - rough(o.x, o.z - e)) / (2 * e)) * .8, o.r, -Math.atan((rough(o.x + e, o.z) - rough(o.x - e, o.z)) / (2 * e)) * .8); mtx.compose(tmp.set(o.x, h, o.z), qt.setFromEuler(eu), sc.set(o.s, .6 + o.s * .22, o.s * .85)); floes.setMatrixAt(i, mtx) }); floes.instanceMatrix.needsUpdate = true;
  }
  return {before, look, after, heightAt, ride, settle() { waves(0); settle() }};
}
