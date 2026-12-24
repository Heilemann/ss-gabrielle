// Bounced light. bake.py has worked out, for a grid of points through the whole ship, how much light the lamps send round each room by way of its walls and
// furniture, and how much of the open sky gets in through ports, doors and hatches. Here every surface looks itself up in that grid. The lamps' share is
// stored in colour; the sky's is only a share, so it brightens, dims and reddens with the hour, the sun and the clouds.
import * as T from 'three';
const GLSL = /* glsl */`
uniform sampler3D uGlowTex; uniform mat4 uGlowInv; uniform vec3 uGlowLo, uGlowSize, uGlowSun, uGlowSunCol, uGlowLamp; uniform vec4 uGlow; uniform float uGlowDay; varying vec3 vGlowAt;
float glowIn(float x){ return pow(x, .42) * smoothstep(.001, .012, x); }           // the eye makes much of a little daylight, but a pinhole at a seam is none
float glowSky(vec3 n){ return .675 + .325 * n.y; }
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
uniform mat4 directionalShadowMatrix[NUM_DIR_LIGHT_SHADOWS];
#endif
vec4 glowAt(vec3 u, float layer){ return textureLod(uGlowTex, vec3(u.x, u.z, (clamp(u.y, uGlow.z, 1. - uGlow.z) + layer) * .25), 0.); }    // four grids, one on top of another
`;
// Close by, the lamps are real and cast shadows. Farther than those reach, what the grid knows of every lamp takes over.
const LAMPS = T.ShaderChunk.lights_fragment_begin.replace('getPointLightInfo( pointLight, geometryPosition, directLight );', '$& directLight.color *= glowNear;')
  .replace('directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ]', 'directLight.color *= glowSun(); $&');
