// The builder's model: Gabrielle as a shipyard would have shown her in the owners' boardroom, clean and still on a mahogany stand.
// She keeps her own size here and the room is built a hundred times too large around her, so everything else in the viewer goes on working.
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const BASE = -9, FLOOR = -96, W = 940, D = 820, H = 330;                        // room heights and sizes; one unit is a centimetre of the room
/** The room, its surfaces and its light, worked out beforehand by room.py. Fetched once, in good time if possible. */
let bag = null; export const prepare = () => bag ??= (async () => {
  const gz = /\.gz$/.test(document.documentElement.dataset.model || ''), name = 'room/room.glb' + (gz ? '.gz' : ''), need = async u => { const r = await fetch(u); if (!r.ok) throw new Error(u + ' ' + r.status); return r }, pics = new T.TextureLoader();
  const [res, stuff, top] = await Promise.all([need(name), need('room/room.json').then(r => r.json()), need('room/light.json').then(r => r.json())]), buf = await (gz ? new Response(res.body.pipeThrough(new DecompressionStream('gzip'))) : res).arrayBuffer(), glb = await new GLTFLoader().parseAsync(buf, '');
  const get = async (n, color) => { const t = await pics.loadAsync(`room/${n}.webp`); t.flipY = false; t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 8; t.colorSpace = color ? T.SRGBColorSpace : T.NoColorSpace; t.repeat.setScalar(1 / 2048); return t }, tex = {}, want = new Map([['light', 1], ['fire', 1]]);
  const has = {mahogany: 'nr', walnut: 'nr', parquet: 'nr', damask: 'nr', leather: 'nr', rug: 'n', velvet: 'n', silk: 'n', brick: 'n', plaster: 'n', spines: 'n'}; for (const k in stuff) if (k && stuff[k].map) { want.set(stuff[k].map, 1); for (const q of has[stuff[k].map] || '') want.set(stuff[k].map + '_' + q, 0) }
  await Promise.all([...want].map(async ([n, c]) => { tex[n] = await get(n, c) })); for (const n of ['light', 'fire']) { tex[n].repeat.setScalar(1); tex[n].wrapS = tex[n].wrapT = T.ClampToEdgeWrapping; tex[n].generateMipmaps = false; tex[n].minFilter = T.LinearFilter; tex[n].channel = 1; tex[n].anisotropy = 1 }
  return {glb, stuff, top, tex};
})().catch(e => { bag = null; throw e });
const sheet = (w, h, f) => { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 8; return t };
const rnd = (s => () => (s = Math.imul(s ^ s >>> 15, 1 | s) + 0x6D2B79F5 | 0, ((s ^ s >>> 14) >>> 0) / 4294967296))(7);

/** Model paint: [colour, roughness, metalness]. What is not named keeps its own picture, without the dirt. */
const PAINT = {hull: [0x14161a, .34], bottom: [0x8e2c20, .4], wall: [0xf0ebdc, .45], ceiling: [0xf0ebdc, .55], white: [0xf3efe3, .4], boat: [0xf3efe3, .36], bulkhead: [0xd9d6ca, .55], dado: [0x3f5a48, .42], steel: [0x8b9294, .45], buff: [0xd9a553, .42], mast: [0xd9a553, .42],
  redlead: [0x9c3424, .42], metal: [0x23262b, .4, .3], plate: [0x7c3a2c, .55], engine: [0x2f5a3e, .35], stack: [0x141518, .4], boiler: [0x1e1f22, .45, .2], tarp: [0x5b5f4a, .8], brass: [0xd9aa52, .24, .75], copper: [0xc4764a, .24, 1], black: [0x111214, .4], wire: [0x1a1b1d, .6]};

