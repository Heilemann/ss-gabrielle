// The water: waves, foam, the ship's own wash and wake, spray, ice, and how she rides.
//
// The sea is a sum of some tens of thousands of free waves, worked out on the graphics card by Fourier transform in four
// bands of length (swell, wind sea, chop, ripples). Each band tiles, but the tiles are of unrelated sizes and turned to
// unrelated angles, so their sum never visibly repeats. The two long bands are also summed here on the processor, wave by
// wave from the same table, so heightAt() gives the surface that is drawn.
// Foam is remembered: two sheets fixed to the water hold what has broken, and it spreads, thins and drifts astern.
import * as T from 'three';
import {SPEED, TAU, G, FAR, clamp, mix, smooth, turn, rng, table, OUT} from './sea-common.js';
import {SKY, AIR, airy} from './weather.js';

const N = 256, CYCLE = 1200;                 // samples across a tile; seconds before the wave clock comes round again
// The bands: tile size m, how far it is turned, longest and shortest wave carried m.
const BANDS = [[1733, .31, 900, 40], [291, 1.13, 40, 6.6], [48.7, 2.27, 6.6, 1.1], [8.1, .74, 1.1, .1]].map(([L, a, long, short]) => ({L, c: Math.cos(a), s: Math.sin(a), lo: TAU / long, hi: TAU / short}));
const STEM = 65.8, STERN = -60;                // where the waterline begins and ends, m along the ship

// Points on the water are given in the ship's frame. A tile's vec4 turns, scales and slides one onto the tile.
const TILE = /* glsl */`
vec2 tl(vec4 t, vec2 p){ return vec2(t.x * p.x - t.y * p.y, t.y * p.x + t.x * p.y) + t.zw; }`;

// How high each wave stands: a wind sea after JONSWAP, spread about the wind, and two trains of old swell.
const HEIGHTS = /* glsl */`
uniform float uWp, uAl, uDir, uTail; uniform vec4 uSwA, uSwB;
float fan(float a, float s){ float c = cos(a), h = .5 + .5 * c; return h <= 0. ? 0. : pow(h, s) * sqrt(s + .3) * .28209 * smoothstep(-.35, .1, c); }
float old(vec4 q, float w, float th){ float d = (w - q.x) / q.w; return q.y * exp(-.5 * d * d) * fan(th - q.z, 38.); }
float stand(vec2 k, float dk, float lo, float hi){
  float q = length(k); if (q < lo || q >= hi) return 0.;
  float w = sqrt(9.81 * q), th = atan(k.y, k.x), r = w / uWp, e = (r - 1.) / .09;
  float S = uAl * exp(-1.25 / (r * r * r * r)) * pow(2.2, exp(-.5 * e * e)) / (w * w * w * w * w) * (1. + uTail * smoothstep(1.5, 9., q));
  float P = S * fan(th - uDir, clamp(12. / (r * r), 1.5, 12.)) + old(uSwA, w, th) + old(uSwB, w, th);
  return sqrt(P * 9.81 / w / q) * dk; }`;
function standJS(p, kx, kz, dk) {
  const q = Math.hypot(kx, kz), w = Math.sqrt(9.81 * q), th = Math.atan2(kz, kx), r = w / p.wp, e = (r - 1) / .09, r2 = r * r;
  const fan = (a, s) => { const c = Math.cos(a), h = .5 + .5 * c; return h <= 0 ? 0 : Math.pow(h, s) * Math.sqrt(s + .3) * .28209 * smooth(-.35, .1, c) };
  const old = o => { const d = (w - o[0]) / o[3]; return d > 7 || d < -7 ? 0 : o[1] * Math.exp(-.5 * d * d) * fan(th - o[2], 38) };
  const S = p.al * Math.exp(-1.25 / (r2 * r2)) * Math.pow(2.2, Math.exp(-.5 * e * e)) / (w ** 5) * (1 + p.tail * smooth(1.5, 9, q));
  return Math.sqrt((S * fan(th - p.dir, clamp(12 / r2, 1.5, 12)) + old(p.swA) + old(p.swB)) * 9.81 / w / q) * dk;
}

// The ship's own waves close to: the crest that curls off each bow, the hollow at her shoulder, the lift under her counter.
// Beyond that the Kelvin pattern takes over, from a sheet worked out once.
const OWN = /* glsl */`
uniform sampler2D uKel; uniform float uBow;
float past(float s){ return .5 * (s + sqrt(s * s + 9.)); }      // metres behind the stem, easing in, so the crest rounds her bow instead of meeting in a point
float bowLine(vec2 p){ float q = max(past(${STEM.toFixed(1)} - p.x) - .6, 0.); return sqrt(p.y * p.y + .5) - 6.9 * (1. - exp(-q / 10.)) - .15 - q * .23; }
float bowWave(vec2 p){
  float s = ${STEM.toFixed(1)} - p.x; if (s < -5. || s > 150. || abs(p.y) > 60.) return 0.;
  float q = past(s), d = bowLine(p), w = mix(2. + q * .06, 1.95 + q * .05, smoothstep(-1., 1., d)), rise = smoothstep(-4.5, 5., s);
  float y = 1.2 * uBow * rise * exp(-q / 27.) * exp(-d * d / (w * w));
  float in1 = abs(p.y) - 6.6; y -= .42 * smoothstep(12., 32., s) * exp(-(s - 32.) * (s - 32.) / 420.) * exp(-max(in1, 0.) / 7.);
  float a = s - 126.; y += .55 * exp(-a * a / 60.) * exp(-p.y * p.y / 90.);
  return y; }
float own(vec2 p){ return bowWave(p) + textureLod(uKel, vec2((80. - p.x) / 1000., abs(p.y) / 180.), 0.).r; }`;

// Moving the surface: the three long bands and the ship's waves. sp is how far apart the points being moved are, in metres.
const MOVE = TILE + OWN + /* glsl */`
uniform sampler2D uD0, uD1, uD2; uniform vec4 uT0, uT1, uT2;
vec3 swell(vec2 p, float sp){ vec4 a = textureLod(uD0, tl(uT0, p), max(log2(sp * .3), 0.)) + textureLod(uD1, tl(uT1, p), max(log2(sp * 1.6), 0.)); return a.yxz; }
vec3 move(vec2 p, float sp){ vec3 a = swell(p, sp); if (sp < 1.8) a += textureLod(uD2, tl(uT2, p), max(log2(sp * 9.), 0.)).yxz * smoothstep(1.8, .9, sp); a.y += own(p); return a; }`;

const VERT = 'void main(){ gl_Position = vec4(position.xy, 0., 1.); }';

/** Runs one shader over a whole render target. */
function painter(renderer) {
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const mesh = new T.Mesh(g), scene = new T.Scene(), cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1); mesh.frustumCulled = false; scene.add(mesh);
  return (mat, target) => { const was = renderer.getRenderTarget(), clear = renderer.autoClear; mesh.material = mat; renderer.autoClear = false; renderer.setRenderTarget(target); renderer.render(scene, cam); renderer.setRenderTarget(was); renderer.autoClear = clear };
}
const work = (uniforms, fragmentShader) => new T.ShaderMaterial({glslVersion: T.GLSL3, uniforms, vertexShader: VERT, fragmentShader: 'precision highp int; precision highp sampler2D;\n' + fragmentShader, depthTest: false, depthWrite: false, toneMapped: false, fog: false});