// Sunlight creeps in along the joints of walls and decks, where the shadow map is too coarse. Under cover, a spot is only sunlit if the air just in front of it is too.
const SUN = /* glsl */`
float glowSun(){
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
  if (uGlow.w < .5 || uGlow.y < .5) return 1.;
  vec3 p = (uGlowInv * vec4(vGlowAt, 1.)).xyz, u = (p + normalize(mat3(uGlowInv) * (cameraPosition - vGlowAt)) * .3 - uGlowLo) / uGlowSize; if (max(max(abs(u.x - .5), abs(u.y - .5)), abs(u.z - .5)) > .5) return 1.;
  float a = glowAt(u, 0.).a, cover = 1. - smoothstep(.08, .2, a * a); if (cover < .01) return 1.;
  vec4 c = directionalShadowMatrix[0] * vec4(vGlowAt + normalize(cameraPosition - vGlowAt) * .28, 1.);
  return mix(1., getShadow(directionalShadowMap[0], directionalLightShadows[0].shadowMapSize, directionalLightShadows[0].shadowIntensity, directionalLightShadows[0].shadowBias, directionalLightShadows[0].shadowRadius, c), cover);
#else
  return 1.;
#endif
}
`;
const START = /* glsl */`
float glowFar = uGlow.w > .5 ? smoothstep(6.5, 11., length(vViewPosition)) : 0., glowNear = 1. - glowFar * uGlowLamp.z;
${LAMPS}`;
const USE = /* glsl */`
#include <lights_fragment_maps>
if (uGlow.w > .5) {
  vec3 gn = normalize(mat3(uGlowInv) * inverseTransformDirection(normal, viewMatrix)), gv = normalize(mat3(uGlowInv) * (cameraPosition - vGlowAt)), gr = reflect(-gv, gn);
  vec3 ga_ = (uGlowInv * vec4(vGlowAt, 1.)).xyz, gp = ga_ + gn * .3 + gv * min(.3, length(vViewPosition) * .5), gu = (gp - uGlowLo) / uGlowSize;         // read a step out from the wall and a step toward the eye, or the next cabin would shine through it
  vec4 ga = glowAt(gu, 0.), gb = glowAt(gu, 1.), gd = glowAt(gu, 3.); vec3 gc = glowAt(gu, 2.).xyz * 2. - 1.; gb.xyz = gb.xyz * 2. - 1.; gd.xyz = gd.xyz * 2. - 1.;
  float within = step(max(max(abs(gu.x - .5), abs(gu.y - .5)), abs(gu.z - .5)), .5), one = length(gd.xyz); ga *= ga; gd.w *= gd.w;
  float below = step(ga_.y, 12.3), burn = mix(uGlowDay, 1., below); vec3 lamps = ga.rgb * vec3(1., 1.148, 1.516) * uGlowLamp.x * within * burn * mix(1.2, 2.4, below); float open_ = within * uGlow.y, day = mix(1., glowIn(clamp(ga.a * max(1. + 2. * dot(gc, gn), 0.) / glowSky(gn), 0., 1.)), open_), gleam = mix(1., clamp(ga.a * max(1. + 2. * dot(gc, gr), 0.) / glowSky(gr), 0., 1.), open_);
  irradiance = irradiance * day + PI * lamps * max(1. + 2. * dot(gb.xyz, gn), 0.);
  irradiance += vec3(1., .716, .423) * gd.w * uGlowLamp.y * burn * within * mix(1., glowFar, uGlowLamp.z) * (max(dot(gd.xyz, gn), 0.) + (1. - one) * .25);
  irradiance += uGlowSunCol * ga.a * (1. - day) * max(dot(gc, uGlowSun), 0.) * open_;               // sun through the openings that face it, handed round the room
  iblIrradiance *= day; float sleek = 1. - smoothstep(.12, .75, material.roughness), roof = 1. - smoothstep(.1, .6, ga.a);          // under a roof, polished things mirror a room: pale ceiling, dark floor, a door or port, the lamps
  float gaze = atan(gr.z, gr.x), look = mix(.22, 1.5, smoothstep(-.35, .55, gr.y)) * (.72 + .5 * smoothstep(.25, .6, sin(gaze * 4. + ga_.x * .7) * (1. - abs(gr.y))));
  float spark = pow(max(dot(gr, normalize(gb.xyz + vec3(1e-4))), 0.), mix(6., 46., sleek)) * mix(.6, 5., sleek); vec3 room = lamps * max(1. + 2. * dot(gb.xyz, gr), 0.);
  radiance = radiance * gleam * mix(1., look, sleek * roof) + room * mix(1., look, sleek * roof) + lamps * spark * roof;
}`;
export async function createLight() {
  const d = await (await fetch('light.json')).json(), pic = await createImageBitmap(await (await fetch('light.webp')).blob(), {colorSpaceConversion: 'none', premultiplyAlpha: 'none'});
  const [X, Y, Z] = d.dim, k = document.createElement('canvas'); k.width = X * 6; k.height = Y * Z; const c = k.getContext('2d', {willReadFrequently: true}); c.drawImage(pic, 0, 0); const px = c.getImageData(0, 0, X * 6, Y * Z).data;
  const n = X * Y * Z * 4, D = new Uint8Array(n * 4);
  for (let r = 0, i = 0; r < Y * Z; r++) for (let x = 0; x < X; x++, i += 4) for (let q = 0; q < 4; q++) { const a = (r * X * 6 + x) * 4, at = s => a + s * X * 4, [rgb, one] = [[0, 3], [1], [2], [4, 5]][q], o = q * n + i; for (let c = 0; c < 3; c++) D[o + c] = px[at(rgb) + c]; D[o + 3] = one ? px[at(one)] : 255 }
  const t = new T.Data3DTexture(D, X, Z, Y * 4); t.format = T.RGBAFormat; t.minFilter = t.magFilter = T.LinearFilter; t.unpackAlignment = 4; t.needsUpdate = true;
  const u = {uGlowTex: {value: t}, uGlowInv: {value: new T.Matrix4()}, uGlowLo: {value: new T.Vector3(...d.lo).subScalar(d.cell / 2)}, uGlowSize: {value: new T.Vector3(X, Y, Z).multiplyScalar(d.cell)}, uGlowSun: {value: new T.Vector3(0, 1, 0)}, uGlowSunCol: {value: new T.Color(0, 0, 0)}, uGlowLamp: {value: new T.Vector3()}, uGlowDay: {value: 1}, uGlow: {value: new T.Vector4(0, 1, .5 / Y, 1)}};
  /** The cargo lamps let down into the deep holds: a cable, a tin shade and a bulb each. */
  function hang(ship) {
    const g = new T.Group(), tin = new T.MeshStandardMaterial({color: 0xd8d6cc, roughness: .5, side: T.DoubleSide}), cord = new T.MeshStandardMaterial({color: 0x16150f, roughness: .9}), bulb = new T.MeshStandardMaterial({color: 0xffdcae, emissive: 0xffb860, emissiveIntensity: 1.6});
    for (const [x, y, z] of d.hang ?? []) { const add = (geo, m, up) => { const o = new T.Mesh(geo, m); o.position.set(x, y + up, z); g.add(o) }, top = 9 - y; add(new T.CylinderGeometry(.012, .012, top - .3, 6), cord, .3 + (top - .3) / 2); add(new T.CylinderGeometry(.05, .24, .2, 20, 1, true), tin, .16); add(new T.CylinderGeometry(.05, .05, .08, 12), cord, .29); add(new T.SphereGeometry(.06, 14, 10), bulb, .07) }
    for (const m of [tin, cord]) this.lit(m); ship.add(g); this.hung = g; return (d.hang ?? []).map(p => [...p, 'hold']);
  }
  return {u, gain: 1, hang,
    /** The share of open sky at a spot aboard, 0 to 1. */
    sky(p) { const x = Math.round((p.x - d.lo[0]) / d.cell), y = Math.round((p.y - d.lo[1]) / d.cell), z = Math.round((p.z - d.lo[2]) / d.cell); return x < 0 || y < 0 || z < 0 || x >= X || y >= Y || z >= Z ? 1 : (D[((y * Z + z) * X + x) * 4 + 3] / 255) ** 2 },
    /** Lets one of the ship's materials stand in that light. */
    lit(m) {
      if (!m.isMeshStandardMaterial || m.transparent) return m; const was = m.onBeforeCompile, key = m.customProgramCacheKey.bind(m)();
      m.onBeforeCompile = function (sh, gl) { was.call(this, sh, gl); Object.assign(sh.uniforms, u);
        sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vGlowAt;').replace('#include <project_vertex>', '#include <project_vertex>\n  vGlowAt = (modelMatrix * vec4(transformed, 1.)).xyz;');
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + GLSL).replace('void main() {', SUN + 'void main() {').replace('#include <lights_fragment_begin>', START).replace('#include <lights_fragment_maps>', USE) };
      m.customProgramCacheKey = () => key + '|glow'; m.needsUpdate = true; return m;
    },
    /** lamps: how strongly they burn; inside: whether the real lamps near the eye are the cabin's, 0 to 1; day: whether there is a sky; sun: the sun's light, if it is up. */
    update(ship, lamps, day, sun, inside) {
      u.uGlowInv.value.copy(ship.matrixWorld).invert(); u.uGlowLamp.value.set(lamps * d.top * this.gain, lamps * d.near, inside); u.uGlow.value.y = day ? 1 : 0; u.uGlow.value.w = lamps || day ? 1 : 0;
      if (sun) { u.uGlowSun.value.copy(sun.position).sub(sun.target.position).transformDirection(u.uGlowInv.value); u.uGlowSunCol.value.copy(sun.color).multiplyScalar(sun.intensity * 1.2) } else u.uGlowSunCol.value.setRGB(0, 0, 0);
    }};
}