export function createStand({scene, gl, meshes, clip, glow}) {
  const room = new T.Group(); room.visible = false; scene.add(room);
  const own = k => meshes.find(m => m.userData.m.name === k)?.userData.m.map;

  // ---- the ship's clean paint
  const strakes = sheet(512, 512, (c, w) => { c.fillStyle = '#fff'; c.fillRect(0, 0, w, w); c.strokeStyle = '#888'; c.lineWidth = 1.6; const l = (a, b, x, y) => { c.beginPath(); c.moveTo(a, b); c.lineTo(x, y); c.stroke() }; for (const y of [.1, .4333, .7667]) l(0, y * w, w, y * w); l(.3 * w, .1 * w, .3 * w, .4333 * w); l(.7 * w, .4333 * w, .7 * w, .7667 * w); l(.1 * w, .7667 * w, .1 * w, w); l(.1 * w, 0, .1 * w, .1 * w) }); strakes.colorSpace = T.NoColorSpace;
  const pine = sheet(1024, 1024, (c, w) => { const n = 16; for (let i = 0; i < n; i++) { let x = -rnd() * w; while (x < w) { const l = w * (.6 + rnd() * .5), q = rnd() * 16 - 8; c.fillStyle = `rgb(${205 + q},${172 + q},${122 + q * .8})`; c.fillRect(x, i * w / n, l, w / n); c.fillStyle = '#6d5636'; c.fillRect(x, i * w / n, 2, w / n); x += l } c.fillStyle = '#5a4730'; c.fillRect(0, i * w / n, w, 3) } });
  const kinds = new Map();
  for (const m of meshes) {
    const o = m.userData.m, below = /hull \/ rudder|stern frame/.test(m.userData.n), k = /propeller/i.test(m.userData.n) && /metal|brass|steel/.test(o.name) && !/shaft|spare|crate/i.test(m.userData.n) ? 'brass' : below ? 'bottom' : o.name;
    if (!kinds.has(k)) { const p = PAINT[k], c = new T.MeshStandardMaterial().copy(o); c.clippingPlanes = clip; c.name = k;
      if (p) { c.map = null; c.bumpMap = null; c.color.setHex(p[0]); c.roughness = p[1]; c.metalness = p[2] ?? 0 } else c.bumpMap = null;
      if (k === 'hull' || k === 'bottom') { c.bumpMap = strakes; c.bumpScale = .2 } if (k === 'deck') { c.map = pine; c.color.setHex(0xffffff); c.roughness = .6 }
      kinds.set(k, glow ? glow.lit(c) : c) }
    m.userData.clean = kinds.get(k);
  }

  // ---- the room. Its light is already worked out, spot by spot; here it is laid on, with the fire kept apart so that it can flicker.
  const u = {uFireMap: {value: null}, uTop: {value: new T.Vector2()}, uFire: {value: 1}, uUp: {value: 0}, uLift: {value: 1}, uAt: {value: []}, uHue: {value: []}, uT: {value: 0}, uLamp: {value: [[112, -38, 17], [172, 300, 28], [-196, 292, 28]].map(l => new T.Vector4(...l, 1))}}, half = new T.Vector3(W / 2, H / 2, D / 2), mid = new T.Vector3(0, FLOOR + H / 2, 0);
  const begin = T.ShaderChunk.lights_fragment_begin, c0 = begin.indexOf('IncidentLight directLight;'), c1 = begin.indexOf('#if defined( RE_IndirectDiffuse )'), bare = begin.slice(0, c0) + 'IncidentLight directLight;\n' + begin.slice(c1).replace(/vec3 irradiance = [^;]+;/, 'vec3 irradiance = vec3(0.);').replace(/irradiance \+= get[^;]+;/g, '');
  const dress = (m, n) => { m.onBeforeCompile = s => { Object.assign(s.uniforms, u);
    s.vertexShader = 'varying vec3 vAt;\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvAt = (modelMatrix * vec4(transformed, 1.)).xyz;');
    s.fragmentShader = `#define N_LIT ${n}\nvarying vec3 vAt; uniform sampler2D uFireMap; uniform vec2 uTop; uniform float uFire, uUp, uLift; uniform vec4 uAt[N_LIT], uLamp[3]; uniform vec3 uHue[N_LIT];\n` + s.fragmentShader
      .replace('#include <clipping_planes_fragment>', /* glsl */`{ // Whatever stands between the eye and the model along the walls, or right before the eye, melts away.
        float g = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))); vec3 s_ = sign(cameraPosition), a_ = vAt * s_, c_ = cameraPosition * s_; float k_ = 1.;
        if (c_.x > ${W / 2 - 110}. && a_.x > ${W / 2 - 95}. && a_.x > c_.x - 14.) k_ = 0.; if (c_.z > ${D / 2 - 110}. && a_.z > ${D / 2 - 95}. && a_.z > c_.z - 14.) k_ = 0.; if (vAt.y > ${FLOOR + 4}. && (c_.z > 235. && a_.z > min(c_.z - 70., 300.) || c_.x > 300. && a_.x > min(c_.x - 60., 380.))) k_ = 0.; if (vAt.y > ${FLOOR + H - 30}. && cameraPosition.y > ${FLOOR + H - 60}.) k_ = 0.;
        vec2 f_ = vAt.xz - cameraPosition.xz; float t_ = dot(f_, -normalize(cameraPosition.xz + 1e-4)); float d_ = distance(vAt, cameraPosition); if (abs(vAt.x) < 146. && abs(vAt.z) < 65.) { if (vAt.y > -17.9 && (abs(vAt.x) > 66. || abs(vAt.z) > 17.)) k_ = min(k_, smoothstep(14., 34., d_)); }
        else k_ = min(k_, max(smoothstep(25., 75., d_), step(length(cameraPosition.xz) - 95., t_)));
        if (vAt.y > ${FLOOR + 1.5} && (vAt.y > -17.95 || abs(vAt.z) > 200.)) for (int i = 0; i < 3; i++) if (distance(vAt.xz, uLamp[i].xy) < uLamp[i].z) k_ = min(k_, uLamp[i].w);
        ${m.userData.hang ? 'k_ = min(k_, uLift);' : ''} if (k_ <= g) discard; }
        #include <clipping_planes_fragment>`)
      .replace('#include <lights_fragment_begin>', bare)
      .replace('#include <lights_fragment_maps>', /* glsl */`
        vec3 baked = texture2D(lightMap, vLightMapUv).rgb * uTop.x * lightMapIntensity, blaze = texture2D(uFireMap, vLightMapUv).rgb * uTop.y * uFire * lightMapIntensity, wn = inverseTransformDirection(normal, viewMatrix), wg = inverseTransformDirection(nonPerturbedNormal, viewMatrix), gloss = vec3(0.); vec2 up_ = vec2(1e-3), dn_ = up_;
        float lum = dot(baked + blaze, vec3(.3, .55, .15));
        for (int i = 0; i < N_LIT; i++) { vec3 L = uAt[i].xyz - vAt; float d2 = dot(L, L), e = uAt[i].w / (d2 + 40.); L *= inversesqrt(d2); if (i == N_LIT - 1) e *= uFire; float nl = max(dot(wn, L), 0.), ng = max(dot(wg, L), 0.); up_ += e * vec2(nl * .8 + .2); dn_ += e * vec2(ng * .8 + .2);
          gloss += uHue[i] * e * nl * smoothstep(0., .2, ng) * smoothstep(.25, .9, lum / (e * ng + .02)) * BRDF_GGX((viewMatrix * vec4(L, 0.)).xyz, geometryViewDir, normal, material); }
        irradiance += (baked + blaze) * clamp(up_.x / dn_.x, .45, 1.6); reflectedLight.directSpecular += min(gloss, vec3(2.4)) * .45;
        #if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
        { vec3 R = inverseTransformDirection(normalize(mix(reflect(-geometryViewDir, normal), normal, material.roughness * material.roughness)), viewMatrix); vec3 q_ = (sign(R) * vec3(${half.x}., ${half.y}., ${half.z}.) - (vAt - vec3(0., ${mid.y}., 0.))) / (abs(R) + 1e-5) * sign(R); float t_ = max(min(q_.x, min(q_.y, q_.z)), 0.);
          radiance += textureCubeUV(envMap, envMapRotation * normalize(vAt + R * t_ - vec3(0., 30., 0.)), material.roughness).rgb * envMapIntensity * smoothstep(.0, 1.6, lum); }
        #endif`)
      .replace('#include <opaque_fragment>', 'outgoingLight *= uUp;\n#include <opaque_fragment>') }; m.customProgramCacheKey = () => 'room' + n + (m.userData.hang ? 'h' : ''); return m };
  const hung = []; let ready = false, begun = 0, env = null, wake = null;
  const furnish = ({glb, stuff, top, tex}) => {
    const list = stuff[''], n = list.length; u.uFireMap.value = tex.fire; u.uTop.value.set(top.light, top.fire); u.uAt.value = list.map(l => new T.Vector4(l[0], l[1], l[2], l[3] * 1000 * (l[4] === 2 ? .8 : 1.5))); u.uHue.value = list.map(l => l[4] === 2 ? new T.Vector3(1, .44, .16) : new T.Vector3(1, .68, .40));
    for (const o of [...glb.scene.children]) {
      const k = o.name, d = stuff[k]; let map = d.map ? tex[d.map] : null; if (d.own && own(d.own)) { map = own(d.own).clone(); const c = d.cell || [0, 0, 1, 1]; map.repeat.set(c[2] / 2048, c[3] / 2048); map.offset.set(c[0], c[1]); map.needsUpdate = true }
      const m = new T.MeshStandardMaterial({name: k, color: new T.Color(...d.color), roughness: d.rough, metalness: d.metal, map, side: d.two ? T.DoubleSide : T.FrontSide, lightMap: tex.light, lightMapIntensity: 1}); m.userData.hang = /^hang_/.test(k);
      if (d.map && tex[d.map + '_n'] && d.bump) { m.normalMap = tex[d.map + '_n']; m.normalScale.set(d.bump, -d.bump) } if (d.map && tex[d.map + '_r']) m.roughnessMap = tex[d.map + '_r'];
      if (d.glow) { m.emissive.setRGB(...d.glow); m.emissiveIntensity = d.much; if (d.picture || k === 'silk') m.emissiveMap = map; if (d.picture) m.color.setScalar(0); if (d.fire) embers.push(m) }
      o.material = dress(m, n); o.receiveShadow = o.castShadow = false; if (m.userData.hang) hung.push(o); room.add(o);
    }
    room.add(flame); ready = true; begun = 0; wake?.();
  }, embers = [];
  // The flames: a few sheets of rising noise, one behind another.
  const flame = new T.Mesh((() => { const P = [], Q = [], I = []; for (let i = 0; i < 4; i++) { const x = -452 + i * 4, w = 31 - Math.abs(i - 1.5) * 5, h = 58 - i * 7, z = [0, -5, 6, 1][i]; for (const [a, b] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) { P.push(x, FLOOR + 7 + b * h, z - a * w); Q.push(a, b, i) } I.push(...[0, 1, 2, 0, 2, 3].map(q => q + i * 4)) } return new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(P, 3)).setAttribute('q', new T.Float32BufferAttribute(Q, 3)).setIndex(I) })(),
    new T.ShaderMaterial({transparent: true, depthWrite: false, side: T.DoubleSide, blending: T.AdditiveBlending, uniforms: {uT: u.uT, uUp: u.uUp}, vertexShader: 'attribute vec3 q; varying vec3 vQ; void main(){ vQ = q; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: /* glsl */`
      uniform float uT, uUp; varying vec3 vQ; float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); } float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + 1.), f.x), f.y); }
      void main(){ float s = vQ.z * 17.3; vec2 p = vec2(vQ.x, vQ.y); float a = n(vec2(p.x * 2.6 + s, p.y * 2.2 - uT * 1.7)), b = n(vec2(p.x * 6. - s, p.y * 4.5 - uT * 3.1)); p.x += (a - .5) * .75 * p.y; float tongue = .42 + .58 * n(vec2(vQ.x * 3.4 + s, uT * .8 + s)); float f = (1. - abs(p.x) * 1.05) * 1.25 - p.y / tongue * .95 + (b - .5) * .75 * (.3 + p.y); f = smoothstep(.0, .75, f) * smoothstep(0., .1, vQ.y);
        vec3 c = mix(vec3(1.2, .16, .015), vec3(2.6, .85, .16), smoothstep(.15, .7, f)); c = mix(c, vec3(3.6, 2.2, .8), smoothstep(.65, 1., f)); gl_FragColor = vec4(c * f * uUp, 1.); }`})); flame.frustumCulled = false;

  // ---- light on the ship herself: the two green shades over the table, dusk from the windows, the fire at her stern
  const day = new T.DirectionalLight(0xffd3a2, 3.4); day.position.set(38, 170, 92); day.castShadow = true; day.shadow.mapSize.set(4096, 4096); day.shadow.bias = -.0008; day.shadow.normalBias = .1; day.shadow.radius = 4; Object.assign(day.shadow.camera, {left: -100, right: 100, top: 60, bottom: -60, near: 20, far: 380});
  const dusk = new T.DirectionalLight(0x86a8e0, 1.1); dusk.position.set(-60, 60, -200); const far_ = new T.DirectionalLight(0xffb878, .9); far_.position.set(-90, 130, -70); const fire = new T.PointLight(0xff8a3c, 0, 0, 2); fire.position.set(-440, -50, 0); const FIRE = 170000;
  room.add(day, day.target, dusk, far_, fire); const was = {};
  // Does this lamp stand between the eye and the ship? A few points of it are looked through, to see whether she is behind.
  const box_ = new T.Box3(new T.Vector3(-70, -18, -13), new T.Vector3(70, 32, 13)), look = new T.Ray(), pt = new T.Vector3(), out_ = new T.Vector3(), sideways = new T.Vector3();
  const blocks = (l, low, high, eye) => { sideways.set(eye.z - l.y, 0, l.x - eye.x).normalize(); if (Math.hypot(eye.x - l.x, eye.z - l.y) < l.z + 22) return true; for (const y of [low, (low + high) / 2, high]) for (const s of [-1, 0, 1]) { pt.set(l.x, y, l.y).addScaledVector(sideways, s * l.z); look.origin.copy(pt); look.direction.copy(pt).sub(eye).normalize(); if (look.intersectBox(box_, out_)) return true } return false };
  const capture = () => { const hid = scene.children.filter(o => o !== room && o.visible), g = new T.PMREMGenerator(gl), up = u.uUp.value; hid.forEach(o => { o.visible = false }); hung.forEach(o => { o.visible = false }); u.uUp.value = 1; scene.environment = null; env = g.fromScene(scene, 0, 1, 1500, {position: new T.Vector3(0, 30, 0)}).texture; g.dispose(); hid.forEach(o => { o.visible = true }); hung.forEach(o => { o.visible = true }); u.uUp.value = up };
  prepare().then(furnish).catch(e => console.error('room', e));

  // ---- the picture is taken as with a close-up lens: what is much nearer or farther than the subject goes soft
  const rt = new T.WebGLRenderTarget(4, 4, {type: T.HalfFloatType, samples: 4, depthTexture: new T.DepthTexture(4, 4, T.UnsignedIntType)}), px = new T.Vector2();
  const lens = new T.ShaderMaterial({depthTest: false, depthWrite: false, uniforms: {uPic: {value: rt.texture}, uDepth: {value: rt.depthTexture}, uCam: {value: new T.Vector4()}, uPix: {value: new T.Vector2()}, uGlow: {value: null}}, vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: /* glsl */`
    uniform sampler2D uPic, uDepth, uGlow; uniform vec4 uCam; uniform vec2 uPix; varying vec2 vUv;                    // uCam: near, far, focus, widest blur in pixels
    float far_(vec2 u){ float d = texture2D(uDepth, u).r; return uCam.x * uCam.y / (uCam.y - d * (uCam.y - uCam.x)); }
    float soft(float z){ float k = abs(z - uCam.z) / z; return clamp((k - .2) * 1.5, 0., 1.) * uCam.w; }
    void main(){
      float z = far_(vUv), r = soft(z); vec4 sum = vec4(texture2D(uPic, vUv).rgb, 1.);
      for (int i = 1; i < 44; i++) { float f = float(i), q = sqrt(f / 44.) * uCam.w, a = f * 2.39996; vec2 u = vUv + vec2(cos(a), sin(a)) * q * uPix; float zs = far_(u), rs = soft(zs); if (zs > z + z * .02) rs = min(rs, r); float w = smoothstep(q - 1.2, q + .4, rs); sum += vec4(min(texture2D(uPic, u).rgb, vec3(9.)), 1.) * w; }
      vec2 e = vUv - .5; vec3 c = sum.rgb / sum.a + texture2D(uGlow, vUv).rgb * .4; gl_FragColor = vec4(c * (1. - dot(e, e) * .8), 1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`}), quad = new T.Mesh(new T.PlaneGeometry(2, 2), lens), flat = new T.Scene(), eye = new T.Camera(); quad.frustumCulled = false; flat.add(quad);
  // Bright things glow a little into what is round them.
  const small = [0, 1].map(() => new T.WebGLRenderTarget(4, 4, {type: T.HalfFloatType, depthBuffer: false})), soft = new T.ShaderMaterial({depthTest: false, depthWrite: false, toneMapped: false, uniforms: {uPic: {value: null}, uStep: {value: new T.Vector2()}, uFirst: {value: 0}}, vertexShader: lens.vertexShader, fragmentShader: /* glsl */`uniform sampler2D uPic; uniform vec2 uStep; uniform float uFirst; varying vec2 vUv;
    void main(){ vec3 s = vec3(0.); float w = 0.; for (int i = -9; i < 10; i++) { float f = float(i), g = exp(-f * f / 32.); vec3 c = texture2D(uPic, vUv + uStep * f).rgb; if (uFirst > .5) { c = min(c, vec3(14.)); float l = max(c.r, max(c.g, c.b)); c *= smoothstep(1.2, 4., l); } s += c * g; w += g; } gl_FragColor = vec4(s / w, 1.); }`}); lens.uniforms.uGlow.value = small[1].texture;
  return {
    room, day, floor: BASE, onready(f) { wake = f; if (ready) f() },
    show(on) {
      if (on === room.visible) return; room.visible = on;
      if (!on) { scene.environment = was.env; scene.environmentIntensity = was.k; return }
      was.env = scene.environment; was.k = scene.environmentIntensity; scene.background = new T.Color(0x050403); scene.fog = null; scene.environment = env; scene.environmentIntensity = 1;
    },
    /** The fire, the coming up of the light, and the lamp drawn up out of the way. True while there is anything to see change. */
    stir(dt, t, cam, calm) {
      if (!ready) return false; if (!env) { capture(); scene.environment = env }
      begun += dt; u.uUp.value = calm ? 1 : T.MathUtils.smoothstep(begun, 0, 1.1); if (!calm) u.uT.value = t; const s = t * 1.7, f = calm ? 1 : 1 + .10 * Math.sin(s * 3.1) * Math.sin(s * 1.3 + 1) + .07 * Math.sin(s * 7.7 + 2 * Math.sin(s * .9)) + .05 * Math.sin(s * 13.1); u.uFire.value = f; fire.intensity = FIRE * f; for (const m of embers) m.emissiveIntensity = 5 * (.6 + .4 * f * f);
      const p = cam.position, up = p.y > 78 || cam.aspect < 1 && Math.hypot(p.x, p.z) > 200 && p.y > 60 ? 0 : 1; u.uLift.value += (up - u.uLift.value) * (calm ? 1 : Math.min(1, dt * 4)); hung.forEach(o => { o.visible = u.uLift.value > .02 }); u.uLamp.value.forEach((l, i) => { const w = blocks(l, i ? 40 : -6, i ? 74 : 28, p) ? 0 : 1; l.w += (w - l.w) * (calm ? 1 : Math.min(1, dt * 5)) }); return !calm || begun < .3;
    },
    render(cam, focus) {
      gl.getDrawingBufferSize(px); if (rt.width !== px.x || rt.height !== px.y) { rt.setSize(px.x, px.y); small.forEach(q => q.setSize(Math.ceil(px.x / 5), Math.ceil(px.y / 5))) }
      gl.setRenderTarget(rt); gl.render(scene, cam); const w = small[0].width, h = small[0].height, v = soft.uniforms; quad.material = soft; v.uPic.value = rt.texture; v.uStep.value.set(.8 / w, 0); v.uFirst.value = 1; gl.setRenderTarget(small[0]); gl.render(flat, eye); v.uPic.value = small[0].texture; v.uStep.value.set(0, .8 / h); v.uFirst.value = 0; gl.setRenderTarget(small[1]); gl.render(flat, eye); quad.material = lens;
      gl.setRenderTarget(null); lens.uniforms.uCam.value.set(cam.near, cam.far, focus, px.y * .011); lens.uniforms.uPix.value.set(1 / px.x, 1 / px.y); gl.render(flat, eye);
    }};
}
