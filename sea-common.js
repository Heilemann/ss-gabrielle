// What the weather and the water share: constants, small maths, the tiling noise sheet and soft puffs.
import * as T from 'three';

export const SPEED = 4.9;                 // 9.5 knots through the water, m/s
export const HEADING = 240;               // true bearing of +x, degrees
export const LAT = -60 * Math.PI / 180, DECL = -12 * Math.PI / 180;   // late October, sixty south
export const TAU = Math.PI * 2, G = 9.81, FAR = 32000;

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t) };
export const turn = a => Math.atan2(Math.sin(a), Math.cos(a));
export function rng(s) { return () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 } }
/** Rows of [key, ...values], read at x with straight lines between. */
export function table(rows, x) {
  if (x <= rows[0][0]) return rows[0].slice(1);
  for (let i = 1; i < rows.length; i++) if (x <= rows[i][0]) { const a = rows[i - 1], b = rows[i], t = (x - a[0]) / (b[0] - a[0]); return a.slice(1).map((v, j) => mix(v, b[j + 1], t)) }
  return rows[rows.length - 1].slice(1);
}

// ------------------------------------------------------------------ small tiling sheets, computed once
export function sheets() {
  const S = 256, r = rng(11), size = S * S;
  // ripples: many short waves that fit the tile exactly, stored as slopes
  const nx = new Float32Array(size), nz = new Float32Array(size);
  for (let i = 0; i < 46; i++) {
    const a = r() * TAU, f = 3 + Math.pow(r(), 1.4) * 30, kx = Math.round(Math.cos(a) * f), kz = Math.round(Math.sin(a) * f), k = Math.hypot(kx, kz) || 1, h = Math.pow(k, -1.15), p = r() * TAU;
    for (let y = 0, o = 0; y < S; y++) for (let x = 0; x < S; x++, o++) { const c = Math.cos((kx * x + kz * y) / S * TAU + p) * h; nx[o] += c * kx; nz[o] += c * kz }
  }
  let m = 0; for (let i = 0; i < size; i++) m = Math.max(m, Math.abs(nx[i]), Math.abs(nz[i]));
  // broad noise (clouds) and lacy cells (foam)
  const value = cells => { const g = Array.from({length: cells * cells}, r); return (u, v) => { const x = u * cells, y = v * cells, i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j, s = a * a * (3 - 2 * a), t = b * b * (3 - 2 * b), q = (p, w) => g[(w % cells) * cells + p % cells]; return mix(mix(q(i, j), q(i + 1, j), s), mix(q(i, j + 1), q(i + 1, j + 1), s), t) } };
  const oct = [4, 8, 16, 32, 64].map(value), cell = c => { const p = Array.from({length: c * c}, () => [r(), r()]); return (u, v) => { const x = u * c, y = v * c, i = Math.floor(x), j = Math.floor(y); let d = 9; for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) { const q = p[((j + b + c) % c) * c + (i + a + c) % c]; d = Math.min(d, Math.hypot(i + a + q[0] - x, j + b + q[1] - y)) } return d } };
  const c1 = cell(11), c2 = cell(27), A = new Uint8Array(size * 4);
  const fb = new Float32Array(size); let lo = 9, hi = -9;
  for (let y = 0, o = 0; y < S; y++) for (let x = 0; x < S; x++, o++) { let s = 0, w = .5; for (const f of oct) { s += f(x / S, y / S) * w; w *= .55 } fb[o] = s; lo = Math.min(lo, s); hi = Math.max(hi, s) }
  for (let y = 0, o = 0; y < S; y++) for (let x = 0; x < S; x++, o++) {
    const u = (x / S + fb[o] * .06) % 1, v = (y / S + fb[(o + 777) % size] * .06) % 1;
    A[o * 4] = 127.5 + 127 * nx[o] / m; A[o * 4 + 1] = 127.5 + 127 * nz[o] / m; A[o * 4 + 2] = 255 * (fb[o] - lo) / (hi - lo); A[o * 4 + 3] = 255 * clamp(c1(u, v) * .75 + c2(u, v) * .45);
  }
  const t = new T.DataTexture(A, S, S, T.RGBAFormat); t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}

export const OUT = `
#include <tonemapping_fragment>
#include <colorspace_fragment>
`;

// ------------------------------------------------------------------ puffs: funnel smoke and spray
export function puffs(kit, max, soft) {
  const {tex, shared, sky, camera, group} = kit;
    const g = new T.InstancedBufferGeometry(), q = new T.PlaneGeometry(1, 1); g.index = q.index; g.setAttribute('position', q.attributes.position); g.setAttribute('uv', q.attributes.uv);
    const a = new T.InstancedBufferAttribute(new Float32Array(max * 4), 4), b = new T.InstancedBufferAttribute(new Float32Array(max * 4), 4); a.setUsage(T.DynamicDrawUsage); b.setUsage(T.DynamicDrawUsage); g.setAttribute('aP', a); g.setAttribute('aC', b);
    const m = new T.Mesh(g, new T.ShaderMaterial({transparent: true, depthWrite: false, fog: false, uniforms: {uTex: {value: tex}, uDens: shared.uDens, uHaze: sky.uHaze, uSoft: {value: soft}, ...kit.air},
      vertexShader: kit.AIR + 'attribute vec4 aP, aC; varying vec4 vA; varying vec2 vU; varying vec4 vC; varying float vD, vR; void main(){ vec4 p = viewMatrix * vec4(aP.xyz, 1.); vD = length(p.xyz); vR = aC.w; float s = sin(aC.w * 40.), c = cos(aC.w * 40.); p.xy += mat2(c, s, -s, c) * position.xy * aP.w; vU = uv; vC = aC; vA = air(cameraPosition, aP.xyz - cameraPosition); gl_Position = projectionMatrix * p; }',
      fragmentShader: `varying vec4 vA; uniform sampler2D uTex; uniform float uDens, uSoft; uniform vec3 uHaze; varying vec2 vU; varying vec4 vC; varying float vD, vR;
        void main(){ float r = length(vU - .5) * 2., n = texture2D(uTex, vU * .35 + vR * 7.).b * .7 + texture2D(uTex, vU * .9 + vR * 3.).b * .3, a = smoothstep(1., .15, r + (n - .5) * uSoft) * vC.y; if (a < .004) discard; float k = vD * uDens; k = 1. - exp(-k * k);
        gl_FragColor = vec4(mix(uHaze * vC.x * (.75 + .5 * vU.y * n), uHaze, k) * vA.a + vA.rgb, a * smoothstep(.3, 4., vD)); ${OUT} }`}));
    m.frustumCulled = false; m.renderOrder = 20; group.add(m);
    const live = []; let next = 0;
    return {live, mesh: m, emit(p) { if (live.length < max) live.push(p); else { live[next] = p; next = (next + 1) % max } },
      step(dt, f) { let n = 0; for (let i = 0; i < live.length;) { const p = live[i]; p.t += dt; if (p.t > p.life || f(p, dt) === false) { live[i] = live[live.length - 1]; live.pop(); continue } i++ }
        live.sort((x, y) => y.p.distanceToSquared(camera.position) - x.p.distanceToSquared(camera.position)); for (const p of live) { a.setXYZW(n, p.p.x, p.p.y, p.p.z, p.size); b.setXYZW(n, p.shade, p.alpha, 0, p.seed); n++ } g.instanceCount = n; m.visible = n > 0; a.needsUpdate = b.needsUpdate = true }};
  }
