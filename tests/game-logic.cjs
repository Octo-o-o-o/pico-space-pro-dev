// Deterministic geometry and gameplay checks independent of WebGL or an XR runtime.
const assert = require('node:assert/strict');
const T = require('../assets/game/logic.js');

const state = T.round();
const p = [0,0,-2];
const target = {id:0,point:p,radius:.2};
const far = {id:1,point:[0,0,-4],radius:.4};
const ray = {origin:[0,0,0],direction:[0,0,-1]};
assert.equal(T.nearest(ray,[far,target]).id,0);
assert.equal(T.nearest({...ray,direction:[0,0,1]},[far,target]),null);
assert.equal(T.nearest(null,[target]),null);
assert.equal(T.targetRay({}, {}, {}),null);
assert.equal(T.targetRay({getPose:()=>null},{targetRaySpace:{}},{}),null);
const input = {targetRaySpace:{}};
const identity = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
function poseRay(matrix) {
  return T.targetRay({getPose:()=>({transform:{matrix}})},input,{});
}
assert.equal(T.nearest(poseRay(new Float32Array(identity)),[target]).id,0);
for (const matrix of [[],identity.slice(0,12),identity.map((v,i)=>i===8 ? NaN : v),
                      identity.map((v,i)=>i===13 ? Infinity : v),new Float32Array(16)]) {
  assert.equal(poseRay(matrix),null,'An unusable tracking sample must not produce a ray');
}
assert.equal(T.nearest({...ray,direction:[NaN,0,0]},[target]),null);
assert.equal(T.nearest({...ray,origin:[1,1,0]},[target]),null);
for (const [w,h] of [[320,568],[384,854],[430,932],[480,660],[520,520],[640,741],[900,414],
                     [768,1024],[1080,1080],[1366,768],[1920,1080],[3840,1440]]) {
  const c = T.desktop(w,h);
  for (let i=0;i<96;i++) {
    state.tick(i*50,true);
    const targets = state.targets(false,c.narrow);
    for (const t of targets) {
      const [x,y] = c.screen(t.point);
      assert.ok(x>17 && x<w-17 && y>42 && y<h-50,`Target ${t.id} clipped at ${w}×${h}`);
      const pick = c.ray(x/w,y/h);
      assert.equal(T.nearest(pick,targets)?.id,t.id,'Projection and hit testing must agree');
    }
  }
}
assert.ok(!state.collect('exit'));
assert.ok(state.collect(0));
assert.ok(!state.collect(0));
assert.equal(state.count,1);
const before = state.time;
state.pause(true);
state.tick(100000,true);
assert.ok(!state.collect(1));
state.pause(false);
state.tick(200000,false);
state.tick(300000,true);
assert.equal(state.time,before);
state.tick(400000,true);
assert.ok(state.time<=before+.051);
for (let i=1;i<T.stars.length;i++) assert.ok(state.collect(i));
assert.equal(state.complete,true);
assert.equal(state.targets().length,0);
assert.deepEqual(state.targets(true).map(t=>t.id),['replay','exit']);
state.reset();
assert.equal(state.count,0);
assert.equal(state.complete,false);
const reduced = T.round(false);
const frozen = reduced.targets();
reduced.tick(0,true);
reduced.tick(25,true);
assert.deepEqual(reduced.targets(),frozen);
console.log('Game logic, ray intersections, projection, tracking gaps and reduced motion passed');
