// The weather: the systems that make it, the sky, the light, rain, snow and funnel smoke.
import * as T from 'three';
import {SPEED, HEADING, LAT, DECL, TAU, FAR, clamp, mix, smooth, turn, rng, table, OUT, puffs} from './sea-common.js';

const RX = 71, RZ = 11;             // half the length and breadth the roof map covers, metres
const WASH = 9;                      // below this height above the keel the sea keeps the plating clean
const CLOCK = 600;                 // weather runs this many times faster than real time when left to itself

export const WEATHERS = ['Clear', 'Overcast', 'Fog', 'Rain', 'Snow', 'Gale', 'Blizzard'];
//            wind m/s  hPa    cloud  rain  snow  fog   visibility m  air F
const AIM = {
  Clear:    [6.5,  1019, .27, 0,   0,   0,   34000, 31],
  Overcast: [9.5,  1006, .93, 0,   0,   0,   16000, 34],
  Fog:      [3,    1012, .85, 0,   0,   .95, 330,   35],
  Rain:     [12,   998,  .97, .8,  0,   .12, 2600,  39],
  Snow:     [3.6,  1000, .95, 0,   .6,  .15, 900,   27],
  Gale:     [22,   977,  .92, .3,  0,   .06, 6500,  33],
  Blizzard: [26,   968,  1,   0,   1,   .6,  330,   13],
};

// Squalls: broad patches of thicker air that ride down the wind past the ship. Everything that falls or drifts thickens
// and thins with this one field, and anybody else may read it: squall(world xz) gives 0 (a lull) to 1 (the thick of it).
const SQUALL = /* glsl */`
uniform vec4 uSquall;      // the way the wind blows (x, z), metres of wind gone by, how gusty it is 0..1
vec3 downwind(vec3 p){ return vec3(dot(p.xz, uSquall.xy) - uSquall.z, p.y, dot(p.xz, vec2(-uSquall.y, uSquall.x))); }
float squall(vec2 xz){ vec2 q = downwind(vec3(xz.x, 0., xz.y)).xz; return smoothstep(.30, .72, textureLod(uTex, q * vec2(8., 12.) / 4096., 0.).b * .66 + textureLod(uTex, q * vec2(28., 52.) / 4096. + .31, 0.).b * .34); }`;

// ------------------------------------------------------------------ the sky, as GLSL. The water mirrors it through sky(direction, fine) and haze(direction).
export const SKY = /* glsl */`
uniform sampler2D uGrain; uniform vec3 uSun, uMoon, uSunCol, uZen, uHor, uWarm, uHaze, uCloudLit, uCloudDark, uScud;
uniform float uCloud, uFog, uStars, uTime, uDens, uAurora, uIce; uniform vec2 uDrift; uniform sampler2D uTex;
${SQUALL}
float toward(vec3 d){ vec2 a = normalize(d.xz + 1e-5), b = normalize(uSun.xz + 1e-5); return pow(.5 + .5 * dot(a, b), 4.); }
vec3 haze(vec3 d){ return uHaze + uWarm * toward(d) * (1. - .85 * uCloud) * (1. - uFog); }
// Two kinds of cloud: separate heaps for fair weather, and the closed deck of a low.
float heapCloud(vec2 p){ return clamp((.66 * texture2D(uTex, p * .21).b + .34 * texture2D(uTex, p * .67 + .37).b - .22) * 1.75, 0., 1.); }
float deckCloud(vec2 p){ return clamp((.60 * texture2D(uTex, p * .11).b + .40 * texture2D(uTex, p * .31 + .37).b - .2) * 1.65, 0., 1.); }
vec3 aurora(vec3 d){
  // Curtains standing in the south, seen edge on: a few sheets of air from the green foot up to the faint red top.
  vec3 s = vec3(0.); vec2 b = d.xz / (d.y + .10);
  for (int i = 0; i < 12; i++) { float h = float(i) / 11.; vec2 p = b * (1. + h * .55), q = vec2(dot(p, vec2(.87, .5)), dot(p, vec2(.5, -.87)));
    float w = texture2D(uTex, vec2(q.x * .045 + uTime * .0011, uTime * .0007)).b, x = q.y - 2.2 - (w - .5) * 4.6, r = texture2D(uTex, vec2(q.x * .32 + w * .9 - uTime * .004, .2 + w)).b;
    s += exp(-x * x * 9.) * (.06 + 2.4 * r * r * r) * exp(-h * 2.4) * mix(vec3(.10, .62, .30), vec3(.38, .10, .30), h * h) * smoothstep(0., .1, h + .04); }
  return s * .11 * smoothstep(.02, .22, d.y);
}
vec3 sky(vec3 d, float fine){
  float y = max(d.y, 0.), s = max(dot(d, uSun), 0.), near = toward(d);
  vec3 c = mix(uHor, uZen, 1. - exp(-y * 3.4)) + uWarm * near * exp(-y * 7.);
  c += uSunCol * (.035 * pow(s, 8.) + .16 * pow(s, 90.)) * (1. - .9 * uCloud);
  if (uAurora > .01) c += vec3(.004, .017, .010) * uAurora * smoothstep(-.4, 1., dot(normalize(d.xz + 1e-5), vec2(.5, -.87))) * exp(-y * 2.);
  if (fine > .5) {
    c += uSunCol * 14. * smoothstep(.99988, .99994, s) * (1. - uCloud);
    if (uIce > .01) {   // ice in clear cold air: the ring round the sun, brightest level with it
      float a = acos(clamp(s, 0., 1.)), g = smoothstep(.372, .388, a) * smoothstep(.46, .39, a), l = exp(-pow((d.y - uSun.y) * 16., 2.));
      c += uSunCol * uIce * g * mix(vec3(.9, 1., 1.15), vec3(1.4, .95, .7), smoothstep(.41, .384, a)) * (.018 + .10 * l); }
    if (uStars > .01) {
      vec3 q = floor(d * 150.); float h = fract(sin(dot(q, vec3(12.9898, 78.233, 37.719))) * 43758.5453); vec3 f = fract(d * 150.) - .5; vec2 w = vec2(dot(d, vec3(.31, .55, .775)), atan(d.x, d.z));
      float milk = exp(-w.x * w.x * 22.) * (.35 + .9 * texture2D(uTex, vec2(w.y * .32, w.x * .9)).b);
      c += uStars * (.25 + 1.6 * pow(fract(h * 917.), 4.)) * step(.984 - .012 * milk, h) * smoothstep(.30, .0, length(f)) * mix(vec3(.62, .75, 1.), vec3(1., .86, .7), fract(h * 331.)) * smoothstep(0., .25, y);
      c += uStars * milk * vec3(.020, .023, .032) * smoothstep(.05, .5, y);
      float m = dot(d, uMoon); c += uStars * (vec3(1.5, 1.55, 1.6) * (.75 + .25 * texture2D(uTex, d.xz * 6.).b) * smoothstep(.99990, .99993, m) + vec3(.10, .13, .19) * pow(max(m, 0.), 220.) + vec3(.02, .03, .05) * pow(max(m, 0.), 14.));
      if (uAurora > .01) c += aurora(d) * uAurora;
    }
    if (uCloud < .9) {  // mares' tails, very high and combed out by the wind up there
      vec2 p = d.xz / (y + .22) + uDrift * .3; p = vec2(p.x * .85 + p.y * .53, p.y * .85 - p.x * .53); float b = texture2D(uTex, p * vec2(.035, .11)).b, w = texture2D(uTex, p * vec2(.09, .55) + b * .22).b * .6 + texture2D(uTex, p * vec2(.21, 1.6) + b * .4).b * .4;
      c = mix(c, uCloudLit * 1.08 + uWarm * near * .8 + uSunCol * .12 * pow(s, 6.), smoothstep(.48, .68, b) * smoothstep(.36, .84, w) * .55 * smoothstep(.02, .3, y) * (1. - smoothstep(.5, .9, uCloud))); }
  }
  if (uCloud > .02) {
    float g = smoothstep(.45, .8, uCloud), e = 1. - uCloud * 1.12; vec2 p = d.xz / (y + .16) * 1.5 + uDrift, sd = normalize(uSun.xz + 1e-4); vec3 glow = uSunCol * .10 * pow(s, 10.) + uWarm * near * .5 * exp(-y * 4.);
    if (g < 1.) {
      float up = smoothstep(.0, .09, y) * (1. - g);
      if (fine > .5) {  // heaps with flat feet and rounded tops: walk up through them, feet first
        float t = 1., j = texelFetch(uGrain, ivec2(gl_FragCoord.xy) & 63, 0).r; vec3 k = vec3(0.);
        for (int i = 0; i < 26; i++) { float h = (float(i) + j) / 26.; vec2 q = d.xz / (y + .16) * 1.5 * (1. + h * .32) + uDrift; float n = heapCloud(q) + (texture2D(uTex, q * 1.9 + h * vec2(.31, .23)).b - .5) * .17 + (texture2D(uTex, q * 4.7 - h * vec2(.27, .44)).b - .5) * .10, a = smoothstep(0., .15, n - e - h * h * h * .34) * .40;   // many thin slices with soft edges, shaken by a grain that has no pattern
          if (a > .004) { float l = clamp(.18 + h * 1.15 + (n - heapCloud(q + sd * .16)) * 1.5, 0., 1.); k += t * a * (mix(uCloudDark, uCloudLit * 1.12, l) + glow * (1.6 - h)); t *= 1. - a; } if (t < .03) break; }
        c = mix(c, k + c * t, up);
      } else { float n = heapCloud(p * 1.0), a = smoothstep(e, e + .2, n); c = mix(c, mix(uCloudDark, uCloudLit, .62) + glow, a * up * .9); }
    }
    if (g > 0.) {
      float n = deckCloud(p), l = smoothstep(.12, .88, n), a = g * smoothstep(e, e + .22, n + g * .3);
      if (fine > .5) { float n2 = deckCloud(p + sd * .16), f = texture2D(uTex, p * .83 + .11).b * .6 + texture2D(uTex, p * 2.1 + n * .2).b * .4; l = clamp(l * .85 + (n - n2) * 2.4 + (f - .5) * .8 + .04, 0., 1.); }
      c = mix(c, mix(uCloudDark, uCloudLit, l) + glow * (1. - a * .7), a * smoothstep(-.01, .10, y) * .97);
    }
    if (fine > .5 && uScud.z > .01) {   // torn rags of low cloud, racing under the rest
      vec2 q = d.xz / (y + .11) * .8 + uScud.xy; float b = texture2D(uTex, q * .13).b, r = b * .5 + texture2D(uTex, q * .47 + b * .08).b * .32 + texture2D(uTex, q * 1.7 + b * .2).b * .18, a = smoothstep(.50, .66, r);
      c = mix(c, uCloudDark * mix(1.05, .66, smoothstep(.54, .74, r)), a * uScud.z * .85 * smoothstep(.01, .13, y)); }
  }
  float k = uDens * 250. / (y + .002), h = max(exp(-y / (.018 + .035 * uCloud + .12 * uFog)), 1. - exp(-k * k));
  return mix(c, haze(d), clamp(h, 0., 1.));
}`;