// ------------------------------------------------------------------ the wave field
function createWaves(kit, paint) {
  const {weather} = kit, W4 = N * 4;
  const sheet = (w, h, o) => new T.WebGLRenderTarget(w, h, {format: T.RGBAFormat, type: T.FloatType, minFilter: T.NearestFilter, magFilter: T.NearestFilter, depthBuffer: false, generateMipmaps: false, ...o});
  // One random wave for every spot in every band: its phase, how lucky it is in height, and its frequency in whole turns per cycle.
  const seed = new Float32Array(W4 * N * 4), r = rng(20), modes = [];
  BANDS.forEach((b, c) => { const list = []; for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const n = x < N / 2 ? x : x - N, m = y < N / 2 ? y : y - N, k = Math.hypot(n, m) * TAU / b.L, o = (y * W4 + c * N + x) * 4, ph = r() * TAU, luck = .6 + .8 * r(), j = Math.round(Math.sqrt(G * k + 7.4e-5 * k ** 3) / TAU * CYCLE);
    seed[o] = Math.cos(ph) * luck; seed[o + 1] = Math.sin(ph) * luck; seed[o + 2] = j;
    if (c < 2 && k >= b.lo && k < b.hi) list.push([n, m, seed[o], seed[o + 1], j]);
  }
    if (c < 2) { const q = list.length, M = {q, n: new Int16Array(q), m: new Int16Array(q), re: new Float64Array(q), im: new Float64Array(q), j: new Int32Array(q), kx: new Float64Array(q), kz: new Float64Array(q), ux: new Float64Array(q), uz: new Float64Array(q), a: [new Float64Array(q), new Float64Array(q)], pr: new Float64Array(q), pi: new Float64Array(q), at: -1, b};
      list.forEach(([n, m, re, im, j], i) => { M.n[i] = n; M.m[i] = m; M.re[i] = re; M.im[i] = im; M.j[i] = j; const kx = (b.c * n + b.s * m) * TAU / b.L, kz = (-b.s * n + b.c * m) * TAU / b.L, k = Math.hypot(kx, kz); M.kx[i] = kx; M.kz[i] = kz; M.ux[i] = kx / k; M.uz[i] = kz / k }); modes.push(M) } });
  const seedTex = new T.DataTexture(seed, W4, N, T.RGBAFormat, T.FloatType); seedTex.needsUpdate = true;

  const band = {uL: {value: new T.Vector4(...BANDS.map(b => TAU / b.L))}, uC: {value: new T.Vector4(...BANDS.map(b => b.c))}, uS: {value: new T.Vector4(...BANDS.map(b => b.s))}, uLo: {value: new T.Vector4(...BANDS.map(b => b.lo))}, uHi: {value: new T.Vector4(...BANDS.map(b => b.hi))}};
  const AT = /* glsl */`uniform vec4 uL, uC, uS, uLo, uHi; int cas; ivec2 c, n; vec2 wave(){ c = ivec2(gl_FragCoord.xy); cas = c.x >> 8; n = ivec2(c.x & 255, c.y); vec2 f = vec2(n) - 256. * vec2(greaterThanEqual(n, ivec2(128))); return vec2(uC[cas] * f.x + uS[cas] * f.y, -uS[cas] * f.x + uC[cas] * f.y) * uL[cas]; }`;
  const heights = [sheet(W4, N), sheet(W4, N)], spec = {uWp: {value: 1}, uAl: {value: 0}, uDir: {value: 0}, uTail: {value: 0}, uSwA: {value: new T.Vector4()}, uSwB: {value: new T.Vector4()}};
  const heightMat = work({...band, ...spec, uSeed: {value: seedTex}}, HEIGHTS + AT + `uniform sampler2D uSeed; out vec4 o; void main(){ vec2 k = wave(); o = vec4(texelFetch(uSeed, c, 0).xy * stand(k, uL[cas], uLo[cas], uHi[cas]), 0., 1.); }`);
  // The spectrum at this instant, eight real fields packed in four complex ones: height, sideways shift, slopes, crowding.
  const pair = () => sheet(W4, N, {count: 2}), ping = [pair(), pair()];
  const nowMat = work({...band, uSeed: {value: seedTex}, uA: {value: null}, uB: {value: null}, uMix: {value: 0}, uClock: {value: 0}, uChop: {value: 1}}, AT + /* glsl */`
    uniform sampler2D uSeed, uA, uB; uniform float uMix, uClock, uChop; layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
    vec2 mul(vec2 a, vec2 b){ return vec2(a.x * b.x - a.y * b.y, a.x * b.y + a.y * b.x); }
    vec2 both(vec2 p, vec2 q){ return p + vec2(-q.y, q.x); }
    void main(){ vec2 k = wave(); float q = length(k); if (q < 1e-6) { o0 = o1 = vec4(0.); return; } ivec2 c2 = ivec2(cas * 256 + ((256 - n.x) & 255), (256 - n.y) & 255);
      vec2 a = mix(texelFetch(uA, c, 0).xy, texelFetch(uB, c, 0).xy, uMix), b = mix(texelFetch(uA, c2, 0).xy, texelFetch(uB, c2, 0).xy, uMix); float t = 6.2831853 * fract(texelFetch(uSeed, c, 0).z * uClock); vec2 e = vec2(cos(t), -sin(t));
      vec2 h = mul(a, e), g = mul(b, e); h = .5 * (h + vec2(g.x, -g.y)); vec2 ih = vec2(-h.y, h.x), u = k / q * uChop;
      o0 = vec4(both(h, ih * u.x), both(ih * u.y, -h * k.x * u.y)); o1 = vec4(both(ih * k.x, ih * k.y), both(-h * k.x * u.x, -h * k.y * u.y)); }`);
  // One step of the transform, four points at a time: four steps along, four down.
  const fftMat = work({uX: {value: null}, uY: {value: null}, uM: {value: 4}, uDown: {value: 0}, uBand: {value: 0}}, /* glsl */`
    uniform sampler2D uX, uY; uniform int uM, uDown, uBand; layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
    vec4 mul(vec4 a, vec2 w){ return vec4(a.x * w.x - a.y * w.y, a.x * w.y + a.y * w.x, a.z * w.x - a.w * w.y, a.z * w.y + a.w * w.x); }
    void main(){ ivec2 c = ivec2(gl_FragCoord.xy) + ivec2(uBand * 256, 0); int at = uDown == 1 ? c.y : c.x & 255, s = uM / 4, i = (at / uM) * s + at % s; ivec2 p = uDown == 1 ? ivec2(c.x, i) : ivec2((c.x & ~255) + i, c.y), d = uDown == 1 ? ivec2(0, 64) : ivec2(64, 0);
      float a = 6.2831853 * float(at % uM) / float(uM); vec2 w = vec2(cos(a), sin(a)), w2 = vec2(w.x * w.x - w.y * w.y, 2. * w.x * w.y), w3 = vec2(w2.x * w.x - w2.y * w.y, w2.x * w.y + w2.y * w.x);
      o0 = texelFetch(uX, p, 0) + mul(texelFetch(uX, p + d, 0), w) + mul(texelFetch(uX, p + 2 * d, 0), w2) + mul(texelFetch(uX, p + 3 * d, 0), w3);
      o1 = texelFetch(uY, p, 0) + mul(texelFetch(uY, p + d, 0), w) + mul(texelFetch(uY, p + 2 * d, 0), w2) + mul(texelFetch(uY, p + 3 * d, 0), w3); }`);
  // What the drawing reads, a pair for each band: [height, shift x, shift z, shear] and [slope x, slope z, crowding x, crowding z].
  const out = BANDS.map(() => sheet(N, N, {count: 2, type: T.HalfFloatType, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, generateMipmaps: true, anisotropy: 4}));

  const U = {uT0: {value: new T.Vector4()}, uT1: {value: new T.Vector4()}, uT2: {value: new T.Vector4()}, uT3: {value: new T.Vector4()}};
  out.forEach((o, i) => { U['uD' + i] = {value: o.textures[0]}; U['uS' + i] = {value: o.textures[1]} });
  const S = {time: 0, travel: 0, U, modes, out, chop: 1.1, tail: 0, mss: new T.Vector4()};

  // ---- the sea state. Heights are worked out for a new state a few hundred waves at a time, then the sea eases over to it.
  let cur = 0, ease = 1, job = null, last = null;
  function wanted() {
    const w = weather, wind = Math.sqrt(Math.max(.03, w.sea ** 2 - w.swell ** 2)), wp = TAU / (3.6 * Math.sqrt(wind) + 1.4), m0 = wind * wind / 16, sw = w.swell * w.swell / 16, dir = w.waveDir;
    const train = (T0, part, d) => { const f = TAU / T0, s = f * .07; return [f, sw * part / (s * 2.50663), d, s] };
    return {wp, al: 5 * wp ** 4 * m0 * .774, dir, tail: .35 + .05 * Math.min(w.wind, 20), swA: train(11.6, .6, 2.0), swB: train(8.4, .4, 2.75), key: [wind * 3, dir * 8, w.swell * 5, w.wind * .15]};
  }
  const same = (a, b) => a && b.key.every((v, i) => Math.abs(v - a.key[i]) < .08);
  function heightsFor(p, slot) {
    spec.uWp.value = p.wp; spec.uAl.value = p.al; spec.uDir.value = p.dir; spec.uTail.value = p.tail; spec.uSwA.value.set(...p.swA); spec.uSwB.value.set(...p.swB); paint(heightMat, heights[slot]); last = p;
  }
  function some(j, count) { while (count > 0 && j.b < 2) { const M = modes[j.b], a = M.a[1 - cur], dk = TAU / M.b.L, end = Math.min(M.q, j.i + count); count -= end - j.i; for (let i = j.i; i < end; i++) a[i] = standJS(j.p, M.kx[i], M.kz[i], dk); j.i = end; if (end === M.q) { j.b++; j.i = 0 } } return j.b === 2 }
  S.change = now => {
    const p = wanted(); if (now) { some({p, b: 0, i: 0}, 1e9); heightsFor(p, 1 - cur); cur = 1 - cur; ease = 1; job = null; modes.forEach(m => m.at = -1); return }
    if (!job && ease >= 1 && !same(last, p)) job = {p, b: 0, i: 0};
    if (job && some(job, 450)) { heightsFor(job.p, 1 - cur); job = null; ease = 0 }
  };
  S.step = dt => {
    S.time = (S.time + dt + CYCLE) % CYCLE; S.travel += SPEED * dt; if (ease < 1) { ease += dt / .7; if (ease >= 1) { cur = 1 - cur; ease = 1 } } S.stamp = (S.stamp ?? 0) + 1;
  };
  /** Slides a tile with the water; vx, vz is how far its pattern has drifted through the water. */
  S.tile = (v, L, c, s, vx = 0, vz = 0, half = 0) => { const x = S.travel - vx, z = -vz, f = q => q - Math.floor(q); return v.set(c / L, s / L, f((c * x - s * z) / L + half), f((s * x + c * z) / L + half)) };
  /** The graphics card's half of the work, once a frame. */
  S.draw = () => {
    BANDS.forEach((b, i) => S.tile(U['uT' + i].value, b.L, b.c, b.s, 0, 0, .5 / N));
    const u = nowMat.uniforms, f = fftMat.uniforms; u.uA.value = heights[cur].texture; u.uB.value = heights[1 - cur].texture; u.uMix.value = ease < 1 ? ease : 0; u.uClock.value = S.time / CYCLE; u.uChop.value = S.chop; paint(nowMat, ping[0]); let a = 0;
    for (let i = 0; i < 8; i++) { f.uX.value = ping[a].textures[0]; f.uY.value = ping[a].textures[1]; f.uM.value = 4 ** (i % 4 + 1); f.uDown.value = i > 3 ? 1 : 0; f.uBand.value = 0; if (i < 7) { a = 1 - a; paint(fftMat, ping[a]) } else for (let b = 0; b < 4; b++) { f.uBand.value = b; paint(fftMat, out[b]) } }
    const p = last; S.mss.set(...BANDS.map(b => { const lo = Math.max(b.lo, p.wp * p.wp / G); return b.hi <= lo ? 0 : p.al / G / G / 2 * Math.log(b.hi / lo) * (1 + p.tail * smooth(1.5, 9, (lo + b.hi) / 2)) }));
  };

  // ---- the same waves here
  const turns = CYCLE * .55 | 0, tc = new Float64Array(turns), ts = new Float64Array(turns); let turnAt = -1;
  function phasors(M) {
    if (M.at === S.stamp) return; M.at = S.stamp;
    if (turnAt !== S.stamp) { turnAt = S.stamp; const w = TAU * S.time / CYCLE; for (let j = 0; j < turns; j++) { tc[j] = Math.cos(w * j); ts[j] = Math.sin(w * j) } }
    const {q, re, im, j, pr, pi} = M, A = M.a[cur], B = M.a[1 - cur], e = ease < 1 ? ease : 0; for (let i = 0; i < q; i++) { const a = A[i] + (B[i] - A[i]) * e, c = tc[j[i]], s = ts[j[i]]; pr[i] = a * (re[i] * c + im[i] * s); pi[i] = a * (im[i] * c - re[i] * s) }
  }
  const K = 48, nc = new Float64Array(2 * K + 1), ns = new Float64Array(2 * K + 1), mc = new Float64Array(2 * K + 1), ms = new Float64Array(2 * K + 1), sum = [0, 0, 0];
  function powers(a, c, s) { for (let i = -K; i <= K; i++) { c[i + K] = Math.cos(a * i); s[i + K] = Math.sin(a * i) } }
  function at(M, x, z) { const b = M.b, w = TAU / b.L; x += S.travel; powers((b.c * x - b.s * z) * w % TAU, nc, ns); powers((b.s * x + b.c * z) * w % TAU, mc, ms) }
  function add(M, x, z) {
    phasors(M); at(M, x, z); const {q, n, m, pr, pi, ux, uz} = M; let h = 0, dx = 0, dz = 0;
    for (let i = 0; i < q; i++) { const a = n[i] + K, b = m[i] + K, c = nc[a] * mc[b] - ns[a] * ms[b], s = nc[a] * ms[b] + ns[a] * mc[b]; h += pr[i] * c - pi[i] * s; const v = pr[i] * s + pi[i] * c; dx -= v * ux[i]; dz -= v * uz[i] }
    sum[0] += h; sum[1] += dx * S.chop; sum[2] += dz * S.chop;
  }
  /** Height above the still level at a point of the surface, found by stepping back along the sideways shift. */
  S.height = (x, z, own) => { let px = x, pz = z; for (let i = 0; i < 4; i++) { sum[0] = sum[1] = sum[2] = 0; add(modes[0], px, pz); add(modes[1], px, pz); if (i < 3) { px = x - sum[1]; pz = z - sum[2] } } return sum[0] + own(px, pz) };
  /** Sums the swell band against ready-made weights: how the whole hull answers it. weights is [re, im] arrays. */
  S.answer = (weights, res) => {
    const M = modes[0]; phasors(M); at(M, 0, 0); const {q, n, m, pr, pi} = M; res.fill(0);
    for (let i = 0; i < q; i++) { const a = n[i] + K, b = m[i] + K, c = nc[a] * mc[b] - ns[a] * ms[b], s = nc[a] * ms[b] + ns[a] * mc[b], x = pr[i] * c - pi[i] * s, y = pr[i] * s + pi[i] * c; for (let w = 0; w < 3; w++) res[w] += x * weights[w][0][i] - y * weights[w][1][i] }
    return res;
  };
  return S;
}

