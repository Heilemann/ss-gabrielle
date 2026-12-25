// The viewer: loads the ship, joins the sea, the wires and the walker, and runs the controls.
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {computeBoundsTree, acceleratedRaycast} from 'three-mesh-bvh';
T.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree; T.Mesh.prototype.raycast = acceleratedRaycast;
const $ = i => document.getElementById(i), stage = $('stage'), canvas = $('c'), BLUE = new T.Color(0x233a8a);

// Each deck level hides everything above it. A mesh name reads "layer / part".
const above = [['flying bridge', 'rigging', 'stack'], ['bridge deck'], ['boat deck', 'boats', 'castles', 'fittings'], ['main deck', 'hatch covers / hatch'], ['tween deck', 'hatch covers']];
const LEVELS = [['whole', 'Whole ship', 0], ['bridge', 'Bridge', 1], ['super', 'Boat deck', 2], ['main', 'Main deck', 3], ['tween', 'Tween deck', 4], ['holds', 'Holds', 5]];
const WHOLE = [['Whole ship', 'Quarter'], ['Starboard side', 'Starboard'], ['Port side', 'Port'], ['Bow on', 'Bow'], ['Stern on', 'Stern'], ['From above', 'Above'], ['From below', 'Below']];
const VIEWS = {Quarter: [.62, .3, .66], Starboard: [0, .06, 1], Port: [0, .06, -1], Bow: [1, .12, .0001], Stern: [-1, .1, .0001], Above: [0, 1, .0001], Below: [-.5, -.5, .7]};
// Plans: [deck level, name, height the walls are cut at, the floor, how wide a room is shown, and the part worth showing if not all of her: middle, length], in metres above the keel.
const PLANS = [['whole', 'Open decks', 22.7, 19.5, 26], ['bridge', 'Bridge', 18.9, 17.1, 13, [2, 22]], ['super', 'Boat deck', 16.5, 14.7, 13, [-6, 44]], ['main', 'Main deck', 14, 12.2, 13], ['tween', 'Tween deck', 11.3, 9.2, 25], ['holds', 'Holds and engine room', 8.8, .7, 26]];
// The whole ship from the side: [name, how far to starboard of the middle she is sliced]. The eye is to starboard; 99 leaves her whole.
const SIDES = [['Side, down the middle', .35], ['Side, starboard cabins', 3.2], ['Side, port cabins', -3.2], ['Side, outside', 99]];
// She is long, so each plan can jump to a part of her: [name, middle, length].
const AREAS = [['Aft', -45, 44], ['Midships', -8, 36], ['Fore', 37, 60]], FREIGHT = [['Aft holds', -38, 32], ['Engine room', -8.5, 32], ['Fore holds', 28.5, 47]];
const PARTS = {whole: AREAS, side: AREAS, main: [['Aft cabins', -57.5, 19], ['Middle cabins', -7.5, 34], ['Fore cabins', 58, 19]], tween: FREIGHT, holds: FREIGHT};
const SKIP = /^(WC|Showers|WC, shower|Superstructure|Bridge deck|Aerial|Stack|Crow's nest|Rudder|Engine|.* tank)$/;
const HOLDS = {"Owner's suite": 'expedition office', 'Tweendeck hold #1': 'tractors', 'Tweendeck hold #2': 'the Shackleton', 'Tweendeck hold #3': 'camp stores', 'Tweendeck hold #4': 'the Enderby', 'Tweendeck hold #5': 'the dogs', 'Lower hold #1': 'oxygen', 'Lower hold #2': 'gasoline', 'Lower hold #4': 'the Weddell', 'Lower hold #5': 'timber'};
$('deck').append(...LEVELS.map(([k, n]) => new Option(n, k)));

const gl = new T.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance'});
let ratio = Math.min(devicePixelRatio, 2); gl.setPixelRatio(ratio);
gl.localClippingEnabled = true; gl.shadowMap.enabled = true; gl.shadowMap.type = T.PCFSoftShadowMap; gl.shadowMap.autoUpdate = false; gl.toneMapping = T.ACESFilmicToneMapping;
const scene = new T.Scene(), ship = new T.Group(); scene.background = BLUE; scene.add(ship);
const cam = new T.PerspectiveCamera(28, 1, .5, 6000), orbit = new OrbitControls(cam, canvas), calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
orbit.enableDamping = !calm; orbit.dampingFactor = .07; orbit.minDistance = 4; orbit.maxDistance = 700; orbit.zoomToCursor = true;

// Drawing-board light, used when the sea is off.
const yard = new T.Group(); scene.add(yard);
{ const key = new T.DirectionalLight(0xfff4e2, 2.6); key.position.set(60, 90, 70); key.castShadow = true; key.shadow.mapSize.set(4096, 4096); key.shadow.bias = -.0008; key.shadow.normalBias = .1;
  Object.assign(key.shadow.camera, {left: -75, right: 75, top: 45, bottom: -45, near: 10, far: 260});
  const fill = new T.DirectionalLight(0xbfd0ff, .9), under = new T.DirectionalLight(0xbfd0ff, .6); fill.position.set(-60, 20, -80); under.position.set(-20, -60, 30);
  yard.key = key; yard.add(new T.HemisphereLight(0xdfe8ff, 0x5a5f7a, 1.5), key, fill, under) }
// A few real lamps, moved to whichever fittings are nearest the eye.
const LAMPS = Array.from({length: 4}, () => { const l = new T.PointLight(0xffdcae, 0, 10, 1.5); l.castShadow = true; l.shadow.mapSize.set(512, 512); l.shadow.camera.near = .12; l.shadow.radius = 2.5; l.shadow.bias = -.004; l.shadow.normalBias = .02; l.shadow.autoUpdate = false; l.userData = {k: 0, lamp: null, was: new T.Matrix4()}; ship.add(l); return l });
/** Keeps the real lamps on the fittings nearest the eye. One that is no longer wanted dies down before it is moved, and its shadows are drawn once, where it comes to hang. */
function burn(p, on, dt, snap) {
  const open = inside < .5 ? 1 : glow ? glow.sky(p) : 0, all = on < .02 ? [] : nav.lamps.map(l => [(l[0] - p.x) ** 2 + ((l[1] - p.y) * 1.8) ** 2 + (l[2] - p.z) ** 2, l]).filter(q => q[0] < 260).sort((a, b) => a[0] - b[0]), kind = d => all.filter(q => /deck|mast/.test(q[1][3]) === d);
  const near = open === 1 ? kind(true).slice(0, 4) : open > .1 ? [...kind(true).slice(0, 2), ...kind(false).slice(0, 2)] : kind(false).slice(0, 4), free = near.filter(q => !LAMPS.some(l => l.userData.lamp === q[1]));
  for (const l of LAMPS) {
    const u = l.userData, q = near.find(q => q[1] === u.lamp); u.k = snap ? +!!q : unit(u.k + (q ? dt : -dt) * 3);
    if (!q && u.k === 0 && free.length) { u.lamp = free.shift()[1]; l.position.set(u.lamp[0], u.lamp[1], u.lamp[2]); l.shadow.needsUpdate = gl.shadowMap.needsUpdate = true; u.was.copy(ship.matrixWorld); if (snap) u.k = 1 }
    if (u.lamp && !l.shadow.needsUpdate) l.shadow.matrix.makeTranslation(v.copy(l.position).applyMatrix4(u.was).negate()).multiply(u.was).multiply(M4.copy(ship.matrixWorld).invert());      // she rolls, and the shadows roll with her
    const d = u.lamp ? (u.lamp[0] - p.x) ** 2 + ((u.lamp[1] - p.y) * 1.8) ** 2 + (u.lamp[2] - p.z) ** 2 : 1e4; l.intensity = u.lamp ? on * u.k * (u.lamp[1] > 12.3 && !/deck|mast/.test(u.lamp[3]) ? upper : 1) * (u.lamp[1] > 12.3 ? 1.7 : 6) * Math.min(1, Math.max(0, (260 - d) / 120)) : 0;
  }
}
let upper = 1;                                   // cabins with a port need their lamps less by day
const M4 = new T.Matrix4(), unit = x => Math.min(1, Math.max(0, x));

const cutS = new T.Plane(new T.Vector3(0, 0, -1), 99), cutB = new T.Plane(new T.Vector3(-1, 0, 0), 99), cutT = new T.Plane(new T.Vector3(0, -1, 0), 99), clip = [cutS.clone(), cutB.clone(), cutT.clone()];
const ink = new T.LineBasicMaterial({color: 0xffffff, transparent: true, opacity: .8, clippingPlanes: clip});
// Blueprint: flat blue between the lines, and where a wall is cut through, the inside of it shows pale, as on a drawing.
const faint = ink.clone(); faint.opacity = .34; faint.clippingPlanes = clip;
const flat = new T.MeshBasicMaterial({color: BLUE, side: T.DoubleSide, clippingPlanes: clip, polygonOffset: true, polygonOffsetFactor: .6, polygonOffsetUnits: 1});
const cut = flat.clone(); cut.clippingPlanes = clip; cut.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', 'if (!gl_FrontFacing) outgoingLight = mix(diffuse, vec3(.78, .85, 1.), .42);\n#include <opaque_fragment>') };
// Round things have no edges to draw, so each part also gets a rim: its far side, swollen by a pixel, peeping out from behind.
const uPx = {value: new T.Vector2()}, uBlue = {value: 0}, rims = [.82, .36].map(k => { const m = new T.MeshBasicMaterial({color: BLUE.clone().lerp(new T.Color(1, 1, 1), k), side: T.BackSide, clippingPlanes: clip, polygonOffset: true, polygonOffsetFactor: 2.5, polygonOffsetUnits: 12});   // set back, so a part cut open does not fill with it
  m.onBeforeCompile = s => { s.uniforms.uPx = uPx; s.vertexShader = 'uniform vec2 uPx;\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvec2 rim = (normalMatrix * normal).xy; gl_Position.xy += rim / max(length(rim), 1e-4) * uPx * gl_Position.w;') }; return m });