// ------------------------------------------------------------------ the air itself: snow curtains, rain shafts and fog banks.
// Everything that is drawn works out for itself how much of it lies between there and the eye, by walking along the line of sight and stopping exactly at the
// surface. So it has no layers, needs no grain to hide them, and lies as softly against the ship as against the sky. Its patches are made of broad waves,
// never finer than the steps are long. air(from the eye to there) gives what it adds (rgb) and how much still shows through (a).
export const AIR = /* glsl */`
uniform vec4 uAirSq, uAirAmt; uniform vec2 uAirSlant; uniform vec3 uAirHaze, uAirCol; uniform float uAirDens, uAirOn, uAirLevel;
float airWave(vec2 p){ vec2 w = p + 26. * vec2(sin(p.y * .017 + 1.3), sin(p.x * .0143 + .4));
  return .5 + .19 * (sin(dot(w, vec2(.0213, .0094))) + .8 * sin(dot(w, vec2(-.0131, .0297)) + 1.7) + .62 * sin(dot(w, vec2(.0412, .0271)) + 4.1) + .5 * sin(dot(w, vec2(-.0533, .0389)) + .6)); }
vec4 airAt(vec3 p){
  float y = max(p.y - uAirLevel, 0.); vec3 q = vec3(dot(p.xz, uAirSq.xy) - uAirSq.z, y, dot(p.xz, vec2(-uAirSq.y, uAirSq.x))), c = vec3(0.); float sum = 1e-7;
  if (uAirAmt.x > 1e-5) { float g = airWave(q.xz * vec2(.6, .9)), t = smoothstep(.2, .8, airWave(vec2(q.x * .5 + y * .6, q.z * 1.5 + y * 1.3) + 90.)), n = uAirAmt.x * mix(.7, .2 + 1.7 * g * g, uAirSq.w) * (.4 + 1.3 * t) * exp(-y / 150.); sum += n; c += n * mix(uAirHaze * .80, uAirCol * uAirAmt.w, .25 + .75 * t); }
  if (uAirAmt.y > 1e-5) { vec2 f = p.xz + uAirSlant * y - uAirSq.z * uAirSq.xy; float n = uAirAmt.y * (.4 + 1.5 * smoothstep(.3, .8, airWave(f * 1.2))); sum += n; c += n * uAirHaze * .97; }
  if (uAirAmt.z > 1e-5) { float n = airWave(q.xz), h = 6. + 44. * smoothstep(.3, .95, n), k = uAirAmt.z * (2. * smoothstep(.22, .9, n) * exp(-y * y / (h * h)) + .10 * exp(-y / 30.)); sum += k; c += k * uAirHaze * mix(.92, 1.08, n); }   // banks lie on the water, with ragged tops
  return vec4(c, sum);
}
vec4 air(vec3 eye, vec3 way){
  if (uAirOn < .5 || uAirAmt.x + uAirAmt.y + uAirAmt.z < 2e-5) return vec4(0., 0., 0., 1.);
  float end = length(way), a = 6., show = 1.; vec3 d = way / max(end, 1e-4), c = vec3(0.); if (end <= a) return vec4(0., 0., 0., 1.); end = min(end, 760.); vec4 was = airAt(eye + d * a) * 0.;
  for (int i = 0; i < 12; i++) {
    float b = a * 1.4965; vec4 now = airAt(eye + d * b); float to = min(b, end), f = (to - a) / (b - a); vec4 m = mix(was, now, f * .5);
    float s = exp(-m.a * (to - a)), k = a * uAirDens; k = 1. - exp(-k * k); c += show * (1. - s) * mix(m.rgb / m.a, uAirHaze, k); show *= s; if (b >= end) break; a = b; was = now; }
  return vec4(c, show);
}`;
/** Lets a material of three.js's own stand in that air. */
export function airy(material, kit) {
  if (!material?.isMeshStandardMaterial || breathing.has(material)) return material; breathing.add(material);
  const was = material.onBeforeCompile, key = material.customProgramCacheKey.bind(material)();
  material.onBeforeCompile = function (sh, gl) {
    was.call(this, sh, gl); Object.assign(sh.uniforms, kit.air);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vAirWay;').replace('#include <project_vertex>', '#include <project_vertex>\n  vAirWay = mvPosition.xyz * mat3(viewMatrix);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vAirWay; uniform float uAirIn; uniform mat4 uAirInv; uniform sampler2D uAirRoof;${AIR}`)
      .replace('#include <fog_fragment>', 'if (uAirOn < .5) {\n#include <fog_fragment>\n}')                                // the even fog too, in true light and behind this air, as the sea and the sky have it
      .replace('#include <tonemapping_fragment>', `#ifdef USE_FOG
      if (uAirOn > .5) { float k = length(vAirWay) * uAirDens; gl_FragColor.rgb = mix(gl_FragColor.rgb, uAirHaze * gl_FragColor.a, 1. - exp(-k * k)); vec4 a = air(cameraPosition, vAirWay);
        if (uAirIn > .01) { vec3 q = (uAirInv * vec4(cameraPosition + vAirWay, 1.)).xyz; float under = smoothstep(.05, .6, textureLod(uAirRoof, vec2(q.x / ${(2 * RX).toFixed(1)} + .5, .5 - q.z / ${(2 * RZ).toFixed(1)}), 0.).r - q.y); a = mix(a, vec4(0., 0., 0., 1.), under * uAirIn); }   // none indoors, seen from indoors
        gl_FragColor.rgb = gl_FragColor.rgb * a.a + a.rgb * gl_FragColor.a; }
      #endif
        #include <tonemapping_fragment>`);
  };
  material.customProgramCacheKey = () => key + '|air'; material.needsUpdate = true; return material;
}
const breathing = new WeakSet(), done = new WeakSet();
/** Even, patternless grain, 64 by 64: noise with everything broad taken out of it, over and over, and its values spread evenly again. */
function grain() {
  const n = 64, r = rng(5); let v = Float32Array.from({length: n * n}, r); const K = []; for (let y = -3; y < 4; y++) for (let x = -3; x < 4; x++) K.push([x, y, Math.exp(-(x * x + y * y) / 3)]); const sum = K.reduce((s, k) => s + k[2], 0);
  for (let pass = 0; pass < 10; pass++) { const h = v.map((c, i) => { let s = 0; for (const [x, y, w] of K) s += w * v[((i >> 6) + y & 63) * n + ((i & 63) + x & 63)]; return c - s / sum }); [...h.keys()].sort((a, b) => h[a] - h[b]).forEach((i, q) => { v[i] = (q + .5) / (n * n) }) }
  const t = new T.DataTexture(Uint8Array.from(v, q => q * 256), n, n, T.RedFormat); t.needsUpdate = true; return t;
}
// How hard the salt has got at each paint. Rust runs down the outside of the ship only, and never repeats: it is placed by where on her it is.
const RUST = {hull: .85, bottom: .6, white: .5, wall: .42, steel: .8, buff: .55, mast: .55, metal: .8, stack: .35, boat: .3, redlead: .5};
// Noise with no period, unlike the sheet: for whatever is seen along the whole ship.
const NOISE = `
float hs(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float vn(vec2 p){ vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1., 0.)), f.x), mix(hs(i + vec2(0., 1.)), hs(i + 1.), f.x), f.y); }`;
// The hull's picture is six metres square. Its rows of plates are cut at the seams, given at these heights in it, and every plate takes
// its own piece of the row, some turned end for end.
const SEAMS = {hull: [.377, .800], bottom: [.312, .803]};
const PLATES = ([a, b]) => `
vec4 plateId(vec2 uv){ float f = floor(uv.y), w = uv.y - f, row = f * 2. + (w < ${a.toFixed(3)} ? -1. : w < ${b.toFixed(3)} ? 0. : 1.) + 200.; float c = floor(uv.x * 1.13 + hs(vec2(row, 7.)) * 9.) + 100.; return vec4(hs(vec2(c, row)), hs(vec2(row, c + 50.)) < .5 ? -1. : 1., 0., hs(vec2(c + 17., row + 31.))); }
vec4 plateAt(sampler2D s, vec2 uv, vec2 dx, vec2 dy){ vec4 k = plateId(uv); vec2 m = vec2(k.y, 1.); return textureGrad(s, uv * m + vec2(k.x, 0.), dx * m, dy * m); }`;
/** Lets snow lie on, and rain wet, whatever faces the open sky. Works in the ship's own frame, so it holds while she rolls.
 *  Safe on shared materials, on clipped ones, and more than once. Call it after createWeather. */
