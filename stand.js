// The builder's model: Gabrielle as a shipyard would have shown her in the owners' boardroom, clean and still on a mahogany stand.
// She keeps her own size here and the room is built a hundred times too large around her, so everything else in the viewer goes on working.
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

const BASE = -9, TABLE = -18, FLOOR = -96, W = 940, D = 820, H = 330;          // room heights and sizes; one unit is a centimetre of the room
const sheet = (w, h, f) => { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 8; return t };
const rnd = (s => () => (s = Math.imul(s ^ s >>> 15, 1 | s) + 0x6D2B79F5 | 0, ((s ^ s >>> 14) >>> 0) / 4294967296))(7);

/** Model paint: [colour, roughness, metalness]. What is not named keeps its own picture, without the dirt. */
const PAINT = {hull: [0x14161a, .34], bottom: [0x8e2c20, .4], wall: [0xf0ebdc, .45], ceiling: [0xf0ebdc, .55], white: [0xf3efe3, .4], boat: [0xf3efe3, .36], bulkhead: [0xd9d6ca, .55], dado: [0x3f5a48, .42], steel: [0x8b9294, .45], buff: [0xd9a553, .42], mast: [0xd9a553, .42],
  redlead: [0x9c3424, .42], metal: [0x23262b, .4, .3], plate: [0x7c3a2c, .55], engine: [0x2f5a3e, .35], stack: [0x141518, .4], boiler: [0x1e1f22, .45, .2], tarp: [0x5b5f4a, .8], brass: [0xd9aa52, .24, .75], copper: [0xc4764a, .24, 1], black: [0x111214, .4], wire: [0x1a1b1d, .6]};

