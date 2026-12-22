// Runs the engine: one crank angle moves every part from the pistons to the screw.
import * as T from 'three';
export function createDrive({meshes, nav}) {
  const d = nav.drive; if (!d) return null;
  const own = n => meshes.filter(m => m.userData.n.replace(/ \([^)]*\)$/, '') === 'machinery / ' + n), sets = [], X = new T.Vector3(1, 0, 0), S = new T.Vector3(...d.shaft), Z = new T.Vector3(0, 0, 1);
  const q = new T.Quaternion(), v = new T.Vector3(), cy = d.crank[1], R = d.throw, L = d.rod;
  for (const m of meshes) if (/^machinery \/ (crankshaft|connecting|crosshead and|eccentric|valve (link|spindle)|propeller)/.test(m.userData.n)) { m.matrixAutoUpdate = false; m.userData.moves = true }
  // Swing a part about the pivot it was modelled round (from), and carry that pivot to (to).
  const put = (ms, quat, from, to) => { v.copy(from).applyQuaternion(quat); for (const m of ms) { m.matrix.makeRotationFromQuaternion(quat).setPosition(to.x - v.x, to.y - v.y, to.z - v.z); m.matrixWorldNeedsUpdate = true } };
  const crank = own('crankshaft'), shaft = own('propeller shaft'), screw = own('propeller'), c0 = new T.Vector3(...d.crank), s0 = new T.Vector3(...d.screw), a = new T.Vector3(), b = new T.Vector3(), none = new T.Quaternion();
  const ex0 = Math.atan2(d.eccz, d.ecch), LE = Math.hypot(d.eccz, d.ecch), lead = d.lead * Math.PI / 180;
  const cyl = d.cyl.map((c, i) => ({x: c.x, ph: c.phase * Math.PI / 180, rod: own(`connecting rod ${i + 1}`), head: own(`crosshead and piston ${i + 1}`), link: own(`valve link ${i + 1}`), spin: own(`valve spindle ${i + 1}`), ecc: [own(`eccentric rod ${i + 1} ahead`), own(`eccentric rod ${i + 1} astern`)]}));
  const D = {
    angle: 0, rpm: d.rpm,
    update(dt) {
      const t = D.angle = (D.angle + dt * D.rpm / 60 * Math.PI * 2) % (Math.PI * 2);          // clockwise seen from astern: a right-handed screw going ahead
      put(crank, q.setFromAxisAngle(X, t), c0, c0); put(shaft, q.setFromAxisAngle(S, t), s0, s0); put(screw, q.setFromAxisAngle(X, t), s0, s0);
      for (const c of cyl) {
        const h = t + c.ph, up = Math.sqrt(L * L - (R * Math.sin(h)) ** 2), rise = R * Math.cos(h) + up - R - L;
        a.set(c.x, cy + R, 0); b.set(c.x, cy + R * Math.cos(h), R * Math.sin(h)); put(c.rod, q.setFromAxisAngle(X, Math.asin(-R * Math.sin(h) / L)), a, b);
        put(c.head, none, a.set(0, 0, 0), b.set(0, rise, 0)); const y = [];
        c.ecc.forEach((ms, k) => { const g = h + (k ? -lead : lead), ey = d.ecc * Math.cos(g), ez = d.ecc * Math.sin(g), dz = d.eccz - ez, dy = Math.sqrt(LE * LE - dz * dz); y.push(ey + dy - d.ecch); put(ms, q.setFromAxisAngle(X, Math.atan2(dz, dy) - ex0), a.set(c.x, cy, 0), b.set(c.x, cy + ey, ez)) });
        const mid = (y[0] + y[1]) / 2; a.set(c.x, cy + d.ecch, d.eccz); put(c.link, q.setFromAxisAngle(Z, Math.atan2(y[1] - y[0], d.span)), a, b.set(c.x, a.y + mid, a.z)); put(c.spin, none, a.set(0, 0, 0), b.set(0, mid, 0));
      }
    }
  };
  D.update(0); return D;
}