export function frost(material, kit) {
  const u = kit.frost; if (!u || !material?.isMeshStandardMaterial || material.transparent || done.has(material)) return material;
  done.add(material); const rust = RUST[material.name] || 0, plates = material.map && SEAMS[material.name], was = material.onBeforeCompile, key = material.customProgramCacheKey.bind(material)();
  material.onBeforeCompile = function (sh, gl) {
    was.call(this, sh, gl); Object.assign(sh.uniforms, u);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform mat4 uShipInv; varying vec3 vAboard;')
      .replace('#include <project_vertex>', `#include <project_vertex>
        { vec4 q = vec4(transformed, 1.);
        #ifdef USE_INSTANCING
          q = instanceMatrix * q;
        #endif
        vAboard = (uShipInv * modelMatrix * q).xyz; }`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform mat4 uShipInv; uniform vec4 uSettle; uniform vec2 uFrom; uniform sampler2D uOpen, uTex; varying vec3 vAboard;' + (rust ? NOISE : '') + (plates ? PLATES(plates) : ''))
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        ${rust ? `{
          vec3 up = normalize(mat3(uShipInv) * inverseTransformDirection(nonPerturbedNormal, viewMatrix)), a = vAboard; bool side_ = abs(up.z) > abs(up.x) + .02; float along = side_ ? a.x : a.z + 40.;      // the margins keep a wall that faces dead ahead from changing its mind as she rolls
          vec2 q = a.xz + up.xz * .5; float out_ = smoothstep(-.5, .1, a.y - textureLod(uOpen, vec2(q.x / ${(2 * RX).toFixed(1)} + .5, .5 - q.y / ${(2 * RZ).toFixed(1)}), 0.).r);
          vec2 p = vec2(along + (up.z < -.02 ? 311. : 0.) + (side_ ? 0. : 170.), a.y + a.z * abs(up.y) * 1.3);${/buff|mast/.test(material.name) ? ' along = abs(atan(up.z, up.x)) * .5 + (a.x + a.z) * .7; p = vec2(along, a.y + a.z * abs(up.y) * 1.3);      /* round things: followed round, so that no line shows where one side gives way to the next */' : ''} float px = fwidth(along) + fwidth(a.y), far_ = smoothstep(.08, .5, px);
          float area = vn(p * vec2(.052, .10)) * .6 + vn(p * vec2(.19, .23) + 9.) * .4, lean = vn(p * vec2(.6, .3));
          float run = vn(vec2(p.x * 1.15 + lean * .3, p.y * .10 + lean)) * .5 + vn(vec2(p.x * 3.7, p.y * .27 + lean * 2.)) * .5, spot = vn(p * .83) * .36 + vn(p * 2.6 + 5.) * .32 + mix(vn(p * 8.3) * .6 + vn(p * 21.) * .4, .5, far_) * .32;
          float flat_ = abs(up.y), r = smoothstep(.76, 1.06, run + (area - .5) * .9) * (1. - smoothstep(.5, .8, flat_)) * .62 + smoothstep(.71, .86, spot + (area - .5) * .5) * .8;
          r = clamp(r * out_ * ${rust.toFixed(2)}, 0., .88); diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(.085, .022, .007), vec3(.30, .098, .028), mix(vn(p * 5.1 + 3.), .5, far_) * .7 + area * .3), r); roughnessFactor = mix(roughnessFactor, .95, r); metalnessFactor *= 1. - r;
        }` : ''}
        if (uSettle.x + uSettle.y + uSettle.z > .004) {
          vec3 up = normalize(mat3(uShipInv) * inverseTransformDirection(nonPerturbedNormal, viewMatrix)); vec2 at = vAboard.xz + vec2(vAboard.y * .37, vAboard.y * .21) * (1. - abs(up.y));
          float n = texture2D(uTex, at * .23).b * .6 + texture2D(uTex, at * 1.3 + .4).b * .4;
          vec2 q = vAboard.xz + up.xz * .4 + (n - .5) * .5; float top = textureLod(uOpen, vec2(q.x / ${(2 * RX).toFixed(1)} + .5, .5 - q.y / ${(2 * RZ).toFixed(1)}), 0.).r, open = smoothstep(top - .42, top - .16, vAboard.y) * smoothstep(1.9, 2.7, distance(vAboard.xz, vec2(-2.33, 0.)) + step(vAboard.y, 14.) * 9.);   // the funnel is too hot for it
          float flat_ = smoothstep(.45, .85, up.y + (n - .5) * .25), lie = open * flat_ * smoothstep(0., .34, uSettle.x * 1.42 - n) * smoothstep(0., .08, uSettle.x);
          float side = open * (1. - flat_) * uSettle.z * smoothstep(.62, 1.05, dot(up.xz, uFrom) + (n - .5) * 1.1) * smoothstep(${WASH.toFixed(1)}, ${(WASH + 5).toFixed(1)}, vAboard.y) * .8, snow = max(lie, side), wet = open * uSettle.y * (1. - snow);
          diffuseColor.rgb = mix(diffuseColor.rgb * (1. - .52 * wet), mix(vec3(.60, .67, .77), vec3(.82, .85, .89), smoothstep(.2, .75, n)), snow);
          roughnessFactor = mix(mix(roughnessFactor, .22 + .3 * n, wet * flat_ * .85), .92, snow); metalnessFactor *= 1. - snow;
          vec2 lump = (texture2D(uTex, at * .11).rg - .5) * .5 + (texture2D(uTex, at.yx * .37).rg - .5) * .25;
          normal = normalize(mix(normal, normalize(nonPerturbedNormal + mat3(viewMatrix) * (vec3(lump.x, 0., lump.y) * mat3(uShipInv)) * flat_), snow));
        }`);
    if (plates) sh.fragmentShader = sh.fragmentShader
      .replace('#include <map_fragment>', `vec4 sheet = plateAt(map, vMapUv, dFdx(vMapUv), dFdy(vMapUv)); float tone = plateId(vMapUv).w; ${material.name === 'hull' ? 'float baked = clamp((sheet.r - sheet.b) * 14., 0., 1.); sheet.rgb = mix(sheet.rgb, vec3(sheet.b), baked * .85);' : ''} diffuseColor *= vec4(sheet.rgb * mix(.80, 1.16, tone), 1.);`)
      .replace('#include <bumpmap_pars_fragment>', T.ShaderChunk.bumpmap_pars_fragment.replace(/texture2D\( bumpMap, (vBumpMapUv[^)]*?) \)/g, 'plateAt( bumpMap, $1, dSTdx, dSTdy )'));
  };
  material.customProgramCacheKey = () => key + '|frost' + rust + (plates || ''); material.needsUpdate = true; return material;
}

export function createWeather(kit) {
  const {scene, ship, renderer, camera, group, tex, rand, V, LEVEL, sky, shared, weather, iceMat, calm} = kit;
  const pace = calm < 1 ? .35 : 1;                       // people who ask for less motion get slower snow and no fluttering
  Object.assign(sky, {uGrain: {value: grain()}, uSquall: {value: new T.Vector4(1, 0, 0, 0)}, uScud: {value: V()}, uAurora: {value: 0}, uIce: {value: 0}});

  // ---------------------------------------------------------------- roof map: the highest thing at each spot aboard, so rain and snow stop there
  const roof = new T.WebGLRenderTarget(1024, 160, {type: T.HalfFloatType, format: T.RGBAFormat, minFilter: T.NearestFilter, magFilter: T.NearestFilter});
  const roofCam = new T.OrthographicCamera(-RX, RX, RZ, -RZ, .1, 60); roofCam.position.set(0, 45, 0); roofCam.up.set(0, 0, -1); roofCam.lookAt(0, 0, 0);
  const roofScene = new T.Scene(); roofScene.overrideMaterial = new T.ShaderMaterial({side: T.DoubleSide, vertexShader: 'varying float y; void main(){ vec4 p = modelMatrix * vec4(position, 1.); y = p.y; gl_Position = projectionMatrix * viewMatrix * p; }', fragmentShader: 'varying float y; void main(){ gl_FragColor = vec4(y, 0., 0., 1.); }'});
  // Snow lies under a wire or a rail as if it were not there, so for settling the thin things are rubbed out: each height
  // first drops to the lowest near it, then rises back to the highest of those.
  const rub = () => new T.WebGLRenderTarget(1024, 160, {type: T.HalfFloatType, format: T.RGBAFormat, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: false}), low = rub(), open = rub();
  const rubMat = new T.ShaderMaterial({depthTest: false, depthWrite: false, fog: false, uniforms: {uMap: {value: null}, uUp: {value: 0}}, vertexShader: 'varying vec2 vU; void main(){ vU = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: 'uniform sampler2D uMap; uniform float uUp; varying vec2 vU; void main(){ float h = uUp > .5 ? -1. : 99.; for (int j = -2; j < 3; j++) for (int i = -2; i < 3; i++) { float a = textureLod(uMap, vU + vec2(i, j) / vec2(1024., 160.), 0.).r; h = uUp > .5 ? max(h, a) : min(h, a); } gl_FragColor = vec4(h, 0., 0., 1.); }'});
  const screen = new T.BufferGeometry(); screen.setAttribute('position', new T.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const rubScene = new T.Scene(), rubMesh = new T.Mesh(screen, rubMat); rubMesh.frustumCulled = false; rubScene.add(rubMesh);
  // What frost() hands the ship's materials: snow lying, wetness, snow plastered on the weather side; and where the wind comes from, in the ship's frame.
  const lying = new T.Vector4(), bare = new T.Vector4(), from = new T.Vector2(1, 0); kit.frost = {uShipInv: shared.uShipInv, uTex: sky.uTex, uOpen: {value: open.texture}, uFrom: {value: from}, uSettle: {get value() { return group.visible ? lying : bare }}};
  let roofCount = -1, roofWait = 0;
  function readRoof() {
    let n = 0; const skip = []; ship.traverse(o => { if (o.isMesh && o.visible) n++; if ((o.isLine || o.isLight || o.isSprite || o.isPoints) && o.visible) skip.push(o) }); if (!n || n === roofCount) return; roofCount = n;
    const p = ship.position.clone(), q = ship.quaternion.clone(), old = renderer.getRenderTarget(), cc = renderer.getClearColor(new T.Color()), ca = renderer.getClearAlpha();
    for (const o of skip) o.visible = false; ship.position.set(0, 0, 0); ship.quaternion.identity(); roofScene.children.push(ship);
    renderer.setRenderTarget(roof); renderer.setClearColor(0, 1); renderer.clear(); renderer.render(roofScene, roofCam);
    for (const [a, b, up] of [[roof, low, 0], [low, open, 1]]) { rubMat.uniforms.uMap.value = a.texture; rubMat.uniforms.uUp.value = up; renderer.setRenderTarget(b); renderer.render(rubScene, roofCam) }
    renderer.setRenderTarget(old); renderer.setClearColor(cc, ca);
    roofScene.children.length = 0; ship.position.copy(p); ship.quaternion.copy(q); ship.updateMatrixWorld(true); for (const o of skip) o.visible = true;
  }

  // ---------------------------------------------------------------- sky
  kit.AIR = AIR; const airU = kit.air = {uAirSq: sky.uSquall, uAirAmt: {value: new T.Vector4()}, uAirSlant: {value: new T.Vector2()}, uAirHaze: sky.uHaze, uAirCol: {value: V()}, uAirDens: shared.uDens, uAirOn: {value: 1}, uAirLevel: {value: LEVEL}, uAirIn: {value: 0}, uAirInv: shared.uShipInv, uAirRoof: {value: roof.texture}};      // shared by everything that stands in it
  const domeMat = new T.ShaderMaterial({uniforms: {...sky, ...shared, ...airU, uAirRoof: {value: null}, uEnv: {value: 0}}, side: T.BackSide, depthWrite: false, fog: false,
    vertexShader: 'varying vec3 vD; void main(){ vD = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.); gl_Position = p.xyww; }',
    fragmentShader: SKY + AIR + `varying vec3 vD; uniform float uUnder, uEnv; uniform vec3 uDeep;
    void main(){ vec3 d = normalize(vD); vec3 c = d.y < 0. && uEnv > .5 ? mix(haze(d), uDeep * 2., smoothstep(0., -.25, d.y)) : sky(d, 1. - uEnv); if (uEnv < .5) { vec4 a = air(cameraPosition, d * 2000.); c = c * a.a + a.rgb; }
      if (uUnder > .5) c = mix(uDeep, uDeep * 3.5, smoothstep(-.4, 1., d.y)); gl_FragColor = vec4(c, 1.); ${OUT} gl_FragColor.rgb += (texelFetch(uGrain, ivec2(gl_FragCoord.xy) & 63, 0).r - .5) / 255.; }`});      // half a step of grain, or thick weather shows the screen's own steps as rings
  const dome = new T.Mesh(new T.SphereGeometry(1, 48, 32), domeMat); dome.frustumCulled = false; dome.renderOrder = -100; group.add(dome);
  const envMat = domeMat.clone(); envMat.uniforms = {...domeMat.uniforms, uEnv: {value: 1}, uUnder: {value: 0}}; const envScene = new T.Scene(), envDome = new T.Mesh(dome.geometry, envMat); envDome.frustumCulled = false; envScene.add(envDome);
  const pmrem = new T.PMREMGenerator(renderer); let env = null, envWait = 0, envKey = 0;

  const hemi = new T.HemisphereLight(0xffffff, 0x445055, 1); group.add(hemi);
  const sun = new T.DirectionalLight(0xffffff, 2); sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -.0006; sun.shadow.normalBias = .1;
  Object.assign(sun.shadow.camera, {left: -76, right: 76, top: 46, bottom: -46, near: 10, far: 280}); ship.add(sun, sun.target); sun.target.position.set(0, 9, 0);
  // The shadows are drawn only now and then. In between they must ride with her as she rolls, or they slide off what casts them.
  const sh = sun.shadow, drawnAt = sh.updateMatrices, held = new T.Matrix4(), back = new T.Matrix4(); sh.updateMatrices = l => { drawnAt.call(sh, l); held.copy(sh.matrix).multiply(ship.matrixWorld) };
  const holdShadows = () => sh.matrix.copy(held).multiply(back.copy(ship.matrixWorld).invert());
  const shadowDir = V();

  const smoke = puffs(kit, 420, 1.1); let smokeDue = 0, funnel = null;
  const nameOf = o => o.userData.n ?? o.userData.name ?? o.name ?? '';

  // ---------------------------------------------------------------- what falls. Nothing is drawn under a roof: the roof map says how high the ship stands at each spot.
  const ROOF = /* glsl */`uniform sampler2D uRoof; uniform mat4 uShipInv;
    float open(vec3 w){ vec3 q = (uShipInv * vec4(w, 1.)).xyz; vec2 t = vec2(q.x / ${(2 * RX).toFixed(1)} + .5, .5 - q.z / ${(2 * RZ).toFixed(1)}); return any(lessThan(t, vec2(0.))) || any(greaterThan(t, vec2(1.))) ? 1. : step(textureLod(uRoof, t, 0.).r + .02, q.y); }`;
  const air = {uTex: sky.uTex, uSquall: sky.uSquall, uHaze: sky.uHaze, uTime: sky.uTime, uDens: shared.uDens, uShipInv: shared.uShipInv, uRoof: {value: roof.texture}, uPx: {value: 1}, uLamp: {value: 0}};
  const flakeCol = airU.uAirCol, dropCol = {value: V()};

  // Flakes and drops: a box of them kept in front of the camera. They hold their places in the world while the box moves, so
  // nothing slides when the camera turns. Each is a small card drawn from where it is back to where it was a shutter's
  // time ago: a flake when it dawdles, a streak when it is driven.
  const CLASSES = [[.86, .8, .05], [.96, 1, -.03], [1.05, 1.3, .02], [1.16, .55, -.06]];      // of speed, of fall, off the wind
  const card = new T.PlaneGeometry(2, 2);
  function fall({count, box, wide, least, shutter, sway, wind, down, color, strength, shape, seed, clear}) {
    const g = new T.InstancedBufferGeometry(), S = new Float32Array(count * 4), r = rng(seed); for (let i = 0; i < S.length; i++) S[i] = r(); g.index = card.index; g.setAttribute('position', card.attributes.position); g.setAttribute('aS', new T.InstancedBufferAttribute(S, 4)); g.instanceCount = count;
    const four = () => CLASSES.map(() => V()), u = {...air, uShift: {value: four()}, uVel: {value: four()}, uBox: {value: V(...box)}, uMid: {value: V()}, uAmt: {value: 0}, uColor: color, uWide: {value: new T.Vector3(...wide, least)}, uShut: {value: shutter}, uSway: {value: new T.Vector2(...sway)}, uStrength: {value: strength}, uNear: {value: new T.Vector2(...clear)}};
    const mat = new T.ShaderMaterial({transparent: true, depthWrite: false, fog: false, side: T.DoubleSide, uniforms: u,
      vertexShader: `attribute vec4 aS; uniform vec3 uShift[4], uVel[4], uBox, uMid, uWide; uniform vec2 uSway, uNear; uniform float uLamp, uAmt, uPx, uTime, uShut, uStrength, uDens; uniform sampler2D uTex; ${SQUALL} ${ROOF}
        varying vec2 vP; varying float vL, vA, vK, vUp, vW, vLamp; flat varying float vS;
        void main(){ gl_Position = vec4(2., 2., 2., 1.); vP = vec2(0.); vL = vA = vK = vS = vUp = vW = vLamp = 0.;
          int c = gl_InstanceID & 3; float r = aS.w, r2 = fract(r * 97.13), r3 = fract(r * 413.7), r4 = fract(r * 1597.3);
          vec3 p = mod(aS.xyz * uBox + uShift[c] - uMid + .5 * uBox, uBox) - .5 * uBox; vec3 e = abs(p) / uBox; p += uMid; vec3 v = uVel[c];
          float s = squall(p.xz); if (r3 > uAmt * mix(1., .22 + 1.15 * s, uSquall.w)) return;
          float a = smoothstep(.5, .38, max(max(e.x, e.z), e.y));
          vec3 ph = vec3(uTime * uSway.y) * vec3(.8 + r2 * .5, .6 + r3 * .5, .9 + r4 * .4) + aS.yzx * 25.1 + r * 6.; p += uSway.x * sin(ph) * vec3(1., .5, 1.); v += uSway.x * uSway.y * cos(ph) * vec3(1., .5, 1.);
          vec3 q = p - v * uShut; float d = distance(p, cameraPosition); a *= smoothstep(uNear.x, uNear.y, d); if (a < .01 || p.y < ${(LEVEL - 3).toFixed(1)} || open(p) * open(q) < .5) return;
          vec4 A = viewMatrix * vec4(p, 1.), B = viewMatrix * vec4(q, 1.); if (A.z > -.12 || B.z > -.12) return;
          float w = mix(uWide.x, uWide.y, r2 * r2) * .5, h = max(w, uWide.z * .5 * -A.z / uPx); vec2 D = A.xy / -A.z - B.xy / -B.z; float L = length(D); D = L > 1e-6 ? D / L : vec2(0., 1.);
          if (L * -A.z < h * .6) { float t = r * 6.283 + uTime * (r4 - .5) * 3.; D = vec2(cos(t), sin(t)); }
          vW = smoothstep(.75, 1., w / h); vL = .5 * L * -A.z / h; vP = position.xy * vec2(1., 1. + vL); vS = r; vA = a * uStrength * mix(.55, 1., w / h) * mix(1., .72, smoothstep(0., 14., vL)); vK = d * uDens; vK = 1. - exp(-vK * vK); { vec3 o = (uShipInv * vec4(p, 1.)).xyz; vLamp = uLamp * (.3 + r3) * smoothstep(9., 0., length(max(abs(o.xz) - vec2(60., 5.5), 0.))) * smoothstep(25., 14., o.y); }   // after dark the deck lamps catch it
          vUp = smoothstep(.0, .22, (p.y - cameraPosition.y) / d);
          vec4 E = position.y > 0. ? A : B; float hh = h * E.z / A.z; E.xy += (D * position.y + vec2(D.y, -D.x) * position.x * ${shape ? '(1. - .5 * r3 * abs(sin(uTime * (1. + 3. * r4) + r * 40.)))' : '1.'}) * hh; gl_Position = projectionMatrix * E; gl_Position.z = max(gl_Position.z, -.999 * gl_Position.w); }`,
      fragmentShader: `uniform vec3 uColor, uHaze; varying vec2 vP; varying float vL, vA, vK, vUp, vW, vLamp; flat varying float vS;
        void main(){ vec2 q = vec2(vP.x, sign(vP.y) * max(abs(vP.y) - vL, 0.)); float r = length(q);
          ${shape ? 'if (vL < 3.) { float t_ = atan(q.y, q.x); r *= 1. + (.20 * sin(t_ * 3. + vS * 50.) + .13 * sin(t_ * 5. + vS * 170.) + .08 * sin(t_ * 9. + vS * 90.) + .41) * (1. - vL / 3.); }' : ''}
          float t = vP.y / (1. + vL), thin = 1. - smoothstep(1., 5., vL) * vW * .38 * (1. - t); r /= thin; float a = smoothstep(1., ${shape ? '.3' : '.1'}, r) * mix(1., .30 + .70 * smoothstep(-1., .6, t), smoothstep(1., 5., vL)) * vA * (1. - vK); if (a < .004) discard; gl_FragColor = vec4(mix(mix(uColor * (.82 + .34 * fract(vS * 77.)), uHaze * .5, vUp * step(.45, fract(vS * 31.)) * .8) + vec3(.34, .25, .15) * vLamp, uHaze, vK), a)   /* against the sky half of them show dark */; ${OUT} }`});
    const m = new T.Mesh(g, mat); m.frustumCulled = false; m.renderOrder = 30; m.visible = false; group.add(m); return {m, u, box, wind, down, sway, strength, shut: shutter};
  }
  const snow = [
    {count: 22000, box: [15, 11, 15], wide: [.008, .032], least: 1.7, shutter: 1 / 55, sway: [.16, 1.7], shape: true, strength: 1, clear: [.35, 1.3]},
    {count: 34000, box: [58, 38, 58], wide: [.015, .042], least: 1.7, shutter: 1 / 45, sway: [.3, 1.3], shape: true, strength: .85, clear: [6, 13]},
    {count: 46000, box: [270, 130, 270], wide: [.05, .15], least: 1.5, shutter: 1 / 30, sway: [.8, .9], shape: false, strength: .75, clear: [18, 40]},
  ].map((o, i) => fall({...o, seed: 4 + i, color: flakeCol, wind: 1, down: 1.25}));
  const rain = [
    {count: 9000, box: [14, 11, 14], wide: [.003, .007], least: 1.7, shutter: 1 / 34, strength: .8, clear: [.5, 1.6]},
    {count: 20000, box: [54, 38, 54], wide: [.008, .018], least: 1.7, shutter: 1 / 26, strength: .7, clear: [4, 9]},
    {count: 22000, box: [230, 120, 230], wide: [.03, .07], least: 1.5, shutter: 1 / 16, strength: .6, clear: [18, 40]},
  ].map((o, i) => fall({...o, seed: 14 + i, sway: [0, 1], shape: false, color: dropCol, wind: .9, down: 9}));

  // Rain striking the ship: little crowns wherever the roof map finds a deck.
  const splash = (() => {
    const count = 3600, g = new T.InstancedBufferGeometry(), S = new Float32Array(count * 4), r = rng(77); for (let i = 0; i < S.length; i++) S[i] = r(); g.index = card.index; g.setAttribute('position', card.attributes.position); g.setAttribute('aS', new T.InstancedBufferAttribute(S, 4)); g.instanceCount = count;
    const u = {...air, uShip: {value: ship.matrixWorld}, uAmt: {value: 0}, uColor: dropCol};
    const m = new T.Mesh(g, new T.ShaderMaterial({transparent: true, depthWrite: false, fog: false, uniforms: u,
      vertexShader: `attribute vec4 aS; uniform mat4 uShip; uniform float uTime, uAmt, uDens, uPx; uniform sampler2D uRoof; varying vec2 vP; varying float vA, vT;
        void main(){ gl_Position = vec4(2., 2., 2., 1.); vP = position.xy; vA = vT = 0.; float n = uTime * (4. + 2. * aS.z) + aS.w * 9., i = floor(n); vT = fract(n); vec2 r = fract(aS.xy + i * vec2(.7548777, .5698403)); if (aS.z > uAmt) return;
          float y = textureLod(uRoof, vec2(r.x, 1. - r.y), 0.).r; if (y < 9.) return; vec4 p = viewMatrix * uShip * vec4((r.x - .5) * ${(2 * RX).toFixed(1)}, y + .03, (r.y - .5) * ${(2 * RZ).toFixed(1)}, 1.); float d = -p.z; if (d < .3) return;
          float s = max(.035 + .055 * vT, .8 * d / uPx); p.xy += position.xy * vec2(s, s * .7) + vec2(0., s * .6); vA = (1. - vT) * smoothstep(110., 30., d) * .7; gl_Position = projectionMatrix * p; }`,
      fragmentShader: `uniform vec3 uColor; varying vec2 vP; varying float vA, vT; void main(){ float r = length(vP * vec2(1., 1.2) + vec2(0., .4)), a = smoothstep(.34, .1, abs(r - .35 - .4 * vT)) * smoothstep(-.7, -.1, vP.y + .3) * vA; if (a < .01) discard; gl_FragColor = vec4(uColor, a); ${OUT} }`}));
    m.frustumCulled = false; m.renderOrder = 28; m.visible = false; group.add(m); return {m, u};
  })();

  // ================================================================ weather
  weather.settled = 0; let wet = 0, plaster = 0, breath = 1, hurry = 0, auto = true, name = 'Overcast', hour = 15, hPa = 1006, dir = 2.4, gustA = 0, gustB = 0, veer = 0, manualDir = 2.45;
  // Lows march in from the west. Pressure, and through its gradient the wind, come from whichever are near.
  const lows = [{e: -1350, n: -250}, {e: -3700, n: 350}, {e: -5900, n: -500}].map(l => ({...l, depth: 34 + rand() * 14, r: 520 + rand() * 120, v: 11 + rand() * 4}));
  function systems(dt) {
    let p = 1021, ge = 0, gn = 0, sector = 0;
    for (const l of lows) {
      l.e += l.v * dt * CLOCK / 1000; if (l.e > 2400) Object.assign(l, {e: Math.min(...lows.map(q => q.e)) - 1700 - rand() * 1100, n: (rand() - .5) * 1300, depth: 22 + rand() * 30, r: 430 + rand() * 240, v: 10 + rand() * 6});
      const d = l.depth * Math.exp(-(l.e * l.e + l.n * l.n) / (2 * l.r * l.r)); p -= d; sector += clamp(d / 14) * clamp(l.e / l.r, -1, 1); ge -= d * l.e / (l.r * l.r); gn -= d * l.n / (l.r * l.r);          // hPa per km, at the ship
    }
    const k = .1 / (1.25 * -1.263e-4) * .58, east = -gn * k, north = ge * k, c = Math.cos(.35), s = Math.sin(.35), e = east * c + north * s, n = north * c - east * s;     // geostrophic, slowed and turned toward the low by friction
    const wind = Math.min(28, Math.hypot(e, n) + 1.5), warm = clamp(-n / 14, -1, 1), cloud = clamp(.12 + (1016 - p) / 26 + .22 * warm - .38 * sector), wet = smooth(.72, 1, cloud) * smooth(1008, 992, p), air = 33 + 8 * warm - (wind > 14 ? 3 : 0), fog = smooth(7, 3, wind) * smooth(-.3, .1, warm) * .95, cold = smooth(36, 31, air);
    const rn = wet * (1 - cold), sn = wet * cold, vis = 30000 * Math.pow(.011, Math.max(fog, sn * smooth(9, 24, wind), sn * .7, rn * .5));
    return {dir: Math.atan2(e, n) - HEADING * Math.PI / 180, a: [wind, p, cloud, rn, sn, fog + .5 * sn * smooth(12, 24, wind), vis, air]};
  }
  function classify() { const w = weather; return w.snow > .35 && w.wind > 16 ? 'Blizzard' : w.wind > 17 ? 'Gale' : w.fog > .45 ? 'Fog' : w.snow > .15 ? 'Snow' : w.rain > .15 ? 'Rain' : w.cloud > .6 ? 'Overcast' : 'Clear' }
  function forecast(dt, now) {
    const s = systems(auto ? dt : 0), aim = auto ? s.a : AIM[name], rate = (hurry = Math.max(0, hurry - dt)) > 0 && !auto ? 5 : 1, ease = tau => now ? 1 : 1 - Math.exp(-dt * rate / tau), w = weather; if (!auto) { manualDir += (rand() - .5) * .05 * Math.sqrt(dt); manualDir += (2.45 - manualDir) * dt * .02 }
    w.wind += (aim[0] - w.wind) * ease(7); hPa += (aim[1] - hPa) * ease(9); w.cloud += (aim[2] - w.cloud) * ease(8); w.rain += (aim[3] - w.rain) * ease(6); w.snow += (aim[4] - w.snow) * ease(6); w.fog += (aim[5] - w.fog) * ease(9); w.air += (aim[7] - w.air) * ease(14);
    w.visibility = Math.exp(mix(Math.log(w.visibility), Math.log(aim[6]), ease(9))); w.pressure = hPa * .02953; dir += turn((auto ? s.dir : manualDir) - dir) * ease(10);
    // gusts: a slow surge and a quick flutter, both growing with the wind
    const d = Math.max(dt, 1e-4), n = () => (rand() + rand() + rand() - 1.5) * 2; gustA += -gustA * d / 7 + n() * Math.sqrt(d) * .30; gustB += -gustB * d / 1.1 + n() * Math.sqrt(d) * .45; veer += -veer * d / 9 + n() * Math.sqrt(d) * .05;
    w.gust = Math.max(0, w.wind * (1 + .24 * gustA + .10 * gustB)); w.windDir = turn(dir + veer * .8);
    // Snow lies in cold air and goes when it is mild; rain takes it faster. A blizzard also plasters the side it blows on.
    const falling = w.snow > .08 && w.air < 34 ? w.snow : 0; w.settled = clamp(w.settled + dt * rate * (falling ? falling * .022 * (1.02 - w.settled) : -(.002 + .012 * smooth(33, 38, w.air) + .05 * w.rain) * (.15 + w.settled))); wet += (clamp(w.rain * 1.6) - wet) * (1 - Math.exp(-dt / (w.rain > .1 ? 6 : 25)));
    plaster = clamp(plaster + dt * rate * (falling && w.wind > 14 ? .02 : -.012)); breath += ((calm < 1 ? 1 : clamp(1 + .55 * gustA, .45, 1.9)) - breath) * (1 - Math.exp(-d / 1.5));
    // the sea takes longer to rise than the wind, and longer still to go down
    const full = Math.min(5.4, .0165 * w.wind * w.wind) + .15; w.sea += (Math.hypot(full, w.swell) - w.sea) * ease(full > w.sea ? 16 : 26); w.waveDir += turn(dir - w.waveDir) * ease(45); w.name = auto ? classify() : name;
  }

  // ---------------------------------------------------------------- light and sky for the hour
  const A3 = (v, a, o = 0) => v.set(a[o], a[o + 1], a[o + 2]), lum = v => v.x * .3 + v.y * .59 + v.z * .11;
  let light = 1, shade = 0, day = 1; const tmp2 = V(), puff = tex.image.data, side = tex.image.width;
  /** How much cloud stands in front of the sun: the same heaps that sky() draws, looked up where the sun is. */
  function veil(S, c) {
    if (S.y < .02 || c < .03 || c > .85) return 0; const px = S.x / (S.y + .16) * 1.5 + sky.uDrift.value.x, py = S.z / (S.y + .16) * 1.5 + sky.uDrift.value.y;
    const b = (u, w) => { u = (u % 1 + 1) % 1 * side - .5; w = (w % 1 + 1) % 1 * side - .5; const i = Math.floor(u), j = Math.floor(w), s = u - i, t = w - j, g = (x, y) => puff[(((y + side) % side) * side + (x + side) % side) * 4 + 2] / 255; return mix(mix(g(i, j), g(i + 1, j), s), mix(g(i, j + 1), g(i + 1, j + 1), s), t) };
    const n = clamp((.66 * b(px * .21, py * .21) + .34 * b(px * .67 + .37, py * .67 + .37) - .22) * 1.75), e = 1 - c * 1.12; return smooth(e, e + .25, n) * (1 - smooth(.45, .8, c)) * smooth(0, .09, S.y);
  }
  function skyState() {
    const H = (hour - 12) * 15 * Math.PI / 180, sa = Math.sin(LAT) * Math.sin(DECL) + Math.cos(LAT) * Math.cos(DECL) * Math.cos(H), alt = Math.asin(sa), east = -Math.cos(DECL) * Math.sin(H), north = Math.sin(DECL) * Math.cos(LAT) - Math.cos(DECL) * Math.sin(LAT) * Math.cos(H);
    const bear = Math.atan2(east, north) - HEADING * Math.PI / 180, a = alt * 180 / Math.PI, S = sky.uSun.value.set(Math.cos(bear) * Math.cos(alt), sa, Math.sin(bear) * Math.cos(alt)), M = sky.uMoon.value.set(.42, .52, .74).normalize();
    const c = weather.cloud, f = weather.fog, dull = smooth(.25, .95, c), t = table([[-16, .013, .022, .050, .040, .056, .090], [-8, .024, .042, .10, .088, .098, .142], [-2, .070, .115, .240, .30, .25, .25], [6, .115, .225, .45, .56, .56, .57], [20, .10, .24, .56, .60, .72, .84], [45, .11, .27, .62, .66, .79, .91]], a);
    A3(sky.uZen.value, t); A3(sky.uHor.value, t, 3); A3(sky.uWarm.value, table([[-11, 0, 0, 0], [-4, .42, .15, .05], [2, .62, .27, .09], [12, .18, .11, .05], [26, 0, 0, 0]], a));
    const storm = smooth(.35, .9, weather.snow) * smooth(12, 24, weather.wind), g = lum(sky.uHor.value) * mix(1, .74, dull) * mix(1, .8, smooth(15, 26, weather.wind)) * mix(1, .55, storm), grey = V(g * .94, g * .985, g * 1.04);
    sky.uHaze.value.copy(sky.uHor.value).lerp(grey, Math.max(dull, f)); sky.uCloudLit.value.copy(grey).multiplyScalar(mix(1.14, .92, smooth(14, 22, weather.wind))).addScaledVector(sky.uWarm.value, .35 * (1 - dull)); if (a > 0) sky.uCloudLit.value.multiplyScalar(mix(1.35, 1, dull));
    sky.uCloudDark.value.copy(grey).multiplyScalar(mix(.58, .40, smooth(12, 24, weather.wind))); { const nt = smooth(-3, -10, a), hz = sky.uHor.value; sky.uCloudLit.value.lerp(hz, nt * .75); sky.uCloudDark.value.lerp(tmp2.copy(hz).multiplyScalar(.6), nt * .75); iceMat.color.setScalar(mix(1, .5, nt)) } sky.uCloud.value = c; sky.uFog.value = f; sky.uStars.value = smooth(-5, -12, a);
    const l = table([[-1.5, 0, 1, .5, .25], [4, 1.3, 1, .60, .34], [14, 2.7, 1, .82, .63], [42, 3.3, 1, .94, .85]], a), through = (1 - .93 * dull) * (1 - .8 * f) * (1 - .8 * (shade += (veil(S, c) - shade) * .04)), night = smooth(-4, -9, a);
    sky.uSunCol.value.set(l[1], l[2], l[3]).multiplyScalar(l[0] * through);
    day = smooth(-7, 7, a) * mix(1, .72, dull) * mix(1, .8, f) * mix(1, .75, storm); const useSun = a > -2; if (useSun) { shared.uKey.value.copy(S); shared.uKeyCol.value.copy(sky.uSunCol.value) } else { shared.uKey.value.copy(M); shared.uKeyCol.value.set(.20, .25, .34).multiplyScalar(night * mix(1, .12, dull)) } sun.color.setRGB(...(useSun ? l.slice(1) : [.62, .74, 1])); sun.intensity = useSun ? l[0] * through : 1.15 * night * mix(1, .3, dull);
    const D = (useSun ? S : M).clone(); if (D.y < .06) { D.y = .06; D.normalize() } sun.position.copy(D).multiplyScalar(130).add(sun.target.position); if (shadowDir.distanceTo(D) > .01) { shadowDir.copy(D); renderer.shadowMap.needsUpdate = true }
    const hi = table([[-16, 1.0], [-8, 1.0], [-2, 1.05], [6, 1.25], [20, 1.55], [45, 1.7]], a)[0] * mix(1, 1.12, dull) * mix(1, .85, smooth(16, 26, weather.wind)), hc = sky.uZen.value.clone().multiplyScalar(1 - dull).addScaledVector(sky.uHaze.value, .55 + dull), mx = Math.max(hc.x, hc.y, hc.z); hemi.intensity = hi * mix(1, .8, storm); hemi.color.setRGB(hc.x / mx, hc.y / mx, hc.z / mx).lerp(new T.Color(1, 1, 1), .35);
    hemi.groundColor.setRGB(.24, .29, .31); light = lum(sky.uHaze.value); shared.uAmb.value.copy(sky.uHaze.value).multiplyScalar(.85 + .5 * night).addScaledVector(sky.uZen.value, .15); shared.uDeep.value.set(.024, .058, .056).multiplyScalar(light * 1.05 + .035);
    // Part of what shortens the view is in the shells, where it comes and goes; the rest is even.
    // Seen from farther off than the ship is long, the air thins, or a narrow screen that has to stand well back would lose her.
    const back = Math.min(1, 165 / Math.max(1, camera.position.length())), w = weather, blow = smooth(8, 20, w.wind), lift = Math.max(smooth(.1, .8, w.snow), smooth(.2, .8, w.fog)); shared.uDens.value = 1.55 / w.visibility * mix(1, mix(.42, .5, smooth(.1, .8, w.snow)), lift) * back;
    airU.uAirAmt.value.x = smooth(.05, 1, w.snow) * mix(.0070, .0036 * breath, blow) * back; airU.uAirAmt.value.y = w.rain * .0021; airU.uAirAmt.value.z = smooth(.35, .95, f * (1 - w.snow)) * .013;
    flakeCol.value.copy(shared.uAmb.value).multiplyScalar(mix(1.5, 2.8, storm)).addScaledVector(sky.uSunCol.value, .06); dropCol.value.copy(shared.uAmb.value).multiplyScalar(1.45);
    air.uLamp.value = smooth(3, -7, a); sky.uAurora.value = sky.uStars.value * smooth(.6, .3, c) * (1 - f) * .9; sky.uIce.value = smooth(.5, .3, c) * smooth(34, 28, w.air) * smooth(-1, 4, a); sky.uScud.value.z = smooth(.55, .85, c) * smooth(8, 20, w.wind) * (1 - storm * .5);
  }
  const fog = new T.FogExp2(0xffffff, .0001), ORIGIN = new T.Vector2(), ahead = V();
  /** three.js mixes fog in after tone mapping, so its colour has to be tone mapped here to match the sky. */
  function aces(v, out) {
    if (renderer.toneMapping !== T.ACESFilmicToneMapping) return out.setRGB(v.x, v.y, v.z); const e = renderer.toneMappingExposure / .6, a = v.x * e, b = v.y * e, c = v.z * e, f = x => (x * (x + .0245786) - .000090537) / (x * (.983729 * x + .4329510) + .238081);
    const R = f(.59719 * a + .35458 * b + .04823 * c), Gr = f(.07600 * a + .90834 * b + .01566 * c), B = f(.02840 * a + .13383 * b + .83777 * c); return out.setRGB(clamp(1.60475 * R - .53108 * Gr - .07367 * B), clamp(-.10208 * R + 1.10813 * Gr - .00605 * B), clamp(-.00327 * R - .07276 * Gr + 1.07602 * B));
  }
  function refreshEnv(dt) {
    envWait -= dt; const key = light * 40 + weather.cloud * 6 + weather.fog * 6 + hour * 3; if (envWait > 0 || (env && Math.abs(key - envKey) < .8)) return; envWait = 5; envKey = key;
    const n = pmrem.fromScene(envScene, .03, .1, 10, {size: 64}); env?.dispose(); env = n; scene.environment = env.texture;
  }

  // ---------------------------------------------------------------- frame
  /** Before the water moves: the forecast, the sky and the light. */
  function before(dt) {
    if ((roofWait -= dt) <= 0) { roofWait = .7; readRoof() }
    if (auto) hour = (hour + dt / 60) % 24;                                      // left to itself, a day goes by in twenty-four minutes
    forecast(dt); skyState(); refreshEnv(dt); sky.uDrift.value.x -= dt * Math.cos(weather.waveDir) * (.004 + weather.wind * .0011); sky.uDrift.value.y -= dt * Math.sin(weather.waveDir) * (.004 + weather.wind * .0011);
    sky.uScud.value.x -= dt * Math.cos(weather.waveDir) * weather.wind * .0052 * pace; sky.uScud.value.y -= dt * Math.sin(weather.waveDir) * weather.wind * .0052 * pace;
  }
  /** After the ship has moved. app is the wind felt aboard, in the world's frame; under is true with the camera below the surface. */
  function after(dt, {app, under}) {
    aces(sky.uHaze.value, fog.color); fog.density = shared.uDens.value; if (under) { aces(tmp2.copy(shared.uDeep.value).multiplyScalar(1.6), fog.color); fog.density = .0045 } scene.fog = fog;
    if (!funnel) ship.traverse(o => { if (o.isMesh && /^stack ?\/ ?stack|^stack_+stack/.test(nameOf(o))) funnel = o });
    // Smoke: in light airs it climbs and spreads; in a gale it is torn off flat at the lip, even dragged down behind the funnel.
    const W = weather.wind, tear = smooth(9, 22, W), hard = Math.hypot(app.x, app.z), every = Math.max(.034, .075 / (1 + tear * 1.1));
    smokeDue -= dt; while (smokeDue <= 0) { smokeDue += every; if (funnel && !funnel.visible) continue; const p = ship.localToWorld(V(-2.33 + (rand() - .5) * .8, 24.6, (rand() - .5) * .8)); smoke.emit({p, v: V((rand() - .5) * .6, (3.2 + rand()) * mix(1, .3, tear), (rand() - .5) * .6), t: 0, life: mix(15, 9, tear), size: 1.5, shade: .16 + rand() * .1, alpha: 0, seed: rand(), g: .8 + rand() * .6, up: mix(.55 + 6 / (4 + W), -.5 + rand() * .9, tear)}) }
    smoke.step(dt, (p, d) => { const k = Math.min(1, d * mix(1.6, 5, tear)), rough = 9 + tear * 26; p.v.x += (app.x * .92 - p.v.x) * k; p.v.z += (app.z * .92 - p.v.z) * k; p.v.y += (p.up - p.v.y) * d * mix(.7, 2.4, tear); p.v.x += (rand() - .5) * d * rough; p.v.z += (rand() - .5) * d * rough; p.v.y += (rand() - .5) * d * rough * tear; p.p.addScaledVector(p.v, d); const u = p.t / p.life; p.size = 1.5 + p.g * mix(9, 7, tear) * Math.pow(u, .8) * (1 + W * .02); p.alpha = mix(.62, .5, tear) * Math.min(1, p.t * 5) * Math.pow(1 - u, 1.7); p.shade += d * .025 });

    // Wind, for everything that flies. On a quiet day the ship's own way through the air is played down, so that snow falls.
    const sq = sky.uSquall.value, way = Math.max(hard, .01); sq.set(app.x / way, app.z / way, (sq.z + hard * dt * pace) % 4096, smooth(5, 18, W));
    from.set(-sq.x, -sq.y).rotateAround(ORIGIN, Math.atan2(ship.matrixWorld.elements[2], ship.matrixWorld.elements[0])); lying.set(weather.settled, wet * smooth(32, 35, weather.air), plaster * weather.settled, 0);
    camera.getWorldDirection(ahead); air.uPx.value = renderer.domElement.height * camera.projectionMatrix.elements[5] * .5;
    const carry = mix(.3, .95, smooth(5, 16, W)), flutter = calm < 1 ? .4 : 1;
    for (const [set, amt, k] of [[snow, weather.snow, carry], [rain, weather.rain, .8]]) for (const f of set) {
      f.m.visible = amt > .02 && !under; if (!f.m.visible) continue; const u = f.u; const race = set === rain ? 0 : smooth(12, 24, W); u.uShut.value = f.shut * (set === rain ? 1 : mix(.3, 1, smooth(6, 18, W))) * (1 + 1.2 * race); u.uStrength.value = f.strength * (1 - .5 * race);      /* driven hard, each flake is a longer and fainter streak, so that one picture runs into the next */ u.uAmt.value = Math.min(1, amt * (set === rain ? 1.2 : 1.7)); u.uMid.value.copy(kit.eye); u.uMid.value.x += ahead.x * f.box[0] * .38; u.uMid.value.y += ahead.y * f.box[1] * .38; u.uMid.value.z += ahead.z * f.box[2] * .38; u.uSway.value.set(f.sway[0] * flutter, f.sway[1] * mix(1, 3.2, smooth(8, 22, W)) * pace);
      CLASSES.forEach(([fast, sink, off], i) => { const s = f.wind * k * fast, v = u.uVel.value[i].set((app.x - app.z * off) * s, -f.down * (set === rain ? .8 + sink * .2 : sink), (app.z + app.x * off) * s), q = u.uShift.value[i]; v.multiplyScalar(pace); q.addScaledVector(v, dt); q.set(q.x % f.box[0], q.y % f.box[1], q.z % f.box[2]) }) }
    splash.m.visible = weather.rain > .03 && !under; splash.u.uAmt.value = weather.rain;
    const v = rain[1].u.uVel.value[1]; if (v.y) airU.uAirSlant.value.set(-v.x / v.y, -v.z / v.y);
    airU.uAirAmt.value.w = mix(.8, .60, smooth(12, 24, W));
    airU.uAirOn.value = under ? 0 : 1; airU.uAirIn.value += ((kit.roofed ? 1 : 0) - airU.uAirIn.value) * Math.min(1, dt * 5);
  }
  /** Goes straight to a weather by name, or to whatever the passing systems give. */
  function jump(n) { if (n) pick(n); forecast(0, true); weather.sea = Math.hypot(Math.min(5.4, .0165 * weather.wind ** 2) + .15, weather.swell); weather.waveDir = dir; weather.settled = {Snow: .8, Blizzard: .92}[weather.name] ?? 0; plaster = weather.name === 'Blizzard' ? .85 : 0; wet = clamp(weather.rain * 1.6); envWait = 0; envKey = -99; skyState() }
  function pick(n) { if (!AIM[n]) return false; auto = false; name = n; hurry = 12; return true }
  return {before, after, jump, pick, sun, hemi, holdShadows, fog, frost: m => airy(frost(m, kit), kit), airy: m => airy(m, kit), get env() { return env },
    get day() { return day }, get hour() { return hour }, set hour(h) { hour = ((h % 24) + 24) % 24; envWait = 0 }, get auto() { return auto }, set auto(v) { auto = !!v }};
}
