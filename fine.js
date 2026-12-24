// Close-up detail. The painted sheets are a metre or two across, so near to they run out; this lays the grain, brush marks and weave over them that the eye
// expects at arm's length. It is one small picture made here, mipmapped, so it fades to nothing by itself a few steps back.
import * as T from 'three';
const N = 512;
/** Tiling noise: cells across and down, a few octaves. */
function noise(seed, nx, ny, oct) {
  const out = new Float32Array(N * N); let amp = 1, sum = 0;
  for (let o = 0; o < oct; o++, nx *= 2, ny *= 2, amp *= .55) {
    const g = new Float32Array(nx * ny); let s = seed + o * 977; for (let i = 0; i < g.length; i++) { s = Math.imul(s ^ s >>> 15, 1 | s) + 0x6D2B79F5 | 0; g[i] = ((s ^ s >>> 14) >>> 0) / 4294967296 }
    for (let y = 0; y < N; y++) { const v = y / N * ny, j = v | 0, f = v - j, b = f * f * (3 - 2 * f), r0 = (j % ny) * nx, r1 = ((j + 1) % ny) * nx;
      for (let x = 0; x < N; x++) { const u = x / N * nx, i = u | 0, e = u - i, a = e * e * (3 - 2 * e), i0 = i % nx, i1 = (i + 1) % nx; out[y * N + x] += amp * ((g[r0 + i0] * (1 - a) + g[r0 + i1] * a) * (1 - b) + (g[r1 + i0] * (1 - a) + g[r1 + i1] * a) * b) } }
    sum += amp;
  }
  for (let i = 0; i < out.length; i++) out[i] /= sum; return out;
}
function picture() {
  const grain = noise(11, 64, 2, 3), pore = noise(23, 128, 12, 2), peel = noise(31, 40, 40, 3), brush = noise(43, 6, 96, 2), wear = noise(59, 8, 8, 5), D = new Uint8Array(N * N * 4), c = x => Math.max(0, Math.min(255, x * 255));
  for (let y = 0, i = 0; y < N; y++) for (let x = 0; x < N; x++, i++) {
    const p = pore[i] > .64 ? (pore[i] - .64) * 2.6 : 0, over = Math.sin(x / N * Math.PI * 96), up = Math.sin(y / N * Math.PI * 96), w = ((x / N * 48 | 0) + (y / N * 48 | 0)) % 2 ? Math.abs(over) : Math.abs(up);
    D[i * 4] = c(.5 + (grain[i] - .5) * 1.5 - p); D[i * 4 + 1] = c(.5 + (peel[i] - .5) * 1.1 + (brush[i] - .5) * .6); D[i * 4 + 2] = c(.22 + w * .44 + (grain[i] - .5) * .5); D[i * 4 + 3] = c(.5 + (wear[i] - .5) * 2.2);
  }
  const t = new T.DataTexture(D, N, N); t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}
// material: [which layer, how many times it repeats within one sheet, colour, relief in millimetres, roughness]
const WOOD = (tile, k = 1) => ['r', tile / .24, .34 * k, .22 * k, .3], PAINT = tile => ['g', tile / .22, .05, .16, .22], CLOTH = (tile, k = 1) => ['b', tile / .11, .36 * k, .5 * k, .1];
const KIND = {furniture: WOOD(1.2), door: WOOD(1.2), panel: WOOD(2, .8), spar: WOOD(1.2), wood: WOOD(1.6, 1.3), deck: WOOD(2.4, 1.2), wall: PAINT(3.2), ceiling: PAINT(3.2), dado: PAINT(1.5), white: PAINT(1.5), bulkhead: PAINT(3), steel: PAINT(1.5), buff: PAINT(1.5), redlead: PAINT(1.5), metal: PAINT(1),
  boat: PAINT(1.5), yellow: PAINT(1.5), orange: PAINT(1.5), mast: PAINT(1.5), engine: PAINT(2), boiler: PAINT(2.5), plate: PAINT(4), lino: ['a', 2.44 / .5, .16, .05, .4], tile: ['a', 1 / .5, .08, .04, .35], wool: CLOTH(1), canvas: CLOTH(1, .45), leather: ['a', 1 / .12, .3, .35, .3], tarp: CLOTH(3, .8), sacking: CLOTH(1, 1.3), lagging: CLOTH(2.4)};
let pic = null;
/** Lays the detail over one of the ship's materials. */
export function fine(m, name = m.name) {
  const k = KIND[name]; if (!k || !m.isMeshStandardMaterial || m.transparent) return m; pic ??= picture(); const [ch, rep, col, deep, rough] = k, was = m.onBeforeCompile, key = m.customProgramCacheKey.bind(m)();
  m.onBeforeCompile = function (s, gl) { was.call(this, s, gl); s.uniforms.uFine = {value: pic}; s.uniforms.uFineK = {value: new T.Vector4(rep, col, deep / 1000, rough)};
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vFine;').replace('#include <begin_vertex>', '#include <begin_vertex>\n  vFine = uv;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vFine; uniform sampler2D uFine; uniform vec4 uFineK;')
      .replace('#include <map_fragment>', `#include <map_fragment>\n  vec2 fineAt = vFine * uFineK.x; float fineH = texture2D(uFine, fineAt).${ch}, fineNear = 1. - smoothstep(2.5, 7., length(vViewPosition)); diffuseColor.rgb *= 1. + (fineH - .5) * uFineK.y * fineNear;`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n  roughnessFactor = clamp(roughnessFactor + (.5 - fineH) * uFineK.w * fineNear, .06, 1.);')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
  if (fineNear > .01) { vec2 dx_ = dFdx(fineAt), dy_ = dFdy(fineAt); vec3 px_ = dFdx(-vViewPosition), py_ = dFdy(-vViewPosition), r1_ = cross(py_, normal), r2_ = cross(normal, px_); float det_ = dot(px_, r1_) * faceDirection, hx_ = texture2D(uFine, fineAt + dx_).${ch} - fineH, hy_ = texture2D(uFine, fineAt + dy_).${ch} - fineH;
    normal = normalize(abs(det_) * normal - sign(det_) * uFineK.z * fineNear * (hx_ * r1_ + hy_ * r2_)); }`) };
  m.customProgramCacheKey = () => key + '|fine' + ch; m.needsUpdate = true; return m;
}
