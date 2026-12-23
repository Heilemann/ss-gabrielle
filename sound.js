// What you hear: the sea and the weather, the ship at work, and the room you are standing in.
// Nothing is on a timer that the ship could decide instead. Rays from the ear measure the space around it, and that sets the echo,
// how much of the outdoors gets in, and whether you are in the lee. The engine is struck by its own cranks, the bow booms when it
// truly meets a wave, timber creaks as she rolls, and the rigging sings at the pitch its thickness gives it in that wind.
// Everything is placed in the ship's own frame: metres, x to the bow, y up, z to starboard.
import * as T from 'three';
const {min, max, abs, exp, sin, cos, PI, hypot, random, round, floor} = Math, clamp = (v, a = 0, b = 1) => min(b, max(a, v)), smooth = (a, b, v) => { v = clamp((v - a) / (b - a)); return v * v * (3 - 2 * v) };
const any = a => a[floor(random() * a.length)], vary = (v, k = .06) => v * (1 + (random() * 2 - 1) * k);
// What stops sound: the ship's plating, walls, decks and doors. Furniture and rigging do not.
const WALL = /^hull \/ (shell|inner plating|bulwark|stern)|(walls|bulkheads|doors|deckheads|coamings|hatch covers|floors|tank top|skylight|skylight glass|wheelhouse windows|porthole glass|ladder trunks|stair casing|panelling|dodgers)( \(|$)|\/ (main|tween|boat|bridge|flying bridge|aftcastle|forecastle) deck$|boilers? \(boiler\)/i;
const CLOCKS = [[-21.4, 13.8, 0], [5.9, 13.8, 0], [-1, 16, 2.7], [6.1, 16, -.5], [.9, 18.7, .5], [3.1, 18.7, 0], [-12.8, 6.8, 3.1]];
const COWLS = [[-10.4, 17.5, 2.3], [-7.6, 17.5, 2.3], [-10.4, 17.5, -2.3], [-7.6, 17.5, -2.3], [-10.8, 16, 0]];
const ROOMS = [.24, .6, 1.4, 3.2];                                              // the echoes kept ready, by how long each rings, in seconds

export function createSound({camera, ship, meshes, nav, sea, drive, walker, wires}) {
  const walls = meshes.filter(m => WALL.test(m.userData.n)), v = new T.Vector3(), w = new T.Vector3(), q = new T.Quaternion(), ear = new T.Vector3(), fwd = new T.Vector3(), top = new T.Vector3(), ray = new T.Raycaster();
  let ctx = null, wanted = false, ready = false, bufs = {}, info = {}, master, guard, trim, dry, send, outdoors, voices = [], beds = {}, slow = 0, turn = 0, drip = 0, mode = 'sea', loading = null;
  const S = {
    /** Turns sound on or off. The first time must come from a click, tap or key press, or the browser keeps it silent. */
    set on(yes) { wanted = yes; if (yes) wake(); else if (ctx) { ramp(master.gain, 0, .15); setTimeout(() => { if (!wanted) ctx.suspend() }, 700) } },
    get on() { return wanted }, get ctx() { return ctx }, get tap() { return trim }, get ready() { return ready }, update, strike, pluck, foot,
    /** What the ear makes of the place it is in. For tests and the curious. */
    get place() { return {open: +room.open.toFixed(2), sky: +room.sky.toFixed(2), wind: +room.wind.toFixed(2), rings: +room.T.toFixed(2), across: round(room.size * 10) / 10, voices: Object.fromEntries(voices.filter(s => s.level > .003).map(s => [s.name, [+s.level.toFixed(3), +s.walls.toFixed(1)]])), beds: Object.fromEntries(Object.entries(beds).filter(([, b]) => b.level > .003).map(([k, b]) => [k, +b.level.toFixed(3)]))} }
  };
  const ramp = (p, to, t = .12) => p.setTargetAtTime(to, ctx.currentTime, t);

  // ---------------------------------------------------------------- setting up
  async function wake() {
    if (!ctx) build(); if (ctx.state !== 'running') ctx.resume().catch(() => {});
    await (loading ||= load()); if (!wanted) return; ramp(master.gain, .9, ready === true ? .25 : 1); ready = true;
  }
  function build() {
    ctx = new (window.AudioContext || window.webkitAudioContext)({latencyHint: 'balanced'});
    guard = ctx.createDynamicsCompressor(); Object.assign(guard.threshold, {value: -9}); guard.knee.value = 8; guard.ratio.value = 10; guard.attack.value = .003; guard.release.value = .28;
    master = ctx.createGain(); master.gain.value = 0; master.connect(filter('highpass', 42)).connect(guard).connect(trim = ctx.createGain()).connect(ctx.destination); trim.gain.value = .62;
    dry = ctx.createGain(); dry.connect(master); send = filter('highpass', 170, .5); outdoors = {in: ctx.createGain(), lp: filter('lowpass', 18000, .4)}; outdoors.in.connect(outdoors.lp).connect(master);
    // Echo: the four walls-and-decks tails, mixed to suit, and three quick bounces timed to the nearest walls.
    room.tails = ROOMS.map((s, i) => { const c = ctx.createConvolver(), g = ctx.createGain(); c.normalize = true; c.buffer = tail(s, i); g.gain.value = 0; send.connect(c).connect(g).connect(master); return g });
    room.taps = [0, 1, 2].map(i => { const d = ctx.createDelay(.2), g = ctx.createGain(), p = pan([-.6, 0, .6][i]); d.delayTime.value = .01; g.gain.value = 0; send.connect(d).connect(g).connect(p).connect(master); return {d, g} });
    document.addEventListener('visibilitychange', () => { if (document.hidden) ctx.suspend(); else if (wanted) ctx.resume() });
  }
  const filter = (type, f, Q = .7) => { const b = ctx.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = Q; return b };
  const pan = x => { const p = ctx.createStereoPanner(); p.pan.value = x; return p };
  /** The ring of a steel room, made from noise: high notes die first, and the first instants are thinly scattered. */
  function tail(secs, seed) {
    const n = floor(ctx.sampleRate * min(3.4, secs * 1.15)), b = ctx.createBuffer(2, n, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let a = 0, e = 0; for (let i = 0; i < n; i++) { const t = i / ctx.sampleRate, thin = t < .03 + seed * .012 ? (random() < .12 + t * 14 ? 1.6 : 0) : 1, k = .25 + .7 * exp(-t / secs * 5); a += (random() * 2 - 1 - a) * k; e += (a - e) * .012; d[i] = (a - e) * thin * exp(-6.9 * t / secs) } }
    return b;
  }
  async function load() {
    info = await (await fetch('sounds/sounds.json')).json();
    await Promise.all(Object.keys(info).map(async n => { try { const r = await fetch(`sounds/${n}.mp3`); if (!r.ok) throw r.status; const b = await ctx.decodeAudioData(await r.arrayBuffer()); bufs[n] = info[n].loop ? seamless(b) : b } catch (e) { console.warn('sound', n, e) } }));
    bufs.morse = morse(); bufs.hiss = hiss(); furnish();
  }
  /** Files gain a sliver of silence at each end when packed. Trim it and lay the tail over the head, so the loop has no seam. */
  function seamless(b) {
    const R = b.sampleRate, x = b.getChannelData(0), cut = floor(R * .08), lap = floor(R * .9), n = x.length - 2 * cut - lap, o = ctx.createBuffer(1, n, R), y = o.getChannelData(0); y.set(x.subarray(cut, cut + n));
    for (let i = 0; i < lap; i++) { const k = i / lap * PI / 2; y[i] = y[i] * sin(k) + x[cut + n + i] * cos(k) } return o;
  }
  function hiss() { const b = ctx.createBuffer(1, ctx.sampleRate * 5, ctx.sampleRate), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = random() * 2 - 1; return b }
  /** The receiver in the radio room: static, and two operators working far off. */
  function morse() {
    const R = 22050, L = 46, b = ctx.createBuffer(1, R * L, R), d = b.getChannelData(0), C = {A: '.-', B: '-...', C: '-.-.', D: '-..', E: '.', F: '..-.', G: '--.', H: '....', I: '..', K: '-.-', L: '.-..', M: '--', N: '-.', O: '---', P: '.--.', Q: '--.-', R: '.-.', S: '...', T: '-', U: '..-', V: '...-', W: '.--', X: '-..-', Y: '-.--', 7: '--...', 2: '..---', 3: '...--', 0: '-----'};
    let a = 0, e = 0; for (let i = 0; i < d.length; i++) { a += (random() * 2 - 1 - a) * .35; e += (a - e) * .06; d[i] = (a - e) * .22 * (1 + .5 * sin(i / R * 2 * PI / 11.5)); if (random() < 2.2 / R) for (let k = 0, A = random() * .7; k < 700 && i + k < d.length; k++) d[i + k] += (random() - .5) * A * exp(-k / 160) }
    const key = (text, at, unit, hz, vol) => { for (const c of text) { if (c === ' ') { at += unit * 4; continue } for (const s of C[c] || '') { const n = unit * (s === '-' ? 3 : 1); for (let i = floor(at * R), z = floor((at + n) * R); i < z && i < d.length; i++) { const t = i / R; d[i] += sin(2 * PI * hz * t) * vol * min(1, (t - at) / .005, (at + n - t) / .005) * (.75 + .25 * sin(t * 1.7)) } at += n + unit } at += unit * 2 } };
    key('CQ CQ DE GABRIELLE GABRIELLE K', 2, .062, 760, .34); key('ICE AHEAD 73', 29, .05, 610, .14); key('R R 73 SK', 38, .055, 890, .08); return b;
  }

  // ---------------------------------------------------------------- things that sound
  const loopOf = (name, rate = 1) => { const s = ctx.createBufferSource(), b = bufs[name]; if (!b) return null; s.buffer = b; s.loop = true; s.playbackRate.value = rate; s.start(0, random() * b.duration); return s };
  /** A sound with no one place, like the sea: two copies at slightly different speeds, left and right, so it never repeats. */
  function bed(name, to = outdoors.in, {rate = 1, wide = .75, as = name} = {}) { const g = ctx.createGain(); g.gain.value = 0; g.connect(to); for (const [k, x] of [[.93, -wide], [1.06, wide]]) loopOf(name, rate * k)?.connect(pan(x)).connect(g); return beds[as] = {g, level: 0} }
  /** A sound that comes from somewhere aboard. at: a place, or several to take the nearest of. near: how close it is at full strength. */
  function voice(name, at, {clip = name, near = 2, level = () => 1, rate = 1, echo = .5, fade = 1, src} = {}) {
    const s = {name, at: Array.isArray(at[0]) ? at : [at], near, want: level, echo, level: 0, walls: 0, seen: 0, in: ctx.createGain(), g: ctx.createGain(), lp: filter('lowpass', 16000, .3), p: ctx.createPanner(), s: ctx.createGain()};
    Object.assign(s.p, {panningModel: 'equalpower', distanceModel: 'inverse', refDistance: near, rolloffFactor: fade}); s.g.gain.value = 0; s.s.gain.value = 0; put(s.p, s.at[0]);
    s.src = src ? null : loopOf(clip, rate); s.src?.connect(s.in); s.in.connect(s.g).connect(s.lp); s.lp.connect(s.p).connect(dry); s.lp.connect(s.s).connect(send); s.walls = through(s.at[0]); voices.push(s); return s;
  }
  const put = (p, a) => { if (p.positionX) { p.positionX.value = a[0]; p.positionY.value = a[1]; p.positionZ.value = a[2] } else p.setPosition(...a) };
  const far = a => hypot(a[0] - ear.x, a[1] - ear.y, a[2] - ear.z);
  const reach = a => hypot(a[0] - ear.x, (a[1] - ear.y) * 4, a[2] - ear.z);                   // which of several is nearest: one on this deck, before one through the ceiling
  /** How many walls, decks and doors stand between the ear and a place. */
  function through(a) { w.set(...a); const L = w.distanceTo(ear); if (L < .3) return 0; aim(w.sub(ear).divideScalar(L)); ray.far = L - .25; ray.firstHitOnly = false; let n = 0, last = -9; for (const h of ray.intersectObjects(walls, false)) if (h.distance - last > .3) { n++; last = h.distance } ray.far = Infinity; return min(5, n) }
  const aim = d => { v.copy(ear).applyMatrix4(ship.matrixWorld); ray.set(v, d.transformDirection(ship.matrixWorld)) };
  const damp = n => .4 ** n, dull = n => max(130, 17000 * .24 ** n);
  /** Something that happens once. at: null for right here (your own feet). */
  function shot(name, {at = null, gain = 1, near = 2, rate = 1, when = 0, from = 0, long, echo = .6, soft = 18000, fade = 1, to} = {}) {
    const b = bufs[name]; if (!b || ctx.state !== 'running') return; const t = when || ctx.currentTime, s = ctx.createBufferSource(), g = ctx.createGain(), n = at && !to ? through(at) : 0, lp = filter('lowpass', min(soft, dull(n)), .3); s.buffer = b; s.playbackRate.value = rate; g.gain.value = gain * damp(n);
    if (!to) (S.heard ||= []).push([+ctx.currentTime.toFixed(1), name, +g.gain.value.toFixed(2)]) > 30 && S.heard.shift();
    s.connect(g).connect(lp); if (to) lp.connect(to); else if (at) { const p = ctx.createPanner(); Object.assign(p, {panningModel: 'HRTF', distanceModel: 'inverse', refDistance: near, rolloffFactor: fade}); put(p, at); lp.connect(p).connect(dry) } else lp.connect(dry);
    if (!to) { const e = ctx.createGain(); e.gain.value = echo * (at ? near / max(near, near + fade * (far(at) - near)) ** .7 / near ** .3 : 1); lp.connect(e).connect(send) }
    s.start(t, from, long ?? b.duration); return s;
  }
  const engine = {};
  function furnish() {
    const W = () => sea.weather, blow = () => app / 15;
    bed('sea'); bed('storm'); bed('wind'); bed('gale'); bed('rain'); bed('sleet'); bed('roof', dry); bed('hull', dry, {wide: .5});
    // The rigging: a wire sheds eddies at a fifth of the wind's speed over its own thickness, which is the note it sings.
    const h = loopOf('hiss'); beds.rigging = {g: ctx.createGain(), level: 0}; beds.rigging.g.gain.value = 0; beds.rigging.g.connect(outdoors.in);
    engine.wires = [[.023, 1, -.4, 22], [.012, .55, .5, 30], [.0045, .16, .1, 38]].map(([d, k, x, Q]) => { const f = filter('bandpass', 300, Q), g = ctx.createGain(); g.gain.value = k * Q ** .5 * .5; h.connect(f).connect(g).connect(pan(x)).connect(beds.rigging.g); return {d, f} });
    // Water along her sides, under the bow and behind the screw.
    const calmer = () => mode === 'sea' ? .8 + .35 * min(1, W().sea / 4) : 0;
    for (const z of [-6.5, 6.5]) voice('wash ' + (z < 0 ? 'port' : 'starboard'), [[50, 7.3, z * .7], [25, 7.3, z * 1.2], [0, 7.3, z * 1.2], [-25, 7.3, z * 1.2], [-50, 7.3, z]], {clip: 'wash', near: 7, rate: z < 0 ? .93 : 1.04, level: () => 1.1 * calmer() * lap[+(z > 0)], echo: .15});
    voice('bow wave', [64, 7.3, 0], {clip: 'wash', near: 7, rate: .84, level: () => 1.5 * calmer(), echo: .15});
    engine.wake = voice('wake', [-66, 6.8, 0], {near: 8, level: () => 1.5 * calmer(), echo: .15});
    // The engine room and what works in it.
    const steam = () => mode === 'plan' ? 0 : 1; engine.v = voice('engine', [[-5.2, 4.4, 0], [-7.6, 4.4, 0], [-10.1, 4.4, 0]], {src: true, near: 3.2, level: () => .95 * steam(), echo: .5}); { const c = Float32Array.from({length: 513}, (_, i) => { const x = i / 256 - 1; return Math.tanh(3.2 * x) * .8 + .12 * (x * x) }), k = ctx.createWaveShaper(), i = ctx.createGain(); k.curve = c; k.oversample = '2x'; engine.in = i; i.connect(k).connect(filter('highpass', 90)).connect(engine.v.in) }      // driven a little, so the stroke has a knock in it that small speakers can carry
    voice('engine room', [-7.8, 6, 0], {clip: 'engineroom', near: 4, rate: .9, level: () => .85 * steam(), echo: .3}); voice('furnaces', [[.7, 2, -1.2], [.7, 2, 1.6]], {clip: 'furnace', near: 2.6, level: () => .8 * steam()});
    voice('feed pumps', [[-7.9, 2, -5], [5.2, 1.9, 0]], {clip: 'pump', near: 1.8, level: () => 1.3 * steam()}); voice('dynamos', [-4.5, 1.6, -5.4], {clip: 'dynamo', near: 1.6, level: () => .7 * steam()});
    voice('tunnel shaft', [[-20, 2.6, 0], [-30, 2.6, 0], [-40, 2.6, 0]], {clip: 'dynamo', rate: .42, near: 1.4, level: () => .32 * steam()});
    engine.up = voice('up the ventilators', COWLS, {src: true, near: 2, level: () => .8 * steam(), echo: 0}); const u = filter('lowpass', 700); engine.v.in.connect(u).connect(engine.up.in); loopOf('engineroom', .8)?.connect(u);
    voice('funnel', [-2.4, 27, 0], {clip: 'furnace', near: 3, rate: .7, level: () => mode === 'sea' ? .9 : 0, echo: 0});
    // Her frames carry the beat to every part of her, too low to have a direction.
    engine.felt = ctx.createGain(); engine.felt.gain.value = 0; const lo = filter('lowpass', 170, .6); engine.v.in.connect(lo).connect(engine.felt).connect(dry);
    voice('refrigeration', [-14.2, 9.9, .5], {clip: 'fridge', near: 1.8, level: () => .9 * steam()}); voice('galley', [-8, 13.2, 0], {near: 1.3, level: () => .7 * steam()});
    voice('dogs', [[-43, 9.8, -4], [-47, 9.8, 3], [-50, 9.8, 0]], {near: 2, level: () => .85 * steam()}); voice('radio', [-2.2, 15.7, 2.5], {clip: 'morse', near: 1, level: () => 1.1 * steam(), echo: .3}); voice('clock', CLOCKS, {near: .9, level: () => .45 * steam()});
    voice('ensign', [-66.6, 15.6, 0], {clip: 'flag', near: 2.2, level: () => mode === 'sea' ? 1.1 * smooth(3, 16, app) : 0, echo: 0}); voice('expedition flag', [36.2, 27.4, 0], {clip: 'flag', rate: 1.12, near: 2, level: () => mode === 'sea' ? smooth(3, 16, app) : 0, echo: 0});
    voice('halyards', [[37, 17, .4], [-38, 17, .4]], {clip: 'halyard', near: 2.4, level: () => mode === 'sea' ? .55 * smooth(5, 18, app) : 0, echo: .1});
    voice('cowls', COWLS.slice(0, 4), {clip: 'wind', rate: .55, near: 1.6, level: () => mode === 'sea' ? 1.6 * min(1.4, blow() ** 1.5) : 0, echo: 0});
  }

  // ---------------------------------------------------------------- the ear: rays out from it, two a frame, to learn the room
  const DIRS = Array.from({length: 40}, (_, i) => { const y = 1 - (i + .5) / 20, r = Math.sqrt(1 - y * y), a = i * 2.39996; return new T.Vector3(cos(a) * r, y, sin(a) * r) }), seen = DIRS.map(() => 60), REACH = 45;
  const room = {open: 1, sky: 1, wind: 1, T: .2, size: 40, snap: true}; let probe = 0, was = new T.Vector3(1e6), app = 9; const up = new T.Vector3();
  function look(i) { aim(w.copy(DIRS[i])); ray.far = REACH; ray.firstHitOnly = true; let d = 60; for (const h of ray.intersectObjects(walls, false)) d = min(d, h.distance); ray.far = Infinity; seen[i] = d }
  function measure(dt) {
    if (was.distanceTo(ear) > 3) { DIRS.forEach((_, i) => look(i)); room.snap = true } else for (let k = 0; k < 2; k++) look(probe = (probe + 1) % DIRS.length); was.copy(ear);
    let open = 0, sky = 0, nsky = 0, lee = 0, nlee = 0, sum = 0, hits = 0; const near = [9, 9, 9], W = up.copy(sea?.windLocal || up).normalize().negate();
    DIRS.forEach((d, i) => { const s = seen[i], o = s > REACH ? 1 : 0; open += o; if (d.y > .55) { sky += o; nsky++ } const k = max(0, d.dot(W)) ** 2; nlee += k; lee += k * smooth(3, 22, s); if (!o) { sum += s; hits++ } const a = abs(d.x) > .8 ? 0 : abs(d.y) > .8 ? 1 : abs(d.z) > .8 ? 2 : -1; if (a >= 0) near[a] = min(near[a], s) });
    open = smooth(.02, .4, open / DIRS.length); const size = hits ? sum / hits : 40, across = size * 1.3, soak = .13 + .3 * exp(-across / 2.6) + open * .8, ring = clamp(.04 * across / soak * 1.35, .1, 4), k = room.snap ? 1 : 1 - exp(-dt * 5); room.snap = false;
    for (const [n, to] of [['open', open], ['sky', sky / nsky], ['wind', lee / nlee], ['T', ring], ['size', size]]) room[n] += (to - room[n]) * k; room.near = near;
  }

  // ---------------------------------------------------------------- every frame
  function update(dt, now) {
    if (!wanted || !ready || !ctx || ctx.state !== 'running') return; mode = now;
    camera.getWorldPosition(v); ear.copy(ship.worldToLocal(v)); q.copy(ship.quaternion).invert().multiply(camera.quaternion); fwd.set(0, 0, -1).applyQuaternion(q); top.set(0, 1, 0).applyQuaternion(q); const L = ctx.listener;
    if (L.positionX) { const t = ctx.currentTime, s = (p, x) => p.setTargetAtTime(x, t, .03); s(L.positionX, ear.x); s(L.positionY, ear.y); s(L.positionZ, ear.z); s(L.forwardX, fwd.x); s(L.forwardY, fwd.y); s(L.forwardZ, fwd.z); s(L.upX, top.x); s(L.upY, top.y); s(L.upZ, top.z) } else { L.setPosition(...ear); L.setOrientation(...fwd, ...top) }
    if (now === 'plan') { if (S.hush !== 1) { S.hush = 1; ramp(master.gain, 0, .3) } return } if (S.hush) { S.hush = 0; ramp(master.gain, .9, .5) }
    beat(dt); measure(dt); if (now === 'sea') { meet(dt); chance(dt) }
    { const s = voices[turn = (turn + 1) % voices.length]; s.seen = through(s.here || s.at[0]) }
    if ((slow += dt) < .06) return; const step = slow; slow = 0; mix(step);
  }
  function mix(dt) {
    const at = now => mode === 'sea' ? now : 0, W = sea?.weather || {}, {open, sky} = room, aboard = abs(ear.x) < 68 && abs(ear.z) < 9.5 && ear.y < 24, high = 1 / (1 + max(0, ear.y - 12) / 45), below = smooth(12.3, 8, ear.y);
    app += (at(sea?.windLocal.length() || 0) - app) * min(1, dt * 3); const rough = smooth(1.6, 5.2, W.sea || 0), gale = smooth(11, 20, app), wind = (.25 + .75 * room.wind) * min(1.7, (app / 15) ** 1.6), snowy = smooth(.1, .8, W.snow || 0) * (1 - gale);
    const set = (n, x) => { const b = beds[n]; b.level = x; ramp(b.g.gain, x, .2) };
    ramp(outdoors.in.gain, .1 + .9 * open); ramp(outdoors.lp.frequency, (240 * 70 ** open) * (1 - .45 * snowy));                       // indoors, the weather is a murmur in the plating; falling snow hushes everything
    set('sea', at(.62 * (1 - .75 * rough) * high)); set('storm', at(1.25 * rough * high)); set('wind', at(.85 * wind * (1 - .7 * gale))); set('gale', at(1.25 * wind * gale)); set('rain', at(1.1 * (W.rain || 0) * (1 - .7 * rough) * (.4 + .6 * high))); set('sleet', at(.85 * (W.snow || 0) * smooth(9, 19, app)));
    set('roof', at((W.rain || 0) * (1 - open) * (ear.y > 12 ? 1.5 : .12) * +aboard)); set('hull', at((1 - open) * (.07 + .5 * below) * (1 + .5 * rough) * (ear.x > -13 && ear.x < 6 ? .35 : 1) * +aboard));
    const aloft = aboard || ear.length() < 60 ? .45 + .55 * smooth(13, 24, ear.y) : max(0, 1 - ear.length() / 260) * .4; set('rigging', at(1.5 * aloft * (.3 + .7 * room.wind) * smooth(6, 24, app) ** 1.5)); for (const {d, f} of engine.wires) ramp(f.frequency, clamp(.2 * app / d * (d < .01 ? .75 : 1), 40, 5000), .35);
    for (const s of voices) {
      let a = s.at[0]; if (s.at.length > 1) { for (const b of s.at) if (reach(b) < reach(a)) a = b; if (s.here !== a) { s.here = a; if (s.p.positionX) { ramp(s.p.positionX, a[0], .4); ramp(s.p.positionY, a[1], .4); ramp(s.p.positionZ, a[2], .4) } else put(s.p, a) } }
      s.walls += (s.seen - s.walls) * min(1, dt * 5); const x = s.want() * damp(s.walls), d = far(a), r = s.near / max(s.near, d); s.level = x * r; ramp(s.g.gain, x); ramp(s.lp.frequency, dull(s.walls) * (1 - .6 * smooth(20, 200, d))); ramp(s.s.gain, s.echo * r ** .45 * (1 - open));
    }
    ramp(engine.felt.gain, aboard ? .16 * exp(-abs(ear.x + 8) / 34) * (1 - .55 * open) : 0);
    // The echo: share it between the two tails either side of how long this room rings.
    const T_ = clamp(room.T, ROOMS[0], ROOMS[3]); let i = 0; while (i < 2 && T_ > ROOMS[i + 1]) i++; const f = clamp(Math.log(T_ / ROOMS[i]) / Math.log(ROOMS[i + 1] / ROOMS[i])), wet = (1 - open) * (.9 + .5 * smooth(.5, 2.5, T_));
    room.tails.forEach((g, k) => ramp(g.gain, wet * (k === i ? cos(f * PI / 2) : k === i + 1 ? sin(f * PI / 2) : 0), .25)); room.taps.forEach((t, k) => { const d = room.near[k]; ramp(t.d.delayTime, clamp(2 * d / 343, .002, .19), .3); ramp(t.g.gain, d > 8.5 ? 0 : (.3 - .03 * d) * (1 - .7 * open), .25) });
  }

  // ---------------------------------------------------------------- the engine: a stroke at the top and bottom of every crank, placed by where the shaft will be a moment from now
  let shaft = null, turned = 0; const LEAD = .13;
  function beat(dt) {
    if (!drive) return; const a = drive.angle, w = drive.rpm / 60 * 2 * PI; if (shaft === null) shaft = a; let d = a - shaft; if (d < -PI) d += 2 * PI; shaft = a; const from = turned + LEAD * w; turned += d; const to = turned + LEAD * w; if (d <= 0) return;
    nav.drive.cyl.forEach((c, i) => { const ph = c.phase * PI / 180; for (const [off, name, g, r] of [[0, 'thump' + (i + 1), [.32, .5, 1.25][i], 1 - i * .07], [PI, 'thump' + ((i + 1) % 3 + 1), [.12, .16, .42][i], .9 - i * .06], [PI * .62, 'clank1', .13, .8 + i * .07], [PI * 1.55, 'clank2', .22, .9 - i * .05]]) { const k = Math.ceil((from + ph - off) / (2 * PI)), at = k * 2 * PI + off - ph; if (at < to) shot(name, {to: engine.in, gain: vary(g, .12), rate: vary(r, .015), when: ctx.currentTime + max(0, (at - turned) / w)}) } });
    if (engine.wake) engine.wake.in.gain.value = 1 + .3 * sin(a * 4);                                       // four blades
  }

  // ---------------------------------------------------------------- the ship and the sea
  let gap = null, rest = 0, lean = 0; const lap = [1, 1], side = [null, null];                             // the wash swells as the water climbs that side, and sinks as it falls away
  /** The bow meets the water: how fast the sea climbs the stem decides how hard it booms. */
  function meet(dt) {
    v.set(61, 7.19, 0).applyMatrix4(ship.matrixWorld); const g = sea.heightAt(v.x, v.z) - v.y, s = gap === null ? 0 : (g - gap) / max(dt, .004); gap = g; rest -= dt; if (abs(s) > 7) rest = 2;                    // the sea was swapped for another, not met
    for (const i of [0, 1]) { v.set(clamp(ear.x, -50, 50), 7.19, i ? 8.5 : -8.5).applyMatrix4(ship.matrixWorld); const h = sea.heightAt(v.x, v.z) - v.y, d = side[i] === null ? 0 : (h - side[i]) / max(dt, .004); side[i] = h; lap[i] += (clamp(1 + d * .4, .45, 1.8) - lap[i]) * min(1, dt * 2.2) }
    S.meets = max((S.meets || 0) * .999, rest < 1.9 ? s : 0);
    if (s > 1.6 && g > -.2 && rest < 0) { const k = clamp((s - 1.3) / 1.5); rest = 2.6 + random() * 1.5; shot(k > .55 ? 'slam1' : any(['slam2', 'slam3']), {at: [61, 8, 0], gain: .5 + 1.5 * k, near: 9, rate: vary(.9 - .1 * k), soft: 9000}); if (k > .35) shot(any(['spray1', 'spray2']), {at: [54, 12.5, random() * 8 - 4], gain: .25 + .9 * k, near: 7, when: ctx.currentTime + .7 + random() * .5, echo: .1}) }
  }
  const odds = (per, dt) => random() < dt / per, round_ = (r0, r1, dy = 1) => { const a = random() * 2 * PI, r = r0 + random() * (r1 - r0); return [clamp(ear.x + cos(a) * r, -66, 66), ear.y + (random() * 2 - 1) * dy, clamp(ear.z + sin(a) * r, -8, 8)] };
  let helm = 4, fog = 6, bark = 8;
  function chance(dt) {
    const R = sea.ride, W = sea.weather, work = abs(R.vr) * 22 + abs(R.vp) * 45 + abs(R.vh) * .25; lean += (work - lean) * min(1, dt * 2); S.works = lean; const aboard = abs(ear.x) < 68 && abs(ear.z) < 9.5, inside = aboard && room.open < .4, wood = ear.y > 12 || walker?.active && ear.y > 12;
    if (aboard && odds(4.5 / (.12 + lean), dt)) {                                                         // she works: joinery in the houses, plating in the holds, gear on deck
      if (inside && wood) shot(any(['creak1', 'creak2', 'creak3']), {at: round_(1, 4), gain: .1 + .3 * min(1, lean) * random(), near: 1.4, rate: vary(.85, .18)}); else if (inside) shot(any(['groan1', 'groan2']), {at: round_(6, 20, 3), gain: .15 + .5 * min(1.2, lean) * random(), near: 6, rate: vary(.85, .2)}); else shot('chain2', {at: any([[37, 14, 3], [-38, 14, -3], [18, 14, 3], [-24, 14, 3]]), gain: .3 * min(1, lean), near: 3, rate: vary(.9, .15), echo: .1});
    }
    if (odds(9 / (.3 + W.sea * .5), dt)) shot(any(['slam3', 'slam2']), {at: [clamp(ear.x + (random() - .5) * 40, -55, 55), 7.5, random() < .5 ? -8 : 8], gain: .12 + .1 * W.sea * random(), near: 6, rate: vary(.95, .12), soft: 6000});            // odd waves along her side
    if ((helm -= dt) < 0) { helm = 5 + random() * 12; shot('steering', {at: [-59.3, 10.1, 0], gain: .7, near: 2.4, rate: vary(1, .05)}) }
    if ((bark -= dt) < 0) { bark = (9 + random() * 28) / (1 + min(1.5, lean)); const howl = random() < .14; shot(howl ? 'howl' : any(['bark1', 'bark2']), {at: any([[-43, 9.8, -4], [-47, 9.8, 3], [-50, 9.8, 0]]), gain: howl ? .45 : .6, near: 2.6, rate: vary(.92, .1)}) }
    if ((fog = W.fog > .45 ? fog - dt : max(fog, 6)) < 0) { fog = 120; shot('whistle', {at: [-3.5, 23.4, 0], gain: 1.2, near: 16, echo: .4}) }                                        // one long blast every two minutes, as the rules ask of a ship in fog
    if (W.wind < 15 && W.snow < .5 && W.fog < .6 && sea.hour > 5 && sea.hour < 20 && odds(24, dt)) { const a = random() * 2 * PI, r = 22 + random() * 30; shot(any(['bird1', 'bird2', 'bird1']), {at: [clamp(ear.x, -80, 80) + cos(a) * r, 20 + random() * 12, ear.z + sin(a) * r], gain: .5, near: 9, rate: vary(.85, .08), soft: 5200, echo: 0}) }
  }

  // ---------------------------------------------------------------- things you do
  const FEET = [['rungs', /ladder|rung/i], ['lino', /linoleum|tiled/i], ['grating', /gallery|platform|floor plates|stairs|accommodation/i], ['planks', /hatch covers|dunnage|ramp|crate|pallet|\/ (main|boat|bridge|flying bridge|aftcastle|forecastle) deck$|cradles|pine|wood/i]]; let foot_ = 0;
  /** One footfall. on: the name of what is underfoot. */
  function foot(on, {climbing, fast, crouched} = {}) {
    if (!wanted || !ready) return; let k = climbing ? 'rungs' : FEET.find(f => f[1].test(on || ''))?.[0] || 'steel', gain = {steel: .3, planks: .36, lino: .2, rungs: .26, grating: .2, snow: .36}[k], rate = 1; const W = sea?.weather;
    if (mode === 'sea' && W?.settled > .25 && room.sky > .5 && !climbing) { k = 'snow'; gain = .36 } if (k === 'grating') { k = 'rungs'; rate = .8; shot('steel', step('steel', .16)) } if (k === 'steel' && mode === 'sea' && W?.rain > .2 && room.sky > .5) shot('spray2', {gain: .06, rate: 1.7, from: .06, long: .3});
    shot(k, step(k, gain * (fast ? 1.35 : 1), rate));
  }
  const step = (k, gain, rate = 1) => { const n = info[k]?.n || 1; let i = floor(random() * n); if (i === foot_) i = (i + 1) % n; foot_ = i; return {gain: vary(gain, .2), rate: vary(rate, .05), from: .5 * i + .02, long: .47, echo: .55} };
  /** Pluck a wire. Long ones are low, thin ones bright. */
  function pluck(at, long) {
    if (!wanted || !ready || !long) return; const R = ctx.sampleRate, hz = clamp(900 / long, 45, 260), n = round(R / hz), b = ctx.createBuffer(1, R * 1.8, R), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = i < n ? (random() * 2 - 1) * .6 : (d[i - n] + (d[i - n - 1] || 0)) * .497;
    bufs.twang = b; ship.worldToLocal(w.copy(at)); const p = w.toArray(); shot('twang', {at: p, gain: .8, near: 3 + far(p) * .3, soft: 2600, echo: .1});
  }
  /** Strike the bell for a time of day: up to eight strokes, in pairs, and the short dog watches between six and eight in the evening. */
  function strike(hour) {
    if (!wanted || !ready || mode === 'plan') return; const h = round(hour * 2) % 48; let n = h % 8 || 8; if (h > 36 && h < 40) n = h - 36; clearTimeout(S.watch);
    S.watch = setTimeout(() => { let t = ctx.currentTime + .05; for (let i = 0; i < n; i++) { shot('bell', {at: [57.1, 15.7, 0], gain: .8, near: 22, when: t, rate: vary(1, .002), echo: .3}); t += i % 2 ? 1.25 : .55 } }, 600);
  }
  return S;
}