const floats = new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(-72, 7.187, 9), new T.Vector3(72, 7.187, 9)]), new T.LineDashedMaterial({color: 0xffffff, dashSize: .9, gapSize: .6})); floats.computeLineDistances(); floats.visible = false; ship.add(floats);
const light = ink.clone(); light.opacity = .5; light.clippingPlanes = clip;
const SLIM = /rails|dodgers|davits|boarding chains|ladder|booms/, INBOARD = /hull frames/, OVERHEAD = /Door handles|hanging carcasses|meat rails/, WIDE = /hold #|Hatch|Reefer|[Bb]osun| tank$|castle|^Engine room$|Upper/, MAIN = /^(Lower hold|Engine room$|Bridge$|Bosun|Lower bosun|.* tank$|Steering|Crew's|Officers'|Captain's cabin|Owner|Aftcastle|Forecastle|Reefer)/;
// The sweep of every door, dotted as on the drawing.
const sweeps = [];
function swings(list) {
  const by = {}, leaves = {}, mat = new T.LineDashedMaterial({color: 0xffffff, dashSize: .07, gapSize: .06, transparent: true, opacity: .7});
  for (const [hx, hz, tx, tz, jx, jz, y] of list) {
    const d = PLANS.slice(1).find(q => y > q[3] - 1), r = Math.hypot(tx - hx, tz - hz), a = Math.atan2(tz - hz, tx - hx); let b = Math.atan2(jz - hz, jx - hx) - a; b = Math.atan2(Math.sin(b), Math.cos(b)); const p = by[d[0]] ||= [], Y = d[2] - .03, nx = (tz - hz) / r * .022, nz = (hx - tx) / r * .022;
    for (const s of [1, -1]) (leaves[d[0]] ||= []).push(new T.Vector3(hx + nx * s, Y, hz + nz * s), new T.Vector3(tx + nx * s, Y, tz + nz * s)); leaves[d[0]].push(new T.Vector3(tx + nx, Y, tz + nz), new T.Vector3(tx - nx, Y, tz - nz));      // the leaf itself, which the cut would open like an empty box
    for (let i = 0; i < 14; i++) for (const k of [i, i + 1]) p.push(new T.Vector3(hx + r * Math.cos(a + b * k / 14), d[2] - .03, hz + r * Math.sin(a + b * k / 14)));
  }
  for (const k in leaves) { const l = new T.LineSegments(new T.BufferGeometry().setFromPoints(leaves[k]), new T.LineBasicMaterial({color: 0xffffff})); l.userData.k = k; l.visible = false; sweeps.push(l); ship.add(l) }
  for (const k in by) { const g = new T.BufferGeometry().setFromPoints(by[k]), at = []; let s = 0; for (let i = 0; i < by[k].length; i += 2) { if (i % 28 === 0) s = 0; at.push(s, s += by[k][i].distanceTo(by[k][i + 1])) } g.setAttribute('lineDistance', new T.Float32BufferAttribute(at, 1)); const l = new T.LineSegments(g, mat); l.userData.k = k; l.visible = false; sweeps.push(l); ship.add(l) }
}
const paper = new T.MeshLambertMaterial({color: 0x2f4bab, side: T.DoubleSide, clippingPlanes: clip, polygonOffset: true, polygonOffsetFactor: .6, polygonOffsetUnits: 1});

const meshes = []; let nav = {cameras: [], lamps: [], drawn: []}, labels = [], drawn = new Set(), picked = null, dirty = true, fly = null, sea = null, wires = null, walker = null, drive = null, sound = null, glow = null, stood = null, Stand = null;
let focus = 0;                                                         // how far off the model is sharpest
let spot = null;                                                       // standing at a camera aboard: {eye, yaw, pitch}
let inside = 0, roofed = false, shadowKey = '';
const draw = () => { dirty = true }; orbit.addEventListener('change', draw);
const level = () => LEVELS.find(l => l[0] === (plan ? plan.side ? 'whole' : plan.deck[0] : $('deck').value));
const lines = () => plan ? !plan.color : $('drawing').checked, wet = () => sea && $('atsea').checked && !lines() && !dry && !plan;
const model = () => Stand && !$('atsea').checked && !lines() && !plan;    // on her stand, in the boardroom
let plan = null;                                                       // the overhead plan on show: {deck, room, back}
let dry = false;                                                       // a view of the hull below the waterline: the sea is lifted away for it