export function createStand({scene, gl, meshes, clip, glow}) {
  const room = new T.Group(); room.visible = false; scene.add(room);
  const own = k => meshes.find(m => m.userData.m.name === k)?.userData.m.map, grain = (base, dark, n, seed) => sheet(1024, 1024, (c, w) => {               // straight grain, running across the picture
    c.fillStyle = base; c.fillRect(0, 0, w, w); const wave = [1, 2, 3].map(() => rnd() * 6.3), y0 = (y, x) => y + 4 * Math.sin(x / w * 6.283 + wave[0] + y * .006) + 2 * Math.sin(x / w * 12.566 + wave[1] + y * .013);
    for (let i = 0; i < n; i++) { const y = rnd() * w, a = rnd(), wide = .6 + rnd() ** 3 * 7; c.strokeStyle = dark; c.globalAlpha = .03 + a * a * .2; c.lineWidth = wide; for (const o of [-w, 0, w]) { c.beginPath(); for (let x = 0; x <= w; x += 32) c[x ? 'lineTo' : 'moveTo'](x, y0(y + o, x)); c.stroke() } }
    c.lineWidth = 1; for (let i = 0; i < 2600; i++) { const x = rnd() * w, y = rnd() * w, l = 8 + rnd() * 34; c.globalAlpha = .1 + rnd() * .2; c.beginPath(); c.moveTo(x, y0(y, x)); c.lineTo(x + l, y0(y, x + l)); c.stroke() } c.globalAlpha = 1 }),
    red = grain('#6a3a24', '#200b05', 520), brown = grain('#6b4426', '#26140a', 420), wood = (map, color, roughness, envMapIntensity = .6) => new T.MeshPhysicalMaterial({map, color, roughness, envMapIntensity, specularIntensity: .4});

  // ---- the ship's clean paint
  const strakes = sheet(512, 512, (c, w) => { c.fillStyle = '#fff'; c.fillRect(0, 0, w, w); c.strokeStyle = '#888'; c.lineWidth = 1.6; const l = (a, b, x, y) => { c.beginPath(); c.moveTo(a, b); c.lineTo(x, y); c.stroke() }; for (const y of [.1, .4333, .7667]) l(0, y * w, w, y * w); l(.3 * w, .1 * w, .3 * w, .4333 * w); l(.7 * w, .4333 * w, .7 * w, .7667 * w); l(.1 * w, .7667 * w, .1 * w, w); l(.1 * w, 0, .1 * w, .1 * w) }); strakes.colorSpace = T.NoColorSpace;
  const pine = sheet(1024, 1024, (c, w) => { const n = 16; for (let i = 0; i < n; i++) { let x = -rnd() * w; while (x < w) { const l = w * (.6 + rnd() * .5), q = rnd() * 16 - 8; c.fillStyle = `rgb(${205 + q},${172 + q},${122 + q * .8})`; c.fillRect(x, i * w / n, l, w / n); c.fillStyle = '#6d5636'; c.fillRect(x, i * w / n, 2, w / n); x += l } c.fillStyle = '#5a4730'; c.fillRect(0, i * w / n, w, 3) } });
  const kinds = new Map();
  for (const m of meshes) {
    const o = m.userData.m, below = /hull \/ rudder|stern frame/.test(m.userData.n), k = /propeller/i.test(m.userData.n) && /metal|brass|steel/.test(o.name) && !/shaft|spare|crate/i.test(m.userData.n) ? 'brass' : below ? 'bottom' : o.name;
    if (!kinds.has(k)) { const p = PAINT[k], c = new T.MeshStandardMaterial().copy(o); c.clippingPlanes = clip; c.name = k;
      if (p) { c.map = null; c.bumpMap = null; c.color.setHex(p[0]); c.roughness = p[1]; c.metalness = p[2] ?? 0 } else c.bumpMap = null;
      if (k === 'hull' || k === 'bottom') { c.bumpMap = strakes; c.bumpScale = .7 } if (k === 'deck') { c.map = pine; c.color.setHex(0xffffff); c.roughness = .6 }
      kinds.set(k, glow ? glow.lit(c) : c) }
    m.userData.clean = kinds.get(k);
  }

  // ---- the room. Boxes are gathered by material and joined, so it draws in a few strokes.
  const heap = new Map(), put = (mat, g, x = 0, y = 0, z = 0, ry = 0) => { if (ry) g.rotateY(ry); g.translate(x, y, z); if (g.index) g = g.toNonIndexed(); if (!heap.has(mat)) heap.set(mat, []); heap.get(mat).push(g); return g };
  const box = (mat, w, h, d, x, y, z, ry = 0, s = 90) => { const g = new T.BoxGeometry(w, h, d), p = g.attributes.position, n = g.attributes.normal, u = g.attributes.uv, o = rnd(); for (let i = 0; i < p.count; i++) { const X = p.getX(i), Y = p.getY(i), Z = p.getZ(i), a = Math.abs(n.getX(i)) > .5 ? [Z, Y] : Math.abs(n.getY(i)) > .5 ? [X, Z] : [X, Y]; const long = Math.max(w, d) >= h; u.setXY(i, (long ? a[0] : a[1]) / s + o, (long ? a[1] : a[0]) / s + o) } return put(mat, g, x, y, z, ry) };
  const turned = (mat, pts, x, y, z, seg = 40) => put(mat, new T.LatheGeometry(pts.map(q => new T.Vector2(...q)), seg), x, y, z);
  const mahogany = wood(red, 0xffffff, .3), panel = wood(brown, 0xd8c4b4, .5), oak = wood(brown, 0xb89c88, .45), brass = new T.MeshStandardMaterial({color: 0xd2a24a, roughness: .2, metalness: 1}), plaster = new T.MeshStandardMaterial({color: 0x3c4a40, roughness: .95}), cream = new T.MeshStandardMaterial({color: 0xcfc6ae, roughness: .95}), paperM = new T.MeshStandardMaterial({color: 0xe9dfc4, roughness: .95}), felt = new T.MeshStandardMaterial({color: 0x263c30, roughness: 1});

  // The stand: a moulded plinth, two turned columns, the maker's plate.
  box(mahogany, 118, 1.2, 21, 0, BASE - .6, 0, 0, 60); box(mahogany, 121, 4.6, 24, 0, BASE - 3.5, 0, 0, 60); box(mahogany, 126, 1.4, 28, 0, BASE - 6.5, 0, 0, 60); box(mahogany, 129, 1.8, 31, 0, TABLE + .9, 0, 0, 60);
  for (const x of [-31, 31]) turned(brass, [[0, 0], [3.4, 0], [3.4, .5], [2.6, .9], [1.5, 1.5], [1.1, 2.6], [1.5, 3.6], [1.9, 4.2], [1.5, 4.8], [1.05, 5.8], [1.2, 7], [2, 7.8], [2.7, 8.3], [2.7, 9.05], [0, 9.05]], x, BASE, 0);
  const plate = new T.MeshStandardMaterial({roughness: .3, metalness: .35, map: sheet(2048, 256, (c, w, h) => { c.fillStyle = '#d8ab55'; c.fillRect(0, 0, w, h); c.strokeStyle = '#4a3310'; c.lineWidth = 5; c.strokeRect(16, 16, w - 32, h - 32); c.fillStyle = '#2e1f08'; c.textAlign = 'center'; c.font = '700 104px Cutive,"American Typewriter",Georgia,serif'; c.fillText('S.S. GABRIELLE', w / 2, 130); c.font = '54px Cutive,Georgia,serif'; c.fillText('Length 432 feet     Beam 45 feet     Scale 1 to 100', w / 2, 204); for (const x of [44, w - 44]) for (const y of [44, h - 44]) { c.beginPath(); c.arc(x, y, 9, 0, 7); c.fill() } })});
  for (const s of [1, -1]) { const g = new T.PlaneGeometry(30, 3.75); if (s < 0) g.rotateY(Math.PI); put(plate, g, 0, BASE - 3.5, 12.06 * s) }

  // The table she stands on.
  const top = wood(red, 0xbba99c, .4, .5); box(top, 290, 5, 128, 0, TABLE - 2.5, 0, 0, 120); box(oak, 262, 10, 100, 0, TABLE - 10, 0, 0, 80);
  for (const x of [-122, 122]) for (const z of [-44, 44]) turned(oak, [[0, 0], [5, 0], [6, 4], [4, 8], [5.5, 22], [7.5, 40], [6, 56], [4, 60], [6.5, 63], [6.5, 73], [0, 73]], x, FLOOR, z, 20);

  // Walls: panelling below, dark green above, a rail between. Seen from outside they are not there, so a tall screen can stand well back.
  const side = (len, ry, off) => {                                               // built facing +z, then turned about the middle of the room
    const add = (mat, w, h, d, x, y, z) => { const g = box(mat, w, h, d, x, y, z - off); g.rotateY(ry) }, flat = (mat, w, h, x, y, z) => { put(mat, new T.PlaneGeometry(w, h), x, y, z - off).rotateY(ry) };
    flat(plaster, len, H - 128, 0, FLOOR + 128 + (H - 128) / 2, 0); const n = Math.round(len / 78), s = len / n; flat(panel, len, 128, 0, FLOOR + 64, 0);
    for (let i = 0; i < n; i++) { const x = -len / 2 + s * (i + .5); flat(panel, s - 26, 84, x, FLOOR + 72, 2.6); for (const e of [-1, 1]) { flat(oak, 2.4, 88, x + e * (s / 2 - 12), FLOOR + 72, 3); flat(oak, s - 22, 2.4, x, FLOOR + 72 + e * 43, 3) } }
    flat(oak, len, 16, 0, FLOOR + 8, 4); flat(oak, len, 7, 0, FLOOR + 130, 5); flat(oak, len, 3, 0, FLOOR + H - 46, 3); flat(cream, len, 16, 0, FLOOR + H - 8, 4) };
  side(W, 0, D / 2); side(W, Math.PI, D / 2); side(D, Math.PI / 2, W / 2); side(D, -Math.PI / 2, W / 2);
  { const f = new T.PlaneGeometry(W, D).rotateX(-Math.PI / 2), u = f.attributes.uv; for (let i = 0; i < 4; i++) u.setXY(i, u.getX(i) * 8, u.getY(i) * 7); put(wood(brown, 0x9a8272, .5), f, 0, FLOOR, 0); put(cream, new T.PlaneGeometry(W, D).rotateX(Math.PI / 2), 0, FLOOR + H, 0) }
  const rug = new T.MeshStandardMaterial({roughness: 1, color: 0x8f8a84, map: sheet(1024, 640, (c, w, h) => { const frame = (i, f) => { c.fillStyle = f; c.fillRect(i, i, w - 2 * i, h - 2 * i) }; frame(0, '#2a2320'); frame(14, '#5a2621'); frame(60, '#a58a5c'); frame(68, '#26323a'); frame(120, '#a58a5c'); frame(127, '#5a2621'); const gem = (x, y, r, a, b) => { for (const [k, f] of [[1, a], [.62, b], [.3, a]]) { c.fillStyle = f; c.beginPath(); c.moveTo(x, y - r * k); c.lineTo(x + r * k, y); c.lineTo(x, y + r * k); c.lineTo(x - r * k, y); c.fill() } }; for (let x = 94; x < w - 60; x += 38) { gem(x, 94, 15, '#94754a', '#5a2621'); gem(x, h - 94, 15, '#94754a', '#5a2621') } for (let y = 132; y < h - 100; y += 38) { gem(94, y, 15, '#94754a', '#5a2621'); gem(w - 94, y, 15, '#94754a', '#5a2621') } for (let y = 190; y < h - 150; y += 65) for (let x = 190; x < w - 150; x += 65) gem(x, y, 20, '#26323a', '#94754a'); for (const [r, f] of [[170, '#a58a5c'], [164, '#26323a'], [120, '#a58a5c'], [115, '#5a2621']]) { c.fillStyle = f; c.beginPath(); c.moveTo(w / 2, h / 2 - r); c.lineTo(w / 2 + r * 1.5, h / 2); c.lineTo(w / 2, h / 2 + r); c.lineTo(w / 2 - r * 1.5, h / 2); c.fill() } for (let y = -2; y < 3; y++) for (let x = -2; x < 3; x++) if (Math.abs(x) + Math.abs(y) < 3) gem(w / 2 + x * 45, h / 2 + y * 30, 11, '#a58a5c', '#26323a') })});
  put(rug, new T.PlaneGeometry(520, 325).rotateX(-Math.PI / 2), 0, FLOOR + .5, 0);

  // Two tall windows to port, with the harbour out in the haze, and heavy curtains.
  const view = new T.MeshBasicMaterial({map: sheet(512, 1024, (c, w, h) => { const g = c.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#dfe8f2'); g.addColorStop(.6, '#f6f0e2'); g.addColorStop(.72, '#d9d4c8'); g.addColorStop(1, '#8f9696'); c.fillStyle = g; c.fillRect(0, 0, w, h); c.filter = 'blur(5px)'; c.fillStyle = 'rgba(92,104,114,.6)'; for (let x = 0; x < w; x += 46) c.fillRect(x, h * (.66 - rnd() * .07), 42, h * .12); c.strokeStyle = 'rgba(80,92,102,.7)'; c.lineWidth = 7; for (const x of [120, 330]) { c.beginPath(); c.moveTo(x, h * .7); c.lineTo(x, h * .45); c.lineTo(x + 95, h * .38); c.moveTo(x, h * .5); c.lineTo(x + 50, h * .42); c.stroke() } c.fillStyle = 'rgba(120,132,138,.8)'; c.fillRect(0, h * .76, w, h * .24) })}); view.color.setScalar(2.3);
  const cloth = new T.MeshStandardMaterial({color: 0x5e2a22, roughness: .95, side: T.DoubleSide}), frameM = new T.MeshStandardMaterial({color: 0xd8d0bb, roughness: .6}), back = -D / 2;
  for (const x of [-150, 150]) { const y = FLOOR + 178, w = 118, h = 226; put(view, new T.PlaneGeometry(w, h), x, y, back + 5.5); for (const e of [-1, 1]) { box(frameM, 7, h + 14, 9, x + e * (w / 2 + 2), y, back + 7); box(frameM, w + 10, 7, 9, x, y + e * (h / 2 + 3), back + 7) } for (const i of [-1, 1]) box(frameM, 3, h, 4, x + i * w / 6, y, back + 8); for (const i of [-1.5, -.5, .5, 1.5]) box(frameM, w, i === .5 ? 6 : 3, 4, x, y + i * h / 4.6, back + 8); box(frameM, w + 26, 5, 20, x, y - h / 2 - 8, back + 12);
    for (const e of [-1, 1]) { const g = new T.PlaneGeometry(44, 268, 44, 6), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const k = (p.getY(i) + 134) / 268, tie = 1 - .35 * Math.exp(-(((k - .4) / .22) ** 2)); p.setXYZ(i, p.getX(i) * tie + e * (1 - tie) * 22, p.getY(i), 5 * Math.sin(p.getX(i) * .85) * tie) } g.computeVertexNormals(); put(cloth, g, x + e * (w / 2 + 16), FLOOR + 150, back + 20) }
    box(oak, w + 90, 5, 5, x, FLOOR + 286, back + 20) }

  // On the other walls: her chart, a photograph, a clock, a bookcase, a pair of chairs.
  const hung = (map, w, h, x, y, z, ry, cell) => { const g = new T.PlaneGeometry(w, h); if (cell) { const u = g.attributes.uv; for (let i = 0; i < 4; i++) u.setXY(i, cell[0] + u.getX(i) * cell[2], cell[1] + u.getY(i) * cell[3]) } const m = new T.MeshStandardMaterial({map, roughness: .5}); g.translate(0, 0, 3); put(m, g, 0, 0, 0, ry).translate(x, y, z); for (const e of [-1, 1]) { for (const [a, b, c, d] of [[w + 10, 5, 0, e * (h / 2 + 2)], [5, h + 10, e * (w / 2 + 2), 0]]) { const q = box(mahogany, a, b, 6, c, d, 2); q.rotateY(ry); q.translate(x, y, z) } } };
  const chart = own('chart'), papers = own('papers'); if (chart) hung(chart, 150, 110, W / 2 - 4, FLOOR + 206, -60, -Math.PI / 2);
  const books = ['5a2620', '27392f', '1f2c40', '6b4a22', '3a2a22', '7a6a4a'].map(c => new T.MeshStandardMaterial({color: parseInt(c, 16), roughness: .7}));
  { const x = -W / 2 + 22, hh = 214; for (const z of [-150, 0, 150]) box(oak, 40, hh, 5, x, FLOOR + hh / 2, z); for (let i = 0; i < 6; i++) box(oak, 40, 4, 304, x, FLOOR + 8 + i * 41, 0); box(oak, 48, 8, 316, x, FLOOR + hh + 2, 0);
    for (let i = 0; i < 5; i++) for (const s of [-147, 3]) { let z = s; while (z < s + 138) { const t = 2.6 + rnd() * 4, h = 22 + rnd() * 11; if (rnd() > .07) box(books[rnd() * 6 | 0], 22, h, t - .3, x + 3, FLOOR + 10 + i * 41 + h / 2, z + t / 2); z += t } } }
  const hide = new T.MeshStandardMaterial({color: 0x4a2419, roughness: .42}), pad = (w, h, d, x, y, z, ry, ox, oz) => { const g = new T.CapsuleGeometry(.5, 1, 6, 14).rotateZ(Math.PI / 2).scale(w / 2, h, d); g.translate(x, y, z); g.rotateY(ry); put(hide, g, ox, FLOOR, oz) };
  for (const [x, z, r] of [[-250, 270, 2.5], [250, 270, -2.5]]) { pad(66, 26, 66, 0, 40, 0, r, x, z); pad(72, 66, 24, 0, 74, -32, r, x, z); for (const e of [-1, 1]) pad(24, 40, 70, e * 36, 50, 0, r, x, z); const g = new T.BoxGeometry(80, 24, 74); g.translate(0, 18, -2); put(hide, g.rotateY(r), x, FLOOR, z) }

  // On the table: a chart held by dividers, some books, papers, and the lamp.
  const T0 = TABLE + .15, sheetOf = (map, w, d, x, z, ry, y = 0, cell) => { const g = new T.PlaneGeometry(w, d, 24, 1), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setZ(i, .9 * Math.max(0, Math.abs(p.getX(i)) / w * 2 - .82) ** 2 * w); if (cell) { const u = g.attributes.uv; for (let i = 0; i < u.count; i++) u.setXY(i, cell[0] + u.getX(i) * cell[2], cell[1] + u.getY(i) * cell[3]) } g.computeVertexNormals(); put(map ? new T.MeshStandardMaterial({map, roughness: .95, side: T.DoubleSide}) : paperM, g.rotateX(-Math.PI / 2), x, T0 + y, z, ry) };
  if (chart) sheetOf(chart, 62, 44, 104, 34, -.18); sheetOf(null, 21, 29.7, -98, 40, .3); sheetOf(null, 21, 29.7, -92, 43, .12, .12);
  { const leg = r => { const g = new T.CylinderGeometry(.5, .12, 17, 10).translate(0, -8.5, 0).rotateZ(r).rotateX(Math.PI / 2); g.rotateY(.6); put(brass, g, 100, T0 + .8, 38) }; leg(.24); leg(-.24); put(brass, new T.SphereGeometry(1, 16, 12), 100, T0 + 1, 38) }
  for (const [i, w, d, r] of [[0, 25, 18, .5], [2, 23, 17, .42], [1, 21, 15, .62]]) { const y = T0 + 2 + (i === 0 ? 0 : i === 2 ? 4 : 7.6); box(books[i], w, 3.6, d, -112, y, -36, r); box(paperM, w - .8, 2.8, d + .1, -111.4, y, -36, r) }
  const lampAt = new T.Vector3(112, 0, -40), shade = new T.MeshStandardMaterial({color: 0x1d5a3c, roughness: .25, side: T.DoubleSide, emissive: 0x0c3a22, emissiveIntensity: .7});
  turned(brass, [[0, 0], [9, 0], [9, 1], [7, 2.2], [2, 3], [1.1, 5], [1.1, 36], [1.8, 37], [0, 38]], lampAt.x, TABLE, lampAt.z); turned(shade, [[4, 0], [6, -1], [13, -6], [15, -11], [15, -11.6]], lampAt.x, TABLE + 44, lampAt.z); turned(brass, [[0, 2], [1.6, 1], [4.2, 0], [4.2, -.6]], lampAt.x, TABLE + 44, lampAt.z); put(new T.MeshBasicMaterial({color: new T.Color(6, 4.2, 2.2)}), new T.SphereGeometry(3, 16, 12), lampAt.x, TABLE + 35, lampAt.z);

  for (const [m, list] of heap) { const o = new T.Mesh(mergeGeometries(list), m); o.receiveShadow = !m.isMeshBasicMaterial; o.castShadow = [mahogany, brass, oak, top, ...books, hide].includes(m); room.add(o) } heap.clear();
  if (papers) { /* the ship's own framed photograph, on the long wall */ const g = new T.PlaneGeometry(58, 58), u = g.attributes.uv; for (let i = 0; i < 4; i++) u.setXY(i, u.getX(i) * .5, (1 - u.getY(i)) * .5 + .5); const o = new T.Mesh(g, new T.MeshStandardMaterial({map: papers, roughness: .5})); o.rotation.y = Math.PI; o.position.set(0, FLOOR + 205, D / 2 - 6); room.add(o) }

  // ---- light: day from the windows, the lamp's warm pool, a little of everything from the room itself
  const day = new T.DirectionalLight(0xe6edf6, 2.5); day.position.set(-95, 150, -170); day.castShadow = true; day.shadow.mapSize.set(4096, 4096); day.shadow.bias = -.0008; day.shadow.normalBias = .1; day.shadow.radius = 4; Object.assign(day.shadow.camera, {left: -155, right: 155, top: 95, bottom: -95, near: 20, far: 480});
  const lamp = new T.SpotLight(0xffc27a, 26000, 420, 1.15, .7, 2); lamp.position.set(lampAt.x, TABLE + 38, lampAt.z); lamp.target.position.set(lampAt.x - 14, TABLE, lampAt.z + 10);
  const warm = new T.DirectionalLight(0xffd9a6, 1.9); warm.position.set(120, 90, 210);                       // the ceiling lights, on the side away from the windows
  room.add(day, day.target, lamp, lamp.target, warm, new T.HemisphereLight(0xdfe2e4, 0x5a3d2a, .55));
  let env = null; const was = {};

  // ---- the picture is taken as with a close-up lens: what is much nearer or farther than the subject goes soft
  const rt = new T.WebGLRenderTarget(4, 4, {type: T.HalfFloatType, samples: 4, depthTexture: new T.DepthTexture(4, 4, T.UnsignedIntType)}), px = new T.Vector2();
  const lens = new T.ShaderMaterial({depthTest: false, depthWrite: false, uniforms: {uPic: {value: rt.texture}, uDepth: {value: rt.depthTexture}, uCam: {value: new T.Vector4()}, uPix: {value: new T.Vector2()}}, vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: /* glsl */`
    uniform sampler2D uPic, uDepth; uniform vec4 uCam; uniform vec2 uPix; varying vec2 vUv;                    // uCam: near, far, focus, widest blur in pixels
    float far_(vec2 u){ float d = texture2D(uDepth, u).r; return uCam.x * uCam.y / (uCam.y - d * (uCam.y - uCam.x)); }
    float soft(float z){ float k = abs(z - uCam.z) / z; return clamp((k - .2) * 1.5, 0., 1.) * uCam.w; }
    void main(){
      float z = far_(vUv), r = soft(z); vec4 sum = vec4(texture2D(uPic, vUv).rgb, 1.);
      for (int i = 1; i < 44; i++) { float f = float(i), q = sqrt(f / 44.) * uCam.w, a = f * 2.39996; vec2 u = vUv + vec2(cos(a), sin(a)) * q * uPix; float zs = far_(u), rs = soft(zs); if (zs > z + z * .02) rs = min(rs, r); float w = smoothstep(q - 1.2, q + .4, rs); sum += vec4(min(texture2D(uPic, u).rgb, vec3(9.)), 1.) * w; }
      vec2 e = vUv - .5; gl_FragColor = vec4(sum.rgb / sum.a * (1. - dot(e, e) * .55), 1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`}), quad = new T.Mesh(new T.PlaneGeometry(2, 2), lens), flat = new T.Scene(), eye = new T.Camera(); quad.frustumCulled = false; flat.add(quad);
  return {
    room, day, floor: BASE,
    show(on) {
      if (on === room.visible) return; room.visible = on;
      if (!on) { scene.environment = was.env; scene.environmentIntensity = was.k; return }
      was.env = scene.environment; was.k = scene.environmentIntensity; scene.background = new T.Color(0x0d0b09); scene.fog = null;
      if (!env) { const hid = scene.children.filter(o => o !== room && o.visible), g = new T.PMREMGenerator(gl); hid.forEach(o => { o.visible = false }); scene.environment = null; env = g.fromScene(scene, .02, 1, 1500, {position: new T.Vector3(0, 30, 0)}).texture; g.dispose(); hid.forEach(o => { o.visible = true }) }
      scene.environment = env; scene.environmentIntensity = .75;
    },
    render(cam, focus) {
      gl.getDrawingBufferSize(px); if (rt.width !== px.x || rt.height !== px.y) rt.setSize(px.x, px.y);
      gl.setRenderTarget(rt); gl.render(scene, cam); gl.setRenderTarget(null); lens.uniforms.uCam.value.set(cam.near, cam.far, focus, px.y * .011); lens.uniforms.uPix.value.set(1 / px.x, 1 / px.y); gl.render(flat, eye);
    }};
}
