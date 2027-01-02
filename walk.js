// Walk through flat 101 in real-time 3D and try colours on its walls. The flat, its light and the walkable floor come from
// walk_export.py. The 360 photos of index.html stay as they are; this page stands beside them.
import * as THREE from "three";
import { GLTFLoader } from "./lib/loaders/GLTFLoader.js";

const FT = .3048, W = 43.875, EYE = 5, TOP = 16;
const $ = id => document.getElementById(id);
const canvas = $("view"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const TOUCH = matchMedia("(pointer: coarse)").matches;
// plan feet of flat 102, as in rooms.json -> three.js metres; flat 101 is the mirror image
const at = (x, y, z) => new THREE.Vector3((W - x) * FT, z * FT, -y * FT);

const ROOMS = {        // boxes x0, y0, x1, y1
  hall: [[0, 23.97, 18.83, 34.34]], kitchen: [[0, 15.59, 10.56, 23.97]],
  passage: [[10.56, 10.56, 13.89, 14.94], [10.56, 14.94, 14.46, 23.97]],
  bedroom_1: [[0, 4.03, 10.56, 15.59]], balcony: [[-1, -1, 10.56, 4.03]], bedroom_2: [[10.56, -1, 21.94, 10.56]],
  attached_toilet: [[13.89, 10.56, 21.94, 14.94]], common_toilet: [[14.46, 14.94, 18.83, 23.97]],
};
const PAINTED = ["hall", "kitchen", "passage", "bedroom_1", "bedroom_2"];      // the toilets are tiled
const SHADES = [["Original", null], ["White", "#f1efe9"], ["Ivory", "#eee0c0"], ["Light grey", "#c9cbcb"], ["Sky blue", "#a9c7dc"],
  ["Sage green", "#a9b89a"], ["Peach", "#eebd9d"], ["Lavender", "#c3b6d6"], ["Terracotta", "#bd6e4f"], ["Teal", "#4f8583"]];

// ------------------------------------------------------------- picture
// the same film look as the photos: AgX with a little more contrast
THREE.ShaderChunk.tonemapping_pars_fragment = THREE.ShaderChunk.tonemapping_pars_fragment.replace(
  /vec3 CustomToneMapping\( vec3 color \) \{ return color; \}/,
  `vec3 CustomToneMapping(vec3 color) {
    vec3 c = pow(clamp(AgXToneMapping(color), 0., 1.), vec3(1. / 2.2));
    c = mix(c, c * c * (3. - 2. * c), .2);
    return pow(max(mix(vec3(dot(c, vec3(.2126, .7152, .0722))), c, 1.1), 0.), vec3(2.2));
  }`);
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, TOUCH ? 1.5 : 2));
renderer.toneMapping = THREE.CustomToneMapping;
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(70, 1, .05, 200);
cam.rotation.order = "YXZ";
let dirty = true;

// light is stored as log2(1 + 64 x) / log2(1 + 64 * TOP), see walk_export.py
const DECODE = `vec3 lightOf(vec3 c) { return (exp2(c * ${Math.log2(1 + 64 * TOP).toFixed(6)}) - 1.) / 64.; }\n`;
const expo = { value: 1 };                                // how wide the eye is open
function lit(m, map) {                                    // a material that takes all its light from a baked picture
  m.lightMap = map;
  map.channel = 1;
  m.onBeforeCompile = sh => {
    sh.uniforms.expo = expo;
    sh.fragmentShader = "uniform float expo;\n" + DECODE + sh.fragmentShader.replace("#include <lights_fragment_maps>", `
      vec3 here = lightOf(texture2D(lightMap, vLightMapUv).rgb);
      irradiance += here * PI;
      #if defined(USE_ENVMAP) && defined(RE_IndirectSpecular)      // dark corners do not shine
        radiance += getIBLRadiance(geometryViewDir, geometryNormal, material.roughness) * clamp(dot(here, vec3(.5)) * expo, 0., 1.);
      #endif`);
  };
}
const sky = new THREE.Mesh(new THREE.SphereGeometry(100, 48, 24), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, uniforms: { map: { value: null } },
  vertexShader: "varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
  fragmentShader: `uniform sampler2D map; varying vec3 d;\n${DECODE}
    void main(){ vec3 n = normalize(d);
      gl_FragColor = vec4(lightOf(texture2D(map, vec2(atan(n.z, n.x) / 6.28318531 + .5, asin(clamp(n.y, -1., 1.)) / 3.14159265 + .5)).rgb), 1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }` }));
sky.renderOrder = -1;
sky.visible = false;
scene.add(sky);