// ------------------------------------------------------------------ the pattern foam breaks up into
/** A tiling sheet. Red: the order in which foam gives way as it thins, evenly spread from 0 to 1, last along the threads between bubbles. Green: grain. Blue: broad patches. */
function foamSheet() {
  const S = 512, r = rng(31), size = S * S, A = new Uint8Array(size * 4), v = new Float32Array(size);
  const noise = c => { const g = Float32Array.from({length: c * c}, r); return (u, w) => { const x = u * c, y = w * c, i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j, s = a * a * (3 - 2 * a), t = b * b * (3 - 2 * b), i0 = ((i % c) + c) % c, i1 = (i0 + 1) % c, j0 = (((j % c) + c) % c) * c, j1 = (j0 + c) % (c * c); return mix(mix(g[j0 + i0], g[j0 + i1], s), mix(g[j1 + i0], g[j1 + i1], s), t) } };
  const cells = c => { const p = Float32Array.from({length: c * c * 2}, r); return (u, w) => { const x = u * c, y = w * c, i = Math.floor(x), j = Math.floor(y); let d1 = 9, d2 = 9; for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) { const o = ((((j + b) % c) + c) % c * c + (((i + a) % c) + c) % c) * 2, dx = i + a + p[o] - x, dy = j + b + p[o + 1] - y, d = Math.sqrt(dx * dx + dy * dy); if (d < d1) { d2 = d1; d1 = d } else if (d < d2) d2 = d } return d2 - d1 } };
  const n1 = noise(4), n2 = noise(9), n3 = noise(21), n4 = noise(47), n5 = noise(120), c1 = cells(9), c2 = cells(23), c3 = cells(58);
  for (let y = 0, o = 0; y < S; y++) for (let x = 0; x < S; x++, o++) {
    const u = x / S, w = y / S, a = n2(u, w), b = n3(u, w), du = u + (a - .5) * .07 + (b - .5) * .028, dw = w + (n2(w, u) - .5) * .07 + (n3(w, u) - .5) * .028, big = n1(u, w) * .5 + a * .3 + b * .2;
    const t = Math.exp(-c1(du, dw) * 4.2) * .5 + Math.exp(-c2(du, dw) * 3.6) * .32 + Math.exp(-c3(du, dw) * 3) * .16, g = n4(u, w) * .5 + n5(u, w) * .5; v[o] = t * (.55 + .9 * big) + big * .55 + g * .10; A[o * 4 + 1] = 255 * g; A[o * 4 + 2] = 255 * clamp((big - .5) * 1.7 + .5); A[o * 4 + 3] = 255;
  }
  const order = v.slice().sort(), knots = Array.from({length: 65}, (_, i) => order[Math.min(size - 1, Math.round(i / 64 * size))]); for (let o = 0; o < size; o++) { let a = 0, b = 64; while (b - a > 1) { const m = (a + b) >> 1; knots[m] <= v[o] ? a = m : b = m } A[o * 4] = 255 * clamp((a + (v[o] - knots[a]) / Math.max(1e-6, knots[b] - knots[a])) / 64) }
  const t = new T.DataTexture(A, S, S, T.RGBAFormat); t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}

// ------------------------------------------------------------------ the wake far out
/** Kelvin's pattern for a ship at her speed: a steady sum over all headings of the waves that keep station with her, one set from the bow and one from the stern. Drawn once, then read back once so the processor has it too. */
function kelvin(renderer, paint) {
  const W = 1024, H = 256, t = new T.WebGLRenderTarget(W, H, {type: T.HalfFloatType, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: false, generateMipmaps: false});
  const m = work({}, /* glsl */`out vec4 o;
    float set(float X, float Y){ if (X < 0.) return 0.; float k0 = 9.81 / ${(SPEED * SPEED).toFixed(3)}, y = 0.; for (int i = 0; i < 640; i++) { float u = (float(i) - 319.5) / 319.5 * 2.2, q = 1. + u * u; y += exp(-k0 * q * 1.35) * sqrt(q) * cos(k0 * sqrt(q) * (X + Y * u)); } return y * 4.4 / 640. * smoothstep(0., 9., X) * exp(-X / 420.); }
    float ship(vec2 p){ return .62 * set(${STEM.toFixed(1)} - p.x, abs(p.y)) - .50 * set(${STERN.toFixed(1)} - p.x, abs(p.y)); }
    void main(){ vec2 p = vec2(80. - gl_FragCoord.x / ${W}. * 1000., gl_FragCoord.y / ${H}. * 180.); float e = smoothstep(180., 150., p.y) * smoothstep(-920., -780., p.x), h = ship(p), d = .4; o = vec4(h, (ship(p + vec2(d, 0.)) - h) / d, (ship(p + vec2(0., d)) - h) / d, 1.) * e; }`);
  paint(m, t); const raw = new Uint16Array(W * H * 4), a = new Float32Array(W * H); renderer.readRenderTargetPixels(t, 0, 0, W, H, raw); for (let i = 0; i < a.length; i++) a[i] = T.DataUtils.fromHalfFloat(raw[i * 4]); m.dispose();
  return {texture: t.texture, at(x, z) { const u = clamp((80 - x) / 1000 * W - .5, 0, W - 1.001), v = clamp(Math.abs(z) / 180 * H - .5, 0, H - 1.001), i = u | 0, j = v | 0, o = j * W + i; return mix(mix(a[o], a[o + 1], u - i), mix(a[o + W], a[o + W + 1], u - i), v - j) }};
}

// ------------------------------------------------------------------ foam: what has broken, remembered
// Two square sheets fixed to the water and wrapping round, one wide and one fine. Each frame a spot fades, spreads and catches what breaks there now.
// Red: a crest breaking. Green: the lace it leaves. Blue: air churned deep by the ship. Alpha: the ship's own foam.
const WIDE = 1400, FINE = 250, FN = 1024;
function createFoam(kit, paint, S, hullTex, own) {
  const {tex, sky} = kit, opt = {type: T.HalfFloatType, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, generateMipmaps: true, depthBuffer: false, anisotropy: 4};
  const level = (size, mid) => ({size, mid, a: new T.WebGLRenderTarget(FN, FN, opt), b: new T.WebGLRenderTarget(FN, FN, opt), due: 0}), wide = level(WIDE, -250), fine = level(FINE, 0);
  const u = {...S.U, ...own, uTex: {value: tex}, uTime: sky.uTime, uHull: {value: hullTex}, uPrev: {value: null}, uSize: {value: 1}, uMid: {value: 0}, uGone: {value: 0}, uDt: {value: 0}, uBreak: {value: .5}, uSig: {value: .1}, uLast: {value: 8}, uBlow: {value: new T.Vector2(1, 0)}, uGale: {value: 0}, uTGust: {value: new T.Vector4()}, uTStreak: {value: new T.Vector4()}, uSlam: {value: 1}};
  const m = work(u, TILE + OWN + /* glsl */`
    uniform sampler2D uPrev, uTex, uHull, uS0, uS1, uS2; uniform vec4 uT0, uT1, uT2, uTGust, uTStreak; uniform vec2 uBlow; uniform float uTime, uSize, uMid, uGone, uDt, uSig, uBreak, uLast, uGale, uSlam; out vec4 o;
    void main(){
      vec2 uv = gl_FragCoord.xy / ${FN}.; float S = uSize, px = S / ${FN}.; vec2 p = uv * S; p.x -= uGone; p.x += S * floor((.5 * S + uMid - p.x) / S); p.y -= S * floor(p.y / S + .5);
      vec4 was = textureLod(uPrev, uv, 0.); vec2 w = uBlow / ${FN}., l = vec2(-w.y, w.x);
      vec4 along = textureLod(uPrev, uv + w * 1.3, 0.) + textureLod(uPrev, uv - w * 1.3, 0.), across = textureLod(uPrev, uv + l * 1.3, 0.) + textureLod(uPrev, uv - l * 1.3, 0.);
      float d1 = clamp(uDt * .16 / (px * px), 0., .2), d2 = d1 * mix(1., .25, uGale); was += (along - 2. * was) * d1 * mix(1., 3., uGale) * .5 + (across - 2. * was) * d2 * .5;
      // crests: the surface folding on itself, more readily under a gust
      float lod = log2(px); vec2 g = textureLod(uS0, tl(uT0, p), max(lod - 2.76, 0.)).zw + textureLod(uS1, tl(uT1, p), max(lod - .19, 0.)).zw + textureLod(uS2, tl(uT2, p), max(lod + 2.4, 0.)).zw * .55;
      float J = (1. + g.x) * (1. + g.y), gust = texture(uTex, tl(uTGust, p)).b, streak = texture(uTex, tl(uTStreak, p) * vec2(1., 9.)).b, brk = 1. - smoothstep(uBreak - uSig, uBreak + uSig * .2, J + (.5 - gust) * uSig * 2.2);
      was.r = max(was.r * exp(-uDt / .8), brk); was.g = max(was.g * exp(-uDt / (uLast * mix(1., .35 + 1.5 * smoothstep(.35, .7, streak), uGale))), was.r * .85);
      was.g += uDt * uGale * .022 * smoothstep(.54, .74, streak);                    // and the wind draws what is left into long streaks
      // the ship
      was.b *= exp(-uDt / 110.); was.a *= exp(-uDt / mix(6., 28., clamp(was.b * 1.6, 0., 1.)));
      if (p.x > 90.) was.ba = vec2(0.);
      float s = ${STEM.toFixed(1)} - p.x, az = abs(p.y);
      if (s > -4. && s < 150. && az < 60.) {
        float hb = texture(uHull, vec2((p.x + 68.) / 136., 7.187 / 15.5)).r, e = az - hb, n = texture(uTex, vec2(p.x * .021 + uTime * .21, p.y * .03 + uTime * .05)).b, n2 = texture(uTex, vec2(p.x * .09 - uTime * .31, p.y * .11 + sign(p.y) * .3)).b, q = max(s, 0.), d = bowLine(p) + (n2 - .5) * (.6 + q * .05);
        float line = exp(-pow((d + .15) / (.85 + q * .04), 2.)) * smoothstep(-2.5, -.5, s) * exp(-q / 24.), curl = smoothstep(.34, .62, n * .55 + n2 * .45 + .30 * exp(-q / 9.) + .10 * (uSlam - 1.));
        was.a += uDt * line * curl * 3.2 * uSlam;
        float in1 = smoothstep(.3, -1.5, d) * smoothstep(-.3, .4, e) * exp(-q / 20.); was.a += uDt * in1 * smoothstep(.5, .75, n2) * .7 * uSlam;
        if (s < 126.) { float side = exp(-max(e, 0.) / (.28 + .007 * q)) * smoothstep(-.6, 0., e); was.a += uDt * side * smoothstep(2., 9., s) * smoothstep(.42, .72, n * .6 + n2 * .4) * .5; was.b += uDt * side * .22 * q / 128.; }
        float a = s - 126.; if (a > -1.) { float race = exp(-pow(az / 3.1, 2.)) * smoothstep(-1., 3., a) * (1. - smoothstep(9., 17., a)); was.a += uDt * race * (.7 + 1.8 * smoothstep(.3, .7, n2)); was.b += uDt * race * 1.7; float rim = exp(-pow((az - 5.2) / 1.1, 2.)) * smoothstep(-1., 2., a) * (1. - smoothstep(6., 13., a)); was.a += uDt * rim * 1.6 * smoothstep(.4, .7, n); }
      }
      o = clamp(was, 0., 1.); }`);
  return {wide, fine, u, step(dt, now) {
    for (const [i, L] of [wide, fine].entries()) { L.due += dt; if (!now && (S.stamp & 1) !== i) continue; u.uPrev.value = L.a.texture; u.uSize.value = L.size; u.uMid.value = L.mid; u.uGone.value = S.travel % L.size; u.uDt.value = L.due; L.due = 0; paint(m, L.b); [L.a, L.b] = [L.b, L.a] }
  }};
}