/** The pierced walls are cut up into slivers whose seams run slantwise to the portholes. No wall has a slanting edge, so those go. */
function square(g, n) {
  if (!/\/ walls|dado|panelling/.test(n)) return g; const p = g.attributes.position.array, out = [];
  for (let i = 0; i < p.length; i += 6) { const h = Math.hypot(p[i + 3] - p[i], p[i + 5] - p[i + 2]), u = Math.abs(p[i + 4] - p[i + 1]); if (Math.hypot(h, u) < .16 || u < .12 * h || h < .03 * u) out.push(...p.subarray(i, i + 6)) }
  return new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(out, 3));
}
const outline = m => { if (m.userData.e) return; m.userData.e = new T.LineSegments(square(new T.EdgesGeometry(m.geometry, m.userData.drawn ? 28 : 40), m.userData.n), SLIM.test(m.userData.n) ? light : m.userData.drawn ? ink : faint); m.userData.e.visible = false; m.add(m.userData.e);
  const r = m.userData.r = new T.Mesh(m.geometry, rims[m.userData.drawn && !SLIM.test(m.userData.n) ? 0 : 1]); r.visible = false; m.add(r) };
const shoot = () => model() && stood && !spot && !walker?.active ? stood.render(cam, focus) : gl.render(scene, cam);
/** Hold the picture as it is, and let it melt into the next one. Call it just before a change. */
function blend(ms = 750) {
  if (calm || !meshes.length || !$('load').hidden) return; const o = $('was'); if (o.width !== canvas.width || o.height !== canvas.height) { o.width = canvas.width; o.height = canvas.height }
  shoot(); o.getContext('2d').drawImage(canvas, 0, 0); o.getAnimations().forEach(a => a.cancel()); o.animate([{opacity: 1}, {opacity: 0}], {duration: ms, easing: 'cubic-bezier(.45,0,.3,1)'});
  $('labels').animate([{opacity: 0}, {opacity: 0, offset: .35}, {opacity: 1}], {duration: ms * 1.3, easing: 'ease-out'});
}
function apply() {
  if (model() && !stood && meshes.length) { stood = Stand.createStand({scene, gl, meshes, clip, glow}); stood.onready(draw) }
  const hid = above.slice(0, level()[2]).flat(), ln = lines(); if (plan && !plan.side) hid.push('rigging'); if (plan?.side && plan.slice < -1) hid.push('rigging', 'stack');      /* cut to port of them, only scraps would be left */ cutT.constant = plan && !plan.side ? plan.deck[2] : 99; cutT.normal.set(0, -1, 0);
  if (plan?.side && plan.whole === SIDES[1] && !plan.room && !plan.at) { const n = Math.hypot(.22, 1); cutT.normal.set(0, -.22 / n, -1 / n); cutT.constant = (3.2 + .22 * 12) / n }      // the house is narrower the higher it goes, so the slice leans in with it
  cutS.constant = plan?.side ? plan.slice : plan || $('cutSide').value === '0' ? 99 : 7.6 - 15 * $('cutSide').value / 100; cutB.constant = plan || $('cutBow').value === '0' ? 99 : 67 - 133 * $('cutBow').value / 100;
  const away = ($('atsea').checked || model()) && !ln ? /, lowered/ : /, stowed/;                 // the side ladder is hoisted in for sea
  const blue = plan && ln, near = plan && (plan.room || plan.at || plan.part != null || plan.deck[5] && !plan.side); floats.visible = !!(blue && plan.side); document.body.classList.toggle('ink', !!blue); sweeps.forEach(q => { q.visible = !!(near && blue && !plan.side && q.userData.k === plan.deck[0]) });
  for (const m of meshes) {
    const n = m.userData.n; m.visible = !hid.some(h => n.startsWith(h)) && !(ln && !m.userData.drawn && !near) && !away.test(n) && !(blue && (plan.side ? plan.slice > 90 && INBOARD.test(n) : OVERHEAD.test(n)));
    if (ln && m.visible) outline(m);
    if (m.userData.e) { m.userData.e.visible = ln; m.userData.r.visible = !!blue }
    m.material = blue ? !plan.side && !plan.side && /walls|bulkheads/.test(n) ? cut : flat : ln ? paper : model() ? m.userData.clean : m.userData.m;
  }
  gl.toneMapping = ln ? T.NoToneMapping : T.ACESFilmicToneMapping; paper.needsUpdate = true;
  if (wires) { wires.setVisible(!ln || !!plan?.side && plan.slice > -1); wires.setHidden(hid); uBlue.value = blue ? 1 : 0; wires.materials[1].visible = !blue; } gl.shadowMap.enabled = !ln; ground();
  const k = level()[0]; for (const l of labels) l.on = (plan?.side ? (!SKIP.test(l.n) || / tank$/.test(l.n)) && (near || plan.slice > 90 || MAIN.test(l.n)) && (plan.slice > 90 ? l.k === 'whole' && !/skylight/.test(l.n) : l.p.z > plan.slice - 3 || WIDE.test(l.n) || /tween|holds/.test(l.k)) : plan ? !/^(Superstructure|Bridge deck|Rudder|Aerial|Crow's nest)$/.test(l.n) && (near || !/^(Cabin|WC|Showers|First mate|Chief|Engine$|.*boiler|Chain)/.test(l.n)) : $('labelsOn').checked) && (l.k === k || !!plan?.side); gl.shadowMap.needsUpdate = true; draw();
}
function ground() {
  const w = !!wet(), s = !!(model() && stood), k = w ? 'sea' : s ? 'stand' : 'yard'; if (ground.was !== k) { ground.was = k; stood?.show(false); sea?.setVisible(w); if (!w) scene.background = BLUE; stood?.show(s); yard.visible = k === 'yard'; settled = false; gl.shadowMap.needsUpdate = true }
  if (!plan) { orbit.maxDistance = s && cam.aspect > 1 ? 460 : 720;      // a tall screen has to stand outside the wall to see all of her
    orbit.maxPolarAngle = s ? 1.62 : Math.PI }
  yard.key.position.set(...plan?.side ? [12, 45, 95] : plan ? [6, 100, 5] : [60, 90, 70]);
  const plain = !$('atsea').checked; $('wx').hidden = !w; $('model').setAttribute('aria-pressed', plain); document.querySelector('[data-p=weatherP]').hidden = plain || !!plan;
  $('model').hidden = document.querySelector('[data-p=cutP]').hidden = $('spot').hidden = !!plan; $('plan').hidden = $('side').hidden = $('color').hidden = !plan; $('side').setAttribute('aria-pressed', !!plan?.side); $('plans').setAttribute('aria-pressed', !!plan);
}

// ---- outside views
function goto(name, now) {
  // Back off until the whole ship fits, then centre what is seen.
  if (dry) { blend(900); dry = false; ground() }
  const f0 = cam.fov; leaveSpot(); cam.fov = 28; cam.updateProjectionMatrix();
  const d = new T.Vector3(...VIEWS[name]).normalize(), tgt = new T.Vector3(0, 11, 0), c = cam.clone(), q = new T.Vector3(); let dist = 60, to;
  for (let i = 0; i < 60; i++) {
    to = tgt.clone().addScaledVector(d, dist); c.position.copy(to); c.lookAt(tgt); c.updateMatrixWorld(); const b = [9, 9, -9, -9];
    for (const x of [-66.5, 66]) for (const y of [model() ? -17 : 0, x > 0 ? 15 : 17]) for (const z of [-7, 7]) { q.set(x, y, z).project(c); b[0] = Math.min(b[0], q.x); b[1] = Math.min(b[1], q.y); b[2] = Math.max(b[2], q.x); b[3] = Math.max(b[3], q.y) }
    for (const x of [-30, 0, 38]) { q.set(x, 26, 0).project(c); b[1] = Math.min(b[1], q.y); b[3] = Math.max(b[3], q.y) }
    const w = b[2] - b[0], h = b[3] - b[1], k = Math.max(w / 1.88, h / 1.5), t = Math.tan(T.MathUtils.degToRad(cam.fov) / 2) * dist;
    q.set((b[0] + b[2]) / 2 * t * cam.aspect, ((b[1] + b[3]) / 2 + .06) * t, 0).applyQuaternion(c.quaternion); tgt.addScaledVector(q, .6); dist *= 1 + (k - 1) * .6;
  }
  glide(to, tgt, f0, now);
}
/** Circle round to a new view from outside. A long way round swings wide, so as not to pass through the ship. */
function glide(to, tgt, f0, now, flat) {
  if (now || calm) { cam.position.copy(to); orbit.target.copy(tgt); orbit.update(); draw(); return }
  const s0 = new T.Spherical().setFromVector3(cam.position.clone().sub(orbit.target)), s1 = new T.Spherical().setFromVector3(to.clone().sub(tgt));
  s1.theta = s0.theta + Math.atan2(Math.sin(s1.theta - s0.theta), Math.cos(s1.theta - s0.theta));
  const turn = Math.abs(s1.theta - s0.theta), far = cam.position.distanceTo(to), wide = flat ? 0 : Math.max(0, 95 - Math.min(s0.radius, s1.radius)) * Math.min(1, turn / 1.6 + orbit.target.distanceTo(tgt) / 90);
  fly = {t: performance.now(), ms: flat ? 1100 : 1200 + Math.min(1100, far * 7), s0, s1, a: orbit.target.clone(), b: tgt.clone(), f0, f1: cam.fov, wide, low: flat ? -1e9 : Math.min(cam.position.y, to.y)}; cam.fov = f0;
}

// ---- camera spots: those outside circle the ship, those aboard stand on her and move with her
const V3 = a => new T.Vector3(...a);
function leaveSpot() { if (!spot) return; spot = null; orbit.enabled = true; const d = new T.Vector3(0, 0, -1).applyQuaternion(cam.quaternion); orbit.target.copy(cam.position).addScaledVector(d, 30); $('spot').value = '' }
function stand(c) {
  const d = V3(c.target).sub(V3(c.eye)).normalize(); spot = {eye: V3(c.eye), yaw: Math.atan2(-d.x, -d.z), pitch: Math.asin(d.y), fov: c.fov}; orbit.enabled = false; cam.fov = c.fov; size();
}
const deep = c => (c.group === 'Outside' || !!c.orbit) && !!c.eye && c.eye[1] < 6;           // rudder and propeller, and the cutaway of the shaft
function take(i, now) {
  const c = nav.cameras[i]; if (!c) return; if ($('spot').value !== String(i)) roofed = null; $('spot').value = i; fly = null; const was = !spot && !walker?.active, out = !!(c.view || c.group === 'Outside' || c.orbit), go = () => {
    if (!was && !out && !now) blend(600);
    if (level()[2]) { $('deck').value = 'whole'; apply() }
    if (c.view) { goto(c.view, now || !was); $('spot').value = i; $('fade').style.opacity = 0; return }
    const cut = String(c.cut || 0); if ($('cutSide').value !== cut || $('cutBow').value !== '0') { $('cutSide').value = cut; $('cutBow').value = 0; apply() }
    if (deep(c) !== dry) { blend(900); dry = !dry; ground() }
    if (c.group === 'Outside' || c.orbit) { const f0 = cam.fov, tgt = V3(c.target); spot = null; orbit.enabled = true; cam.fov = c.fov; glide(V3(c.eye).sub(tgt).multiplyScalar(Math.max(1, 1.5 / cam.aspect)).add(tgt), tgt, f0, now || !was); size() } else stand(c);
    $('part').textContent = ''; $('fade').style.opacity = 0; draw() };
  if (now || calm || was === out) return go();                                      // the screen goes dark only between outside and aboard
  $('fade').style.opacity = 1; setTimeout(go, 330);
}
const step = d => {
  if (plan) { const o = [...$('plan').options].filter(q => plan.room ? q.value.split('/')[1] && q.value[0] == PLANS.indexOf(plan.deck) : !q.value.split('/')[1] && (q.value[0] === 's') === ($('plan').value[0] === 's')), i = o.findIndex(q => q.value === $('plan').value); return pick(o[(i + d + o.length) % o.length].value) }
  const n = nav.cameras.length, i = $('spot').value; take(i === '' ? (d > 0 ? 0 : n - 1) : (+i + d + n) % n) };

// ---- plans: straight down on one deck, with everything above it lifted off and the walls cut. The eye stands so far off
// that nothing leans, which makes it a flat drawing. Bow to the right, or up on a tall screen.
const FLAT = 1, HALF = Math.tan(T.MathUtils.degToRad(FLAT / 2));
function drawPlan({deck, room, at, side = false, whole = SIDES[0], part = null, color = plan?.color}, now) {
  const from = plan, p = at || room?.p, slice = side ? !p ? whole[1] : /tween|holds/.test(deck[0]) && room?.n !== 'Shaft tunnel' ? Math.max(1.6, p.z + .3) : p.z + .3 : 0      // in the holds, just clear of what stands in the middle
   , detail = q => !!(q?.room || q?.at || q?.part != null), same = from?.deck === deck && !!from.color === !!color && detail(from) === detail({room, at, part}) && from.side === side && from.slice === slice, tall = cam.aspect < 1 && !side;
  const parts = p ? null : PARTS[side ? 'side' : deck[0]], bit = parts?.[part];
  const [w, h] = bit ? [bit[2], side ? 27 : 17] : p ? [deck[4], deck[4] * .62] : side ? [139, 31] : deck[5] ? [deck[5][1], 17] : [139, 21], a = tall ? [h, w] : [w, h], free = 1 - (tall ? 260 : 200) / Math.max(400, stage.clientHeight);
  const high = Math.max(a[1] / free, a[0] / cam.aspect), d = high / 2 / HALF, tgt = side ? new T.Vector3(p ? p.x : bit?.[1] ?? 0, (p ? deck[0] === 'whole' ? p.y + 1 : deck[3] + ({holds: 4, tween: 1.6}[deck[0]] || 1.1) : bit ? 12.5 : 13) - high * .05, p ? p.z : 0) : new T.Vector3(p ? p.x : bit?.[1] ?? deck[5]?.[0] ?? 0, deck[3], p ? p.z : 0); if (tall) tgt.x -= high * .075; else if (!side) tgt.z += high * .05;
  if (!same && !now) blend(from ? 750 : 900);
  if (!from) { ship.userData.back = {spot: $('spot').value, eye: spot && {...spot}, cam: cam.position.clone(), tgt: orbit.target.clone(), fov: cam.fov} }
  plan = {deck, room, at, side, slice, whole, part, color, back: ship.userData.back}; fly = null; spot = null; cam.fov = FLAT; roofed = null; orbit.enabled = true; orbit.enableRotate = false; orbit.minDistance = 3 / HALF; orbit.maxDistance = 200 / HALF; orbit.mouseButtons.LEFT = T.MOUSE.PAN; orbit.touches.ONE = T.TOUCH.PAN;
  $('plan').value = side && !p ? `s${SIDES.indexOf(whole)}/` : `${PLANS.indexOf(deck)}/${room ? labels.indexOf(room) : ''}`; $('part').textContent = ''; if (!same) apply();
  const bar = $('parts'); bar.hidden = !parts; bar.replaceChildren(...(parts ? [['Whole ship'], ...parts] : []).map(([n], i) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = n; b.setAttribute('aria-pressed', i ? part === i - 1 : !bit); b.onclick = () => { drawPlan({...plan, part: i ? i - 1 : null}); bar.children[i].focus() }; return b }));
  document.body.classList.add('plan'); $('color').setAttribute('aria-pressed', !!color);
  const off = side ? new T.Vector3(0, 1e-6 * d, d) : tall ? new T.Vector3(-1e-6 * d, d, 0) : new T.Vector3(0, d, 1e-6 * d);
  if (!from) { orbit.target.copy(tgt); cam.position.copy(tgt).addScaledVector(off, 1.18) } glide(tgt.clone().add(off), tgt, FLAT, now, true); size();
}
function leavePlan() {
  if (!plan) return; blend(900); const b = plan.back; plan = null; $('parts').hidden = true; document.body.classList.remove('plan'); fly = null; orbit.enableRotate = true; orbit.minDistance = 4; orbit.maxDistance = 700; orbit.mouseButtons.LEFT = T.MOUSE.ROTATE; orbit.touches.ONE = T.TOUCH.ROTATE;
  $('spot').value = b.spot; cam.fov = b.fov; cam.position.copy(b.cam); orbit.target.copy(b.tgt); spot = b.eye; orbit.enabled = !spot; roofed = null; apply(); if (!spot) orbit.update(); size();
}
const pick = s => { const [d, r] = s.split('/'); if (d[0] === 's') return drawPlan({deck: plan?.deck || PLANS[3], side: true, whole: SIDES[d[1]], part: plan?.part}); drawPlan({deck: PLANS[d], room: r ? labels[r] : null, side: !!r && !!plan?.side, part: plan?.part}) };
/** From a spot aboard, open the plan of that deck, centred there. From outside, start with the main deck. */
function plans() {
  if (plan) return leavePlan(); panel(''); const y = spot && spot.eye.y - 1.2; drawPlan({deck: spot ? PLANS.find(q => y > q[3] - 1) || PLANS.at(-1) : PLANS[3], at: spot?.eye});
}

function size() { const r = stage.getBoundingClientRect(); if (!r.width || !r.height) return; gl.setSize(r.width, r.height, false); cam.aspect = r.width / r.height; cam.updateProjectionMatrix(); uPx.value.set(2.2 / r.width, 2.2 / r.height); draw() }
const ro = new ResizeObserver(size); ro.observe(stage); size();

// ---- labels
const v = new T.Vector3(), up = new T.Vector3(), ray = new T.Raycaster();
function place() {
  const W = stage.clientWidth, H = stage.clientHeight, used = [[0, 0, 330, 80]];
  for (const l of labels) {
    if (!l.on || walker?.active) { l.el.hidden = true; continue }
    v.copy(l.p); if (plan?.side && WIDE.test(l.n)) v.z = Math.min(v.z, plan.slice - .1); const cut = cutS.distanceToPoint(v) < 0 || cutB.distanceToPoint(v) < 0 || cutT.distanceToPoint(v) < 0; ship.localToWorld(v).project(cam);
    const x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H, w = l.w / 2 + 4, box = [x - w, y - 9, x + w, y + 9];
    const ok = !cut && v.z < 1 && x > w && x < W - w && y > 8 && y < H - (plan ? 150 : 100) && !used.some(u => box[0] < u[2] && box[2] > u[0] && box[1] < u[3] && box[3] > u[1]);
    l.el.hidden = !ok; if (ok) { used.push(box); l.el.style.transform = `translate(${x - l.w / 2}px,${y - 8}px)` }
  }
}

// ---- weather line
const PTS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
let wxT = 0, press = [], top = 0;
function report(t) {
  if (t < wxT || !sea) return; wxT = t + 700; const w = sea.weather, kn = q => Math.round(q * 1.944); press.push(w.pressure); if (press.length > 25) press.shift();
  const d = w.pressure - press[0], trend = Math.abs(d) < .006 ? 'steady' : d < 0 ? 'falling' : 'rising', from = PTS[Math.round((((w.heading + w.windDir / Math.PI * 180 + 180) % 360) + 360) % 360 / 22.5) % 16];
  $('wx').textContent = `${w.name}, wind ${from} ${kn(w.wind)} knots`;
  $('glass').textContent = `Gusts ${kn(top = Math.max(w.wind, w.gust, top * .97))} knots, seas ${Math.round(w.sea * 3.281)} ft, ${Math.round(w.air)} °F. Barometer ${w.pressure.toFixed(2)}, ${trend}.`;
  const h = sea.hour ?? +$('hour').value; if (sea.auto && !$('hour').matches(':active')) $('hour').value = h; $('hourOut').textContent = `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor(h % 1 * 60)).padStart(2, '0')}`;
}

// ---- light indoors
let roofT = 0;
function indoors(t, dt) {
  let snapped = false;
  const p = v.copy(cam.position); ship.worldToLocal(p); const near = Math.abs(p.z) < 7.5 && Math.abs(p.x) < 68 && p.y < 22;
  if (t > roofT || roofed === null) { roofT = t + 220; const snap = roofed === null; snapped = snap; ray.set(cam.position, up.set(0, 1, 0).applyQuaternion(ship.quaternion)); ray.far = 14; ray.firstHitOnly = true; roofed = near && meshes.some(m => m.visible && m.userData.solid && ray.intersectObject(m, false).length); ray.far = Infinity; if (snap) inside = +roofed; if (sea) sea.roofed = !!roofed }
  inside += (roofed - inside) * Math.min(1, dt * 4);
  const noon = wet() ? sea.day ?? 1 : 0, night = wet() ? T.MathUtils.clamp(1.6 - noon * 2.4, 0, 1) : 0, on = Math.max(inside, night);
  upper = 1 - .6 * noon; if (glow) glow.u.uGlowDay.value = upper; burn(p.clone(), on, dt, snapped);
  gl.toneMappingExposure = 1.1 + inside * (.4 + .35 * noon);                    // the eye opens up below
  return inside;
}

let last = 0, slow = 0, touched = 0, settled = false; for (const e of ['pointerdown', 'wheel', 'keydown']) addEventListener(e, () => { touched = performance.now() }, {passive: true, capture: true});
const wl = new T.Vector3(), g0 = new T.Vector3(0, -9.81, 0), ql = new T.Quaternion(), still = new T.Vector3();
/** The eye stays above the waves. */
function dryEye() { if (!wet()) return; const p = cam.position, low = Math.max(sea.heightAt(p.x, p.z), sea.heightAt(0, 0) - .5) + 1.3; if (p.y < low) { p.y = low; cam.lookAt(orbit.target); cam.updateMatrixWorld() } }
function tick(t) {
  requestAnimationFrame(tick); const dt = Math.min(.1, (t - last) / 1000 || .016); last = t;
  const still_ = stood?.room.visible, live = !lines() && (!!wet() || walker?.active || !!drive && !still_);
  if (walker?.active) settled = false; else if (still_ && !settled && wires) { settled = true; for (let i = 0; i < 150; i++) wires.update(.033, {wind: wl.set(-7, 0, .6), gravity: g0.set(0, -9.81, 0)}); dirty = true }      // the flags are set as if in a breeze, and then nothing stirs
  orbit.autoRotate = !!still_ && !calm && !spot && !fly && !down && !walker?.active && t - touched > 14000; orbit.autoRotateSpeed = -.28;
  if (!spot && !walker?.active) dryEye();                                               // a drag or the wheel may have dipped it since the last picture
  if (wet()) { sea.update(dt, t / 1000); ship.updateMatrixWorld(); sea.holdShadows(); const s = sea.sun; const k = s.position.toArray().map(q => Math.round(q * 2)).join(); if (k !== shadowKey) { shadowKey = k; gl.shadowMap.needsUpdate = true } report(t) }
  ship.updateMatrixWorld();
  if (wires && !lines() && live) { if (wet()) { wl.copy(sea.windLocal); g0.copy(sea.gravityLocal) } else { wl.copy(still); g0.set(0, -9.81, 0) } wires.update(dt, {wind: wl, gravity: g0}) }
  if (live) drive?.update(dt);
  clip[0].copy(cutS).applyMatrix4(ship.matrixWorld); clip[1].copy(cutB).applyMatrix4(ship.matrixWorld); clip[2].copy(cutT).applyMatrix4(ship.matrixWorld);
  if (walker?.active) { walker.update(dt); }
  else if (spot) { cam.position.copy(spot.eye).applyMatrix4(ship.matrixWorld); ql.setFromEuler(new T.Euler(spot.pitch, spot.yaw, 0, 'YXZ')); cam.quaternion.copy(ship.quaternion).multiply(ql) }
  else {
    if (fly) { const k = Math.min(1, (t - fly.t) / fly.ms), e = k < 0 ? 0 : k * k * k * (k * (6 * k - 15) + 10), {s0, s1} = fly;
      orbit.target.lerpVectors(fly.a, fly.b, e); cam.position.setFromSphericalCoords(s0.radius + (s1.radius - s0.radius) * e + fly.wide * Math.sin(Math.PI * e), s0.phi + (s1.phi - s0.phi) * e, s0.theta + (s1.theta - s0.theta) * e).add(orbit.target); cam.position.y = Math.max(cam.position.y, fly.low); cam.fov = fly.f0 + (fly.f1 - fly.f0) * e; if (k >= 1) fly = null; dirty = true }
    orbit.update();
    dryEye();
    if (still_ && cam.position.y < -7) { cam.position.y = -7; cam.lookAt(orbit.target) }
  }
  sound?.update(dt, plan || lines() || still_ && !walker?.active ? 'plan' : wet() ? 'sea' : 'model');
  if (still_ && stood.stir(dt, t / 1000, cam, calm)) dirty = true;                     // the fire in the grate, and the lamp drawn up when the eye goes above it
  if (!live && !dirty) return; dirty = false;
  if (still_ && !spot && !walker?.active) { ray.set(cam.position, up.set(0, 0, -1).applyQuaternion(cam.quaternion)); ray.firstHitOnly = true; let d = Infinity; for (const m of meshes) if (m.visible && m.userData.solid) { const h = ray.intersectObject(m, false)[0]; if (h && h.distance < d && clip.every(p => p.distanceToPoint(h.point) >= 0)) d = h.distance } if (d > 500) d = cam.position.distanceTo(orbit.target); focus = focus && !calm ? focus + (d - focus) * Math.min(1, dt * 5) : d; if (Math.abs(d - focus) > d * .004) dirty = true }
  const far = cam.position.length(), aboard = spot || walker?.active; cam.near = plan ? Math.max(1, cam.position.distanceTo(orbit.target) - 90) : aboard ? .1 : Math.max(.3, Math.min((far - 80) * .5, wet() ? Math.abs(cam.position.y - 7.2) * .5 : 1e4)); cam.far = wet() ? 42000 : far + 120; if (still_) { cam.near = aboard ? .1 : T.MathUtils.clamp((far - 80) * .1, .4, 6); cam.far = 1600 } cam.updateProjectionMatrix();
  const h = sea?.hemi, i = indoors(t, dt), hi = h?.intensity, ei = scene.environmentIntensity; if (wet() && !glow) { h.intensity *= 1 - .62 * i; scene.environmentIntensity *= 1 - .75 * i }
  if (glow) glow.hung.visible = !lines() && !plan;
  glow?.update(ship, lines() || plan ? 0 : 1, !!wet() || still_, wet() ? sea.sun : still_ && stood.day, i);
  shoot(); if (wet()) { h.intensity = hi; scene.environmentIntensity = ei } place();
  // Ease the resolution down if the machine cannot keep up.
  if (live && document.visibilityState === 'visible') { slow = slow * .97 + dt * .03; if (slow > .028 && ratio > 1 && t > 9000) { ratio = Math.max(1, ratio - .25); gl.setPixelRatio(ratio); size(); slow = .016 } }
}

// ---- pointer: look around at a spot, click to name
let down = null;
canvas.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY, e.clientX, e.clientY]; fly = null; if (!canvas.used) { canvas.used = 1; $('part').textContent = '' } if (spot) canvas.setPointerCapture(e.pointerId) });
canvas.addEventListener('pointermove', e => { if (!down || !spot || walker?.active) return; const k = cam.fov / 60 * .0042; spot.yaw += (e.clientX - down[2]) * k; spot.pitch = T.MathUtils.clamp(spot.pitch + (e.clientY - down[3]) * k, -1.5, 1.5); down[2] = e.clientX; down[3] = e.clientY; draw() });
canvas.addEventListener('wheel', e => { if (!spot || walker?.active) return; e.preventDefault(); cam.fov = T.MathUtils.clamp(cam.fov * Math.exp(e.deltaY * .001), 14, 85); draw() }, {passive: false});
canvas.addEventListener('pointercancel', () => { down = null });
canvas.addEventListener('pointerup', e => {
  const d = down; down = null; if (!d || walker?.active || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 5) return;
  const r = canvas.getBoundingClientRect(); ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), cam); ray.firstHitOnly = false;
  const hit = ray.intersectObjects(meshes.filter(m => m.visible), false).find(h => clip.every(p => p.distanceToPoint(h.point) >= 0));
  if (picked) for (const m of [picked.userData.m, picked.userData.clean]) m?.emissive.copy(picked.userData.glow); picked = null; draw();
  const near = wires && !lines() ? wires.pick(ray) : null; if (near && near.distance < (hit?.distance ?? Infinity)) { const w = wires.poke(ray); if (w) sound?.pluck(w.point, w.long); $('part').textContent = w ? w.name : ''; return }
  if (!hit) { $('part').textContent = ''; return }
  picked = hit.object; (model() ? picked.userData.clean : picked.userData.m).emissive.setHex(0x3a2a10);
  const [a, b] = picked.userData.n.replace(/ \(.*\)/, '').split(' / '), high = Math.round(ship.worldToLocal(hit.point.clone()).y / .3048); $('part').textContent = `${b[0].toUpperCase() + b.slice(1)}${b.toLowerCase().includes(a) ? '' : ', ' + a}. ${high} ft above the keel.`;
});