// ------------------------------------------------------------- files
const pictures = new THREE.TextureLoader();
const kept = {};
const once = (key, make) => kept[key] ??= make().catch(e => { delete kept[key]; throw e; });
const plain = (url, flip) => once(url, () => pictures.loadAsync(url).then(t => {
  t.flipY = flip;
  t.generateMipmaps = false;                              // smaller copies would mix neighbours in the light picture
  t.minFilter = THREE.LinearFilter;
  return t;
}));
const pmrem = new THREE.PMREMGenerator(renderer);
// floor tiles and granite reflect the room as it is in its 360 photo
const mirror = (name, night) => once(`env ${name} ${night}`, async () => {
  const t = await pictures.loadAsync(`pano/${name}${night ? "_night" : ""}.jpg`);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.colorSpace = THREE.SRGBColorSpace;
  const env = pmrem.fromEquirectangular(t).texture;
  t.dispose();
  return env;
});

let info = null, grid = null, night = false, room = "";
const mats = { a: [], b: [] }, walls = {}, lamps = [];
let nightOnly = null;
async function daylight(on) {                             // day or night: light pictures, window view and reflections
  const n = on ? "_night" : "", [a, b, v] = await Promise.all([plain(`walk/light_a${n}.jpg`, false), plain(`walk/light_b${n}.jpg`, false), plain(`walk/view${n}.jpg`, true)]);
  night = on;
  for (const [k, map] of [["a", a], ["b", b]]) for (const m of mats[k]) { map.channel = 1; m.lightMap = map; }
  sky.material.uniforms.map.value = v;
  sky.visible = true;
  if (nightOnly) nightOnly.visible = on;
  $("dark").setAttribute("aria-pressed", on);
  reflect();
  dirty = true;
}
function reflect() {
  const r = room, n = night;
  mirror(r, n).then(t => { if (r === room && n === night) { scene.environment = t; dirty = true; } }).catch(() => {});
}

