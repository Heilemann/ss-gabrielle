// The Southern Ocean around the ship: joins the weather (weather.js) to the water (water.js).
// World frame: metres, y up. The ship stays at the origin and heads along +x; the water moves past her.
// createSea() returns the live state; call update(dt) once a frame before rendering.
import * as T from 'three';
import {SPEED, HEADING, G, FAR, clamp, rng, sheets} from './sea-common.js';
import {WEATHERS, createWeather} from './weather.js';
import {createWater} from './water.js';
export {WEATHERS};

export function createSea({scene, ship, renderer, camera, nav}) {
  const LEVEL = nav?.waterline?.y ?? 7.187, calm = globalThis.matchMedia?.('(prefers-reduced-motion:reduce)').matches ? .2 : 1;
  const group = new T.Group(); group.name = 'sea'; scene.add(group);
  const tex = sheets(), V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
  const dens = {value: .0001}, sky = {uDens: dens, uSun: {value: V(0, 1, 0)}, uMoon: {value: V(0, 1, 0)}, uSunCol: {value: V()}, uZen: {value: V()}, uHor: {value: V()}, uWarm: {value: V()}, uHaze: {value: V()}, uCloudLit: {value: V()}, uCloudDark: {value: V()},
    uCloud: {value: 0}, uFog: {value: 0}, uStars: {value: 0}, uTime: {value: 0}, uDrift: {value: new T.Vector2()}, uTex: {value: tex}};
  const shared = {uDens: dens, uKey: {value: V(0, 1, 0)}, uKeyCol: {value: V()}, uShipInv: {value: new T.Matrix4()}, uAmb: {value: V()}, uUnder: {value: 0}, uDeep: {value: V()}};
  // The one state both sides read. The weather writes it; the water only reads it.
  const weather = {name: 'Overcast', wind: 9, gust: 9, windDir: 2.4, sea: 2, cloud: .6, rain: 0, snow: 0, fog: 0, visibility: 20000, pressure: 29.7, air: 34, heading: HEADING, waveDir: 2.4, swell: 1.4};
  const iceMat = new T.MeshStandardMaterial({vertexColors: true, roughness: .8, metalness: 0, flatShading: true, envMapIntensity: .8});
  const kit = {scene, ship, renderer, camera, nav, group, tex, rand: rng(99), V, LEVEL, calm, sky, shared, weather, iceMat, eye: V()};
  const air = createWeather(kit), water = createWater(kit), {sun, hemi} = air;

  const windLocal = V(-5, 0, 0), gravityLocal = V(0, -G, 0), app = V(), inv = new T.Quaternion(), before = {}; let time = 0, on = false;
  function update(dt) {
    if (!on) return; dt = clamp(dt || 0, 0, .1); time += dt; sky.uTime.value = time;
    air.before(dt); water.before(dt); const ride = water.ride;
    app.set(Math.cos(weather.windDir), 0, Math.sin(weather.windDir)).multiplyScalar(weather.gust); app.x -= SPEED; inv.copy(ship.quaternion).invert(); windLocal.copy(app).applyQuaternion(inv);
    gravityLocal.set(0, -G - ride.ah * calm, 0).applyQuaternion(inv); gravityLocal.x += ride.ap * 11 * calm; gravityLocal.z -= ride.ar * 11 * calm;       // the sway felt at mast height
    shared.uShipInv.value.copy(ship.matrixWorld).invert(); camera.getWorldPosition(kit.eye); const under = water.look();
    if (camera.far < FAR * 1.2) { camera.far = FAR * 1.3; camera.updateProjectionMatrix() }
    const now = {app, under, time}; air.after(dt, now); water.after(dt, now);
  }
  function setWeather(n, now) { if (!air.pick(n) || !now) return; air.jump(n); water.settle() }
  function setVisible(v) {
    if (v === on && before.set) return; group.visible = v; sun.visible = v;
    if (v) { if (!before.set) Object.assign(before, {background: scene.background, fog: scene.fog, environment: scene.environment, intensity: scene.environmentIntensity, set: true}); scene.background = null; scene.fog = air.fog; scene.environment = air.env?.texture ?? null; scene.environmentIntensity = .55; on = true; renderer.shadowMap.needsUpdate = true; return }
    on = false; if (before.set) { scene.background = before.background; scene.fog = before.fog; scene.environment = before.environment; scene.environmentIntensity = before.intensity; before.set = false } ship.position.set(0, 0, 0); ship.quaternion.identity(); ship.updateMatrixWorld(true); renderer.shadowMap.needsUpdate = true;
  }

  // Start in whatever the passing systems give, with the sea already running.
  air.jump(); water.settle(); setVisible(true);
  return {update, group, weather, setWeather, setVisible, holdShadows: air.holdShadows, frost: air.frost, airy: air.airy, set roofed(v) { kit.roofed = v }, heightAt: water.heightAt, windLocal, gravityLocal, sun, hemi, WEATHERS, ride: water.ride,
    setHour(h) { air.hour = h }, get day() { return air.day }, get hour() { return air.hour }, get auto() { return air.auto }, set auto(v) { air.auto = v }};
}