// ---- controls
function walkFrom() {
  if (!walker) return; const at = plan?.room; leavePlan(); if (at) { const f = PLANS.find(q => q[0] === at.k)[3]; spot = {eye: new T.Vector3(at.p.x, f + 1.65, at.p.z), yaw: -Math.PI / 2, pitch: 0} } if (level()[2]) $('deck').value = 'whole'; $('cutSide').value = $('cutBow').value = 0; $('drawing').checked = false; apply(); fly = null; orbit.enabled = false;
  const s = spot, d = s && new T.Vector3(0, 0, -1).applyEuler(new T.Euler(s.pitch, s.yaw, 0, 'YXZ')).add(s.eye); spot = null; cam.fov = 68; document.body.classList.add('walk'); roofed = null;
  walker.enter(s?.eye, d || undefined); size(); canvas.focus();
}
function walked() { document.body.classList.remove('walk'); $('part').textContent = ''; const p = ship.worldToLocal(cam.position.clone()), d = new T.Vector3(0, 0, -1).applyQuaternion(cam.quaternion).applyQuaternion(ship.quaternion.clone().invert()); stand({eye: p.toArray(), target: p.clone().add(d).toArray(), fov: 68}); $('spot').value = '' }
$('walk').addEventListener('click', walkFrom);
// Model: the ship on her own, out of the water, with no weather. From outside, the view steps back to show all of her.
$('model').addEventListener('click', () => { blend(900); $('atsea').checked = !$('atsea').checked; panel(''); apply(); if (!spot && !level()[2] && $('cutSide').value === '0' && $('cutBow').value === '0') take(0) });
$('plans').addEventListener('click', plans); $('color').addEventListener('click', () => drawPlan({...plan, color: !plan.color})); $('side').addEventListener('click', () => drawPlan({...plan, side: !plan.side}));
$('prev').addEventListener('click', () => step(-1)); $('next').addEventListener('click', () => step(1));
const tabs = [...document.querySelectorAll('[data-p]')], panel = id => { for (const b of tabs) { const o = b.dataset.p === id && $(id).hidden; $(b.dataset.p).hidden = !o; b.setAttribute('aria-expanded', o) } };
for (const b of tabs) b.addEventListener('click', () => panel(b.dataset.p));
// ---- sound: on from the first touch, unless it was turned off last time
function hear() {
  const b = $('sound'), keep = v => { try { return v === undefined ? localStorage.getItem('sound') : localStorage.setItem('sound', v) } catch { return null } }, show = () => { b.dataset.on = sound.on; b.setAttribute('aria-label', sound.on ? 'Turn Sound Off' : 'Turn Sound On'); b.title = b.getAttribute('aria-label') + ' (M)' };
  const flip = () => { sound.on = !sound.on; keep(sound.on ? 'on' : 'off'); show() }, first = e => { if (e.type === 'keydown' && /^(Escape|Meta|Control|Alt|Shift|Tab|m)$/i.test(e.key)) return; for (const t of ['pointerup', 'keydown']) removeEventListener(t, first, true); if (keep() !== 'off' && !sound.on && !b.contains(e.target)) { sound.on = true; show() } };
  b.hidden = false; show(); b.onclick = () => { flip(); b.blur() }; for (const t of ['pointerup', 'keydown']) addEventListener(t, first, true);
  addEventListener('keydown', e => { if (e.key.toLowerCase() === 'm' && !e.repeat && !e.metaKey && !e.ctrlKey && !e.altKey && e.target.tagName !== 'SELECT') flip() });
}
addEventListener('keydown', e => { if (e.key === 'Escape' && !walker?.active) panel('') });
$('f').addEventListener('submit', e => e.preventDefault());
$('f').addEventListener('input', e => {
  const i = e.target.id;
  if (i === 'spot') take(+e.target.value); else if (i === 'plan') pick(e.target.value);
  else if (i === 'weather') { if (!sea) return; press = []; if (e.target.value === 'auto') sea.auto = true; else { sea.auto = false; sea.setWeather(e.target.value) } }
  else if (i === 'hour') { sea?.setHour(+e.target.value); sound?.strike(+e.target.value) }
  else { if (i === 'deck' || i === 'drawing') blend(); if (i === 'deck' && level()[2] && (spot || dry)) goto('Quarter'); apply() }
});