// ------------------------------------------------------------- walking
const me = { x: 11.8, y: 27.6, yaw: 0, pitch: 0 };
const roomAt = (x, y) => Object.keys(ROOMS).find(r => ROOMS[r].some(([a, b, c, d]) => x >= a && x < c && y >= b && y < d));
const cell = (x, y) => [Math.round((x - grid.x0) / grid.step), Math.round((y - grid.y0) / grid.step)];
const open = (i, j) => i >= 0 && j >= 0 && i < grid.nx && j < grid.ny && grid.free[j * grid.nx + i] === 1;
const fits = (x, y) => open(...cell(x, y));
function nearest(x, y, far = 25) {                        // the closest cell where a person fits
  const [i, j] = cell(x, y);
  let best = null, d = far * far + 1;
  for (let q = -far; q <= far; q++) for (let p = -far; p <= far; p++) if (p * p + q * q < d && open(i + p, j + q)) { d = p * p + q * q; best = [i + p, j + q]; }
  return best;
}
const clear = (a, b) => {                                 // can one go straight from a to b?
  const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) * 2);
  for (let k = 0; k <= n; k++) if (!open(Math.round(a[0] + (b[0] - a[0]) * k / n), Math.round(a[1] + (b[1] - a[1]) * k / n))) return false;
  return true;
};
function route(x, y) {                                    // the way round the furniture, as plan points
  const from = nearest(me.x, me.y), to = nearest(x, y);
  if (!from || !to) return null;
  const { nx } = grid, goal = from[1] * nx + from[0], back = new Int32Array(grid.free.length).fill(-1), todo = [to[1] * nx + to[0]];
  back[todo[0]] = todo[0];
  for (let h = 0; h < todo.length && back[goal] < 0; h++) {
    const c = todo[h], i = c % nx, j = (c - i) / nx;
    for (const [p, q] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const n = c + q * nx + p;
      if (open(i + p, j + q) && back[n] < 0) { back[n] = c; todo.push(n); }
    }
  }
  if (back[goal] < 0) return null;
  const all = [];
  for (let c = goal; ; c = back[c]) { all.push([c % nx, Math.floor(c / nx)]); if (back[c] === c) break; }
  const way = [];
  for (let k = 0; k < all.length - 1;) {                  // straight pieces as long as possible
    let n = all.length - 1;
    while (n > k + 1 && !clear(all[k], all[n])) n -= Math.max(1, (n - k) >> 3);
    way.push(all[k = Math.max(n, k + 1)]);
  }
  return way.map(([i, j]) => [grid.x0 + i * grid.step, grid.y0 + j * grid.step]);
}
let trip = null;                                          // { way, look, time } while walking by itself
const keys = new Set(), stick = { x: 0, y: 0 };
const near = a => Math.atan2(Math.sin(a), Math.cos(a));
const heading = (dx, dy) => Math.atan2(-dx, dy);          // plan direction -> yaw; plan x runs the other way in flat 101
function step(s) {
  let f = (keys.has("f") ? 1 : 0) - (keys.has("b") ? 1 : 0) - stick.y, r = (keys.has("r") ? 1 : 0) - (keys.has("l") ? 1 : 0) + stick.x;
  const turn = (keys.has("R") ? 1 : 0) - (keys.has("L") ? 1 : 0);
  if (turn) { me.yaw += turn * 1.8 * s; dirty = true; }
  const n = Math.hypot(f, r);
  if (n > .05) {
    trip = null;
    const v = 5 * (keys.has("fast") ? 1.7 : 1) * s / Math.max(1, n), sin = Math.sin(me.yaw), cos = Math.cos(me.yaw);
    const dx = -(sin * f + cos * r) * v, dy = (cos * f - sin * r) * v;
    if (fits(me.x + dx, me.y + dy)) { me.x += dx; me.y += dy; }
    else if (fits(me.x + dx, me.y)) me.x += dx;            // slide along the wall
    else if (fits(me.x, me.y + dy)) me.y += dy;
    dirty = true;
  } else if (trip) {
    let left = trip.speed * s;
    while (left > 0 && trip.way.length) {
      const [x, y] = trip.way[0], d = Math.hypot(x - me.x, y - me.y);
      if (trip.turn && d > .3) me.yaw += near(heading(x - me.x, y - me.y) - me.yaw) * (1 - Math.exp(-5 * s));
      if (d <= left) { me.x = x; me.y = y; trip.way.shift(); left -= d; } else { me.x += (x - me.x) / d * left; me.y += (y - me.y) / d * left; left = 0; }
    }
    if (trip.turn) me.pitch *= Math.exp(-3 * s);
    if (!trip.way.length) {
      const to = trip.look, k = 1 - Math.exp(-5 * s);
      if (!to) trip = null;
      else {
        me.yaw += near(to.yaw - me.yaw) * k;
        me.pitch += (to.pitch - me.pitch) * k;
        if (Math.abs(near(to.yaw - me.yaw)) < .01) trip = null;
      }
    }
    dirty = true;
  }
}
function lookOf(name) {                                   // the first view of a room, as in the photos
  const { eye, look } = info[name], dx = look[0] - eye[0], dy = look[1] - eye[1];
  return { yaw: heading(dx, dy), pitch: Math.atan2(look[2] - eye[2], Math.hypot(dx, dy)) };
}
function visit(name, jump = calm) {
  const [x, y] = info[name].eye, way = jump ? null : route(x, y);
  if (way) {
    const all = [[me.x, me.y], ...way], far = all.slice(1).reduce((s, p, k) => s + Math.hypot(p[0] - all[k][0], p[1] - all[k][1]), 0);
    trip = { way, look: lookOf(name), turn: true, speed: Math.max(6, far / 4) };      // never longer than about four seconds
    return;
  }
  const c = nearest(x, y);
  trip = null;
  [me.x, me.y] = c ? [grid.x0 + c[0] * grid.step, grid.y0 + c[1] * grid.step] : [x, y];
  Object.assign(me, lookOf(name));
  dirty = true;
}

// ------------------------------------------------------------- wall colours
let chosen = {}, everywhere = false;
try { chosen = JSON.parse(localStorage.getItem("walls")) ?? {}; } catch { /* storage is off */ }
const valid = c => typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c);
for (const r in chosen) if (!PAINTED.includes(r) || !valid(chosen[r])) delete chosen[r];
function paint(colour) {                                  // null = the colour the flat has
  if (!everywhere && !PAINTED.includes(room)) return;
  for (const r of everywhere ? PAINTED : [room]) if (colour) chosen[r] = colour; else delete chosen[r];
  try { localStorage.setItem("walls", JSON.stringify(chosen)); } catch { /* storage is off */ }
  for (const r in walls) walls[r].to.copy(chosen[r] ? new THREE.Color(chosen[r]) : walls[r].first);
  panel();
}
function dry(s) {                                         // colours change softly
  const k = calm ? 1 : 1 - Math.exp(-9 * s);
  for (const w of Object.values(walls)) {
    const c = w.m.color, d = Math.abs(c.r - w.to.r) + Math.abs(c.g - w.to.g) + Math.abs(c.b - w.to.b);
    if (!d) continue;
    if (d < .004) c.copy(w.to); else c.lerp(w.to, k);
    dirty = true;
  }
}
const name = r => info?.[r]?.name ?? "";
function panel() {
  const can = PAINTED.includes(room), now = chosen[room] ?? null;
  $("what").textContent = can ? `Walls: ${everywhere ? "all rooms" : name(room)}` : room === "balcony" ? "Balcony: outside paint" : `${name(room)}: tiled walls`;
  $("paint").classList.toggle("tiles", !can && !everywhere);
  $("shades").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", can && (b.dataset.c || null) === now));
  $("paintbtn").firstElementChild.style.background = now ?? first;
  if (now) $("pick").value = now;
  $("where").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", !!b.dataset.all === everywhere));
}
let first = "#e7dfcb";                                    // replaced by the real one when the flat is loaded
function showPaint(on) {
  $("paint").hidden = !on;
  $("paintbtn").setAttribute("aria-expanded", on);
  document.body.classList.toggle("painting", on);
}
$("paintbtn").onclick = () => showPaint($("paint").hidden);
$("shut").onclick = () => { showPaint(false); $("paintbtn").focus(); };
$("where").onclick = e => { const b = e.target.closest("button"); if (b) { everywhere = !!b.dataset.all; panel(); } };
$("shades").onclick = e => { const b = e.target.closest("button"); if (b) paint(b.dataset.c || null); };
$("pick").oninput = () => paint($("pick").value);

