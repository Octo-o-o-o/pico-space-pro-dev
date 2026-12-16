'use strict';
// Metres, right-handed. Both the desktop camera and XR input point along -Z.
const Tide = (() => {
  const add = (a, b) => [a[0]+b[0], a[1]+b[1], a[2]+b[2]];
  const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]];
  const mul = (a, k) => [a[0]*k, a[1]*k, a[2]*k];
  const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  const unit = a => mul(a, 1 / (Math.hypot(...a) || 1));
  const cross = (a, b) => [
    a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]
  ];

  // Front-facing arc, fixed in local space. Check reach and comfort on the headset.
  const stars = [
    [-1.72,  0.14, -3.62], [-0.99,  0.56, -3.35], [ 0.96, 0.47, -3.58],
    [ 1.61, -0.22, -3.20], [ 0.49, -0.49, -2.22], [-0.92,-0.39, -2.28]
  ];
  // A tall screen benefits from using the sky and water instead of zooming out.
  const portrait = [
    [-0.96, 0.28,-2.94], [-0.61,1.04,-2.42], [0.65,1.19,-2.84],
    [ 0.97,-0.08,-2.92], [0.47,-0.54,-1.47], [-0.49,-0.48,-1.51]
  ];
  const replay = [0, -0.20, -1.84];
  const leave = [0.85, 0.87, -2.50];

  function desktop(width, height) {
    const aspect = width / height;
    // Widen the vertical FOV only as needed to fit the island on small screens.
    const narrow = aspect < 0.71;
    const y = narrow ? Math.max(0.96, 0.454/aspect) : Math.max(height < 520 ? 0.56 : 0.49, 0.62/aspect);
    const x = y * aspect;
    const tilt = 0.073;
    const c = Math.cos(tilt), s = Math.sin(tilt);
    const near = 0.05, far = 70;
    const view = new Float32Array([1,0,0,0, 0,c,s,0, 0,-s,c,0, 0,0,0,1]);
    const projection = new Float32Array([
      1/x,0,0,0, 0,1/y,0,0, 0,0,(far+near)/(near-far),-1, 0,0,2*far*near/(near-far),0
    ]);
    return {
      projection, view, narrow,
      ray(u, v) {
        const a = (2*u-1)*x, b = (1-2*v)*y;
        return {origin: [0,0,0], direction: unit([a, c*b-s, -s*b-c])};
      },
      screen([a,b,d]) {
        const depth = -(s*b+c*d);
        return [width * (1+a/(depth*x))/2, height * (1-(c*b-s*d)/(depth*y))/2];
      }
    };
  }

  function targetRay(frame, source, space) {
    if (!source?.targetRaySpace) return null;
    const m = frame.getPose(source.targetRaySpace, space)?.transform?.matrix;
    if (m?.length !== 16 || !m.every(Number.isFinite) || !(m[8] || m[9] || m[10])) return null;
    return {origin: [m[12],m[13],m[14]], direction: unit([-m[8],-m[9],-m[10]])};
  }

  // Ray/sphere intersection. Reject targets behind the player and prefer the front-most one.
  function nearest(ray, targets) {
    if (!ray) return null;
    let best = null;
    for (const target of targets) {
      const delta = sub(target.point, ray.origin);
      const t = dot(delta, ray.direction);
      const h = target.radius**2 - (dot(delta, delta) - t*t);
      if (!Number.isFinite(h) || h < 0 || t <= 0) continue;
      const distance = Math.max(0, t - Math.sqrt(h));
      if (!best || distance < best.distance) best = {...target, distance};
    }
    return best;
  }

  function round(motion=true) {
    const found = new Set();
    let time = 0, last = null, paused = false;
    const state = {
      get count() { return found.size; },
      get complete() { return found.size === stars.length; },
      get time() { return time; },
      get paused() { return paused; },
      targets(xr = false, narrow = false) {
        const list = [];
        if (!paused) {
          const points = !xr && narrow ? portrait : stars;
          points.forEach(([x,y,z], id) => {
            if (!found.has(id)) {
              const point = [x, motion ? y+Math.sin(time*1.7+id)*0.033 : y, z];
              list.push({id, point, radius: narrow ? Math.max(0.16,-z*0.068) : 0.165});
            }
          });
          if (xr && state.complete) list.push({id: 'replay', point: replay, radius: 0.20});
        }
        if (xr) list.push({id: 'exit', point: leave, radius: 0.145});
        return list;
      },
      collect(id) {
        if (paused || !Number.isInteger(id) || id < 0 || id >= stars.length || found.has(id)) return false;
        found.add(id);
        return true;
      },
      pause(value) { paused = value; last = null; },
      reset() { found.clear(); state.pause(false); },
      tick(ms, visible) {
        if (paused || !visible) { last = null; return; }
        if (last !== null) time += Math.max(0, Math.min(0.05, (ms-last)/1000));
        last = ms;
      }
    };
    return state;
  }
  return {add, sub, mul, dot, unit, cross, stars, replay, leave, desktop, targetRay, nearest, round};
})();
if (typeof module !== 'undefined') module.exports = Tide;