const ids = ['atsea', 'labelsOn', 'drawing', 'cutSide', 'cutBow', 'hour', 'weather'];
function restore(s) {
  if (!s?.cam) return; for (const i of ids) if (i in s) { const e = $(i); e.type === 'checkbox' ? e.checked = s[i] : e.value = s[i] } if (s.deck) $('deck').value = s.deck;
  cam.position.fromArray(s.cam); orbit.target.fromArray(s.tgt); if (s.spot != null && s.spot !== '') take(+s.spot, true); if (s.plan) { pick(s.plan); if (s.side && !plan.side) drawPlan({...plan, side: true}, true) }
}
// Names of parts that are open to the sky, or too thin to count as a roof.
const THIN = /rigging|rail|wire|rope|boats|stack|ventilator|ladder|lamp|glass/;
const MODEL = document.documentElement.dataset.model || 'gabrielle.glb';           // the hosted copy carries it gzipped
async function start(saved) {
  goto('Quarter', true);
  const mod = n => import(`./${n}.js`).catch(e => (console.error(n, e), null));
  try {
    const [res, lab, nv, S, W, K, D, A, G, B, F] = await Promise.all([fetch(MODEL), fetch('labels.json').then(r => r.json()), fetch('nav.json').then(r => r.json()), mod('sea'), mod('wires'), mod('walk'), mod('drive'), mod('sound'), import('./light.js').then(q => q.createLight()).catch(e => (console.error('light', e), null)), mod('stand'), mod('fine')]); if (!res.ok) throw new Error(res.status);
    const rd = (/\.gz$/.test(MODEL) ? res.body.pipeThrough(new DecompressionStream('gzip')) : res.body).getReader(), parts = []; let got = 0; for (;;) { const {done, value} = await rd.read(); if (done) break; parts.push(value); got += value.length; $('load').textContent = `Loading the ship, ${(got / 1e6).toFixed(1)} MB` }
    const g = await new GLTFLoader().parseAsync(await new Blob(parts).arrayBuffer(), ''); nav = nv; swings(nv.swings || []); drawn = new Set(nv.drawn);
    g.scene.traverse(o => {
      if (!o.isMesh) return; const n = o.userData.name || o.name, m = o.material.clone(), k = o.material.name; m.clippingPlanes = clip; m.clipShadows = true;
      if (m.map) { m.map.anisotropy = 8; if (!/papers|chart|dials|radio|ensign/.test(k)) { m.bumpMap = m.map; m.bumpScale = 1.4 } }
      if (k === 'glass') { m.transparent = true; m.opacity = .14; m.depthWrite = false }
      if (k === 'lampglass') { m.emissive.setHex(0xffb860); m.emissiveIntensity = 1.6 }
      const c = o.geometry; c.computeBoundingBox(); o.userData = {n, m, glow: m.emissive.clone(), drawn: drawn.has(n.replace(/ \([^)]*\)$/, '')), solid: !THIN.test(n) && k !== 'glass'}; o.castShadow = k !== 'glass' && !/lamp/i.test(n); o.receiveShadow = true; meshes.push(o);
    });
    ship.add(g.scene); $('load').textContent = 'Getting under way'; await new Promise(r => setTimeout(r, 30));
    for (const m of meshes) m.geometry.computeBoundsTree({indirect: true});
    labels = lab.map(([k, n, x, y, z]) => { const el = document.createElement('span'); el.textContent = n; $('labels').append(el); return {k, n, el, p: new T.Vector3(x, y, z), w: el.offsetWidth} });
    document.fonts?.ready.then(() => { for (const l of labels) { l.el.hidden = false; l.w = l.el.offsetWidth } draw() });
    const groups = [...new Set(nav.cameras.map(c => c.group))]; nav.cameras.unshift(...WHOLE.map(([name, view]) => ({group: 'Whole ship', name, view}))); groups.unshift('Whole ship'); nav.cameras.sort((a, b) => groups.indexOf(a.group) - groups.indexOf(b.group));
    const free = new Option('Free view', ''); free.hidden = true; $('spot').append(free, ...groups.map(q => { const o = document.createElement('optgroup'); o.label = q; nav.cameras.forEach((c, i) => c.group === q && o.append(new Option(c.name, i))); return o }));
    { const o = document.createElement('optgroup'); o.label = 'Side view'; o.append(...SIDES.map((q, i) => new Option(q[0], `s${i}/`))); $('plan').append(o) }
    $('plan').append(...PLANS.map((q, i) => { const o = document.createElement('optgroup'), seen = new Set(); o.label = q[1]; o.append(new Option(q[1], i + '/'));
      for (const l of labels.filter(l => l.k === q[0] && !SKIP.test(l.n)).sort((a, b) => a.n.localeCompare(b.n, 'en', {numeric: true}))) if (!seen.has(l.n)) { seen.add(l.n); o.append(new Option(HOLDS[l.n] ? `${l.n}, ${HOLDS[l.n]}` : l.n, `${i}/${labels.indexOf(l)}`)) } return o }));
    if (S) { sea = S.createSea({scene, ship, renderer: gl, camera: cam, nav}); for (const m of meshes) sea.frost?.(m.userData.m); $('weather').append(...sea.WEATHERS.map(w => new Option(w, w))) }
    glow = G; Stand = B; if (F) for (const m of meshes) F.fine(m.userData.m); if (glow) { for (const m of meshes) glow.lit(m.userData.m); nav.lamps.push(...glow.hang(ship)) }
    if (D) drive = D.createDrive({meshes, nav});
    if (W) { wires = W.createWires({ship, nav}); for (const m of wires.materials) { m.clippingPlanes = clip; const f = m.onBeforeCompile, k = m.customProgramCacheKey(); m.onBeforeCompile = (s, r) => { f.call(m, s, r); s.uniforms.uBlue = uBlue; s.fragmentShader = 'uniform float uBlue;\n' + s.fragmentShader.replace('#include <dithering_fragment>', '#include <dithering_fragment>\ngl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(.80, .85, .97), uBlue);') }; m.customProgramCacheKey = () => k + '|blue'; sea?.airy(m) } }
    if (K) { walker = K.createWalker({camera: cam, dom: canvas, ship, meshes: meshes.filter(m => !/, lowered/.test(m.userData.n)), nav, ui: {labels: labels.map(l => ({name: l.n, layer: l.k, p: l.p})), root: stage}}); walker.onexit = walked; (window.requestIdleCallback || setTimeout)(() => walker.prepare()) } else $('walk').hidden = true;
    if (A && sea) { sound = A.createSound({camera: cam, ship, meshes, nav, sea, drive, walker, wires}); if (walker) walker.onstep = sound.foot; hear() }
    $('spot').value = 0; restore(saved); sea?.setHour(+$('hour').value); if (sea && $('weather').value !== 'auto') { sea.auto = false; sea.setWeather($('weather').value, true) } else if (sea) { sea.setWeather('Overcast', true); sea.auto = true }
    apply(); $('load').hidden = true;
    { const todo = [...meshes], idle = window.requestIdleCallback || (f => setTimeout(f, 60)), next = () => { const m = todo.pop(); if (m) { outline(m); idle(next) } }; setTimeout(() => idle(next), 2500); setTimeout(() => Stand?.prepare?.().catch(() => {}), 1500) }   // the line work, made ready a part at a time
  } catch (e) { $('load').textContent = 'The model could not be loaded. Reload the page to try again.'; console.error(e) }
}
requestAnimationFrame(tick);
window.gabrielle = {get sea() { return sea }, get wires() { return wires }, get walker() { return walker }, get sound() { return sound }, get glow() { return glow }, get stand() { return stood }, take, goto, pick, cam, gl, get nav() { return nav }};   // handy in the console
const hot = window.claude?.hot; hot?.snapshot?.(() => ({...Object.fromEntries(ids.map(i => [i, $(i).type === 'checkbox' ? $(i).checked : $(i).value])), deck: level()[0], cam: (plan ? plan.back.cam : cam.position).toArray(), tgt: (plan ? plan.back.tgt : orbit.target).toArray(), spot: plan ? plan.back.spot : $('spot').value, plan: plan ? $('plan').value : '', side: !!plan?.side}));
hot?.ready ? hot.ready(start) : start(hot?.data);