// ------------------------------------------------------------- hands
const fingers = new Map();
let moved = 0;
canvas.addEventListener("pointerdown", e => { fingers.set(e.pointerId, [e.clientX, e.clientY]); moved = 0; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener("pointermove", e => {
  const old = fingers.get(e.pointerId);
  if (!old) return;
  const dx = e.clientX - old[0], dy = e.clientY - old[1], k = cam.fov * Math.PI / 180 / innerHeight;
  moved += Math.hypot(dx, dy);
  fingers.set(e.pointerId, [e.clientX, e.clientY]);
  if (moved < 5) return;
  if (trip) { trip.turn = false; trip.look = null; }
  me.yaw -= dx * k;
  me.pitch = Math.max(-1.3, Math.min(1.3, me.pitch + dy * k));
  dirty = true;
});
const ray = new THREE.Raycaster();
for (const n of ["pointerup", "pointercancel"]) canvas.addEventListener(n, e => {
  if (!fingers.delete(e.pointerId) || n !== "pointerup" || moved >= 5 || !flat) return;
  ray.setFromCamera(new THREE.Vector2(e.clientX / innerWidth * 2 - 1, 1 - e.clientY / innerHeight * 2), cam);      // a tap on the floor: go there
  const hit = ray.intersectObject(flat, true).find(h => h.object.visible && !h.object.material.transparent);
  if (!hit || hit.point.y > .5 * FT) return;
  const way = route(W - hit.point.x / FT, -hit.point.z / FT);
  if (way) trip = { way, look: null, turn: false, speed: 6 };
});
const KEYS = { KeyW: "f", ArrowUp: "f", KeyS: "b", ArrowDown: "b", KeyA: "l", KeyD: "r", ArrowLeft: "L", ArrowRight: "R", ShiftLeft: "fast", ShiftRight: "fast" };
addEventListener("keydown", e => {
  const k = KEYS[e.code];
  if (!k || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input")) return;
  if (k !== "fast") e.preventDefault();
  keys.add(k);
});
addEventListener("keyup", e => keys.delete(KEYS[e.code]));
addEventListener("blur", () => keys.clear());
const pad = e => {
  const r = $("stick").getBoundingClientRect();
  let x = (e.clientX - r.left - r.width / 2) / 40, y = (e.clientY - r.top - r.height / 2) / 40;
  const n = Math.max(1, Math.hypot(x, y));
  put(x / n, y / n);
};
const put = (x, y) => { stick.x = x; stick.y = y; $("stick").firstElementChild.style.transform = `translate(${x * 33}px, ${y * 33}px)`; };
$("stick").addEventListener("pointerdown", e => { $("stick").setPointerCapture(e.pointerId); pad(e); });
$("stick").addEventListener("pointermove", e => { if ($("stick").hasPointerCapture(e.pointerId)) pad(e); });
for (const n of ["pointerup", "pointercancel"]) $("stick").addEventListener(n, () => put(0, 0));
$("rooms").onclick = e => { const b = e.target.closest("button"); if (b && flat) visit(b.dataset.r); };
$("dark").onclick = () => {
  $("status").textContent = "Loading…";
  daylight(!night).then(() => $("status").textContent = "", () => $("status").textContent = "The light could not be loaded. Press the moon again to retry.");
};
$("help").textContent = TOUCH ? "Left circle: walk. Drag: look around. Tap the floor: go there." : "W A S D or arrows: walk. Drag: look around. Click the floor: go there.";

// ------------------------------------------------------------- every picture
function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  cam.aspect = innerWidth / innerHeight;
  cam.fov = innerWidth < innerHeight ? 80 : 66;
  cam.updateProjectionMatrix();
  dirty = true;
}
addEventListener("resize", resize);
resize();
function entered(r) {
  room = r;
  $("room").textContent = name(r);
  $("photos").href = `index.html#tour-${r}`;
  $("rooms").querySelectorAll("button").forEach(b => b.setAttribute("aria-current", b.dataset.r === r));
  $("rooms").querySelector("[aria-current=true]")?.scrollIntoView({ block: "nearest", inline: "center" });
  history.replaceState(null, "", "#" + r);
  panel();
  reflect();
}
let flat = null, last = 0;
const wanted = () => 2 ** (night ? info[room].exposure : info[room].exposure_day ?? info[room].exposure);
renderer.setAnimationLoop(now => {
  const s = Math.min(.05, (now - last) / 1000);
  last = now;
  if (!flat) return;
  step(s);
  dry(s);
  const r = roomAt(me.x, me.y);
  if (r && r !== room) entered(r);
  const w = wanted();                                     // the eye gets used to a darker or brighter room
  if (Math.abs(w / expo.value - 1) > .004) { expo.value *= (w / expo.value) ** (calm ? 1 : 1 - Math.exp(-3.5 * s)); dirty = true; }
  if (!dirty) return;
  dirty = false;
  cam.position.copy(at(me.x, me.y, EYE));
  cam.rotation.set(me.pitch, -me.yaw, 0);
  sky.position.copy(cam.position);
  renderer.toneMappingExposure = expo.value;
  scene.environmentIntensity = .8 / expo.value;            // the photos already have their exposure in them
  for (const m of lamps) m.emissiveIntensity = 3 / expo.value;
  renderer.render(scene, cam);
});

const json = u => fetch(u, { cache: "no-cache" }).then(r => { if (!r.ok) throw r.status; return r.json(); });
Promise.all([json("rooms.json"), json("walk/walk.json"), new GLTFLoader().loadAsync("walk/flat_101.glb", e => { if (e.total) $("status").textContent = `Loading the flat… ${Math.round(e.loaded / e.total * 100)}%`; })]).then(async ([j, g, model]) => {
  info = j["101"];
  grid = g;
  grid.free = new Uint8Array(g.nx * g.ny);
  g.rows.forEach((row, y) => { for (let x = 0; x < g.nx; x++) grid.free[y * g.nx + x] = row.charCodeAt(x / 6 | 0) - 48 >> 5 - x % 6 & 1; });
  $("rooms").innerHTML = Object.entries(info).map(([r, v]) => `<button type="button" data-r="${r}">${v.name}</button>`).join("");
  const blank = new THREE.Texture(), made = {};
  model.scene.traverse(o => {
    if (!o.isMesh) return;
    let top = o;
    while (top.parent !== model.scene) top = top.parent;
    const k = top.name, key = k + o.material.name;
    if (!made[key]) {
      const m = made[key] = o.material.clone();
      if (k !== "Night") { lit(m, blank); mats[k].push(m); }
      if (m.emissive.getHex()) lamps.push(m);
      if (m.transparent) m.depthWrite = false;
      if (m.map) m.map.anisotropy = 8;
      const wall = /^s_Paint_(\w+)$/.exec(m.name);
      if (wall) {
        const c = chosen[wall[1]], was = m.color.clone();
        first = "#" + was.getHexString();
        walls[wall[1]] = { m, first: was, to: c ? new THREE.Color(c) : was.clone() };
        m.color.copy(walls[wall[1]].to);
      }
    }
    o.material = made[key];
    if (k === "Night") nightOnly = top;
  });
  $("shades").innerHTML = SHADES.map(([n, c]) => `<button type="button" data-c="${c ?? ""}"><i style="background:${c ?? first}"></i>${n}</button>`).join("");
  const start = Object.hasOwn(info, location.hash.slice(1)) ? location.hash.slice(1) : "hall";
  visit(start, true);
  room = start;
  await daylight(/[?&]night\b/.test(location.search));
  entered(start);
  expo.value = wanted();
  scene.add(model.scene);
  flat = model.scene;
  dirty = true;
  $("status").textContent = "";
}).catch(e => { console.error(e); $("status").textContent = "The flat could not be loaded. Reload the page to try again."; });
addEventListener("hashchange", () => { const r = location.hash.slice(1); if (flat && r !== room && Object.hasOwn(info, r)) visit(r); });