export function createWater(kit) {
  const {ship, renderer, nav, group, tex, rand, V, LEVEL, calm, sky, shared, weather, iceMat} = kit;
  const paint = painter(renderer), S = createWaves(kit, paint), kel = kelvin(renderer, paint), foamTex = {value: foamSheet()};
  const bowU = {uKel: {value: kel.texture}, uBow: {value: 1}};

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

  // ---------------------------------------------------------------- her likeness from the side, for the mirror and the shadow on the water
  const SIDE = [72, 41], side = new T.WebGLRenderTarget(1024, 292, {type: T.HalfFloatType, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, generateMipmaps: true});
  function drawSide() {
    const cam = new T.OrthographicCamera(-SIDE[0], SIDE[0], SIDE[1], 0, .1, 60), scene = new T.Scene(), plain = new Map(), put = [], cc = renderer.getClearColor(new T.Color()), ca = renderer.getClearAlpha(), was = renderer.getRenderTarget();
    const flat = m => { if (!plain.has(m)) plain.set(m, new T.MeshBasicMaterial({map: m.map ?? null, color: m.color ?? new T.Color(1, 1, 1), vertexColors: !!m.vertexColors, side: T.DoubleSide, fog: false, toneMapped: false})); return plain.get(m) };
    cam.position.set(0, 0, 30).applyMatrix4(ship.matrixWorld); cam.quaternion.copy(ship.quaternion);
    ship.traverse(o => { if (o.isMesh && !o.isInstancedMesh && o.visible && !o.material.isShaderMaterial && !(o.material.transparent && o.material.opacity < .5)) put.push([o, o.material]) }); for (const [o] of put) { o.material = Array.isArray(o.material) ? o.material.map(flat) : flat(o.material); scene.children.push(o) }
    scene.matrixWorldAutoUpdate = false; cam.updateMatrixWorld(); for (const [o] of put) o.matrixAutoUpdate && o.updateWorldMatrix(true, false);
    renderer.setRenderTarget(side); renderer.setClearColor(0, 0); renderer.clear(); renderer.render(scene, cam); renderer.setRenderTarget(was); renderer.setClearColor(cc, ca);
    for (const [o, m] of put) o.material = m; scene.children.length = 0; plain.forEach(m => m.dispose());
  }

  // ---------------------------------------------------------------- what every wet thing shares
  const tiles = {uTGust: {value: new T.Vector4()}, uTGust2: {value: new T.Vector4()}, uTStreak: {value: new T.Vector4()}, uTF1: {value: new T.Vector4()}, uTF2: {value: new T.Vector4()}, uTR: {value: new T.Vector4()}};
  const memory = createFoam(kit, paint, S, hullTex, bowU); memory.u.uTGust = tiles.uTGust; memory.u.uTStreak = tiles.uTStreak;
  const wet = {...sky, ...shared, ...kit.air, ...S.U, ...bowU, ...tiles, uFoam: foamTex, uWide: {value: null}, uFine: {value: null}, uGone: {value: new T.Vector2()}, uLevel: {value: LEVEL}, uWind: {value: 0}, uRain: {value: 0}, uSnow: {value: 0}, uBlow: {value: new T.Vector2(1, 0)}, uHs: {value: 1}, uMss: {value: S.mss}, uApp: {value: V()}};

  // ---------------------------------------------------------------- water: square grids round the camera, one inside the other, each twice as coarse as the last
  // Every corner stays at a fixed point of the plane while the camera moves over it, or the crests would shimmer. Towards its rim a grid
  // melts into the next one, so nothing jumps when they shift along. Cut in quarters, to leave out what is behind the eye.
  const HALF = 96, CELL = .12, STEPS = 13;
  const quarter = (sx, sz) => {
    const P = [], I = []; for (let k = 0; k < STEPS; k++) { const id = new Map(), hole = k ? HALF / 2 - 4 : 0, at = (i, j) => { const q = i * 1000 + j; if (!id.has(q)) { id.set(q, P.length / 3); P.push(i * sx, k, j * sz) } return id.get(q) };
      for (let i = 0; i < HALF; i++) for (let j = 0; j < HALF; j++) { if (i < hole && j < hole) continue; const a = at(i, j), b = at(i + 1, j), c = at(i, j + 1), d = at(i + 1, j + 1); if (sx === sz) I.push(a, c, d, a, d, b); else I.push(a, b, c, b, d, c) } }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(P), 3)); g.setIndex(I); return g;
  };
  const water = new T.Mesh(new T.BufferGeometry(), new T.ShaderMaterial({side: T.DoubleSide, fog: false,
    uniforms: {...wet, uHull: {value: hullTex}, uSide: {value: side.texture}, uCentre: {value: new T.Vector2()}, uInset: {value: .03}},
    vertexShader: MOVE + /* glsl */`
      uniform vec2 uCentre; uniform float uLevel; varying vec2 vP; varying vec3 vW; varying float vH; flat varying vec3 vHole;
      vec2 home(float s){ return floor(uCentre / (2. * s) + .5) * 2. * s; }
      void main(){ float s = ${CELL} * exp2(position.y); vec2 g = position.xz, p = home(s) + g * s, far = abs(p - uCentre) / s;
        float w = clamp((max(far.x, far.y) - ${(HALF * .7).toFixed(1)}) / ${(HALF * .3 - 7).toFixed(1)}, 0., 1.); p -= mod(g, 2.) * s * w;
        vHole = position.y < .5 ? vec3(0., 0., -1.) : vec3(home(s * .5), s * ${(HALF / 2 - 1.5).toFixed(2)});
        vec3 d = move(p, distance(p, uCentre) * .017 + .08); vP = p; vH = d.y; vW = vec3(p.x + d.x, uLevel + d.y, p.y + d.z); gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.); }`,
    fragmentShader: SKY + AIR + TILE + OWN + /* glsl */`
      uniform mat4 uShipInv; uniform sampler2D uHull, uSide, uFoam, uWide, uFine, uS0, uS1, uS2, uS3; uniform float uInset, uWind, uUnder, uLevel, uRain, uSnow, uHs; uniform vec2 uGone, uBlow; uniform vec3 uAmb, uDeep, uKey, uKeyCol; uniform vec4 uT0, uT1, uT2, uT3, uTGust, uTGust2, uTF1, uTF2, uTR, uMss; varying vec2 vP; varying vec3 vW; varying float vH; flat varying vec3 vHole;
      float halfAt(vec3 q){ vec2 u = vec2((q.x - ${X0.toFixed(1)}) / ${(X1 - X0).toFixed(1)}, clamp(q.y / ${Y1.toFixed(1)}, .01, .99)); return u.x < 0. || u.x > 1. ? 0. : texture2D(uHull, u).r; }
      // what of the ship lies along a ray from the water: her colour, and how much of the view she fills
      vec4 shipAt(vec3 q, vec3 d, float blur){ if (q.z * d.z > -.0001) return vec4(0.); vec3 r = mat3(uShipInv) * d; float k = 1. / abs(r.z), z = abs(q.z), t = max(z - 6.5, 0.) * k; vec3 h = q + r * t; for (int i = 0; i < 2; i++) { t = max(z - min(halfAt(h), 6.8), 0.) * k; h = q + r * t; }
        if (h.y > 44. || abs(h.x) > 76.) return vec4(0.); return textureLod(uSide, vec2(h.x / ${(2 * SIDE[0]).toFixed(1)} + .5, max(h.y, 7.9) / ${SIDE[1].toFixed(1)}), clamp(log2(7.1 * (.4 + t * blur)), 0., 6.)); }
      // rings where raindrops land
      vec2 drops(vec2 p, float n){ vec2 c = floor(p), f = fract(p) - .5; float h = fract(sin(dot(mod(c, 97.) + n, vec2(12.99, 78.23))) * 43758.5), t = fract(uTime * 1.7 + h * 9.), h2 = fract(h * 91.7); f -= (vec2(h2, fract(h * 37.3)) - .5) * .5; float r = length(f) + 1e-4, x = (r - t * .42) * 26.; return f / r * cos(x) * exp(-x * x * .12) * (1. - t) * step(fract(h * 713.), uRain); }
      void main(){
        vec3 q = (uShipInv * vec4(vW, 1.)).xyz; float hb = halfAt(q), off = abs(q.z) - hb; if (hb > .06 && off < -uInset) discard;
        vec3 v = cameraPosition - vW; float dist = length(v); v /= dist; float fw = max(length(dFdx(vP)), length(dFdy(vP))); vec2 inn = abs(vP - vHole.xy); if (max(inn.x, inn.y) < vHole.z) discard;   // the finer grid is there
        // gusts darken the water in moving patches; between them it lies smoother
        float g1 = texture2D(uTex, tl(uTGust, vP)).b, g2 = texture2D(uTex, tl(uTGust2, vP)).b, gust = smoothstep(.28, .74, g1 * .62 + g2 * .38);
        vec4 F = texture2D(uWide, vec2(uGone.x + vP.x, vP.y) / ${WIDE.toFixed(1)}); { vec2 e = abs(vP); float near = (1. - smoothstep(95., 120., max(e.x, e.y))) * step(fw, 1.5); vec4 f = texture2D(uFine, vec2(uGone.y + vP.x, vP.y) / ${FINE.toFixed(1)}); F = mix(F, f, near); }
        F.ba *= (1. - smoothstep(-700., -930., vP.x)) * step(vP.x, 88.) * step(abs(vP.y), 300.); float churn = clamp(F.b, 0., 1.);
        float calmed = (1. - .55 * churn) * (1. - .45 * uSnow), fine = mix(.45, 1.35, gust) * calmed;
        vec4 s = texture2D(uS0, tl(uT0, vP)) + texture2D(uS1, tl(uT1, vP)) * mix(1., .75, churn) + (texture2D(uS2, tl(uT2, vP)) * mix(.75, 1.2, gust) * calmed + (texture2D(uS3, tl(uT3, vP)) * 1.25 + texture2D(uS3, tl(uT3, vP).yx * 4.) * vec4(.55, .55, 0., 0.) * (1. - smoothstep(.01, .06, fw))) * fine);
        vec2 sl = s.xy / max(1. + s.zw, .35);
        // how much slope is too fine for this pixel to show: it blurs the mirror instead
        vec4 shortest = vec4(40., 6.6, 1.1, .1), longest = vec4(400., 40., 6.6, 1.1), gone = clamp(log(max(fw * 2.2, 1e-4) / shortest) / log(longest / shortest), 0., 1.); float var = dot(uMss * vec4(1., 1., calmed, fine * fine), gone) + .00012 + .0009 * uRain + .004 * uRain * smoothstep(.01, .1, fw);
        if (vP.x < 80. && abs(vP.y) < 175.) sl += texture2D(uKel, vec2((80. - vP.x) / 1000., abs(vP.y) / 180.)).gb * vec2(1., sign(vP.y));
        if (abs(vP.y) < 45. && vP.x < 70. && vP.x > -88.) { float e = .22, h = bowWave(vP); sl += vec2(bowWave(vP + vec2(e, 0.)) - h, bowWave(vP + vec2(0., e)) - h) / e; }
        if (uRain > .02 && fw < .12) sl += (drops((vP + vec2(uGone.x, 0.)) * 2.6, 0.) + drops((vP + vec2(uGone.x, 0.)) * 4.1 + 7.3, 31.)) * .30 * (1. - smoothstep(.02, .12, fw));
        vec3 n = normalize(vec3(-sl.x, 1., -sl.y)); bool below = !gl_FrontFacing; if (cameraPosition.y < vW.y && below) n = -n;
        if (uUnder > .5) { float up = max(dot(-v, -n), 0.), win = smoothstep(.62, .74, up); vec3 light = uAmb * (.35 + .4 * win) + uKeyCol * .10 * pow(max(dot(refract(-v, n, 1.33), uKey), 0.), 24.); gl_FragColor = vec4(mix(uDeep * 1.6, mix(uDeep * 3., light * vec3(.55, .9, .88), .12 + .75 * win) * (1. - .5 * clamp(F.a + F.r, 0., 1.)), exp(-dist * .018)), 1.); ${OUT} return; }

        // foam: how much there is comes from memory, the shape it takes from the sheet of threads and bubbles
        vec2 warp = sl * .35; float p1 = texture2D(uFoam, tl(uTF1, vP + warp)).r; vec4 t2 = texture2D(uFoam, tl(uTF2, vP + warp * .5)); float far = smoothstep(.25, 3., fw), close = 1. - smoothstep(.006, .03, fw), p3 = texture2D(uFoam, tl(uTF2, vP + warp * .5) * 5. + .37).r, order = mix(mix(p1 * .62 + t2.r * .38, p1 * .42 + t2.r * .32 + p3 * .26, close), .5, far * .85), broad = texture2D(uFoam, tl(uTR, vP)).b;
        float much = 1. - (1. - F.r) * (1. - .62 * F.g * mix(.5, 1.3, broad)) * (1. - clamp(F.a, 0., 1.)); 
        float soft = .07 + .5 * far, foam = smoothstep(1. - soft, 1. + soft, order + much * (1. + soft) + .02) * smoothstep(0., .06, much), thick = clamp((order + much - 1.) * 2.2, 0., 1.);

        float nv = max(dot(n, v), .02), sig = sqrt(var), fr = .02 + .98 * pow(1. - nv, 5. * exp(-2.69 * sig)) / (1. + 22.7 * sig * sqrt(sig));
        vec3 r = reflect(-v, n); r.y = abs(r.y) + sig * .45; r = normalize(r); vec3 refl = sky(r, 0.), kside = vec3(0., 0., sign(q.z));
        float sd = abs(q.z) - 6.8, shade = 1.;
        if (dist < 1200. && sd > -7. && sd < 160.) {
          vec4 m = shipAt(q, r, .11 + sig * 1.2); refl = mix(refl, m.rgb / max(m.a, .01) * (uAmb * .62 + uKeyCol * .30 * max(dot(uKey, kside), 0.)) + uAmb * .012, m.a * (1. - smoothstep(25., 130., sd)));
          if (uKey.y > .02) shade = 1. - .92 * shipAt(q, uKey, .02).a; }

        // light from within: dark going down, green where it comes back through the thin tops of the waves and through churned water
        float top = clamp(vH / max(uHs * .55, .3), -1., 1.6), steep = clamp(length(sl) * 2.2, 0., 1.), thru = smoothstep(-.1, 1.3, top) * (.35 + .65 * steep), into = pow(max(dot(-v.xz, uKey.xz) / max(length(uKey.xz), .05), 0.), 3.) * (1. - .5 * uKey.y);
        vec3 body = mix(uDeep * vec3(.55, .74, .95), uDeep * vec3(.92, 1.02, .92), clamp(1. - nv * 1.05 + .25 * top, 0., 1.));
        body += (uAmb * (.045 + .05 * steep) + uKeyCol * shade * (.012 + .10 * into)) * vec3(.10, .48, .43) * thru * (1. - .55 * nv) * (1. - .35 * uCloud);
        body = mix(body, uAmb * vec3(.13, .36, .34) + uKeyCol * shade * vec3(.012, .035, .032), clamp(churn * .62 + .30 * much * (1. - foam), 0., .75));
        vec3 c = mix(body, refl, fr);
        // sun or moon on the water: how many of the small slopes in this pixel throw it at the eye
        vec3 h = normalize(v + uKey); vec2 z = -h.xz / max(h.y, .05) - sl; float sv = var + .0026 + .0022 * uRain, sp = exp(-dot(z, z) / (2. * sv)) / (6.2832 * sv) / (4. * pow(max(h.y, .05), 4.) * max(nv, .12)); c += uKeyCol * shade * min(sp, 45.) * (.02 + .98 * pow(1. - max(dot(v, h), 0.), 5.)) * smoothstep(-.01, .05, uKey.y);
        // foam is lit like snow, a little darker where it is thin
        vec3 fn = normalize(vec3(-sl.x * .7, 1., -sl.y * .7)); vec3 fc = (uAmb * (.86 + .12 * fn.y) + uKeyCol * shade * .30 * max(dot(fn, uKey), 0.)) * mix(vec3(.62, .72, .73), vec3(.96, .98, 1.), thick) * (.84 + .3 * t2.g * (1. - far)) * (1. - close * .28 * (1. - p3)); c = mix(c, fc, foam * mix(.55, .97, thick));
        float k = dist * uDens; k = 1. - exp(-k * k); k = max(k, smoothstep(6000., 26000., dist)); c = mix(c, haze(-v), k); { vec4 a = air(cameraPosition, -v * dist); c = c * a.a + a.rgb; }
        gl_FragColor = vec4(c, 1.); ${OUT} }`}));
  const quarters = [[1, 1], [1, -1], [-1, 1], [-1, -1]].map(([x, z]) => { const m = new T.Mesh(quarter(x, z), water.material); m.frustumCulled = false; m.renderOrder = 5; group.add(m); return {m, x, z} }), box = new T.Box3(), seen = new T.Frustum(), pv = new T.Matrix4(); const W = water.material.uniforms;

  // The ship's own waves here, as in OWN.
  function own(x, z) {
    let y = kel.at(x, z); const s = STEM - x, az = Math.abs(z); if (s < -5 || s > 150 || az > 60) return y;
    const p = .5 * (s + Math.sqrt(s * s + 9)), l = Math.max(p - .6, 0), d = Math.sqrt(z * z + .5) - 6.9 * (1 - Math.exp(-l / 10)) - .15 - l * .23, w = mix(2 + p * .06, 1.95 + p * .05, smooth(-1, 1, d)), a = s - 126;
    y += 1.2 * bowU.uBow.value * smooth(-4.5, 5, s) * Math.exp(-p / 27) * Math.exp(-d * d / (w * w)) - .42 * smooth(12, 32, s) * Math.exp(-((s - 32) ** 2) / 420) * Math.exp(-Math.max(az - 6.6, 0) / 7);
    return y + .55 * Math.exp(-a * a / 60) * Math.exp(-z * z / 90);
  }
  /** The surface height at a world point. */
  const heightAt = (x, z) => LEVEL + S.height(x, z, own);

  // ---------------------------------------------------------------- ice
  // One look for bergs, floes and brash: firn on top, clean blue in the cracks and where the sea has worn it, a wet band at the waterline.
  function iceLook(m, floe) {
    m.color = iceMat.color; m.onBeforeCompile = sh => {                                                          // the weather dims that colour at night
      Object.assign(sh.uniforms, {uTex: {value: tex}, uLevel: {value: LEVEL}, uIceAmb: shared.uAmb, uUnderI: shared.uUnder}, floe ? {...S.U, ...bowU, uGoneI: floe} : {});
      sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>\nattribute vec3 aI; varying vec3 vI, vOw, vOn; varying float vRise;${floe ? MOVE + FLOE : ''}`)
        .replace('#include <beginnormal_vertex>', floe ? 'float grow; vec3 flN; vec3 flP = floeAt(position, normal, flN, grow); vec3 objectNormal = flN;' : '#include <beginnormal_vertex>')
        .replace('#include <begin_vertex>', (floe ? 'vec3 transformed = flP; vOw = position * vec3(aF.z, 1., aF.z) + aF.w * 31.; vRise = position.y * aG.y;' : '#include <begin_vertex>\nvOw = position; vRise = (modelMatrix * vec4(position, 1.)).y - uLevel;').replace('uLevel', LEVEL.toFixed(3)) + ' vI = aI; vOn = normal;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vI, vOw, vOn; varying float vRise; uniform sampler2D uTex; uniform vec3 uIceAmb; uniform float uUnderI;
        vec4 tri(vec3 p, vec3 n){ vec3 w = pow(abs(n), vec3(4.)); w /= w.x + w.y + w.z; return texture2D(uTex, p.zy) * w.x + texture2D(uTex, p.xz) * w.y + texture2D(uTex, p.xy) * w.z; }`)
        .replace('#include <color_fragment>', `#include <color_fragment>
        vec3 on = normalize(vOn); float s1 = tri(vOw * ${floe ? 'vec3(.23)' : 'vec3(.027, .006, .027)'}, on).b, s2 = tri(vOw * ${floe ? 'vec3(.7)' : 'vec3(.085, .034, .085)'}, on).b, s3 = tri(vOw * ${floe ? 'vec3(2.3)' : 'vec3(.33, .25, .33)'}, on).b, rough1 = s1 * .5 + s2 * .3 + s3 * .2;
        float lie = texture2D(uTex, vec2(vOw.y * ${floe ? '.4' : '.021'} + s1 * .03, .37)).b, snow = smoothstep(.45, .8, on.y + (rough1 - .5) * .5) * vI.y, crackle = clamp(vI.x + smoothstep(.70, .84, s1) * ${floe ? '.25' : '.5'} * (1. - snow), 0., 1.), wet = 1. - smoothstep(.0, ${floe ? '.10' : '2.4'}, vRise + (s2 - .5) * ${floe ? '.1' : '1.6'}), sunk = smoothstep(.1, ${floe ? '-.5' : '-5.'}, vRise);
        vec3 ice = mix(vec3(.80, .865, .895), vec3(.66, .775, .84), smoothstep(.42, .70, lie) * .8); ice = mix(ice, vec3(.17, .46, .64), crackle * .85); ice = mix(ice, vec3(.90, .925, .945), snow); ice = mix(ice, vec3(.30, .55, .63), wet * .75); ice = mix(ice, vec3(.06, .30, .34), sunk); diffuseColor.rgb = ice * (.90 + .14 * s3 + .10 * s2) * diffuse;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(roughness, .22, wet * .8);')
        .replace('#include <normal_fragment_maps>', `{ float hgt = (s1 * ${floe ? '.14' : '4.2'} + s2 * ${floe ? '.05' : '1.1'} + s3 * ${floe ? '.012' : '.12'}) * (1. - .7 * snow) * (1. - .5 * wet); vec3 dx = dFdx(-vViewPosition), dy = dFdy(-vViewPosition), r1 = cross(dy, normal), r2 = cross(normal, dx); float det = dot(dx, r1); vec3 g = sign(det) * (dFdx(hgt) * r1 + dFdy(hgt) * r2); normal = normalize(abs(det) * normal - g); }`)
        .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += uIceAmb * diffuse * (vec3(.02, .16, .24) * crackle * (1. - snow) * .55 + vec3(.01, .13, .14) * wet * .5);');
    }; m.customProgramCacheKey = () => 'ice' + !!floe; return airy(m, kit);
  }
  const bergMat = iceLook(new T.MeshStandardMaterial({roughness: .82, metalness: 0, envMapIntensity: .8}));

  /** A berg: a cliff all round, cut back at the waterline and split by crevasses, with a snowfield (a tabular berg) or worn peaks on top. */
  function berg(r, h, seed, tabular) {
    const R = rng(seed), A = 260, P = [], I = [], D = [], g1 = Array.from({length: 512}, R), nz = (a, f, k) => { const x = ((a / TAU * f) % f + f) % f, i = Math.floor(x), t = x - i, s = t * t * (3 - 2 * t); return mix(g1[(i % f + k * 61) % 512], g1[((i + 1) % f + k * 61) % 512], s) };
    const lob = Array.from({length: 6}, (_, i) => [R() * .24 / (1 + i * .5), R() * TAU]), splits = Array.from({length: tabular ? 26 : 13}, () => [R() * TAU, (.35 + R()) * (tabular ? 5 : 3) / r, .3 + R() * .7]);
    const split = a => { let s = 0; for (const [p, w, d] of splits) { const x = Math.abs(turn(a - p)) / w; if (x < 1) s = Math.max(s, (1 - x) * d) } return s };
    // near a berg of any size the cliff steps in and out in slabs some metres wide
    const facet = a => { const f = Math.max(9, Math.round(r / 7)), x = ((a / TAU * f) % f + f) % f, i = Math.floor(x); return (g1[(i * 7 + 13) % 512] - .5) * 2 * Math.min(1, (x - i) * 9, (i + 1 - x) * 9) };
    const rim = a => { let q = 1; lob.forEach(([m, p], i) => q += m * Math.sin((i + 1) * a + p)); return r * q + (nz(a, 23, 1) - .5) * r * .10 + facet(a) * Math.min(5, r * .035) - split(a) * Math.min(14, r * .13) };
    const peaks = Array.from({length: 3}, (_, i) => [R() * TAU, .15 + R() * .4, .55 + R() * .45, .25 + R() * .25]);
    const lift = (a, q) => { if (tabular) return h * (.97 + .05 * nz(a, 5, 2) * q) + (1 - q * q) * 2.5 - split(a) * 5 * smooth(.8, 1, q); const x = Math.cos(a) * q, z = Math.sin(a) * q; let y = h * (.16 + .30 * mix(.5, nz(a, 7, 3), smooth(0, .6, q))); for (const [p, d, k, w] of peaks) { const e = Math.hypot(x - Math.cos(p) * d, z - Math.sin(p) * d); y = Math.max(y, h * k * Math.pow(Math.max(0, 1 - e / (w * 2.6)), 1.25)) } return y + (nz(a, 31, 4) - .5) * h * .13 * q * q };
    const sq = .66, rows = [[-60, .72], [-16, 1.02], [-5, 1.05], [-1.2, 1.015], [.5, .985], [2.2, .978], [3.6, .995], [.3, 0], [.5, 0], [.7, 0], [.86, 0], [1, 0]], face = 6, put = (a, rr, y, blue, snow) => { P.push(Math.cos(a) * rr, y, Math.sin(a) * rr * sq); D.push(blue, snow, 0) };
    rows.forEach(([y, k], n) => { for (let j = 0; j < A; j++) { const a = j / A * TAU, top = lift(a, 1), o = rim(a), up = n > face ? 3.6 + (top - 3.6) * y : Math.min(y, top * .3 + y * .4), lean = n > face ? 1 + (nz(a, 41, n) - .5) * .02 - .012 * y : 1 + (k - 1) * (n === 0 ? 1 : Math.min(1, 90 / r)), sp = split(a); put(a, o * lean, up, clamp(sp * 1.1 + (nz(a, 37, 5) > .82 ? .4 : 0)) * (n > 10 ? .5 : 1), n > 10 ? .6 : .25) } });
    const top0 = rows.length, rings = tabular ? [1, .985, .95, .86, .66, .36, .12] : [1, .96, .9, .82, .73, .63, .53, .43, .33, .23, .13, .05];
    rings.forEach((q, n) => { for (let j = 0; j < A; j++) { const a = j / A * TAU; put(a, rim(a) * q * (.988), lift(a, q) + (n === 0 ? 0 : tabular ? .5 * Math.sin(q * 9 + a * 3) : 0), split(a) * (q > .9 ? .5 : 0), 1) } });
    const total = top0 + rings.length; for (let n = 0; n < total - 1; n++) { if (n === top0 - 1) continue; for (let j = 0; j < A; j++) { const a = n * A + j, b = n * A + (j + 1) % A; I.push(a, a + A, b, b, a + A, b + A) } }
    const c = P.length / 3; put(0, 0, lift(0, .0), 0, 1); const l = (total - 1) * A; for (let j = 0; j < A; j++) I.push(l + j, c, l + (j + 1) % A);
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('aI', new T.Float32BufferAttribute(D, 3)); g.setIndex(I); g.computeVertexNormals();
    // the collar of broken water round it: position is on the ice, aE says how far out and which way
    const wide = clamp(r * .06, 3, 11), E = [], Q = [], J = []; for (let j = 0; j < A; j++) { const a = j / A * TAU, o = rim(a), b = rim(a + .02), x = Math.cos(a) * o, z = Math.sin(a) * o * sq, tx = Math.cos(a + .02) * b - x, tz = Math.sin(a + .02) * b * sq - z, t = Math.hypot(tx, tz) || 1; for (const e of [0, .35, 1]) { Q.push(x * .96 + tz / t * e * wide, 0, z * .96 - tx / t * e * wide); E.push(e, a * r * .1) } }
    for (let j = 0; j < A; j++) for (let k = 0; k < 2; k++) { const a = j * 3 + k, b = (j + 1) % A * 3 + k; J.push(a, a + 1, b, b, a + 1, b + 1) } const s = new T.BufferGeometry(); s.setAttribute('position', new T.Float32BufferAttribute(Q, 3)); s.setAttribute('aE', new T.Float32BufferAttribute(E, 2)); s.setIndex(J); return [g, s];
  }

  // Floes and brash drift on the graphics card: aF is where (x, z), how big and which one; aG is its turn, thickness, how humped and how long.
  const DRIFT = 1900, driftBy = {value: 0};
  const FLOE = /* glsl */`
    attribute vec4 aF, aG; uniform float uGoneI;
    vec2 floeMid(){ return vec2(mod(aF.x - uGoneI + ${DRIFT / 2}., ${DRIFT}.) - ${DRIFT / 2}., aF.y); }
    float ragged(float a){ float s = aF.w * 6.2832; return .84 + .13 * sin(a * 2. + s * 3.) + .09 * sin(a * 3. - s * 7.) + .07 * sin(a * 5. + s * 13.) + .045 * sin(a * 9. + s * 29.); }
    vec3 floeAt(vec3 p, vec3 n, out vec3 nn, out float grow){ vec2 c = floeMid(); float size = aF.z, e = max(size, 1.6), far = clamp((length(c - cameraPosition.xz) - 500.) * .004, 0., 1.); grow = ragged(atan(p.z, p.x + 1e-4)); vec2 q = p.xz * grow * vec2(size, size * aG.w); float cs = cos(aG.x), sn = sin(aG.x); mat2 T = mat2(cs, sn, -sn, cs); q = T * q;
      vec3 d = swell(c, e); float hx = (swell(c + vec2(e, 0.), e).y - swell(c - vec2(e, 0.), e).y) / (2. * e), hz = (swell(c + vec2(0., e), e).y - swell(c - vec2(0., e), e).y) / (2. * e);
      float y = p.y * aG.y + (p.y > .3 ? aG.z * exp(-dot(p.xz, p.xz) * 3.) * size * .16 * (.75 + .7 * sin(p.x * 5. + aF.w * 40.) * sin(p.z * 4. + aF.w * 17.)) : 0.);
      nn = vec3(T * n.xz, n.y).xzy; nn = normalize(nn + vec3(-hx, 0., -hz) * nn.y * .85); return vec3(c.x + d.x + q.x, ${LEVEL.toFixed(3)} + d.y + y + (q.x * hx + q.y * hz) * .85, c.y + d.z + q.y); }`;
  const floeMat = iceLook(new T.MeshStandardMaterial({roughness: .85, metalness: 0, envMapIntensity: .8}), driftBy);
  function slab(seg, rows) { const P = [], D = [], I = []; for (const [y, k, blue, snow] of rows) for (let j = 0; j < seg; j++) { const t = j / seg * TAU; P.push(Math.cos(t) * k, y, Math.sin(t) * k); D.push(blue, snow, 0) } for (let k = 0; k < rows.length - 1; k++) for (let j = 0; j < seg; j++) { const a = k * seg + j, b = k * seg + (j + 1) % seg; I.push(a, a + seg, b, b, a + seg, b + seg) } const c = P.length / 3, l = (rows.length - 1) * seg; P.push(0, rows[rows.length - 1][0] + .02, 0); D.push(0, 1, 0); for (let j = 0; j < seg; j++) I.push(l + j, c, l + (j + 1) % seg);
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('aI', new T.Float32BufferAttribute(D, 3)); g.setIndex(I); g.computeVertexNormals(); return g }
  function scatter(geo, list, mat) { const g = new T.InstancedBufferGeometry(); g.index = geo.index; for (const k in geo.attributes) g.setAttribute(k, geo.attributes[k]); g.setAttribute('aF', new T.InstancedBufferAttribute(new Float32Array(list.flatMap(o => [o.x, o.z, o.s, o.w])), 4)); g.setAttribute('aG', new T.InstancedBufferAttribute(new Float32Array(list.flatMap(o => [o.r, o.t, o.hump, o.long])), 4)); g.instanceCount = list.length; const m = new T.Mesh(g, mat); m.frustumCulled = false; group.add(m); return m }
  const FLOES = 230, floes = Array.from({length: FLOES}, (_, i) => { const c = Math.floor(i / 23), s = Math.pow(rand(), 2) * 6.5 + .9, side = c % 2 ? 1 : -1; return {x: c * 190 + (rand() - .5) * 170, z: side * (72 + (c * 53 % 190) + rand() * 120 + s * 1.3), s, r: rand() * TAU, w: rand(), t: .55 + s * .13 + rand() * .3, hump: rand() < .35 ? 1 + rand() : rand() * .3, long: .62 + rand() * .4} });
  const brash = Array.from({length: 1500}, () => { const o = floes[Math.floor(rand() * FLOES)], a = rand() * TAU, d = o.s * 1.2 + Math.pow(rand(), 2) * 34, s = .12 + Math.pow(rand(), 3) * .9, z = o.z + Math.sin(a) * d * .7; return {x: o.x + Math.cos(a) * d * 1.6, z: Math.sign(o.z) * Math.max(58, Math.abs(z)), s, r: rand() * TAU, w: rand(), t: .25 + s * (.5 + rand() * .5), hump: rand() * 2, long: .55 + rand() * .45} });
  scatter(slab(40, [[-.9, .86, .2, 0], [-.30, 1.07, .3, 0], [-.10, 1.05, .3, 0], [.05, .93, .8, 0], [.34, .95, .35, .2], [.44, .90, 0, 1], [.47, .6, 0, 1], [.48, .3, 0, 1]]), floes, floeMat); scatter(slab(8, [[-.5, .8, .3, 0], [.1, 1, .5, .1], [.5, .72, .1, .9]]), brash, floeMat);
  floeMat.side = T.DoubleSide;

  // Broken water lapping the ice: a ring that rides the same waves, with the foam sheet's shapes washing in and out.
  const lap = floe => new T.ShaderMaterial({transparent: true, depthWrite: false, fog: false, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4, uniforms: {...wet, uGoneI: driftBy},
    vertexShader: MOVE + (floe ? FLOE : '') + /* glsl */`attribute vec2 aE; varying vec2 vP, vE; varying vec3 vW; uniform float uLevel, uTime; varying float vS;
      void main(){ ${floe ? 'float g = ragged(atan(position.z, position.x)), cs = cos(aG.x), sn = sin(aG.x); vec2 q = position.xz * g * vec2(aF.z, aF.z * aG.w); q += normalize(position.xz) * aE.x * (.35 + aF.z * .16); vec2 p = floeMid() + mat2(cs, sn, -sn, cs) * q; vS = aF.w * 50.; ' : 'vec2 p = (modelMatrix * vec4(position, 1.)).xz; vS = modelMatrix[3].z;'}
        float r = distance(p, cameraPosition.xz); vec3 d = move(p, r * .017 + .02); vP = p; vE = aE; vW = vec3(p.x + d.x, uLevel + d.y + .03 + r * .0012, p.y + d.z); gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.); }`,
    fragmentShader: SKY + TILE + /* glsl */`uniform sampler2D uFoam; uniform vec4 uTF1, uTF2; uniform vec3 uAmb, uKey, uKeyCol; varying vec2 vP, vE; varying vec3 vW; varying float vS;
      void main(){ float fw = length(fwidth(vP)), far = smoothstep(.25, 3., fw), dist = distance(cameraPosition, vW), wash = .5 + .5 * sin(uTime * .8 + vS + vE.y * 2.3 + sin(vE.y * 5.1 + uTime * .3) * 1.4);
        float order = mix(texture2D(uFoam, tl(uTF1, vP)).r * .5 + texture2D(uFoam, tl(uTF2, vP)).r * .5, .5, far * .9), much = (1. - smoothstep(.05, .35 + .6 * wash, vE.x)) * (.42 + .42 * wash), soft = .1 + .5 * far, a = smoothstep(1. - soft, 1. + soft, order + much * (1. + soft)) * smoothstep(0., .1, much);
        vec3 c = (uAmb * .84 + uKeyCol * .28 * max(uKey.y, 0.)) * mix(vec3(.75, .86, .88), vec3(.96, .98, 1.), a); float t = .5 * pow(1. - vE.x, 3.); vec3 under = uAmb * vec3(.12, .36, .37); c = mix(under, c, a / max(a + t * (1. - a), .001)); a = a + t * (1. - a); a *= smoothstep(1., .85, vE.x);
        float k = dist * uDens; k = 1. - exp(-k * k); k = max(k, smoothstep(6000., 26000., dist)); gl_FragColor = vec4(mix(c, haze(normalize(vW - cameraPosition)), k), a * .95); ${OUT} }`});
  const lapBerg = lap(false), lapFloe = lap(true);
  { const Q = [], E = [], I = [], n = 40; for (let j = 0; j < n; j++) for (const e of [0, .4, 1]) { const a = j / n * TAU; Q.push(Math.cos(a), 0, Math.sin(a)); E.push(e, a) } for (let j = 0; j < n; j++) for (let k = 0; k < 2; k++) { const a = j * 3 + k, b = (j + 1) % n * 3 + k; I.push(a, a + 1, b, b, a + 1, b + 1) }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(Q, 3)); g.setAttribute('aE', new T.Float32BufferAttribute(E, 2)); g.setIndex(I); scatter(g, floes, lapFloe).renderOrder = 6; }
  const bergs = [[190, 34, 1, 900, 760], [320, 42, 1, 2600, -1500], [95, 44, 0, 1500, -620], [140, 27, 1, -1200, 1100], [420, 46, 1, 5200, 2600], [70, 34, 0, 3400, 900], [250, 36, 1, -2600, -2100], [60, 27, 0, -500, -520]].map(([r, h, tab, x, z], i) => {
    const [g, s] = berg(r, h, 40 + i, tab), m = new T.Mesh(g, bergMat), c = new T.Mesh(s, lapBerg); m.position.set(x, LEVEL, z); m.rotation.y = i * 1.3; c.frustumCulled = false; c.renderOrder = 6; m.add(c); group.add(m); return {m, c, r, h, p: i * 2} });

  // ---------------------------------------------------------------- spray
  // Thrown water. Each drop's whole flight follows from how it left, so the graphics card can work it out and nothing here moves them.
  const DROPS = 1800, dropG = new T.InstancedBufferGeometry(), quad = new T.PlaneGeometry(1, 1), da = [0, 1, 2].map(() => new T.InstancedBufferAttribute(new Float32Array(DROPS * 4).fill(-99), 4)); dropG.index = quad.index; dropG.setAttribute('position', quad.attributes.position); ['aP', 'aV', 'aW'].forEach((k, i) => { da[i].setUsage(T.DynamicDrawUsage); dropG.setAttribute(k, da[i]) }); dropG.instanceCount = DROPS;
  const PUFF = /* glsl */`uniform sampler2D uFoam; uniform vec3 uAmb, uKey, uKeyCol; varying vec2 vU; varying vec4 vC; varying float vD;
      void main(){ vec2 e = vU * 2. - 1.; float r = dot(e, e), n = texture2D(uFoam, vU * vC.z * GRAIN + vC.y * vec2(7.3, 3.1)).r, g = texture2D(uFoam, vU * vC.z * 2.7 * GRAIN + vC.y * vec2(1.7, 9.1)).r, a = smoothstep(vC.w, vC.w + SOFT, (n * .55 + g * .45) * (1. - r) + .10 * (1. - r)) * vC.x * (1. - smoothstep(.5, 1., r)); if (a < .004) discard;
        vec3 v = normalize(cameraPosition - vWp); vec3 c = uAmb * mix(.70, 1.10, smoothstep(.15, .8, n * .5 + g * .2 + vU.y * .3)) * (.88 + .14 * fract(vC.y * 57.)) + uKeyCol * (.16 + .5 * pow(max(dot(-v, uKey), 0.), 6.)) * smoothstep(-.02, .1, uKey.y); float k = vD * uDens; k = 1. - exp(-k * k); gl_FragColor = vec4(mix(c, haze(-v), k), a * smoothstep(.3, 3., vD)); ${OUT} }`;
  const dropNow = {value: 0}, drops = new T.Mesh(dropG, new T.ShaderMaterial({transparent: true, depthWrite: false, fog: false, defines: {GRAIN: '1.', SOFT: '.34'}, uniforms: {...wet, uNow: dropNow},
    vertexShader: `attribute vec4 aP, aV, aW; uniform float uNow, uLevel; varying vec2 vU; varying vec4 vC; varying float vD; varying vec3 vWp;
      void main(){ float t = uNow - aP.w, u = t / aV.w; if (u < 0. || u >= 1.) { gl_Position = vec4(2., 2., 2., 1.); return; } float big = aW.z, k = mix(.38, .85, smoothstep(.5, 2.2, big)), f = (1. - exp(-k * t)) / k, fall = -9.81 / k; vec3 air = vec3(aW.x, fall, aW.y), p = aP.xyz + air * t + (aV.xyz - air) * f, go = air + (aV.xyz - air) * exp(-k * t);
        float size = big * (.35 + 1.7 * sqrt(u)); vec4 q = viewMatrix * vec4(p, 1.); vec2 s = (mat3(viewMatrix) * go).xy; float sp = length(s); s = sp > .01 ? s / sp : vec2(0., 1.); vec2 e = position.xy * size * vec2(1., 1. + min(sp * .05, .9)); q.xy += vec2(s.y, -s.x) * e.x + s * e.y;
        vU = position.xy + .5; vD = length(q.xyz); vWp = p; vC = vec4(min(t * 12., 1.) * min((1. - u) * 1.4, 1.) * .8, aW.w, .26 + size * .01, .12 + .42 * u); if (p.y < uLevel - 2.5) vC.x = 0.; gl_Position = projectionMatrix * q; }`,
    fragmentShader: SKY + 'varying vec3 vWp;' + PUFF})); drops.frustumCulled = false; drops.renderOrder = 21; group.add(drops); let dropNext = 0, dropLast = -99;
  function toss(x, y, z, vx, vy, vz, life, size, app) { const i = dropNext; dropNext = (i + 1) % DROPS; da[0].setXYZW(i, x, y, z, dropNow.value); da[1].setXYZW(i, vx, vy, vz, life); da[2].setXYZW(i, app.x, app.z, size, rand()); dropLast = dropNow.value; for (const a of da) a.needsUpdate = true }
  // Spindrift: above some 35 knots the wind tears the tops off. Each wisp keeps to one spot of water for as long as it lives, and shows only as far as a crest is breaking there.
  // It must not choose again on the way, or it leaps about; and close to the eye it would be a sheet across the view, so it is left out there.
  const WISPS = 4500, wispG = new T.InstancedBufferGeometry(); wispG.index = quad.index; wispG.setAttribute('position', quad.attributes.position); wispG.setAttribute('aR', new T.InstancedBufferAttribute(new Float32Array(WISPS * 4).map(() => rand()), 4)); wispG.instanceCount = WISPS;
  const wispA = {value: 0}, wisps = new T.Mesh(wispG, new T.ShaderMaterial({transparent: true, depthWrite: false, fog: false, side: T.DoubleSide, defines: {GRAIN: 'vec2(.45, 1.5)', SOFT: '.6'}, uniforms: {...wet, uAmt: wispA, uMid: {value: V()}, uBreak: memory.u.uBreak, uSig: memory.u.uSig},
    vertexShader: MOVE + /* glsl */`attribute vec4 aR; uniform sampler2D uS0, uS1; uniform float uTime, uLevel, uAmt, uBreak, uSig; uniform vec3 uMid, uApp; uniform vec2 uGone; varying vec2 vU; varying vec4 vC; varying float vD; varying vec3 vWp;
      float rnd(float x){ return fract(sin(x) * 43758.5453); }
      void main(){ float T0 = 1.3 + aR.w * 1.2, c = uTime / T0 + aR.x * 7., n = floor(c), u = fract(c), t = u * T0, s = n * 7.13 + aR.y * 311.; vec2 cell = vec2(rnd(s), rnd(s + 3.3)) * 300., at = uMid.xz + mod(cell - uMid.xz, 300.) - 150.; vec2 rim = abs(at - uMid.xz); at.x -= ${SPEED.toFixed(1)} * t; vec2 g = textureLod(uS0, tl(uT0, at), 0.).zw + textureLod(uS1, tl(uT1, at), 1.).zw; float best = (1. + g.x) * (1. + g.y);
        float show = (1. - smoothstep(uBreak + uSig * .1, uBreak + uSig * 1.1, best)) * uAmt * smoothstep(150., 120., max(rim.x, rim.y)) * smoothstep(22., 60., distance(cameraPosition.xz, at)); if (show < .01 || (abs(at.x) < 72. && abs(at.y) < 10.)) { gl_Position = vec4(2., 2., 2., 1.); return; }
        vec3 wind = vec3(uApp.x + ${SPEED.toFixed(1)}, 0., uApp.z), d = move(at, .5), b = vec3(at.x + d.x, uLevel + d.y + .15, at.y + d.z) + wind * t * .55 * vec3(1., 0., 1.); b.y += .5 * sin(u * 3.14) + aR.z * .5; vec3 dir = normalize(wind + 1e-4), toC = normalize(cameraPosition - b), up = normalize(mix(vec3(0., 1., 0.), cross(dir, normalize(cross(vec3(0., 1., 0.) + toC * .6, dir))), .4)); vec3 across = normalize(cross(dir, toC)); if (across.y < 0.) across = -across;
        float L = (6. + 9. * aR.z) * (.5 + u), H = .8 + 1.5 * u; show *= 1. - .85 * smoothstep(.12, .5, toC.y); vec3 p = b + dir * position.x * L + across * (position.y + .3) * H; vU = position.xy + .5; vWp = p; vC = vec4(show * sin(u * 3.14) * .95, aR.y, .30, .03 + .20 * u); vec4 q = viewMatrix * vec4(p, 1.); vD = length(q.xyz); gl_Position = projectionMatrix * q; }`,
    fragmentShader: SKY + 'varying vec3 vWp;' + PUFF})); wisps.frustumCulled = false; wisps.renderOrder = 19; wisps.visible = false; group.add(wisps);

  // ---------------------------------------------------------------- how she rides: three damped springs chasing the water under the hull
  const ride = {heave: 0, pitch: 0, roll: 0, vh: 0, vp: 0, vr: 0, ar: 0, ah: 0, ap: 0}, XS = [-56, -42, -28, -14, 0, 14, 28, 42, 56], pivot = V(0, LEVEL, 0), frame = new T.Euler(0, 0, 0, 'ZXY');
  // The water's push on the hull is a weighted sum over nine stations, port, middle and starboard. The weights turn into one factor per wave.
  let pull = null; const push = [0, 0, 0];
  function weigh() {
    const M = S.modes[0], B = XS.map(x => Math.max(.5, hullAt(x, LEVEL))), sb = B.reduce((a, b) => a + b, 0), xx = XS.reduce((a, x, i) => a + x * x * B[i], 0); pull = [0, 1, 2].map(() => [new Float64Array(M.q), new Float64Array(M.q)]);
    for (let i = 0; i < M.q; i++) { const deep = Math.exp(-Math.hypot(M.kx[i], M.kz[i]) * 2.6); XS.forEach((x, s) => { for (const side of [-1, 0, 1]) { const a = M.kx[i] * x + M.kz[i] * side * B[s], c = Math.cos(a) * deep, z = Math.sin(a) * deep; [B[s] / sb / 3, x * B[s] / xx / 3, side / 2 / XS.length / 6.6].forEach((w, j) => { pull[j][0][i] += w * c; pull[j][1][i] += w * z }) } }) }
  }
  function motion(dt) {
    if (!pull) weigh(); S.answer(pull, push);
    const h = push[0], p = Math.atan(push[1]), r = -Math.atan(push[2]) * 1.2, step = (x, v, goal, T0, z) => { const w = TAU / T0; return w * w * (goal - x) - 2 * z * w * v };
    const n = Math.max(1, Math.ceil(dt / .02)), s = dt / n, lean = clamp(Math.sin(weather.windDir) * weather.gust ** 2 * .00012, -.09, .09), R = ride;
    for (let i = 0; i < n; i++) { R.ah = step(R.heave, R.vh, h, 7.4, .38); R.vh += R.ah * s; R.heave += R.vh * s; R.ap = step(R.pitch, R.vp, p, 7.0, .36); R.vp += R.ap * s; R.pitch += R.vp * s; R.ar = step(R.roll, R.vr, r + lean, 12.2, .10) - 1.6 * R.vr * Math.abs(R.vr); R.vr += R.ar * s; R.roll = clamp(R.roll + R.vr * s, -.42, .42) }
    frame.set(R.roll * calm, 0, R.pitch * calm); ship.quaternion.setFromEuler(frame); ship.position.copy(pivot).applyQuaternion(ship.quaternion).negate().add(pivot); ship.position.y += R.heave * calm; ship.updateMatrixWorld();
  }
  /** Goes straight to the weather's sea, with the ship already moving to it. */
  function settle() { S.change(true); fresh = true; for (let i = 0; i < 420; i++) { S.step(.08); motion(.08) } }

  // ---------------------------------------------------------------- frame
  const bow = V(), prev = {y: 0, set: false}, tmp = V(), drift = [V(), V(), V()]; let bowDue = 0, slam = 0, sided = false, fresh = true, clock = 0;
  /** Moves the waves, then the ship on them. */
  function before(dt) { if (!hullRead) { readHull(); if (hullRead) pull = null } S.change(false); S.step(dt); motion(dt) }
  /** Whether the camera is below the surface, once the ship has moved. Needs kit.eye. */
  function look() {
    const cp = kit.eye, lc = tmp.copy(cp).applyMatrix4(shared.uShipInv.value), hb = hullAt(lc.x, lc.y), inside = Math.abs(lc.z) < hb && lc.y > -.2 && lc.y < 14;
    W.uInset.value = inside ? -.06 : .03; const under = !inside && cp.y < LEVEL + weather.sea * 1.4 + 2.5 && cp.y < heightAt(cp.x, cp.z) - .05; shared.uUnder.value = under ? 1 : 0;
    W.uCentre.value.set(cp.x, cp.z);
    const c = kit.camera; c.updateMatrixWorld(); seen.setFromProjectionMatrix(pv.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse));
    for (const {m, x, z} of quarters) { box.min.set(x > 0 ? cp.x - 20 : -6e4, LEVEL - 25, z > 0 ? cp.z - 20 : -6e4); box.max.set(x > 0 ? 6e4 : cp.x + 20, LEVEL + 25, z > 0 ? 6e4 : cp.z + 20); m.visible = seen.intersectsBox(box) }
    return under;
  }
  function after(dt, {app, time, under}) {
    clock += dt; if (hullRead && !sided) { sided = true; drawSide() }
    const w = weather, bx = Math.cos(w.waveDir), bz = Math.sin(w.waveDir), wind = w.wind, u = memory.u; wet.uWind.value = wind; wet.uRain.value = w.rain; wet.uSnow.value = w.snow; wet.uBlow.value.set(bx, bz); wet.uHs.value = w.sea; wet.uApp.value.copy(app); S.chop = mix(1, 1.18, smooth(8, 22, wind));
    // patterns laid on the water: gust patches run down wind, foam creeps after it
    for (const [i, v] of [[0, wind * .55], [1, wind * .34], [2, wind * .012 + .02]]) drift[i].addScaledVector(tmp.set(bx, 0, bz), v * dt);
    S.tile(tiles.uTGust.value, 610, bx, bz, drift[0].x, drift[0].z); S.tile(tiles.uTGust2.value, 173, .8, .6, drift[1].x, drift[1].z); S.tile(tiles.uTStreak.value, 260, bx, -bz); S.tile(tiles.uTF1.value, 17.3, .92, .39, drift[2].x, drift[2].z); S.tile(tiles.uTF2.value, 5.9, .47, -.88, drift[2].x * .6, drift[2].z * .6); S.tile(tiles.uTR.value, 71, .6, .8);

    // the stem driving into a rising sea: the bow wave swells, and past a point she throws it
    bow.set(65, LEVEL, 0).applyMatrix4(ship.matrixWorld); const dip = heightAt(67.5, 0) - bow.y, rise = prev.set ? clamp((dip - prev.y) / Math.max(dt, .001), -9, 9) : 0; prev.y = dip; prev.set = true; bowDue -= dt;
    slam += (clamp(rise * .33 + dip * .22, -.5, 1.9) - slam) * (1 - Math.exp(-dt / .45)); bowU.uBow.value = clamp(.82 + slam * .55, .45, 1.7); u.uSlam.value = clamp(.9 + slam, .3, 2.6);
    if (dt > 0 && calm === 1 && !under) {
      dropNow.value = clock; const hard = clamp((rise - 1.5) / 3) * smooth(-.2, 2, dip);
      if (hard > .02 && bowDue <= 0) { bowDue = .035; const lip = [-1, 1].map(s => [64.5, 57].map(x => heightAt(x, s * (hullAt(x, LEVEL + dip) + .9))));
        for (let i = 0; i < 4 + hard * 23; i++) { const s = rand() < .5 ? -1 : 1, x = 65.4 - Math.pow(rand(), 1.4) * 9, l = lip[s > 0 ? 1 : 0], up = 3 + hard * 12 * Math.pow(rand(), .8), fog = rand() < .45; tmp.set(x, LEVEL + dip, s * (hullAt(x, LEVEL + dip) + .8)).applyMatrix4(ship.matrixWorld); toss(tmp.x, mix(l[0], l[1], clamp((64.5 - x) / 7.5)) + .1, tmp.z, 1 - rand() * 4, up, s * (3 + hard * 5 * rand() + 2 * rand()), 1.5 + hard * 1.6 + rand(), fog ? 1.1 + hard * 1.4 : .35 + rand() * .8, app) } }
      // a steady spatter off the curl
      if (rand() < dt * 40 * bowU.uBow.value) { const s = rand() < .5 ? -1 : 1, q = Math.pow(rand(), 1.5) * 15, x = STEM - q, z = s * (6.9 * (1 - Math.exp(-q / 10)) + .4 + q * .23); toss(x, heightAt(x, z) + .1, z, -1.5 - rand() * 2, 1.2 + rand() * 1.8, s * (1 + rand() * 1.6), .6 + rand() * .5, .16 + rand() * .22, app) } }
    drops.visible = !under && clock - dropLast < 6; wispA.value = smooth(17, 25, wind); wisps.visible = !under && wispA.value > .02 && calm === 1; if (wisps.visible) { const c = kit.eye, m = wisps.material.uniforms.uMid.value; kit.camera.getWorldDirection(m).setY(0).normalize().multiplyScalar(90).add(c) }

    S.draw(); const sig = u.uSig.value = S.chop * Math.sqrt(S.mss.x + S.mss.y + S.mss.z * .3); u.uBreak.value = 1 - sig * table([[4, 4], [6, 3.1], [9.5, 2.45], [15, 2.05], [22, 1.65], [27, 1.45]], wind)[0]; u.uLast.value = mix(5, 11, smooth(8, 24, wind)); u.uGale.value = smooth(12, 23, wind); u.uBlow.value.set(bx, bz); if (fresh) { fresh = false; const back = 125; S.step(-back); for (let i = 0; i < back; i++) { S.step(1); S.draw(); memory.step(1, true) } }              // she has been under way some time: lay down the wake behind her
    memory.step(dt);
    wet.uWide.value = memory.wide.a.texture; wet.uFine.value = memory.fine.a.texture; wet.uGone.value.set(S.travel % WIDE, S.travel % FINE);
    // ice
    driftBy.value = S.travel % DRIFT;
    for (const o of bergs) { const m = o.m; m.position.x -= SPEED * dt; m.position.y = LEVEL + Math.sin(time * .12 + o.p) * .3; o.c.position.y = 0; o.c.visible = m.position.distanceTo(kit.eye) < 2600; if (m.position.x < -5200) { m.position.x += 11000 + rand() * 1500; m.position.z = (rand() < .5 ? -1 : 1) * (o.r * 1.4 + 330 + rand() * 2300) } }
  }
  return {before, look, after, heightAt, ride, settle};
}
