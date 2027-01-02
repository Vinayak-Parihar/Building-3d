import * as THREE from "three";
import { GLTFLoader } from "./lib/loaders/GLTFLoader.js";
import { OrbitControls } from "./lib/controls/OrbitControls.js";

const FT = 0.3048, W = 43.875, FLOORS = 7;
const file = p => window.FILES?.[p] ?? p;       // the one-file version carries its files inside
const $ = id => document.getElementById(id);
const canvas = $("view");
// plan feet (x east, y north, z up) -> three.js metres
const at = (x, y, z) => new THREE.Vector3(x * FT, z * FT, -y * FT);

const FLATS = {          // boxes: x0, y0, x1, y1 in plan feet, slightly outside the walls
  1: { area: 950, boxes: [[W / 2, -.6, W + .6, 34.3]] },
  2: { area: 950, boxes: [[-.6, -.6, W / 2, 34.3]] },
  3: { area: 865, boxes: [[-.6, 34.3, 18.9, 44.9], [1.4, 44.9, 42.9, 54.9]] },
};
let floor = 1, flat = 1, room = null, rooms = {}, dirty = true;
let tours = {}, home = "";                 // rooms of every flat, and the flat being shown inside

// phones and tablets: fewer leaves and a smaller shadow picture. Sharpness and blur are the same moving or resting, so nothing jumps
const LITE = matchMedia("(pointer: coarse)").matches || Math.min(screen.width, screen.height) < 600 || /[?&]lite\b/.test(location.search);
const FINE = Math.min(devicePixelRatio, 2);
let fine = LITE ? Math.min(FINE, 1.75) : FINE;            // sharpness of the outside view; a slow phone lowers it a step and remembers that
if (LITE) try { fine = Math.min(fine, +localStorage.getItem("fine") || fine); } catch { /* storage is off */ }
const renderer = new THREE.WebGLRenderer({ canvas, alpha: true });      // edges are smoothed in the focus picture below
renderer.setPixelRatio(FINE);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = LITE ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

// ---------------------------------------------------------------- building
const outside = new THREE.Scene();
const cam = new THREE.PerspectiveCamera(38, 1, 1, 400);
const orbit = new OrbitControls(cam, canvas);
orbit.target.copy(at(W / 2, 24, 40));
orbit.enablePan = false;
orbit.enableDamping = !matchMedia("(prefers-reduced-motion: reduce)").matches;
orbit.maxPolarAngle = 1.5;              // stays above the neighbouring roofs and trees
orbit.minDistance = 16;
orbit.maxDistance = 110;
orbit.addEventListener("change", () => dirty = true);

const hemi = new THREE.HemisphereLight(0xdcecff, 0xb09a80, 2.1);
outside.add(hemi);
const sun = new THREE.DirectionalLight(0xfff0d8, 3.4);
sun.position.copy(at(-162, -264, 220));
sun.target.position.copy(orbit.target);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(Math.min(LITE ? 2048 : 4096, renderer.capabilities.maxTextureSize));
Object.assign(sun.shadow.camera, { left: -62, right: 62, top: 50, bottom: -50, near: 5, far: 230 });
sun.shadow.normalBias = .04;
outside.add(sun, sun.target);

// ground that melts into the sky colour at its edge
const ground = new THREE.Mesh(new THREE.CircleGeometry(170, 64), new THREE.ShaderMaterial({
  transparent: true, uniforms: { tint: { value: new THREE.Color(1, 1, 1) } },
  vertexShader: "varying vec2 p; void main(){ p = uv - .5; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
  fragmentShader: "uniform vec3 tint; varying vec2 p; void main(){ gl_FragColor = vec4(vec3(.60, .62, .47) * tint, 1. - smoothstep(.28, .5, length(p))); }",
}));
ground.rotation.x = -Math.PI / 2;
ground.position.copy(at(W / 2, 24, -1));
outside.add(ground);

// ---------------------------------------------------------- neighbourhood
// Simple blocks placed from street photos and a satellite view of the site; sizes and heights are estimates.
// Everything is instanced, so all houses cost one draw call and all trees two.
const hood = new THREE.Group();
outside.add(hood);
const litPanes = new THREE.MeshBasicMaterial();
// tar road in front and the paver block footpath on our side of it: x0, x1, y0, y1, height (plan feet)
const ROAD = [-420, 480, -54, -31.5, -.78];
const FOOTPATH = [[-420, -150, -.4], [-136, -13.4, -.4], [-13.4, 57.3, -.68], [57.3, 221, -.4], [234, 325, -.4], [339, 480, -.4]]   // low at our gate
  .map(([a, b, z]) => [a, b, -31.5, -26, z]);
// each house or tree is a group: its instances, and the solid boxes that can block the view
const groups = [];
// cars and two-wheelers from vehicles.glb, for representation: shape, middle in plan feet, turn (0 = facing the road), height, colour
const E = Math.PI / 2;
const VEHICLES = [
  ["Hatch", 5.6, 9.6, 0, 0, 0xb9bcbe], ["Hatch", 16.4, 9.2, 0, 0, 0x8a1512], ["Sedan", 38.3, 9.8, 0, 0, 0x1d3150],
  ["Suv", 8, 29, -E, 0, 0x4c5054], ["Suv", 35.8, 29, E, 0, 0xe8e8e4], ["Sedan", 35, 48.6, E, 0, 0x5d5a52],
  ["Bike", 26.4, 8.2, .12, 0, 0x101113], ["Scooter", 28.9, 8.4, .06, 0, 0x7c1a16], ["Bike", 31.3, 8, .1, 0, 0x16305c],
  ["Suv", 124, -61, E, -.85, 0x24272b], ["Scooter", 104, -57, E + .2, -.85, 0xdcdcd8], ["Bike", -20, -57, -E, -.85, 0x7a1512],
];
{
  let seed = 7;
  const rnd = (a = 0, b = 1) => { seed = seed * 16807 % 2147483647; return a + (b - a) * seed / 2147483647; };
  const boxes = [], trunks = [], leaves = [], lit = [];
  let panes = 0;
  // two corners in plan feet, z above parking level
  let tag = -1;                                         // group that new boxes belong to, -1 = never hidden
  const group = () => { tag = groups.length; groups.push({ parts: [], solid: [], hidden: false }); };
  let lift = 0;                                         // height change for things standing on the road
  let spin = null;                                      // [centre x, centre y, angle] for buildings at an angle
  const box = (c, x0, y0, z0, x1, y1, z1) => (c === GLASS && panes++ * 7 % 11 < 5 ? lit : boxes).push([c, x0, y0, z0 + lift, x1, y1, z1 + lift, spin, tag]);
  const turned = (x, y, a, draw) => { spin = [x, y, a]; draw(); spin = null; };
  const GLASS = 0x2b3338, WHITE = 0xe9e6df, G = -1;

  function windows(x0, y0, x1, y1, z, shade, sides = "nsew") {
    const put = (a, b, make) => {
      const n = Math.max(1, Math.round((b - a) / 15));
      for (let i = 0; i < n; i++) make(a + (b - a) * (i + .5) / n);
    };
    const one = (cx, cy, dx, dy) => {
      box(GLASS, cx - (dx ? .15 : 2), cy - (dy ? .15 : 2), z + 3, cx + (dx ? .15 : 2), cy + (dy ? .15 : 2), z + 7);
      box(shade, cx + (dx ? Math.min(0, dx) : -2.6), cy + (dy ? Math.min(0, dy) : -2.6), z + 7.2,
        cx + (dx ? Math.max(0, dx) : 2.6), cy + (dy ? Math.max(0, dy) : 2.6), z + 7.6);
    };
    if (sides.includes("s")) put(x0, x1, x => one(x, y0, 0, -1.3));
    if (sides.includes("n")) put(x0, x1, x => one(x, y1, 0, 1.3));
    if (sides.includes("w")) put(y0, y1, y => one(x0, y, -1.3, 0));
    if (sides.includes("e")) put(y0, y1, y => one(x1, y, 1.3, 0));
  }
  function tank(x, y, z) { box(0x1b1c1e, x, y, z + 1, x + 4, y + 4, z + 5.5); box(0x9a958c, x, y, z, x + 4, y + 4, z + 1); }
  function parapet(c, x0, y0, x1, y1, z, h = 2.5) {
    box(c, x0, y0, z, x1, y0 + .5, z + h); box(c, x0, y1 - .5, z, x1, y1, z + h);
    box(c, x0, y0, z, x0 + .5, y1, z + h); box(c, x1 - .5, y0, z, x1, y1, z + h);
  }
  // two-storey house whose balcony faces the road (south)
  function house(x0, x1, { wall, trim, y0 = 0, y1 = 42, stair = true, gate = 0x8a8478, sides = "nsew" }) {
    group();
    box(wall, x0, y0, G, x1, y1, 20);
    parapet(trim, x0, y0, x1, y1, 20);
    box(0x3b2c24, x0 + 2, y0 - .15, 0, x1 - 2, y0, 8);                 // shaded porch
    box(trim, x0, y0 - 9, 8.8, x1, y0, 10);                             // balcony
    box(trim, x0, y0 - 9, 10, x1, y0 - 8.5, 12.6);
    box(trim, x0, y0 - 9, 10, x0 + .5, y0, 12.6); box(trim, x1 - .5, y0 - 9, 10, x1, y0, 12.6);
    box(GLASS, x0 + 4, y0 - .2, 10, x0 + 8, y0, 17); box(GLASS, x0 + 10, y0 - .2, 13, x1 - 3, y0, 17);
    box(wall, x0, y0 - 6, 18.3, x1, y0, 19.2);
    for (const x of [x0 + .2, x1 - 1.4]) box(wall, x, y0 - 8.8, G, x + 1.2, y0 - 7.6, 8.8);
    for (const z of [0, 10]) windows(x0, y0, x1, y1, z, trim, sides.replace("s", ""));
    if (stair) for (let i = 0; i < 11; i++) box(0xb9ad9b, x1 - 5, y0 - 20 + i, i * .85, x1 - 1.8, y0 - 18.9 + i, i * .85 + .35);
    box(wall, x0, y0 - 22, G, x0 + 7, y0 - 21.4, 4.6); box(gate, x0 + 7, y0 - 21.9, -.5, x1 - 1, y0 - 21.5, 5); box(wall, x1 - 1, y0 - 22, G, x1, y0 - 21.4, 5.4);
    box(wall, x1 - .4, y0 - 21.4, G, x1, y0, 4);
    tank(x0 + 3, y1 - 9, 20);
  }
  function flats(x0, y0, x1, y1, floors, wall, trim, stilt = 9) {
    group();
    if (stilt) {
      for (let x = x0 + 1; x < x1; x += (x1 - x0 - 3) / 3) for (let y = y0 + 1; y < y1; y += (y1 - y0 - 3) / 2) box(0xb9b4aa, x, y, G, x + 1.3, y + 1.3, stilt);
      box(0x5d5852, x0 + 12, y0 + 12, G, x1 - 12, y1 - 8, stilt);
    }
    const top = stilt + floors * 10;
    box(wall, x0, y0, stilt || G, x1, y1, top);
    parapet(wall, x0, y0, x1, y1, top, 3);
    for (let f = 0; f < floors; f++) windows(x0, y0, x1, y1, stilt + f * 10, trim);
    for (const x of [x0 + (x1 - x0) * .3, x0 + (x1 - x0) * .66]) box(trim, x, y0 - .7, stilt || G, x + 1.5, y0, top + 3);
    tank(x0 + 8, y1 - 14, top); tank(x0 + 14, y1 - 14, top);
  }
  // trunk, branches and clumps of leaves; every clump later gets a skin of leaf cards
  function tree(x, y, h, c, spread = .42) {
    group();
    const n = 8, r = h * spread, t = h * .02 + .14, fork = h * .34, lean = rnd(-.04, .04) * h;
    trunks.push([x, y, -1, x + lean, y, fork, t, tag]);
    for (let i = 0; i < n; i++) {
      const a = i * 2.4 + rnd(0, .8), d = i ? r * rnd(.4, .72) : 0, k = r * rnd(.42, .56);
      const cx = x + lean + Math.cos(a) * d, cy = y + Math.sin(a) * d, cz = h * (i ? rnd(.5, .78) : .82);
      if (i < 6) trunks.push([x + lean, y, fork - .3, cx, cy, cz, t * .5, tag]);
      leaves.push([cx, cy, cz, k, new THREE.Color(c).multiplyScalar(rnd(.88, 1.14)), tag]);
    }
    tag = -1;
  }
  const MANGO = 0x5d7440, NEEM = 0x7b9052, DRY = 0x979a62;

  // roads (x east, y north), read off the satellite view at about 1.1 px per foot
  const DIRT = 0xa98a68;
  box(0x3b3c3f, ROAD[0], ROAD[2], G, ROAD[1], ROAD[3], ROAD[4] - .06);
  for (let x = ROAD[0] + 4; x < ROAD[1] - 10; x += 22) box(0xd9d7cd, x, -42.95, G, x + 9, -42.55, ROAD[4] + .04);     // lane marks
  for (const y of [-53.4, -32.6]) box(0xd9d7cd, ROAD[0], y, G, ROAD[1], y + .3, ROAD[4] + .04);
  for (const [a, b, y0, y1, z] of FOOTPATH) {
    box(0x8f8b84, a, y0, G, b, y1, z - .06);
    const low = z < -.5, n = Math.round((b - a) / 3), d = (b - a) / n;
    for (let i = 0; i < n; i++) if (low || a > -160 && b < 330) box(low ? 0xa9a59c : i % 2 ? 0x1e1f21 : 0xd8b323, a + i * d, y0 - .5, G, a + (i + 1) * d, y0, z + .02);     // kerb stones
    if (!low && !(a > -160 && b < 330)) box(0xa9a59c, a, y0 - .5, G, b, y0, z + .02);
    box(0xa9a59c, a, y1, G, b, y1 + .3, z + .02);
  }
  box(0xb39a7d, -420, -31, G, 480, -22, -.88);
  box(0xa29c92, -13.4, -31, G, 57.3, -14, -.78);
  box(DIRT, -66, -420, G, -50, -54, -.84);                 // side road opposite
  box(DIRT, 44, -232, G, 57, -54, -.84);                   // second side road, right in front of the building
  box(0xa8967c, -48, -102, G, 44, -54, -.9);               // open plot between the two side roads
  box(DIRT, -150, -31, G, -136, 420, -.84);
  box(DIRT, 221, -31, G, 234, 290, -.84);
  box(DIRT, 325, -54, G, 339, 290, -.84);
  box(0x9c8f7e, -136, 112, G, 221, 126, -.83);             // lane behind
  box(DIRT, 221, 270, G, 339, 284, -.83);
  box(0x9d8264, -130, 70, G, -24, 111, -.93); box(0x9d8264, -20, 128, G, 40, 270, -.93); box(0x9d8264, 240, -10, G, 320, 30, -.93);

  // east: row houses, then the long flats at the corner
  for (let i = 0; i < 5; i++) house(62 + i * 20.5, 82.5 + i * 20.5, { wall: 0xe6d9bf, trim: 0xad7768, gate: 0x7d4a38, sides: i ? "n" : "nw" });
  flats(169, 0, 216, 104, 4, 0xe0dcd3, 0xeeebe4);
  for (const x of [181, 204]) for (let i = 0; i < 6; i++) box(0xe0dcd3, x - 10 + i * 1.7, -.8, 49 + i * 1.4, x + 10 - i * 1.7, .4, 50.4 + i * 1.4);   // gables
  // west: white modern house, red house, the others up to the side street
  house(-50, -19, { wall: WHITE, trim: 0xf2f0ea, stair: false, gate: 0xe4e4e2 });
  box(0x8a5a38, -34, -.35, 10, -24, -.1, 18);
  box(0x46575f, -50.1, -9.15, 9.6, -18.9, -8.9, 11.8);     // dark band on its balcony
  house(-80, -54, { wall: 0xdedad2, trim: 0xa35a58, gate: 0x6f675c });
  house(-103, -81, { wall: 0xe3d0ae, trim: 0xc9a27a });
  house(-126, -104, { wall: 0xe4e6e6, trim: 0x74808c, stair: false });
  flats(-284, 0, -200, 62, 6, 0xcbb8ac, 0xe6dbd0, 0);
  for (let x = -276; x < -212; x += 12) box(0x27303f, x, 12, 62.4, x + 9, 26, 63);     // solar panels
  // plain houses seen from above
  const SKIN = [0xe2d8c6, 0xdcd6cb, 0xe6e2da, 0xd8cbb4, 0xdfcfc0, 0xd5d6d3], TRIM = [0x9b8f80, 0xa8745c, 0x7f8a90, 0xa4988a, 0x8f7f72];
  const plain = (x0, y0, x1, y1, h, wall = SKIN[Math.floor(rnd(0, 6))], trim = TRIM[Math.floor(rnd(0, 5))]) => {
    group();
    box(wall, x0, y0, G, x1, y1, h); parapet(trim, x0, y0, x1, y1, h, 2);
    for (let z = 0; z + 9 < h; z += 10) windows(x0, y0, x1, y1, z, trim);
    tank(x0 + 4, y0 + 5, h);
  };
  // directly behind: the old yellow bungalow, then the back row
  plain(36, 72, 64, 106, 21, 0xdcc88f, 0xa89a78);
  for (let x = 67; x < 150; x += 23) plain(x, 70, x + 21, 107, rnd() < .7 ? 21 : 31);
  // blocks north of the lane
  for (const [a, b] of [[-124, -84], [-72, -27], [46, 92], [112, 160]]) for (let y = 131; y < 240; y += 34) plain(a + rnd(0, 5), y, b - rnd(0, 6), y + 30, rnd() < .75 ? 21 : 11);
  flats(170, 130, 215, 262, 3, 0xe3ded4, 0xb58f7c, 0);
  // the dense colony in the west
  for (let x = -330; x < -170; x += 31) for (let y = 84; y < 250; y += 33) plain(x, y, x + 28, y + 28, rnd() < .6 ? 21 : 11);
  for (let x = -330; x < -230; x += 31) for (let y = -230; y < -75; y += 33) plain(x, y, x + 28, y + 28, rnd() < .5 ? 21 : 11);
  // east of the second street
  flats(276, 40, 320, 90, 3, 0xe4e0d8, 0xa8b0b4, 0); plain(344, 40, 386, 64, 21); plain(344, 135, 380, 172, 21); plain(384, 135, 424, 205, 21); plain(344, 235, 386, 270, 21);
  // across the road
  plain(121, -106, 146, -74, 11, 0xd9c4b0, 0xa65f4e);
  // yellow house with brown bands and the cream house beside it, behind the open plot
  plain(8, -150, 38, -114, 21, 0xe3c88e, 0x8a5f4e);
  for (const z of [9.2, 18.6]) box(0x8a5f4e, 7.8, -150.2, z, 38.2, -113.8, z + 1.3);
  box(0xa3614f, 38, -146, 8.8, 43, -128, 12.6);
  for (const y of [-145.5, -129.5]) box(0xe3c88e, 41.5, y, G, 42.7, y + 1.2, 8.8);
  plain(-28, -156, 4, -118, 21, 0xe9dfc8, 0xcfc4ae);
  tag = -1;
  box(0x9b9284, 4, -105, G, 40, -104.3, 4); box(0x9b9284, 4, -154, G, 4.7, -104.3, 4);
  plain(-112, -100, -72, -74, 11); flats(-44, -222, 2, -172, 2, 0xdfd8ca, 0x9c8a78, 0); plain(-116, -236, -74, -200, 21);
  // the apartment complex stands at an angle
  turned(254, -128, -.36, () => flats(222, -186, 286, -78, 5, 0xe4ddcf, 0xb8a894));
  turned(172, -186, .42, () => flats(140, -230, 204, -142, 5, 0xddd4c6, 0xa99a88));
  turned(110, -262, .55, () => flats(76, -306, 144, -220, 4, 0xe0d9cd, 0xb09c86));
  turned(300, -262, -.36, () => flats(272, -320, 328, -206, 4, 0xdcd5ca, 0xa39482));

  tag = -1;
  // fence posts and electricity poles along the open plots
  for (let x = 60; x < 215; x += 9) box(0xc9c4ba, x, -61, G, x + .5, -60.5, 3.6);
  for (let y = -190; y < -61; y += 9) box(0xc9c4ba, 59, y, G, 59.5, y + .5, 3.6);
  for (let x = -170; x < 300; x += 92) {
    group();                                              // a pole close to the camera hides too, with its wires
    groups[tag].pole = x;
    groups[tag].solid.push(new THREE.Box3().setFromPoints([at(x - 6, -64, -1), at(x + 6, -52, 28)]));
    box(0x5f4a3d, x, -58.4, G, x + .7, -57.7, 28);
    box(0x6d6a66, x - 3, -58.3, 25.6, x + 3.7, -57.8, 26);
    for (const d of [-2.6, 0, 3]) if (x + 92 < 300) box(0x3a3a3a, x + d, -58.1, 26.1, x + d + 92, -58, 26.2);
  }
  tag = -1;

  // trees, thick where the satellite view shows them
  tree(-52, -26, 17, NEEM, .3); tree(-82, -26, 21, MANGO); tree(-104, -26, 20, MANGO, .36);
  for (const x of [-8, 52]) tree(x, -20, 11, MANGO, .36);
  const grove = (n, x0, y0, x1, y1, h0 = 14, h1 = 23) => { for (let i = 0; i < n; i++) tree(rnd(x0, x1), rnd(y0, y1), rnd(h0, h1), [MANGO, NEEM, MANGO, DRY][i % 4], rnd(.4, .52)); };
  grove(13, 68, -104, 112, -69, 13, 20); grove(9, 68, -190, 112, -110, 13, 19);
  tree(-34, -66, 21, NEEM, .46); tree(-14, -84, 14, DRY, .36); tree(-44, -92, 16, NEEM); grove(8, 156, -76, 215, -64, 12, 18);
  grove(12, -200, -150, -118, -68); grove(6, -112, -190, -72, -110); grove(3, -40, -196, 36, -166, 12, 17);
  grove(4, -14, 78, 26, 106, 12, 16); grove(5, -128, 74, -30, 106, 9, 15); grove(5, 40, 226, 160, 268, 16, 22);
  tree(-4, 208, 30, MANGO, .5); tree(-4, 282, 34, MANGO, .55); tree(128, 288, 32, MANGO, .52);
  grove(12, 240, 130, 318, 215); grove(6, 240, -26, 318, 30); grove(14, 345, -120, 470, 25); grove(16, -190, 270, 210, 340, 16, 30);
  grove(8, -196, 70, -156, 250); grove(18, 230, 300, 470, 420, 18, 32); grove(12, 345, -330, 470, -140); grove(10, -220, -330, -72, -245);
  for (let i = 0; i < 70; i++) {                                        // low scrub
    const x = rnd(61, 215), y = rnd(-110, -64), r = rnd(.8, 2.2);
    leaves.push([x, y, r * .3 - 1, r, new THREE.Color(DRY).multiplyScalar(rnd(.8, 1.1))]);
  }

  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  // phones: one mesh per 150 ft square, so squares outside the camera's view are not drawn at all
  const make = (geo, list, set, tagAt, mat = new THREE.MeshLambertMaterial()) => {
    geo.computeBoundingBox();
    const squares = new Map();
    for (const d of list) {
      const [p] = LITE ? set(d) : [], key = p ? Math.floor(p.x / FT / 150) + "," + Math.floor(p.z / FT / 150) : "";
      if (!squares.has(key)) squares.set(key, []);
      squares.get(key).push(d);
    }
    for (const part of squares.values()) fill(geo, part, set, tagAt, mat, list);
  };
  const fill = (geo, part, set, tagAt, mat, list) => {
    const mesh = new THREE.InstancedMesh(geo, mat, part.length);
    part.forEach((d, i) => { const [p, c] = set(d); mesh.setMatrixAt(i, m.compose(p, q, s)); mesh.setColorAt(i, c);
      const g = groups[d[tagAt]];
      if (!g) return;
      g.parts.push([mesh, i, p.y]);
      if (s.x > 2 && s.y > 2 && s.z > 2 || list === leaves) {
        const b = geo.boundingBox.clone().applyMatrix4(m);
        if (list === leaves) b.expandByVector(s.clone().multiplyScalar(.7));      // the leaf cards reach past the core
        if (list === boxes) b.max.y += 1.5;                               // parapet and water tank
        g.solid.push(b);
      }
    });
    mesh.castShadow = true; mesh.receiveShadow = true;
    mesh.computeBoundingSphere();
    hood.add(mesh);
  };
  const col = new THREE.Color();
  const placeBox = ([c, x0, y0, z0, x1, y1, z1, t]) => {
    s.set((x1 - x0) * FT, (z1 - z0) * FT, (y1 - y0) * FT);
    let x = (x0 + x1) / 2, y = (y0 + y1) / 2;
    q.setFromAxisAngle(up, t ? t[2] : 0);
    if (t) { const dx = x - t[0], dy = y - t[1], k = Math.cos(t[2]), n = Math.sin(t[2]); x = t[0] + dx * k - dy * n; y = t[1] + dx * n + dy * k; }
    return [at(x, y, (z0 + z1) / 2), col.set(c === GLASS && list0 === lit ? 0xffffff : c)];
  };
  let list0 = boxes;
  make(new THREE.BoxGeometry(1, 1, 1), boxes, placeBox, 8);
  list0 = lit;
  make(new THREE.BoxGeometry(1, 1, 1), lit, placeBox, 8, litPanes);
  q.identity();
  const dir = new THREE.Vector3(), roll = new THREE.Quaternion(), front = new THREE.Vector3(0, 0, 1);
  make(new THREE.CylinderGeometry(.55, 1, 1, 7), trunks, ([x0, y0, z0, x1, y1, z1, r]) => {
    const a = at(x0, y0, z0), b = at(x1, y1, z1);
    dir.subVectors(b, a);
    s.set(r * FT, dir.length(), r * FT);
    q.setFromUnitVectors(up, dir.normalize());
    return [a.add(b).multiplyScalar(.5), col.set(0x6a5644)];
  }, 7);
  // dark core of each clump, so the sky does not show through the leaves
  make(new THREE.IcosahedronGeometry(1, LITE ? 0 : 1), leaves, ([x, y, z, r, c]) => {
    q.setFromAxisAngle(up, x * 7 + y);
    s.set(r * .6 * FT, r * .46 * FT, r * .6 * FT);
    return [at(x, y, z), col.copy(c).multiplyScalar(.36)];
  }, 5);
  // a sprig of leaves, drawn once on a canvas
  const art = document.createElement("canvas");
  art.width = art.height = 128;
  const g2 = art.getContext("2d");
  for (let i = 0; i < 95; i++) {
    const a = rnd(0, 6.283), d = Math.sqrt(rnd()) * 52, v = Math.round(rnd(150, 255));
    g2.fillStyle = `rgb(${v},${v},${Math.round(v * .9)})`;
    g2.beginPath();
    g2.ellipse(64 + Math.cos(a) * d, 64 + Math.sin(a) * d, rnd(7, 11), rnd(2.6, 4.2), a + rnd(-.9, .9), 0, 6.283);
    g2.fill();
  }
  const sprig = new THREE.CanvasTexture(art);
  sprig.colorSpace = THREE.SRGBColorSpace;
  const cards = [];
  for (const [x, y, z, r, c, t] of leaves) {
    const n = r > 2.6 ? 22 : 6;
    for (let i = 0; i < n; i++) {
      const v = 1 - 1.75 * (i + .5) / n, a = i * 2.4 + x, w = Math.sqrt(1 - v * v), dx = Math.cos(a) * w, dy = Math.sin(a) * w;
      const e = i % 3 ? .82 : .5;
      cards.push([x + dx * r * e, y + dy * r * e, z + v * r * e * .85, r * rnd(1.1, 1.5), dx + rnd(-.35, .35), dy + rnd(-.35, .35), v + .35, rnd(0, 6.283),
        c.clone().multiplyScalar((1.02 + .38 * v) * rnd(.88, 1.12)), t]);
    }
  }
  // phones get half the leaves, each a little larger
  make(new THREE.PlaneGeometry(1, 1), LITE ? cards.filter((c, i) => i % 2).map(c => c.map((v, k) => k === 3 ? v * 1.3 : v)) : cards, ([x, y, z, r, dx, dy, dz, a, c]) => {
    q.setFromUnitVectors(front, dir.set(dx, dz, -dy).normalize()).multiply(roll.setFromAxisAngle(front, a));
    s.set(r * FT, r * FT, 1);
    return [at(x, y, z), c];
  }, 9, new THREE.MeshLambertMaterial({ map: sprig, alphaTest: .4, side: THREE.DoubleSide }));
  // tar and paver blocks, drawn on small canvases that repeat (own random numbers, so the trees stay where they are)
  let grit = 11;
  const dice = (a, b) => { grit = grit * 16807 % 2147483647; return a + (b - a) * grit / 2147483647; };
  const tiled = (w, h, draw) => {
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    draw(c.getContext("2d"));
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 8;
    return new THREE.MeshLambertMaterial({ map: t });
  };
  const flat = (mat, [x0, x1, y0, y1, z], tx, ty) => {
    const g = new THREE.PlaneGeometry((x1 - x0) * FT, (y1 - y0) * FT).rotateX(-Math.PI / 2), uv = g.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (x1 - x0) / tx, uv.getY(i) * (y1 - y0) / ty);
    const m = new THREE.Mesh(g, mat);
    m.position.copy(at((x0 + x1) / 2, (y0 + y1) / 2, z));
    m.receiveShadow = true;
    hood.add(m);
  };
  flat(tiled(256, 256, g => {
    g.fillStyle = "#424346"; g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 5200; i++) {
      const v = Math.round(dice(38, 104));
      g.fillStyle = `rgb(${v},${v},${v + 2})`; g.fillRect(dice(0, 256), dice(0, 256), dice(.8, 2.2), dice(.8, 2.2));
    }
  }), ROAD, 7, 7);
  const pavers = tiled(384, 528, g => {                   // 4 ft x 5.5 ft of blocks, grey border and red middle
    g.fillStyle = "#5d5650"; g.fillRect(0, 0, 384, 528);
    for (let r = 0; r < 12; r++) for (let i = -1; i < 6; i++) {
      const v = dice(-13, 13), edge = r < 2 || r > 9, [a, b, c] = edge ? [158, 154, 147] : [164, 84, 62];
      g.fillStyle = `rgb(${Math.round(a + v)},${Math.round(b + v)},${Math.round(c + v)})`;
      g.fillRect(i * 64 + r % 2 * 32 + 2, r * 44 + 2, 60, 40);
      g.fillStyle = "rgba(255,255,255,.13)"; g.fillRect(i * 64 + r % 2 * 32 + 2, r * 44 + 2, 60, 4);
    }
  });
  for (const f of FOOTPATH) flat(pavers, f, 4, 5.5);
  const shade = new THREE.Mesh(new THREE.PlaneGeometry(190, 190), new THREE.ShadowMaterial({ opacity: .28 }));
  shade.rotation.x = -Math.PI / 2;
  shade.position.copy(at(W / 2, 24, -.97));
  shade.receiveShadow = true;
  hood.add(shade);
}

// hide whatever stands between the camera and our building, for as long as it is in the way
const aims = [], lowAims = [];
for (const x of [0, W / 2, W]) for (const y of [0, 27, 54]) for (const z of [13, 32, 56, 80]) aims.push(at(x, y, z));
for (const x of [0, 11, 22, 33, 44]) for (const y of [0, 27, 54]) for (const z of [2, 8]) lowAims.push(at(x, y, z));
function blocks({ min, max }, a, b) {                    // does the line a-b pass through the box?
  let t0 = 0, t1 = 1;
  for (const k of ["x", "y", "z"]) {
    const d = b[k] - a[k] || 1e-9, u = (min[k] - a[k]) / d, w = (max[k] - a[k]) / d;
    t0 = Math.max(t0, Math.min(u, w)); t1 = Math.min(t1, Math.max(u, w));
    if (t0 > t1) return false;
  }
  return true;
}
function setHidden(g, hide) {
  g.hidden = hide;
  const spans = new Map();                               // send only the changed part to the graphics chip
  for (const [mesh, i, y] of g.parts) {                  // moved far below the ground, out of sight
    mesh.instanceMatrix.array[i * 16 + 13] = hide ? y - 5000 : y;
    const s = spans.get(mesh);
    if (s) { s[0] = Math.min(s[0], i); s[1] = Math.max(s[1], i); } else spans.set(mesh, [i, i]);
  }
  for (const [mesh, [a, b]] of spans) {
    mesh.instanceMatrix.addUpdateRange(a * 16, (b - a + 1) * 16);
    mesh.instanceMatrix.needsUpdate = true;
  }
}
const seen = new THREE.Vector3(NaN);                     // where the camera was, and what it looked at, the last time
let seenTo;
function clearView() {
  const e = cam.position, to = floor ? aims : lowAims;
  if (to !== seenTo || !seen.equals(e)) for (const g of groups) {
    const hide = g.solid.some(b => b.distanceToPoint(e) < 2 || to.some(p => blocks(b, e, p)));
    if (hide !== g.hidden) { setHidden(g, hide); shadowDue = true; }      // its shadow goes with it
  }
  seen.copy(e);
  seenTo = to;
  for (const l of street) { l.body.visible = !l.pole.hidden; l.halo.visible = l.body.visible && l.power.value > 0; }
}

// ------------------------------------------------ focus on our building
// The view is drawn to a picture with its depth, and everything outside our plot is softened. The blur only gathers
// colours from outside the plot, so the building leaves no halo, and the building itself is never touched.
let warming = 0;                                          // models getting ready; drawing meanwhile would wait for them
const focus = (() => {
  const depth = new THREE.DepthTexture(1, 1);
  const full = new THREE.WebGLRenderTarget(1, 1, { samples: 4, depthTexture: depth, type: THREE.UnsignedByteType });
  full.isXRRenderTarget = true;                           // makes three.js write final screen colours into it, as on the canvas
  full.texture.colorSpace = THREE.SRGBColorSpace;
  full.texture.internalFormat = "RGBA8";                  // plain bytes, read back exactly as written
  const small = [0, 1].map(() => new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false, type: THREE.HalfFloatType }));
  const u = { pic: { value: full.texture }, depth: { value: depth }, soft: { value: null }, step: { value: new THREE.Vector2() }, back: { value: new THREE.Matrix4() },
    top: { value: new THREE.Vector3() }, low: { value: new THREE.Vector3() }, lo: { value: at(-14, -55, -40) }, hi: { value: at(57.5, 66, 200) } };
  [u.lo.value, u.hi.value] = [u.lo.value.clone().min(u.hi.value), u.lo.value.clone().max(u.hi.value)];
  const pass = code => new THREE.ShaderMaterial({ uniforms: u, depthTest: false, depthWrite: false,
    vertexShader: "varying vec2 p; void main(){ p = uv; gl_Position = vec4(position.xy, 0., 1.); }",
    fragmentShader: `uniform sampler2D pic, depth, soft; uniform mat4 back; uniform vec3 top, low, lo, hi; uniform vec2 step; varying vec2 p;
      float away(vec2 q) {                                // 0 on our plot and the road in front, 1 a few steps outside
        float d = texture2D(depth, q).r;
        if (d >= 1.) return 1.;
        vec4 w = back * vec4(vec3(q, d) * 2. - 1., 1.);
        return smoothstep(0., 3., length(max(max(lo - w.xyz / w.w, w.xyz / w.w - hi), 0.)));
      }
      vec3 look(vec2 q) { vec4 c = texture2D(pic, q); return c.rgb + mix(top, low, min(1., (1. - q.y) / .7)) * (1. - c.a); }      // with the sky behind
      ${code}` });
  const gather = pass("void main(){ vec4 s = vec4(0.); for (int i = 0; i < 4; i++) { vec2 q = p + (vec2(i % 2, i / 2) - .5) * step; float m = away(q); s += vec4(look(q) * m, m); } gl_FragColor = s / 4.; }");
  const blur = pass("void main(){ vec4 s = vec4(0.); float n = 0.; for (int i = -5; i <= 5; i++) { float w = exp(-float(i * i) / 9.); s += texture2D(soft, p + float(i) * step) * w; n += w; } gl_FragColor = s / n; }");
  const show = pass(`void main(){ vec4 b = texture2D(soft, p); vec3 c = mix(look(p), b.rgb / max(b.a, .001), away(p) * step.x * min(1., b.a * 50.));
    gl_FragColor = vec4(c + (fract(sin(dot(gl_FragCoord.xy, vec2(12.99, 78.23))) * 43758.5) - .5) / 255., 1.); }`);
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)), lens = new THREE.Camera(), size = new THREE.Vector2();
  quad.frustumCulled = false;
  const run = (mat, to) => { quad.material = mat; renderer.setRenderTarget(to); renderer.render(quad, lens); };
  return {
    sky(top, low) { u.top.value.setFromColor(top.clone().convertLinearToSRGB()); u.low.value.setFromColor(low.clone().convertLinearToSRGB()); },
    // gets the shaders of a model ready in the background; without this the page freezes for seconds at its first picture
    async warm(model) {
      warming++;
      renderer.setRenderTarget(full);                     // the shaders differ for the screen and for this picture
      const ready = renderer.compileAsync(model, cam, outside);
      renderer.setRenderTarget(null);
      await ready;
      warming--;
    },
    render() {
      renderer.getDrawingBufferSize(size);
      if (full.width !== size.x || full.height !== size.y) {
        full.setSize(size.x, size.y);
        small.forEach(t => t.setSize(Math.ceil(size.x / 3), Math.ceil(size.y / 3)));
      }
      renderer.setRenderTarget(full);
      renderer.clear();
      renderer.render(outside, cam);
      u.back.value.multiplyMatrices(cam.matrixWorld, cam.projectionMatrixInverse);
      const r = innerHeight / 900 * .48;                  // spread of the blur, the same on every screen size
      u.step.value.set(1.5 / size.x, 1.5 / size.y); run(gather, small[0]);
      u.soft.value = small[0].texture; u.step.value.set(r / innerHeight * size.y / size.x, 0).multiplyScalar(2.2); run(blur, small[1]);
      u.soft.value = small[1].texture; u.step.value.set(0, r / innerHeight * 2.2); run(blur, small[0]);
      u.soft.value = small[0].texture; u.step.value.set(1, 1); run(show, null);
    },
  };
})();

// ---------------------------------------------------- sunlight by the hour
// The back of the building faces north. Sun position for Nashik on today's date, clock time in IST.
const LAT = 20.02 * Math.PI / 180, LON = 73.83;
const shiny = [];                                         // vehicle materials: [material, strength of its reflections]
const glow = [];                                          // glass of our building, one material per floor
const lamps = [[at(W / 2, 16, 8), 34]].map(([p, power]) => {
  const l = new THREE.PointLight(0xffd9a0, 0, 26);
  l.position.copy(p);
  l.power0 = power;
  outside.add(l);
  return l;
});
// Street lamps on the electricity poles. They are only drawn, with a pool of light on the road, so nothing of it falls on the
// building. Now and then, after some seconds or a minute or two, one flickers or goes out for a moment.
const street = groups.filter(g => g.pole !== undefined).map((pole, i) => {
  const x = pole.pole + .35, power = { value: 0 }, body = new THREE.Group(), iron = new THREE.MeshLambertMaterial({ color: 0x6d6a66 });
  const part = (w, d, h, y, z, mat, tilt = 0) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w * FT, h * FT, d * FT), mat);
    m.position.copy(at(x, y, z));
    m.rotation.x = tilt;
    body.add(m);
  };
  const bulb = new THREE.MeshBasicMaterial();
  part(.22, 8.6, .22, -53.9, 23, iron, .14);              // arm over the road
  part(.95, 2.5, .4, -49, 23.65, iron, .06);
  part(.7, 2, .12, -49, 23.38, bulb, .06);
  const light = (geo, vertex, code) => {
    const m = new THREE.Mesh(geo, new THREE.ShaderMaterial({ uniforms: { power }, transparent: true, depthWrite: false, blending: THREE.CustomBlending,
      blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      vertexShader: `varying vec2 p; void main(){ p = uv * 2. - 1.; ${vertex} }`, fragmentShader: `uniform float power; varying vec2 p; void main(){ float d = length(p); ${code} }` }));
    outside.add(m);
    return m;
  };
  const halo = light(new THREE.PlaneGeometry(1, 1), "gl_Position = projectionMatrix * (modelViewMatrix * vec4(0., 0., 0., 1.) + vec4(position.xy * 3.4, .5, 0.));",
    "gl_FragColor = vec4(vec3(1., .72, .38) * (.75 * exp(-d * d * 40.) + .3 * exp(-d * 5.)) * (1. - smoothstep(.7, 1., d)) * power, 1.);");
  halo.position.copy(at(x, -49, 23.2));
  const pool = light(new THREE.PlaneGeometry(56 * FT, 36 * FT).rotateX(-Math.PI / 2), "gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);",
    "gl_FragColor = vec4(vec3(.5, .34, .17) * pow(max(0., 1. - d), 1.5) * power, 1.);");
  pool.position.copy(at(x, -44.5, -.34));
  outside.add(body);
  return { pole, body, halo, pool, bulb, power, on: .05 + .11 * (i * 5 % 6), level: 1, due: 0, plan: [] };
});
const calmer = matchMedia("(prefers-reduced-motion: reduce)");
const rest = l => 1000 * (l.pole.pole === 14 ? 6 + 30 * Math.random() : Math.random() < .5 ? 10 + 35 * Math.random() : 45 + 110 * Math.random());      // the one at our gate is the worst
function streetLight(now) {
  let changed = false;
  for (const l of street) {
    if (!l.due) l.due = now + rest(l) * Math.random();
    if (now >= l.due) {
      if (!l.plan.length && l.level === 1 && !calmer.matches) {
        for (let n = 2 + Math.floor(Math.random() * 5); n--;) l.plan.push([.05 + .4 * Math.random(), 50 + 130 * Math.random()], [.6 + .4 * Math.random(), 60 + 240 * Math.random()]);
        if (Math.random() < .35) l.plan.push([0, 1200 + 4500 * Math.random()], [.7, 80], [.1, 120]);      // out for a few seconds
        l.plan.push([1, 0]);
      }
      const [level, ms] = l.plan.shift() ?? [1, 0];
      l.level = level;
      l.due = now + (l.plan.length ? ms : rest(l));
    }
    const shine = Math.max(0, Math.min(1, (lights.value - l.on) / .04)) * l.level;
    if (shine === l.power.value && l.drawn) continue;
    l.power.value = shine;
    l.drawn = changed = true;
    l.bulb.color.setRGB(.5, .5, .48).lerp(new THREE.Color(1.6, 1.25, .8), shine).multiplyScalar(shine > 0 ? 1 : 1 - .85 * sky.dusk.value);
    l.pool.visible = shine > 0;
  }
  if (changed) dirty = true;
}
// A lamp above every balcony door. 21 real lights would be too slow on a phone, so the building's own materials work out
// the light: floors repeat every 10 ft and flat 101 mirrors 102, which leaves two balconies to look at.
const balcony = { value: 0 };                             // strength, 0 by day
// In the evening the lights come on one after another, each at its own moment, and go off the same way in the morning.
const lights = { value: 0 };                              // 0 = all off, 1 = all on; moves towards lightsDue
let lightsDue = 0;
const lampOn = { value: new Float32Array(FLOORS * 3) };   // for every balcony: right, left, back, floor by floor
const lampAt = Array.from({ length: FLOORS * 3 }, (_, i) => .05 + .85 * (i * 8 % (FLOORS * 3)) / (FLOORS * 3));
const offPane = { value: new THREE.Color(0x2b3338) }, onPane = { value: new THREE.Color(0xffc877) };
litPanes.onBeforeCompile = sh => {                        // windows of the neighbours
  Object.assign(sh.uniforms, { lights, offPane, onPane });
  sh.vertexShader = "varying float turnOn;\n" + sh.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\nturnOn = .03 + .9 * fract(sin(float(gl_InstanceID) * 12.9898 + 1.) * 43758.5453);");
  sh.fragmentShader = "varying float turnOn; uniform float lights; uniform vec3 offPane, onPane;\n" + sh.fragmentShader.replace("#include <color_fragment>", "#include <color_fragment>\ndiffuseColor.rgb = mix(offPane, onPane, smoothstep(turnOn, turnOn + .04, lights));");
};
function setLights(value) {
  lights.value = value;
  const c = new THREE.Color(), night = sky.dusk.value;
  lampAt.forEach((t, i) => {
    const on = lampOn.value[i] = Math.max(0, Math.min(1, (value - t) / .04));
    bulbs.setColorAt(i, c.setScalar(1 - .8 * night * (1 - on)));
  });
  bulbs.instanceColor.needsUpdate = true;
  dirty = true;
}
const bulbs = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial(), FLOORS * 3);
for (let f = 1, i = 0; f <= FLOORS; f++) for (const [x, y, w, d] of [[5, 3.45, 1.3, .3], [W - 5, 3.45, 1.3, .3], [3.2, 39.3, .3, 1.3]])
  bulbs.setMatrixAt(i++, new THREE.Matrix4().makeScale(w * FT, .4 * FT, d * FT).setPosition(at(x, y, f * 10 + 7.9)));
bulbs.count = 0;                                          // each floor brings its own when it is up
outside.add(bulbs);
const tubes = new THREE.Group();                          // lights on the parking ceiling
for (const x of [5, 16, 28, 38]) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(4 * FT, .2 * FT, .4 * FT), litPanes);
  m.position.copy(at(x, 14.2, 9.3));
  tubes.add(m);
}
tubes.visible = false;
outside.add(tubes);
const grown = { value: 0 };                               // height of the building so far, while it goes up
// The building's surfaces: fresh paint with a fine grain and paver blocks, clean as on a new building, worked out from the place on the wall, so no pictures are needed.
const SKIN = { Wall_Cream: 1, Elevation_Brown: 2, Concrete: 3, Paver: 4, White: 5, Balcony_Cladding: 6 };
// Red: one random value per dot. Green: three sizes of soft clouds, 32 to the tile. Drawn once, as working it out for every pixel is slow.
const skinTile = { value: (() => {
  const N = 256, dots = Array.from({ length: N * N }, Math.random), px = new Uint8Array(N * N * 4);
  const soft = (x, y, n) => {                              // smooth noise that repeats after n cells
    const u = x / N * n, v = y / N * n, i = Math.floor(u), j = Math.floor(v), f = (u - i) ** 2 * (3 - 2 * (u - i)), g = (v - j) ** 2 * (3 - 2 * (v - j));
    const d = (a, b) => dots[(b % n) * N + a % n + n];
    return (d(i, j) * (1 - f) + d(i + 1, j) * f) * (1 - g) + (d(i, j + 1) * (1 - f) + d(i + 1, j + 1) * f) * g;
  };
  for (let y = 0, k = 0; y < N; y++) for (let x = 0; x < N; x++, k += 4)
    px.set([255 * dots[y * N + x], 255 * (.55 * soft(x, y, 32) + .28 * soft(x, y, 64) + .17 * soft(x, y, 128)), 0, 255], k);
  const t = new THREE.DataTexture(px, N, N);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = t.needsUpdate = true;
  return t;
})() };
const skinNoise = `uniform sampler2D skinTile;
  float speck(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  float cloud(vec2 p) { return texture2D(skinTile, p / 256.).r; }
  float clouds(vec2 p) { return texture2D(skinTile, p / 32.).g; }
`;
const skinColour = `
      #ifdef SKIN
        vec3 facing = inverseTransformDirection(normalize(vNormal), viewMatrix);
        bool flat_ = abs(facing.y) > .6;
        vec2 on = flat_ ? spot.xz : vec2((abs(facing.x) > .5 ? spot.z + 31. : spot.x) + 60., spot.y);     // metres along the wall and up
        float dot_ = max(fwidth(on.x), fwidth(on.y)), broad = clouds(on * .45) - .5, middle = clouds(on * 2.3) - .5;
        float fine_ = (cloud(on * 26.) - .5) * (1. - smoothstep(.012, .05, dot_));
        #if SKIN == 4                                      // paver blocks, 8 x 16 inches, each its own shade
          vec2 row = on / ${FT} / vec2(1.3, .65);
          row.x += .5 * mod(floor(row.y), 2.);
          vec2 edge = min(fract(row), 1. - fract(row)) * vec2(1.3, .65), wide = fwidth(on / ${FT});
          float seam = (1. - smoothstep(.03, .03 + max(wide.x, wide.y), min(edge.x, edge.y))) * (1. - smoothstep(.12, .5, max(wide.x, wide.y)));
          diffuseColor.rgb *= (.93 + .16 * speck(floor(row))) * (1. - .38 * seam) * (1. + .30 * broad + .2 * middle);
        #elif SKIN == 3
          diffuseColor.rgb *= 1. + .05 * broad + .06 * middle + .14 * fine_;
        #elif SKIN == 2
          diffuseColor.rgb *= 1. + .04 * broad + .03 * middle + .12 * fine_;
        #else
          diffuseColor.rgb *= 1. + .03 * broad + .02 * middle + .08 * fine_;
        #endif
      #endif`;
const skinShine = `
      #ifdef SKIN
        roughnessFactor = clamp(roughnessFactor + .28 * middle + .12 * broad, .3, 1.);
      #endif`;
const skinBump = `
      #if defined(SKIN) && defined(ROUGH_PAINT)
      {                                                    // roller and sand texture of outdoor paint, only near enough to be seen
        float seen_ = 1. - smoothstep(.01, .035, dot_), high = (.0022 * cloud(on * 26.) + .003 * clouds(on * 2.3)) * seen_;
        vec3 ax = dFdx(-vViewPosition), ay = dFdy(-vViewPosition), rx = cross(ay, normal), ry = cross(normal, ax);
        float det = dot(ax, rx) * faceDirection;
        normal = normalize(abs(det) * normal - sign(det) * (dFdx(high) * rx + dFdy(high) * ry));
      }
      #endif`;
function balconyLit(mat) {
  if (SKIN[mat.name]) mat.defines.SKIN = SKIN[mat.name];
  if (!LITE) mat.defines.ROUGH_PAINT = "";
  if (mat.name === "Balcony_Tile") mat.defines.ZIGZAG = "";      // black and cream tiles, sizes and colours as in the room photos
  mat.onBeforeCompile = sh => {
    sh.uniforms.balcony = balcony;
    sh.uniforms.lampOn = lampOn;
    sh.uniforms.grown = grown;
    sh.uniforms.skinTile = skinTile;
    sh.vertexShader = "varying vec3 spot; uniform float grown;\n" + sh.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\ntransformed.y = min(transformed.y, grown);").replace("#include <project_vertex>", "#include <project_vertex>\nspot = (modelMatrix * vec4(transformed, 1.)).xyz;");
    sh.fragmentShader = `varying vec3 spot; uniform float balcony, lampOn[${FLOORS * 3}];\n${skinNoise}` + sh.fragmentShader.replace("#include <color_fragment>", `#include <color_fragment>
      #ifdef ZIGZAG
        float turn = (abs(mod(spot.x, .15) - .075) - spot.z) / .085, soft = fwidth(turn);
        float black = mix(clamp((.25 - abs(fract(turn) - .75)) / max(soft, .001) + .5, 0., 1.), .5, smoothstep(.35, .9, soft));      // plain grey from far away
        diffuseColor.rgb = mix(vec3(.66, .63, .56), vec3(.035, .04, .045), black);
      #endif
      ${skinColour}`).replace("#include <roughnessmap_fragment>", `#include <roughnessmap_fragment>\n${skinShine}`).replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>\n${skinBump}`).replace("#include <emissivemap_fragment>", `#include <emissivemap_fragment>
      if (balcony > 0.) {
        vec3 b = vec3(spot.x, -spot.z, spot.y) / ${FT};                      // plan feet
        float side = b.x > ${W / 2} ? -1. : 1.;
        bool back = b.y > 20.;
        if (!back) b.x = min(b.x, ${W} - b.x);
        float level = floor((b.z + .02) / 10.);
        b.z -= level * 10.;
        bool there = level > .5 && level < ${FLOORS}.5 && (back ? b.x > -1.6 && b.x < 3.6 && b.y > 34.4 && b.y < 44.7 : b.x > -1.6 && b.x < 10.5 && b.y > -2.1 && b.y < 4.);
        if (there) {
          vec3 l = (back ? vec3(1.7, 39.3, 7.7) : vec3(5., 1.9, 7.7)) - b, n = inverseTransformDirection(normal, viewMatrix);
          n = vec3(back ? n.x : n.x * side, -n.z, n.y);
          float d = length(l);
          totalEmissiveRadiance += (diffuseColor.rgb * .8 + .13) * vec3(1., .72, .42) * balcony * lampOn[(int(level) - 1) * 3 + (back ? 2 : side > 0. ? 0 : 1)] * (.25 + max(0., dot(n, l / d))) * step(0., dot(n, l)) / (1. + d * d * .07);
        }
      }`);
  };
}
const disc = (() => {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = c.height = 128;
  const f = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  f.addColorStop(0, "#fff"); f.addColorStop(.16, "#fff"); f.addColorStop(.24, "#ffffff66"); f.addColorStop(1, "#ffffff00");
  g.fillStyle = f;
  g.fillRect(0, 0, 128, 128);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, toneMapped: false }));
  s.scale.setScalar(46);
  outside.add(s);
  return s;
})();
// Clouds: five shapes made here, 66 copies around the horizon, each with its own size and speed. One draw call.
// They drift and slowly change while the day plays, and stand still otherwise.
const clouds = (() => {
  let seed = 23;
  const rnd = (a = 0, b = 1) => { seed = seed * 16807 % 2147483647; return a + (b - a) * seed / 2147483647; };
  const KINDS = 5, w = 192, h = 96, c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = w; c.height = h * KINDS;
  const grid = Float32Array.from({ length: 4096 }, () => rnd());
  const noise = (x, y) => {                               // smooth random values on a 64 x 64 grid
    const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
    const at = (m, n) => grid[(m & 63) + (n & 63) * 64];
    return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b;
  };
  for (let k = 0; k < KINDS; k++) {
    const puffs = Array.from({ length: 14 }, () => { const x = rnd(-.7, .7), r = rnd(.17, .32) * (1.15 - Math.abs(x)); return [x, rnd(-.02, .3) * (1 - Math.abs(x) * 1.3) + r * .55, r]; });
    const pic = g.createImageData(w, h), thick = new Float32Array(w * h);
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const x = i / w * 2 - 1, y = .78 - j / h;             // y = 0 is the flat base
      const n = noise(i * .07 + k * 9, j * .07) * .5 + noise(i * .16, j * .16 + k * 7) * .3 + noise(i * .36 + k * 5, j * .36) * .25 - .52;
      let d = 0;
      for (const [a, b, q] of puffs) d += Math.max(0, 1 - ((x - a) ** 2 + (y - b) ** 2 * 1.5) / (q * q)) ** 2;
      const edge = Math.min(1, (1 - Math.abs(x)) * 6, j / 8, (h - j) / 8);
      thick[i + j * w] = Math.max(0, Math.min(d, 1.6) + n * 1.7 - Math.max(0, .06 - y) * 6) * edge * Math.min(1, d * 8);
    }
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const o = i + j * w, t = thick[o], over = thick[i + Math.max(0, j - 9) * w] + thick[i + Math.max(0, j - 18) * w];
      const a = Math.min(1, Math.max(0, (t - .04) / 1.05));
      pic.data[o * 4] = 255 * Math.max(0, Math.min(1, 1.06 - over * .27 + (t - thick[Math.min(w - 1, i + 3) + j * w]) * .5));      // light from above
      pic.data[o * 4 + 3] = 255 * a * a * (3 - 2 * a);
    }
    g.putImageData(pic, 0, k * h);
  }
  const map = new THREE.CanvasTexture(c);
  map.premultiplyAlpha = false;
  const geo = new THREE.InstancedBufferGeometry(), quad = new THREE.PlaneGeometry(1, 1), N = 66, place = [], kind = [];
  geo.index = quad.index;
  geo.setAttribute("position", quad.attributes.position);
  geo.setAttribute("uv", quad.attributes.uv);
  for (let i = 0; i < N; i++) {
    const up = i < 50 ? rnd(.02, .18) : rnd(.18, .6);     // most of them low, where the camera looks
    place.push((i + rnd(-.4, .4)) * 2.4, up, rnd(.16, .34) * (.7 + up * 1.6), rnd(.012, .05));      // direction, height, width, speed
    if (i < 5) place.splice(-4, 3, ...[[4.17, .05, .17], [4.44, .028, .15], [4.33, .074, .13], [3.9, .06, .2], [4.7, .04, .22]][i]);       // these are in the opening view
    kind.push(i % KINDS, i % 2 ? 1 : -1, rnd(0, 6.28), rnd(.65, 1));                               // shape, mirrored, phase, strength
  }
  geo.setAttribute("place", new THREE.InstancedBufferAttribute(new Float32Array(place), 4));
  geo.setAttribute("kind", new THREE.InstancedBufferAttribute(new Float32Array(kind), 4));
  const u = { map: { value: map }, drift: { value: 0 }, age: { value: 0 }, lit: { value: new THREE.Color() }, under: { value: new THREE.Color() }, strength: { value: 1 } };
  const mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false,
    vertexShader: `attribute vec4 place, kind; uniform float drift, age; varying vec2 p; varying float a;
      void main(){
        float t = place.x + place.w * drift, e = place.y + .012 * sin(age * .35 + kind.z);
        vec3 d = normalize(vec3(cos(t), e, sin(t))), r = vec3(-sin(t), 0., cos(t)), v = cross(d, r) * -1.;
        vec2 size = place.z * vec2(1. + .16 * sin(age * .5 + kind.z), .5 + .09 * sin(age * .7 + kind.z * 2.));
        p = vec2(position.x * kind.y + .5, (${KINDS - 1}. - kind.x + uv.y) / ${KINDS}.);
        a = kind.w * (.78 + .22 * sin(age * .45 + kind.z * 3.));
        if (v.y < 0.) v = -v;
        gl_Position = projectionMatrix * viewMatrix * vec4(cameraPosition + (d + r * position.x * size.x + v * (position.y + .2) * size.y) * 300., 1.);
      }`,
    fragmentShader: `uniform sampler2D map; uniform vec3 lit, under; uniform float strength; varying vec2 p; varying float a;
      void main(){ vec4 c = texture2D(map, p); gl_FragColor = vec4(mix(under, lit, c.r), c.a * a * strength); }`,
  }));
  mesh.frustumCulled = false;
  mesh.renderOrder = -4;                                  // behind everything but the sun
  disc.renderOrder = -5;
  outside.add(mesh);
  let wind = 1;
  return {
    turn() { wind = Math.random() < .5 ? -1 : 1; },       // every Play picks a direction
    move(seconds) { u.age.value += seconds; u.drift.value += seconds * wind; },
    paint(lit, under, strength) { u.lit.value.copy(lit).convertLinearToSRGB(); u.under.value.copy(under).convertLinearToSRGB(); u.strength.value = strength; },
  };
})();
// looks at sun heights of -14, -5, 0, 9 and 28 degrees; values between are blended
const LOOK = [
  { h: -14, cloud: 0x323d5e, under: 0x131a30, thick: .5, top: 0x060b1c, low: 0x18223d, sun: 0x9fb6ea, power: .55, sky: 0x4a5c92, fill: .62, land: 0x242b3c },
  { h: -5, cloud: 0xb58a98, under: 0x3f456c, thick: .75, top: 0x1d2c57, low: 0x8a6272, sun: 0x9fb6ea, power: .1, sky: 0x7f84ab, fill: .8, land: 0x4e4b58 },
  { h: 0, cloud: 0xffcb9c, under: 0xa8748c, thick: .9, top: 0x44659c, low: 0xf2a765, sun: 0xff8440, power: 1.2, sky: 0xdcc0b4, fill: 1.6, land: 0xbfa88e },
  { h: 9, cloud: 0xfff1de, under: 0xc6b6b8, thick: .95, top: 0x568ac4, low: 0xf4d6ac, sun: 0xffbe78, power: 3, sky: 0xe8e4e2, fill: 2.2, land: 0xf4e8d0 },
  { h: 28, cloud: 0xffffff, under: 0xbccbdb, thick: 1, top: 0x5f97cc, low: 0xcfe2ee, sun: 0xfff0d8, power: 3.4, sky: 0xdcecff, fill: 2.1, land: 0xffffff },
];
const sunDir = new THREE.Vector3();
let shadowDue = false, shadowAt = -1e9;                   // while the time changes, shadows follow about 12 times a second
// Window glass: it mirrors the sky of the hour with roofs and trees along the horizon, more so at a flat angle, and each
// sash leans a little differently. Behind it are curtains, some open and some closed; toilet windows are frosted.
const sky = { top: { value: new THREE.Color() }, low: { value: new THREE.Color() }, sunny: { value: new THREE.Color() }, sunAt: { value: new THREE.Vector3(0, 1, 0) }, dusk: { value: 0 }, lights };
function panes(geo) {                                    // every pane is a box of 24 corners: place in it, size in feet, window number, frosted or not
  if (geo.attributes.pane) return;
  const p = geo.attributes.position, pane = new Float32Array(p.count * 4), sort = new Float32Array(p.count * 2), box = new THREE.Box3(), v = new THREE.Vector3(), size = new THREE.Vector3(), mid = new THREE.Vector3(), seen = [];
  for (let i = 0; i < p.count; i += 24) {
    box.makeEmpty();
    for (let k = i; k < i + 24; k++) box.expandByPoint(v.fromBufferAttribute(p, k));
    box.getSize(size).divideScalar(FT);
    const along = size.x > size.z ? "x" : "z", low = box.min.y / FT;
    box.getCenter(mid).setY(0);
    const milky = size.y < 2.6 && low > 4;
    let one = milky ? -1 : seen.findIndex(c => c.distanceTo(mid) < 3 * FT);      // the four panes of a balcony door belong together
    if (one < 0) one = seen.push(mid.clone()) - 1;
    for (let k = i; k < i + 24; k++) {
      v.fromBufferAttribute(p, k);
      pane.set([(v[along] - box.min[along]) / FT, (v.y - box.min.y) / FT, size[along], size.y], k * 4);
      sort.set([one, milky ? 1 : 0], k * 2);      // 1 = frosted
    }
  }
  geo.setAttribute("pane", new THREE.BufferAttribute(pane, 4));
  geo.setAttribute("sort", new THREE.BufferAttribute(sort, 2));
}
function realGlass(mat) {
  mat.side = THREE.FrontSide;
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, sky);
    sh.vertexShader = "attribute vec4 pane; attribute vec2 sort; varying vec4 at4; varying vec2 sort2; varying vec3 spot;\n" + sh.vertexShader.replace("#include <project_vertex>",
      "#include <project_vertex>\nat4 = pane; sort2 = sort; spot = (modelMatrix * vec4(transformed, 1.)).xyz;");
    sh.fragmentShader = `varying vec4 at4; varying vec2 sort2; varying vec3 spot; uniform vec3 top, low, sunny, sunAt; uniform float dusk, lights;
      float luck(float n) { return fract(sin(n * 91.345 + 4.7) * 47453.545); }
      float wave(float x) { float i = floor(x), f = fract(x); return mix(luck(i), luck(i + 1.), f * f * (3. - 2. * f)); }
      vec3 mirrored(vec3 r) {
        float a = atan(r.z, r.x) * 9. + spot.x * .05 + spot.z * .05, h = r.y + spot.y * .003;
        vec3 c = mix(low, top, smoothstep(.0, .4, r.y));
        float puff = wave(a * .55 + 3.) * wave(a * 1.7 + r.y * 9.) * smoothstep(.12, .3, r.y) * (1. - smoothstep(.4, .75, r.y));
        c = mix(c, mix(low, vec3(dot(low, vec3(.33))), .5) * 1.25, puff * 1.2);
        float roofs = .05 + .13 * luck(floor(a * 1.3)), trees = .02 + .1 * wave(a * 2.2) + .025 * wave(a * 9.), soft = .012 + fwidth(h);
        float light = dot(low, vec3(.33));
        c = mix(c, mix(vec3(.5, .46, .41), vec3(.36, .33, .31), luck(floor(a * 1.3) + 9.)) * light, 1. - smoothstep(roofs - soft, roofs + soft, h));
        c = mix(c, vec3(.1, .15, .07) * light, .85 * (1. - smoothstep(trees - soft, trees + soft, h)));
        c = mix(c, vec3(.2, .19, .17) * light, 1. - smoothstep(-.22, -.05, h));
        return c * .8 + sunny * (1. - dusk) * (14. * smoothstep(.9994, .9999, dot(r, sunAt)) + .5 * pow(max(0., dot(r, sunAt)), 60.));
      }
` + sh.fragmentShader.replace("#include <color_fragment>", `#include <color_fragment>
      float id = sort2.x + floor(spot.y / ${(10 * FT).toFixed(4)}) * 37., half_ = at4.z * .5, sash = at4.z > 2.6 ? step(half_, at4.x) : 0.;
      bool frosted = sort2.y > .5;
      float reach = luck(id) < .22 ? 1.02 : mix(.2, .62, luck(id + .3));                // how far each curtain is drawn
      float side_ = min(at4.x, at4.z - at4.x), cloth = 1. - smoothstep(0., .05 + fwidth(side_), side_ - half_ * reach - .05 * sin(at4.y * 1.3 + id));
      float fold = .5 + .5 * sin(at4.x * (15. + 5. * luck(id + 5.)) + 1.2 * wave(at4.x * 3. + id) + .15 * at4.y);
      fold = mix(fold, .5, smoothstep(.1, .35, fwidth(at4.x)));
      float tone = luck(id + .7);
      vec3 weave = tone < .4 ? vec3(.74, .69, .6) : tone < .62 ? vec3(.62, .5, .38) : tone < .8 ? vec3(.5, .55, .57) : vec3(.55, .33, .27);
      if (frosted) { diffuseColor = vec4(.5, .56, .56, .9); cloth = 0.; }
      else {
        diffuseColor.rgb = mix(vec3(.035, .05, .055), weave * (.4 + .45 * fold) * mix(1., .72, at4.y / at4.w), cloth);
        diffuseColor.a = mix(mix(.62, .82, dusk), .95, cloth);
      }
      vec2 rim = min(at4.xy, at4.zw - at4.xy);
      diffuseColor.rgb *= .55 + .45 * smoothstep(0., .3, min(rim.x, rim.y));          // shade of the frame`)
      .replace("#include <emissivemap_fragment>", `#include <emissivemap_fragment>
      totalEmissiveRadiance *= luck(id + 2.) < .3 ? vec3(.06) : frosted ? vec3(.55) : mix(.35 + .5 * at4.y / at4.w, .45 + .5 * fold, cloth) * mix(vec3(1.), weave * 1.5, cloth) * (.75 + .5 * luck(id + 3.)) * smoothstep(0., .04, lights - .03 - .9 * luck(id + 1.7));`)
      .replace("#include <opaque_fragment>", `
      vec3 out_ = normalize(cameraPosition - spot), n_ = inverseTransformDirection(normal, viewMatrix);
      float bend = frosted ? 0. : 1., lean = id * 2. + sash;
      n_ = normalize(n_ + bend * (vec3(luck(lean) - .5, luck(lean + .4) - .5, luck(lean + .8) - .5) * .05 + .006 * vec3(sin(at4.y * 2.1 + id), sin(at4.x * 2.7 + id * 2.), sin(at4.y * 1.7 + at4.x))));
      float glance = 1. - max(0., dot(n_, out_)), shine = (frosted ? .05 : .17) + .78 * glance * glance * glance * glance * glance;
      vec3 r_ = reflect(-out_, n_);
      r_ = normalize(r_ + vec3(0., .16, 0.));                                          // the camera is mostly above: show some sky, not only ground
      vec3 back_ = frosted ? mix(low, top, .4) : mirrored(r_);
      float body = diffuseColor.a * (1. - shine);
      diffuseColor.a = body + shine;
      outgoingLight = (outgoingLight * body + back_ * shine) / diffuseColor.a;
      #include <opaque_fragment>`);
  };
}
function sunAt(hour) {
  const now = new Date(), day = Math.round((now - new Date(now.getFullYear(), 0, 0)) / 864e5), B = 2 * Math.PI * (day - 81) / 364;
  const equation = 9.87 * Math.sin(2 * B) - 7.53 * Math.cos(B) - 1.5 * Math.sin(B);
  const H = (hour + ((LON - 82.5) * 4 + equation) / 60 - 12) * Math.PI / 12;
  const D = 23.44 * Math.PI / 180 * Math.sin(2 * Math.PI * (284 + day) / 365);
  return sunDir.set(-Math.cos(D) * Math.sin(H),                                             // east
    Math.sin(LAT) * Math.sin(D) + Math.cos(LAT) * Math.cos(D) * Math.cos(H),                // up
    -(Math.cos(LAT) * Math.sin(D) - Math.sin(LAT) * Math.cos(D) * Math.cos(H)));            // south
}
const mix = (a, b, t) => new THREE.Color(a).lerp(new THREE.Color(b), t);
function setTime(hour) {
  const d = sunAt(hour), h = Math.asin(d.y) * 180 / Math.PI;
  let i = 0;
  while (i < LOOK.length - 2 && h > LOOK[i + 1].h) i++;
  const a = LOOK[i], b = LOOK[i + 1], t = Math.max(0, Math.min(1, (h - a.h) / (b.h - a.h)));
  const night = Math.max(0, Math.min(1, (3 - h) / 8)), css = c => "#" + c.getHexString();
  document.body.style.background = `linear-gradient(${css(mix(a.top, b.top, t))}, ${css(mix(a.low, b.low, t))} 70%)`;
  focus.sky(mix(a.top, b.top, t), mix(a.low, b.low, t));
  clouds.paint(mix(a.cloud, b.cloud, t), mix(a.under, b.under, t), a.thick + (b.thick - a.thick) * t);
  disc.visible = h > -3;
  disc.position.copy(d);
  disc.material.color.copy(mix(a.sun, b.sun, t));
  sky.top.value.copy(mix(a.top, b.top, t));
  sky.low.value.copy(mix(a.low, b.low, t));
  sky.sunny.value.copy(disc.material.color);
  sky.sunAt.value.copy(d);
  sky.dusk.value = night;
  if (h < -4) d.set(.45, .75, .5).normalize();            // moonlight
  else if (d.y < .07) { d.y = .07; d.normalize(); }
  sun.position.copy(sun.target.position).addScaledVector(d, 112);
  sun.color.copy(mix(a.sun, b.sun, t));
  sun.intensity = a.power + (b.power - a.power) * t;
  hemi.color.copy(mix(a.sky, b.sky, t));
  hemi.intensity = a.fill + (b.fill - a.fill) * t;
  ground.material.uniforms.tint.value.setHex(a.land, THREE.LinearSRGBColorSpace).lerp(new THREE.Color().setHex(b.land, THREE.LinearSRGBColorSpace), t);
  lightsDue = Math.max(0, Math.min(1, (2 - h) / 14));
  setLights(building && !room && !matchMedia("(prefers-reduced-motion: reduce)").matches ? lights.value : lightsDue);
  markMat.color.setRGB(.34 + .7 * night, .13 + .47 * night, .3 * night, THREE.SRGBColorSpace);
  shiny.forEach(([m, k]) => m.envMapIntensity = k * (1 - .88 * night));
  glow.forEach(([m, k]) => m.emissiveIntensity = lightsDue || lights.value ? k : 0);
  lamps.forEach(l => l.intensity = l.power0 * night);
  balcony.value = 2 * night;
  bulbs.material.color.copy(mix(0xd8d6d0, 0xffe2b0, night)).multiplyScalar(1 + 1.5 * night);
  const m = Math.round(hour * 60) % 1440, hh = Math.floor(m / 60);
  $("time").textContent = `${(hh + 11) % 12 + 1}:${String(m % 60).padStart(2, "0")} ${hh < 12 ? "am" : "pm"}`;
  $("clock").value = hour;
  $("clock").setAttribute("aria-valuetext", $("time").textContent);
  $("times").querySelectorAll("button").forEach(e => e.setAttribute("aria-pressed", Math.abs(e.dataset.h - hour) < .05));
  sun.shadow.normalBias = (LITE ? .1 : .04) + .11 * Math.max(0, 1 - Math.max(0, h) / 25);      // low light would stripe the walls
  shadowDue = dirty = true;
}
let playing = 0;                                          // hour shown while the day plays, 0 = stopped
function play(on) {
  const h = +$("clock").value;
  playing = on ? (h < 5.5 || h > 20.9 ? 5.5 : h) : 0;    // at night, start from the next sunrise
  $("play").classList.toggle("on", !!on);
  $("play").title = on ? "Stop" : "Play the day";
  $("play").setAttribute("aria-label", $("play").title);
}
$("clock").oninput = e => { play(false); setTime(+e.target.value); };
$("times").onclick = e => { const x = e.target.closest("button"); if (x) { play(false); setTime(+x.dataset.h); } };
$("play").onclick = () => { if (!playing) clouds.turn(); play(!playing); };

const mark = new THREE.Group();
// the chosen flat glows: whatever is drawn there gets brighter and warmer, with no colour laid over it
const markMat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, toneMapped: false, blending: THREE.CustomBlending,
  blendSrc: THREE.DstColorFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor });
mark.visible = false;                                     // until the building stands
outside.add(mark);

// floor 0 is the parking
const TARGET = orbit.target.clone(), LOW = at(W / 2, 14, 7);
const SIDES = { 1: [.45, 1], 2: [-.45, 1], 3: [-.7, -1] };       // the side each flat can be seen from
function select(f, n) {
  const was = floor;
  floor = f; flat = n;
  mark.children.forEach(m => m.geometry.dispose());
  mark.clear();
  const z = 10 * f;
  if (!f) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(W * FT, .06 * FT, 54 * FT), markMat);
    m.position.copy(at(W / 2, 27, .08));
    mark.add(m);
  } else for (const [x0, y0, x1, y1] of FLATS[n].boxes) {
    const m = new THREE.Mesh(new THREE.BoxGeometry((x1 - x0) * FT, 9.4 * FT, (y1 - y0) * FT), markMat);
    m.position.copy(at((x0 + x1) / 2, (y0 + y1) / 2, z + 4.6));
    mark.add(m);
  }
  $("floors").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.f === f));
  $("flats").querySelectorAll("button").forEach(b => {
    b.setAttribute("aria-pressed", +b.dataset.n === n);
    b.querySelector("b").textContent = `${f}0${b.dataset.n}`;
  });
  $("flats").hidden = $("enter").hidden = !f;
  $("parking").hidden = !!f;
  $("enter").title = `Look inside flat 10${n}`;
  $("enter").setAttribute("aria-label", $("enter").title);
  if (!f !== !was) { resize(); frame(SIDES[n]); }                 // go down to the parking, or back up
  $("note").textContent = !f ? "Vehicles are for representation." : f > 1 ? `The typical floor plan repeats, so ${f}0${n} is shown with the inside of flat 10${n}.` : "";
  dirty = true;
}
$("floors").innerHTML = `<button type="button" data-f="0" aria-label="Parking" title="Parking">P</button>` + Array.from({ length: FLOORS }, (_, i) => `<button type="button" data-f="${i + 1}" aria-label="Floor ${i + 1}">${i + 1}</button>`).join("");
$("flats").innerHTML = Object.entries(FLATS).map(([n, f]) => `<button type="button" data-n="${n}"><b></b><span>${f.area} sq ft</span></button>`).join("");
$("floors").onclick = e => { const b = e.target.closest("button"); if (b) select(+b.dataset.f, flat); };
$("flats").onclick = e => {
  const b = e.target.closest("button");
  if (!b) return;
  select(floor, +b.dataset.n);
  // turn to the side the chosen flat can be seen from
  frame(SIDES[flat]);
};
// "Inside" flies to the living room of the chosen flat: in at the big side window, or for flat 3 over the balcony
const DOORWAY = { 1: [W, 28.6, 1], 2: [0, 28.6, -1], 3: [-1.2, 39.3, -1] };      // plan feet, and which way is out
let flight = null, tour360 = null;
function enter() {
  const to = flat === 1 ? "tour-hall" : `10${flat}-hall`, n = `10${flat}`;
  const inNow = () => { if (location.hash === "#" + to) route(); else location.hash = to; };
  if (flight) return inNow();                              // pressed again: skip the flight
  if (!building || !tours[n] || matchMedia("(prefers-reduced-motion: reduce)").matches) return inNow();
  stopDrone();
  if (rise) endRise();
  openFlat(n);
  const h = +$("clock").value;
  setDark(h > 18.8 || h < 6);
  texture("hall").catch(() => {});                         // the photo loads on the way
  const [x, y, out] = DOORWAY[flat], z = floor * 10 + 5.2, mid = at(W / 2, y, 0);
  const near = at(x + out * 20, y, z + 1), a = cam.position.clone().sub(mid), b = near.clone().sub(mid);
  const turn0 = Math.atan2(a.z, a.x), ra = Math.hypot(a.x, a.z), rb = Math.hypot(b.x, b.z);
  let by = Math.atan2(b.z, b.x) - turn0;
  by = Math.atan2(Math.sin(by), Math.cos(by));             // the short way round the building
  const pts = [cam.position.clone()];
  for (let i = 1; i <= 8; i++) {
    const k = i / 8, r = ra + (rb - ra) * k, t = turn0 + by * k;
    pts.push(new THREE.Vector3(mid.x + r * Math.cos(t), a.y + (near.y - a.y) * k, mid.z + r * Math.sin(t)));
  }
  pts.push(at(x + out * 2.5, y, z));
  const path = new THREE.CatmullRomCurve3(pts, false, "centripetal");
  flight = { to: inNow, path, t: 0, time: 2.4 + .5 * Math.abs(by), from: orbit.target.clone(), look: at(x - out * 12, y, z), back: cam.position.clone(), near: cam.near };
  orbit.enabled = false;
  cam.near = .3;
  cam.updateProjectionMatrix();
  document.body.classList.add("flying");
}
const soft = t => t * t * (3 - 2 * t), gaze = new THREE.Vector3();
function fly(seconds) {
  const f = flight;
  if (f.t >= 1) return;                                    // waiting for the room
  f.t = Math.min(1, f.t + Math.min(.1, seconds) / f.time);
  f.path.getPointAt(soft(f.t), cam.position);
  cam.lookAt(gaze.lerpVectors(f.from, f.look, soft(Math.min(1, f.t * 1.5))));
  dirty = true;
  if (f.t > .9) $("fade").classList.add("on");
  if (f.t === 1) f.to();
}
function land() {                                         // the outside view is again as it was before the flight
  if (!flight) return;
  cam.position.copy(flight.back);
  orbit.target.copy(flight.from);
  cam.near = flight.near;
  cam.updateProjectionMatrix();
  flight = null;
  document.body.classList.remove("flying");
  orbit.enabled = !room;
  orbit.update();
  dirty = true;
}
$("enter").onclick = enter;

// Drone view: slowly round the building, rising and sinking, coming closer and moving away. A touch on the view ends it.
function stopDrone() {
  if (!tour360) return;
  tour360 = null;
  $("dronebtn").setAttribute("aria-pressed", false);
  $("dronebtn").title = "Drone view";
}
function drone(seconds) {
  const s = Math.min(.1, seconds), d = tour360;
  d.t += s;
  d.speed += (1 - d.speed) * Math.min(1, s * .8);          // sets off gently
  const far = whole();
  const p = cam.position.clone().sub(orbit.target), q = new THREE.Spherical().setFromVector3(p), k = Math.min(1, s * .7) * d.speed;
  q.theta += s * d.speed * 2 * Math.PI / 40;
  q.radius += (far * (1.02 + .1 * Math.cos(d.t * .31)) - q.radius) * k;
  q.phi += (Math.PI / 2 - .32 + .2 * Math.cos(d.t * .23) - q.phi) * k;
  orbit.target.lerp(TARGET, k);
  cam.position.setFromSpherical(q).add(orbit.target);
  dirty = true;
}
$("dronebtn").onclick = () => {
  if (tour360) return stopDrone();
  if (flight || room) return;
  glide = null;
  tour360 = { t: 0, speed: 0 };
  $("dronebtn").setAttribute("aria-pressed", true);
  $("dronebtn").title = "Stop the drone view";
};

// height at the bottom of the screen taken by the floating bars
// (the same while they are hidden, so the building stays where it is)
const covered = () => innerHeight - $("dock").getBoundingClientRect().top;

// far enough for the whole building (about 28 m x 22 m) to fit above the panel
function whole() {
  const f = innerHeight / 2 / Math.tan(cam.fov * Math.PI / 360);
  return Math.min(orbit.maxDistance, 1.1 * f * Math.max(28 / (innerHeight - covered() - 16), 22 / innerWidth) + 8);
}
// Zooming in goes to the chosen flat: the closer the camera, the more it looks at that floor. Zoomed out, at the whole building.
const HEART = { 1: [28.5, 20], 2: [15.4, 20], 3: [W / 2, 37] };      // where to look, plan feet, between the flat and the middle
const aimAt = new THREE.Vector3();
function closeUp(seconds) {
  if (!floor) return;
  const far = whole(), k = soft(Math.max(0, Math.min(1, (.94 - cam.position.distanceTo(orbit.target) / far) / .42)));
  aimAt.copy(TARGET).lerp(at(...HEART[flat], floor * 10 + 4.5), k).sub(orbit.target);
  if (aimAt.lengthSq() < 1e-5) return;
  aimAt.multiplyScalar(1 - Math.exp(-7 * Math.min(.1, seconds)));
  orbit.target.add(aimAt);
  cam.position.add(aimAt);                                // the same direction and distance, only moved along
  dirty = true;
}

// Moves the view to a side of the building, or down to the parking. It glides there, round the building and not through it.
let glide = null;                                         // { t, time, aim: [from, to], ball: [from, to], free } on the way
function frame([x, z] = [.45, 1], atOnce = false) {
  stopDrone();
  const aim = floor ? TARGET : LOW, d = floor ? new THREE.Vector3(x, .24, z).normalize().multiplyScalar(whole())
    : new THREE.Vector3(x < 0 ? -.4 : .4, .17, 1).normalize().multiplyScalar(innerWidth < innerHeight ? 36 : 25);      // close and low, always from the road
  const from = new THREE.Spherical().setFromVector3(cam.position.clone().sub(orbit.target)), to = new THREE.Spherical().setFromVector3(d);
  const by = Math.atan2(Math.sin(to.theta - from.theta), Math.cos(to.theta - from.theta));      // the short way round
  to.theta = from.theta + by;
  glide = { t: 0, time: 1.4 + .45 * Math.abs(by), aim: [orbit.target.clone(), aim.clone()], ball: [from, to], free: false };
  if (atOnce || matchMedia("(prefers-reduced-motion: reduce)").matches) glide.t = 1;
  shift(0);
  orbit.update();
}
const ball = new THREE.Spherical(), aimWas = new THREE.Vector3();
function shift(seconds) {
  const g = glide, [a, b] = g.ball;
  g.t = Math.min(1, g.t + Math.min(.05, seconds) / g.time);
  const k = soft(g.t), on = THREE.MathUtils.lerp;
  aimWas.copy(orbit.target);
  orbit.target.lerpVectors(...g.aim, k);
  if (g.free) cam.position.add(orbit.target).sub(aimWas);  // turned or zoomed by hand on the way: only the height goes on
  else cam.position.setFromSpherical(ball.set(on(a.radius, b.radius, k), on(a.phi, b.phi, k), on(a.theta, b.theta, k))).add(orbit.target);
  if (g.t === 1) glide = null;
  dirty = true;
}
const byHand = () => { if (glide) glide.free = true; };
orbit.addEventListener("start", byHand);

let building = null;
// On opening, the building goes up part by part: parking, floors 1 to 7, terrace. The tall frames of the front are one
// piece, so they are cut at the height reached.
// The vehicles come last, one after another.
const parked = [];                                        // for each vehicle: its place and the meshes it is made of
let coming = -1;                                          // how many have come, with the part of the next one; -1 = not yet
function showParked() {
  const m = new THREE.Matrix4(), p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
  parked.forEach(({ place, meshes }, n) => {
    const k = Math.max(1e-6, 1 - (1 - Math.max(0, Math.min(1, coming - n))) ** 3);
    place.decompose(p, q, s);
    m.compose(p, q, s.setScalar(k));
    meshes.forEach(([mesh, i]) => { mesh.setMatrixAt(i, m); mesh.instanceMatrix.needsUpdate = true; });
  });
  shadowDue = dirty = true;
}
function park(seconds) {
  coming = room || matchMedia("(prefers-reduced-motion: reduce)").matches ? parked.length : Math.min(parked.length, coming + Math.min(.12, seconds) / .16);
  showParked();
}
let rise = null;                                          // { parts, frames, i, t } while it goes up
function startRise() {
  const part = n => building.getObjectByName(n), names = ["Ground_Parking", ...Array.from({ length: FLOORS }, (_, i) => `Floor_${i + 1}`), "Terrace"];
  rise = { parts: names.map(part), frames: part("Elevation"), i: 0, t: -1 };
  if (room || matchMedia("(prefers-reduced-motion: reduce)").matches) return endRise();
  rise.frames.traverse(o => o.castShadow = false);
  rise.parts.forEach(p => p.scale.setScalar(1e-6));       // too small to see, but the graphics chip gets ready for all of it now
}
function endRise() {
  rise.parts.forEach(p => p.scale.set(1, /^Floor/.test(p.name) ? 1.001 : 1, 1));      // 3 mm overlap closes hairline gaps between floors
  rise.frames.traverse(o => o.castShadow = o.isMesh);
  grown.value = 1e3;
  bulbs.count = FLOORS * 3;
  tubes.visible = mark.visible = true;
  rise = null;
  coming = 0;
  shadowDue = dirty = true;
}
function grow(seconds) {
  if (room) return endRise();
  shadowDue = dirty = true;
  if (rise.t < 0) { rise.t = 0; return; }                 // the first picture is slow: start counting after it
  rise.t += Math.min(.12, seconds) / (rise.i ? .42 : .7);
  const p = rise.parts[rise.i], k = 1 - (1 - Math.min(1, rise.t)) ** 3, tall = rise.i > FLOORS ? 25 : 10;
  p.scale.set(1, Math.max(.001, k), 1);
  grown.value = (rise.i * 10 + tall * k) * FT;
  if (rise.t < 1) return;
  if (!rise.i) tubes.visible = true; else bulbs.count = Math.min(rise.i, FLOORS) * 3;
  rise.t = 1e-6;
  if (++rise.i === rise.parts.length) endRise();
}
new GLTFLoader().setRequestHeader({ "Cache-Control": "no-cache" }).load(file("vehicles.glb"), async g => {
  while (warming) await wait(20);                         // its own shaders would queue behind the others
  // a plain sky, bright horizon and dark ground for paint, glass and chrome to reflect
  const room = new THREE.Scene(), pmrem = new THREE.PMREMGenerator(renderer);
  room.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 24), new THREE.ShaderMaterial({ side: THREE.BackSide,
    vertexShader: "varying vec3 p; void main(){ p = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
    fragmentShader: "varying vec3 p; void main(){ float h = normalize(p).y; vec3 up = mix(vec3(1.15, 1.12, 1.05), vec3(.32, .52, .85), smoothstep(0., .55, h)); gl_FragColor = vec4(mix(vec3(.17, .15, .13), up, smoothstep(-.03, .03, h)), 1.); }" })));
  const all = new THREE.Group(), places = [];
  const env = pmrem.fromScene(room, .02).texture, up = new THREE.Vector3(0, 1, 0), one = new THREE.Vector3(1, 1, 1), done = {};
  for (const kind of new Set(VEHICLES.map(v => v[0]))) {
    const list = VEHICLES.filter(v => v[0] === kind);
    const spot = list.map(([, x, y, a, z]) => ({ place: new THREE.Matrix4().compose(at(x, y, z), new THREE.Quaternion().setFromAxisAngle(up, a), one), meshes: [] }));
    places.push(...spot);
    g.scene.getObjectByName(kind).traverse(o => {
      if (!o.isMesh) return;
      const paint = o.material.name === "Paint";
      if (!done[o.material.name]) {
        done[o.material.name] = o.material;
        o.material.envMap = env;
        shiny.push([o.material, { Paint: .75, Glass: .5 }[o.material.name] ?? 1]);
      }
      const mesh = new THREE.InstancedMesh(o.geometry, done[o.material.name], list.length);
      list.forEach(([, , , , , c], i) => {
        mesh.setMatrixAt(i, spot[i].place);
        spot[i].meshes.push([mesh, i]);
        if (paint) mesh.setColorAt(i, new THREE.Color(c));
      });
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.computeBoundingSphere();
      all.add(mesh);
    });
  }
  await focus.warm(all);
  parked.push(...places);
  outside.add(all);
  showParked();
  setTime(+$("clock").value);
}, undefined, () => console.warn("vehicles.glb could not be loaded"));
new GLTFLoader().setRequestHeader({ "Cache-Control": "no-cache" }).load(file("building.glb"), async g => {
  g.scene.traverse(o => {
    if (o.isMesh && o.material.name === "Glass") {
      let up = o;
      while (up && !/^Floor_\d$/.test(up.name)) up = up.parent;
      o.material = o.material.clone();
      panes(o.geometry);
      realGlass(o.material);
      o.material.emissive.set(0xffb763);
      glow.push([o.material, up ? [.75, .4, .65, .2, .7, .5, .3][up.name.slice(-1) - 1] : .3]);
    }
    if (!o.isMesh) return;
    if (o.material.name !== "Glass") balconyLit(o.material);
    o.castShadow = !o.material.transparent;
    o.receiveShadow = true;
  });
  await focus.warm(g.scene);
  building = g.scene;
  outside.add(building);
  startRise();
  setTime(+$("clock").value);
  $("status").classList.remove("wait");
  if (!room) $("status").textContent = "";
}, undefined, () => $("status").classList.remove("wait") || ($("status").textContent = "The building could not be loaded. Reload the page to try again."));

// a tap (not a drag) on the building picks the flat behind that point
const ray = new THREE.Raycaster();
let down = null;
function pick(e) {
  if (!building) return;
  const v = new THREE.Vector2(e.clientX / innerWidth * 2 - 1, 1 - e.clientY / innerHeight * 2);
  ray.setFromCamera(v, cam);
  const hit = ray.intersectObjects([building, hood], true)[0];
  if (!hit) return;
  const x = hit.point.x / FT, y = -hit.point.z / FT, f = Math.floor((hit.point.y / FT + .5) / 10);
  if (f === 0 && x > -1 && x < W + 1 && y > -1 && y < 55) { select(0, flat); return; }
  if (hood.children.includes(hit.object)) return;             // a neighbour's house or a tree is in front
  if (f >= 1 && f <= FLOORS) select(f, y > 34.3 ? 3 : x > W / 2 ? 1 : 2);
}

// ------------------------------------------------------------- inside tour
const inside = new THREE.Scene();
const eye = new THREE.PerspectiveCamera(75, 1, .1, 20);
const pano = new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, uniforms: { map: { value: null } },
  vertexShader: "varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
  fragmentShader: `uniform sampler2D map; varying vec3 d;
    void main(){ vec3 n = normalize(d);
      gl_FragColor = texture2D(map, vec2(atan(n.z, n.x) / 6.28318531 + .5, asin(clamp(n.y, -1., 1.)) / 3.14159265 + .5));
      #include <colorspace_fragment>
    }`,
});
inside.add(new THREE.Mesh(new THREE.SphereGeometry(5, 48, 24), pano));
let yaw = 0, pitch = 0, spots = [], ticket = 0;
const cache = new Map();

// a room of the flat shown now is written "kitchen", one of another flat "102/kitchen"
const place = to => to.includes("/") ? to.split("/") : [home, to];
const label = to => { const [f] = place(to); return !to.includes("/") ? rooms[to].name : f === "lobby" ? "Lobby" : `Flat ${f}`; };
let dark = false;                                        // rooms are shown at night
const photo = (to, night = dark) => { const [f, r] = place(to); return `pano/${f === "101" ? "" : f + "/"}${r}${night ? "_night" : ""}.jpg`; };
function texture(name) {
  const key = photo(name);
  if (!cache.has(key)) {
    // "no-cache" asks the server whether the photo changed, so a new render shows without clearing the cache
    const day = photo(name, false), get = k => fetch(file(k), { cache: "no-cache" });
    const p = get(key).then(r => r.ok || key === day ? r : get(day), e => { if (key === day) throw e; return get(day); }).then(async r => {      // no night photo: the day one
      if (!r.ok) throw r.status;
      const url = URL.createObjectURL(await r.blob());
      try { return await new THREE.TextureLoader().loadAsync(url); }
      finally { URL.revokeObjectURL(url); }
    }).then(t => {
      t.colorSpace = THREE.SRGBColorSpace;
      t.generateMipmaps = false;            // mipmaps would draw a line at the picture's seam
      t.minFilter = THREE.LinearFilter;
      return t;
    });
    p.catch(() => cache.delete(key));
    cache.set(key, p);
  }
  return cache.get(key);
}
// flat 101 is the mirror image of the plan coordinates in rooms.json
const east = x => home === "101" ? W - x : x;
const point = ([x, y, z]) => at(east(x), y, z);
const visit = to => { const [f, r] = place(to); location.hash = (f === "101" ? "tour-" : f + "-") + r; };
const wait = ms => new Promise(r => setTimeout(r, ms));

// height of the view in degrees; a room can ask for a wider one
const angle = () => Math.max(innerWidth < innerHeight ? 85 : 72, rooms[room]?.fov ?? 0);

async function go(name, stay = false) {                   // stay: same room by day or night, looking the same way
  const mine = ++ticket, r = rooms[name];
  $("fade").classList.add("on");
  $("status").textContent = "Loading…";
  let t;
  try { [t] = await Promise.all([texture(name), wait(250)]); }
  catch {
    if (mine !== ticket) return;
    land();
    $("fade").classList.remove("on");
    $("status").textContent = `${r.name} could not be loaded. Choose the room again to retry.`;
    return;
  }
  if (mine !== ticket) return;
  pano.uniforms.map.value = t;
  const o = point(r.eye);
  room = name;
  land();
  if (!stay) {
    const d = point(r.look).sub(o);
    yaw = Math.atan2(d.x, -d.z);
    pitch = Math.atan2(d.y, Math.hypot(d.x, d.z));
    eye.fov = angle();
    eye.updateProjectionMatrix();
  }
  $("spots").replaceChildren();
  spots = Object.entries(r.links).map(([to, p]) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label(to);
    b.onclick = () => visit(to);
    $("spots").append(b);
    return { b, dir: point(p).sub(o).normalize() };
  });
  $("room").textContent = r.name;
  $("walk").hidden = home !== "101" || !!window.FILES;    // the 3D flat is a page of its own, not in the one-file version
  $("walk").href = `walk.html${dark ? "?night" : ""}#${name}`;
  $("map").setAttribute("aria-label", `Floor plan. You are here: ${r.name}`);
  $("map").querySelectorAll("polygon").forEach(p => p.classList.toggle("here", p.dataset.r === name));
  $("rooms").querySelectorAll("button").forEach(b => {
    b.setAttribute("aria-current", b.dataset.r === name);
  });
  $("status").textContent = "";
  $("fade").classList.remove("on");
  show(true);
  $("rooms").querySelector("[aria-current=true]").scrollIntoView({ block: "nearest", inline: "center" });
  if (LITE) {                                            // a decoded photo takes 32 MB: a phone keeps this one and only downloads the next
    for (const n of [...cache.keys()]) if (n !== photo(name)) { cache.get(n).then(t => t.dispose()).catch(() => {}); cache.delete(n); }
    Object.keys(r.links).forEach(n => fetch(file(photo(n))).then(r => r.blob()).catch(() => {}));
  } else Object.keys(r.links).forEach(n => texture(n).catch(() => {}));      // next rooms open at once
}

// small floor plan of the flat: north is up, the wedge shows where you are looking. Wall lines from building.py, in plan feet of flat 102
const PLAN_2BHK = {
  hall: ["Living", [[0, 23.97], [18.83, 23.97], [18.83, 34.34], [0, 34.34]], [9.4, 29.9]],
  kitchen: ["Kitchen", [[0, 15.59], [10.56, 15.59], [10.56, 23.97], [0, 23.97]], [5.3, 22]],
  passage: ["", [[10.56, 10.56], [13.89, 10.56], [13.89, 14.94], [14.46, 14.94], [14.46, 23.97], [10.56, 23.97]]],
  bedroom_1: ["Bed 1", [[0, 4.03], [10.56, 4.03], [10.56, 15.59], [0, 15.59]], [4.2, 11.6]],
  balcony: ["Balcony", [[0, 0], [10.56, 0], [10.56, 4.03], [0, 4.03]], [5.3, -1.5]],
  bedroom_2: ["Bed 2", [[10.56, 0], [21.94, 0], [21.94, 10.56], [10.56, 10.56]], [17.6, 4]],
  attached_toilet: ["Toilet", [[13.89, 10.56], [21.94, 10.56], [21.94, 14.94], [13.89, 14.94]], [19.7, 12.3]],
  common_toilet: ["Toilet", [[14.46, 14.94], [18.83, 14.94], [18.83, 23.31], [14.46, 23.31]], [16.65, 21.2]],
};
const DOORS_2BHK = [[10.56, 12.2, 10.56, 15], [3.3, 4.03, 6.7, 4.03], [10.95, 10.56, 13.65, 10.56], [14.3, 10.56, 16.8, 10.56], [14.46, 15.3, 14.46, 17.8],
  [18.83, 30, 18.83, 33.4], [10.8, 23.97, 14.2, 23.97], [10.56, 15.9, 10.56, 23.7]];
const PLAN_103 = {
  hall: ["Living", [[3.77, 34.34], [18.83, 34.34], [18.83, 44.72], [3.77, 44.72]], [11.3, 39.2]],
  kitchen: ["Kitchen", [[17.94, 48.05], [27.31, 48.05], [27.31, 54.28], [17.94, 54.28]], [22.6, 51.8]],
  passage: ["", [[13.56, 44.72], [18.83, 44.72], [18.83, 42.72], [31.69, 42.72], [31.69, 46.55], [27.31, 46.55], [27.31, 48.05], [13.56, 48.05]]],
  bedroom_1: ["Bed 1", [[2, 44.72], [13.56, 44.72], [13.56, 54.28], [2, 54.28]], [7.2, 51.4]],
  balcony: ["Balcony", [[0, 34.34], [3.77, 34.34], [3.77, 44.72], [0, 44.72]], [3.1, 32.5]],
  bedroom_2: ["Bed 2", [[31.69, 42.72], [42.25, 42.72], [42.25, 54.28], [31.69, 54.28]], [37.4, 49.6]],
  attached_toilet: ["WC", [[13.56, 48.05], [17.94, 48.05], [17.94, 54.28], [13.56, 54.28]], [15.75, 52.2]],
  common_toilet: ["WC", [[27.31, 46.55], [31.69, 46.55], [31.69, 54.28], [27.31, 54.28]], [29.5, 52.2]],
};
const DOORS_103 = [[13.9, 44.72, 18.5, 44.72], [18.3, 48.05, 27, 48.05], [13.56, 45, 13.56, 47.8], [13.56, 48.4, 13.56, 50.9],
  [28, 46.55, 30.5, 46.55], [31.69, 43, 31.69, 45.9], [3.77, 36.3, 3.77, 42.3], [18.83, 38, 18.83, 41.4]];
const PLAN_LOBBY = {
  floor: ["Lobby", [[18.83, 28.5], [25.05, 28.5], [25.05, 34.34], [26, 34.34], [26, 42.72], [18.83, 42.72]], [22.2, 34.6]],
  "102/hall": ["102", [[11.5, 28.5], [18.83, 28.5], [18.83, 34.34], [11.5, 34.34]], [15.1, 31.4]],
  "103/hall": ["103", [[11.5, 34.34], [18.83, 34.34], [18.83, 42.72], [11.5, 42.72]], [15.1, 38.5]],
  "101/hall": ["101", [[25.05, 28.5], [32.4, 28.5], [32.4, 34.34], [25.05, 34.34]], [28.8, 31.4]],
  lift: ["Lift", [[18.83, 22.3], [25.05, 22.3], [25.05, 28.5], [18.83, 28.5]], [21.9, 25.4]],
  stairs: ["Stairs", [[26, 34.34], [39, 34.34], [39, 42.72], [26, 42.72]], [32.5, 38.5]],
};
const DOORS_LOBBY = [[18.83, 30, 18.83, 33.4], [18.83, 38, 18.83, 41.4], [25.05, 30, 25.05, 33.4], [20.4, 28.5, 23.5, 28.5], [26, 34.6, 26, 42.4]];
// for each flat: part of the plan shown, place of the N mark, entrance arrow (tip, and which way it points)
const MAPS = {
  101: [PLAN_2BHK, DOORS_2BHK, "21.2 -35.4 23.4 37.9", [23.2, 28.2], [24.3, 31.7, 1]],
  102: [PLAN_2BHK, DOORS_2BHK, "-.7 -35.4 23.4 37.9", [20.7, 28.2], [19.6, 31.7, -1]],
  103: [PLAN_103, DOORS_103, "-.7 -54.9 43.6 23.5", [26, 38], [19.8, 39.7, -1]],
  lobby: [PLAN_LOBBY, DOORS_LOBBY, "10.8 -43.4 28.9 21.8", [34, 26]],
};
function openFlat(n) {                                   // the room buttons and the map of flat n, or of the lobby
  if (home === n) return;
  home = n;
  rooms = tours[n];
  const others = n === "lobby" ? ["101/hall", "102/hall", "103/hall"] : [];
  $("rooms").innerHTML = [...Object.keys(rooms), ...others].map(k => `<button type="button" data-r="${k}">${label(k)}</button>`).join("");
  $("lobbybtn").hidden = n === "lobby";
  const [plan, doors, view, [nx, ny], arrow] = MAPS[n];
  $("map").setAttribute("viewBox", view);
  $("map").classList.toggle("wide", n === "103");
  $("map").classList.toggle("lobby", n === "lobby");
  $("map").innerHTML = Object.entries(plan).map(([r, [, p]]) => `<polygon${rooms[r] || r.includes("/") ? ` data-r="${r}"` : ""} points="${p.map(([x, y]) => `${east(x)},${-y}`).join(" ")}"/>`).join("")
    + doors.map(([a, b, c, e]) => `<line class="door" x1="${east(a)}" y1="${-b}" x2="${east(c)}" y2="${-e}"/>`).join("")
    + Object.values(plan).filter(p => p[2]).map(([t, , [x, y]]) => `<text x="${east(x)}" y="${.4 - y}">${t}</text>`).join("")
    + `<text x="${nx}" y="${1.8 - ny}">N</text><path d="M${nx} ${-1.6 - ny} l.8 2 h-1.6z" fill="#9c4a1c"/>`
    + (arrow ? `<path d="M${arrow[0]} ${-arrow[1]} l${-1.7 * arrow[2]} -.9 v1.8z" fill="#2a140c"/>` : "")
    + `<g id="me"><path d="M0 0 L-3.2 -4.6 A5.6 5.6 0 0 1 3.2 -4.6 Z"/><circle r=".75"/></g>`;
}
$("rooms").onclick = e => { const b = e.target.closest("button"); if (b) visit(b.dataset.r); };
$("lobbybtn").onclick = () => visit("lobby/floor");
$("map").onclick = e => { const p = e.target.closest("[data-r]"); if (p) visit(p.dataset.r); };
let mapOn = true;
const setDark = on => { dark = on; $("dark").setAttribute("aria-pressed", on); };
$("dark").onclick = () => { setDark(!dark); if (room) go(room, true); };
$("planbtn").onclick = () => {
  mapOn = !mapOn;
  $("maps").classList.toggle("shut", !mapOn);
  $("planbtn").setAttribute("aria-expanded", mapOn);
  $("planbtn").title = mapOn ? "Hide the map" : "Show the map";
  $("planbtn").setAttribute("aria-label", $("planbtn").title);
};

function show(tour) {
  document.body.classList.toggle("tour", tour);
  $("panel").hidden = $("sunbar").hidden = tour;
  $("tourbar").hidden = $("tourfoot").hidden = !tour;
  $("maps").hidden = !tour;
  orbit.enabled = !tour;
  if (tour) stopDrone();
  if (!tour) { room = null; land(); orbit.enabled = true; ticket++; spots = []; $("spots").replaceChildren(); $("fade").classList.remove("on"); if (building) $("status").textContent = ""; resize(); }
  dirty = true;
}
function route() {
  const [, n = "101", name] = location.hash.match(/^#(?:tour|(10[23]|lobby))-(\w+)$/) ?? [];
  if (name && Object.hasOwn(tours[n] ?? {}, name)) {
    if (!room) { const h = +$("clock").value; setDark(h > 18.8 || h < 6); }      // from the building: the time it is there
    openFlat(n);
    go(name);
  }
  else show(false);
}
$("back").onclick = () => location.hash = "building";
addEventListener("hashchange", route);

function turn(dx, dy) {
  yaw += dx;
  pitch = Math.max(-1.35, Math.min(1.35, pitch + dy));
  dirty = true;
}
function zoom(k) { eye.fov = Math.max(35, Math.min(90, eye.fov * k)); eye.updateProjectionMatrix(); dirty = true; }

const touches = new Map();
let gap = 0;
canvas.addEventListener("pointerdown", e => {
  if (flight) return;
  stopDrone();
  down = touches.size ? null : [e.clientX, e.clientY];
  touches.set(e.pointerId, [e.clientX, e.clientY]);
  gap = 0;
  if (room) canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointermove", e => {
  const old = touches.get(e.pointerId);
  if (!old) return;
  touches.set(e.pointerId, [e.clientX, e.clientY]);
  if (!room) return;
  if (touches.size === 2) {
    const [a, b] = [...touches.values()], g = Math.hypot(a[0] - b[0], a[1] - b[1]);
    if (gap) zoom(gap / g);
    gap = g;
  } else {
    const k = eye.fov * Math.PI / 180 / innerHeight;
    turn((old[0] - e.clientX) * k, (e.clientY - old[1]) * k);
  }
});
for (const n of ["pointerup", "pointercancel"]) canvas.addEventListener(n, e => {
  touches.delete(e.pointerId);
  if (n === "pointerup" && !room && down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6) pick(e);
  down = null;
});
canvas.addEventListener("wheel", e => { stopDrone(); if (room) { e.preventDefault(); zoom(e.deltaY > 0 ? 1.08 : .93); } }, { passive: false });
canvas.addEventListener("keydown", e => {
  const k = { ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, .1], ArrowDown: [0, -.1] }[e.key];
  if (!k) return;
  e.preventDefault();
  if (flight) return;
  stopDrone();
  if (room) turn(...k);
  else { byHand(); cam.position.sub(orbit.target).applyAxisAngle(new THREE.Vector3(0, 1, 0), k[0]).add(orbit.target); orbit.update(); dirty = true; }
});

// -------------------------------------------------------------------- location map
// web/map.json comes from location_map.py: metres from the building, x east, y south
const NAME_AT = { right: 'x="12" y="5"', left: 'x="-12" y="5" text-anchor="end"', up: 'y="-13" text-anchor="middle"', down: 'y="22" text-anchor="middle"' };
let area = null, mx = 0, my = 0, mpp = 1;                 // middle of the view in metres, and metres for one pixel
function aim() {
  const w = $("area").clientWidth, h = $("area").clientHeight, [x0, y0, x1, y1] = area.box;
  mpp = Math.max(.25, Math.min(mpp, (x1 - x0) / w, (y1 - y0) / h));                // never past the edge of the map
  mx = Math.max(x0 + w * mpp / 2, Math.min(x1 - w * mpp / 2, mx));
  my = Math.max(y0 + h * mpp / 2, Math.min(y1 - h * mpp / 2, my));
  $("area").setAttribute("viewBox", `${mx - w * mpp / 2} ${my - h * mpp / 2} ${w * mpp} ${h * mpp}`);
  $("area").querySelectorAll("[data-at]").forEach(g => g.setAttribute("transform", `translate(${g.dataset.at}) scale(${mpp})`));      // pins and names keep their size
}
function fit(ways) {                                     // the whole of these paths, with room for the names
  const xs = [], ys = [];
  for (const p of ways) { const b = p.getBBox(); xs.push(b.x, b.x + b.width); ys.push(b.y, b.y + b.height); }
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), w = $("area").clientWidth, h = $("area").clientHeight;
  mpp = Math.max((x1 - x0) / (w - 130), (y1 - y0) / (h - 120));
  mx = (x0 + x1) / 2;
  my = (y0 + y1) / 2 - 16 * mpp;
  aim();
}
let chosen = -1;
function choose(i) {                                     // the way from one place, or from all of them
  chosen = i;
  $("area").firstElementChild.classList.toggle("picked", i >= 0);
  $("area").querySelectorAll("[data-i]").forEach(e => e.classList.toggle("on", +e.dataset.i === i));
  $("places").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.i === i));
  const p = area.places[i];
  $("way").textContent = !$("sat").hidden ? SAT_NOTE : p ? `${p.name} to the building: about ${p.km} km by road.` : "Choose a place to see the way from there.";
  fit($("area").querySelectorAll(p ? ".way.on" : ".way"));
}
// Google's own free embed (Share > Embed a map): no key, no account. It is asked for only when someone presses Satellite.
const SAT = "https://www.google.com/maps/embed?pb=!1m17!1m12!1m3!1d1391.651614482952!2d73.82575!3d20.022583!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m2!1m1!2zMjDCsDAxJzIxLjMiTiA3M8KwNDknMzIuNyJF!5e1!3m2!1sen!2sin!4v1798786757340!5m2!1sen!2sin";
const SAT_NOTE = "Google satellite view. The pin shows our building.";
function satellite(on) {
  if (on && !navigator.onLine) { $("way").textContent = "The satellite view needs the internet."; return; }
  if (on && !$("sat").src) $("sat").src = SAT;
  $("sat").hidden = !on;
  $("places").style.visibility = on ? "hidden" : "";       // the ways are drawn on the road map only
  $("satbtn").setAttribute("aria-pressed", on);
  if (area) choose(chosen); else if (on) $("way").textContent = SAT_NOTE;
}
$("satbtn").onclick = () => satellite($("sat").hidden);
$("loc").addEventListener("close", () => satellite(false));
$("locbtn").onclick = async () => {
  $("loc").showModal();
  if (!area) {
    $("way").textContent = "Loading the map…";
    try { area = await fetch(file("map.json"), { cache: "no-cache" }).then(r => { if (!r.ok) throw r.status; return r.json(); }); }
    catch { $("way").textContent = "The map could not be loaded. Google Maps still works."; return; }
    $("area").innerHTML = "<g>" + Object.entries(area.layers).map(([k, d]) => `<path class="${k}" d="${d}"/>`).join("")
      + area.places.map((p, i) => `<path class="way" data-i="${i}" d="${p.path}"/>`).join("")
      + area.places.map((p, i) => `<g class="place" data-i="${i}" data-at="${p.x} ${p.y}"><circle r="7"/><text ${NAME_AT[p.side]}>${p.name}</text></g>`).join("")
      + `<g class="us" data-at="0 0"><path d="M0 0C-4-9-14-16-14-26a14 14 0 0 1 28 0C14-16 4-9 0 0z"/><circle cy="-26" r="5"/><text y="18">Our building</text></g></g>`;
    $("places").innerHTML = [["All", -1], ...area.places.map((p, i) => [p.name, i])].map(([t, i]) => `<button type="button" data-i="${i}">${t}</button>`).join("");
  }
  if ($("loc").open) choose(chosen);
};
// a phone starts from where you are by itself; on a computer Google leaves the start empty, so ask the browser where we are
$("gmaps").onclick = e => {
  if (matchMedia("(pointer: coarse)").matches || !navigator.geolocation) return;
  e.preventDefault();
  const url = $("gmaps").href, tab = open("", "_blank");      // opened now, or the browser would block it as a popup
  if (!tab) { location.href = url; return; }
  tab.opener = null;
  tab.document.body.textContent = "Finding your location…";
  $("way").textContent = "Allow location to get the way from where you are.";
  let gone = false;
  const go = from => { if (!gone) { gone = true; tab.location.replace(url + from); choose(chosen); } };
  setTimeout(go, 15000, "");                             // no answer: Google Maps asks for the start
  navigator.geolocation.getCurrentPosition(p => go(`&origin=${p.coords.latitude.toFixed(5)}%2C${p.coords.longitude.toFixed(5)}`), () => go(""),
    { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
};
$("locclose").onclick = () => $("loc").close();
$("loc").onclick = e => {                                // a click beside the popup closes it
  const b = $("loc").getBoundingClientRect();
  if (e.target === $("loc") && (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom)) $("loc").close();
};
$("places").onclick = e => { const b = e.target.closest("button"); if (b) { choose(+b.dataset.i); b.scrollIntoView({ block: "nearest", inline: "center" }); } };
$("loczoom").onclick = e => { const b = e.target.closest("button"); if (b && area) { mpp *= b.dataset.z; aim(); } };
const fingers = new Map();
let moved = 0;
function drag(e) {                                       // one finger moves the map, two fingers zoom it
  const old = fingers.get(e.pointerId);
  if (!old || !area) return;
  const other = [...fingers].find(([id]) => id !== e.pointerId)?.[1], now = [e.clientX, e.clientY];
  moved += Math.hypot(now[0] - old[0], now[1] - old[1]);
  if (other) closer(Math.hypot(old[0] - other[0], old[1] - other[1]) / Math.max(1, Math.hypot(now[0] - other[0], now[1] - other[1])), ...other);
  else { mx -= (now[0] - old[0]) * mpp; my -= (now[1] - old[1]) * mpp; aim(); }
  fingers.set(e.pointerId, now);
}
function closer(k, x, y) {                               // zoom by k; the point under x, y stays in place
  const b = $("area").getBoundingClientRect(), dx = x - b.left - b.width / 2, dy = y - b.top - b.height / 2, old = mpp;
  mpp *= k;
  aim();
  mx += dx * (old - mpp);
  my += dy * (old - mpp);
  aim();
}
$("area").addEventListener("pointerdown", e => { if (!fingers.size) moved = 0; fingers.set(e.pointerId, [e.clientX, e.clientY]); });
addEventListener("pointermove", drag);
for (const n of ["pointerup", "pointercancel"]) addEventListener(n, e => fingers.delete(e.pointerId));
$("area").addEventListener("click", e => { const p = e.target.closest(".place"); if (p && moved < 8) choose(+p.dataset.i); });
$("area").addEventListener("wheel", e => { e.preventDefault(); if (area) closer(e.deltaY > 0 ? 1.2 : 1 / 1.2, e.clientX, e.clientY); }, { passive: false });
addEventListener("resize", () => { if (area && $("loc").open) aim(); });

// -------------------------------------------------------------------- draw
const shrinks = [];                                       // animations of the last press
$("bars").onclick = () => {
  const off = document.body.classList.toggle("bare");
  $("bars").title = off ? "Show" : "Hide";
  $("bars").setAttribute("aria-label", off ? "Show the floating bars" : "Hide the floating bars");
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  // Hide: the buttons on both bars go one by one from the left, and the bars get shorter with them, until only the compass
  // and "Inside" are left. These line up beside this button and slide in behind it. What has passed the middle of the
  // button is cut off. Inside a flat the room bar and the map slide in whole. Show plays the same backwards.
  const begin = shrinks[0]?.playState === "running" ? shrinks[0].effect.getTiming().duration - shrinks[0].currentTime : 0;      // pressed again half way: turn back from there
  shrinks.forEach(x => x.cancel());
  shrinks.length = 0;
  const lead = room ? 0 : 640, time = lead + (room ? 720 : 620), steps = 60, pad = 8;
  const run = (el, frames) => {
    const x = el.animate(frames, { duration: time, direction: off ? "normal" : "reverse" });
    x.currentTime = begin;
    shrinks.push(x);
  };
  const box = $("bars").getBoundingClientRect(), slot = box.left + box.width / 2;
  const low = box.height > 80 ? 44 : box.height, middle = box.bottom - low / 2;      // on a phone the button is tall while the bars are shown
  run($("bars"), [{ scale: 1 }, { scale: 1, offset: .75 }, { scale: 1.12, offset: .92 }, { scale: 1 }]);      // it swallows them
  run($("note"), [{ opacity: 1, visibility: "visible" }, { opacity: 0, offset: .3 }, { opacity: 0 }]);
  const last = $("enter").hidden ? $("parking") : $("enter"), line = [];
  let edge = box.left - 4;                                 // where the next one waits in line
  for (const [el, stays] of room ? [[$("tourfoot")], [$("maps")]] : [[$("panel"), last], [$("sunbar"), $("compass")]]) {
    const r = el.getBoundingClientRect();
    if (!r.width) continue;
    let c = r;                                             // the part that is left at the end
    const cuts = [[0, 0]];                                 // moment, and how much of the left side is gone
    if (stays) {
      const q = stays.getBoundingClientRect();
      c = new DOMRect(q.left - pad, q.top - pad, q.width + 2 * pad, q.height + 2 * pad);
      const go = [...el.querySelectorAll("button, input, output")].filter(e => e !== stays && !e.closest("[hidden]"))
        .map(e => [e, e.getBoundingClientRect().left]).sort((m, n) => m[1] - n[1]);
      const each = .24, wait = (1 - each) / Math.max(1, go.length - 1);
      cuts.push([each * .4, 0]);
      go.forEach(([e], i) => {
        const from = i * wait * lead / time, to = (i * wait + each) * lead / time;
        run(e, [{ opacity: 1, scale: 1 }, { opacity: 1, scale: 1, offset: from }, { opacity: 0, scale: .3, offset: to }, { opacity: 0, scale: .3 }]);
        cuts.push([i * wait + each, Math.max(0, (go[i + 1]?.[1] - pad || c.left) - r.left)]);
      });
    }
    const m = new DOMMatrix(getComputedStyle(el).transform), k = Math.min(1, .8 * low / c.height);      // two of them are centred with a transform
    line.push({ el, r, c, m, k, edge, cuts });
    edge -= c.width * k + 6;
  }
  const way = slot - edge;
  for (const { el, r, c, m, k, edge, cuts } of line) run(el, Array.from({ length: steps + 1 }, (_, i) => {
    const now = i / steps * time, p = lead ? Math.min(1, now / lead) : 1, t = Math.max(0, (now - lead) / (time - lead));
    const f = soft(Math.min(1, t / .45)), size = 1 + (k - 1) * f, right = c.right + (edge - c.right) * f + Math.max(0, (t - .36) / .64) ** 1.6 * way;
    const x = right - c.width * size / 2, y = c.top + c.height / 2 + (middle - c.top - c.height / 2) * f;
    const ox = c.left + c.width / 2 - r.left - r.width / 2, oy = c.top + c.height / 2 - r.top - r.height / 2;
    const j = cuts.findIndex(q => q[0] >= p), [t1, x1] = cuts[j] ?? cuts.at(-1), [t0, x0] = cuts[j - 1] ?? [t1, x1];
    const left = t1 > t0 ? x0 + (x1 - x0) * (p - t0) / (t1 - t0) : x1, v = soft(Math.max(0, (p - .6) / .4));
    const side = (r.right - c.right) * v + (f < 1 ? 0 : Math.max(0, (right - slot) / size)), whole = !left && !side ? -40 : 0;      // -40 keeps the shadow
    return { translate: `${x - r.left - r.width / 2 + m.e * (1 - size) - size * ox}px ${y - r.top - r.height / 2 + m.f * (1 - size) - size * oy}px`, scale: size, visibility: "visible",
      clipPath: `inset(${(c.top - r.top) * v + whole}px ${Math.min(side, r.width) + whole}px ${(r.bottom - c.bottom) * v + whole}px ${left + whole}px round ${16 - whole}px)` };
  }));
};
function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  eye.aspect = cam.aspect = w / h;
  eye.fov = angle();
  // centre the building in the part of the screen the panel leaves free
  if (!$("panel").hidden) cam.setViewOffset(w, h, 0, covered() / 2, w, h);
  eye.updateProjectionMatrix();
  cam.updateProjectionMatrix();
  dirty = true;
}
addEventListener("resize", resize);

const v = new THREE.Vector3();
let last = 0, drawn = 0, slow = 0, count = 0;
focus.warm(outside);
const sharp = r => { if (renderer.getPixelRatio() !== r) renderer.setPixelRatio(r); };
renderer.setAnimationLoop(now => {
  if (playing && !room) {                      // the whole day in about 25 seconds, slower while the lights come on
    playing += Math.min(.1, (now - last) / 1000) * (lightsDue > 0 && lightsDue < 1 ? .3 : .8);
    clouds.move(Math.min(.1, (now - last) / 1000));
    if (playing >= 21) { play(false); setTime(21); } else setTime(playing);
  }
  if (rise) grow((now - last) / 1000);
  else if (coming >= 0 && coming < parked.length) park((now - last) / 1000);
  if (!room && lights.value !== lightsDue) {
    const step = Math.min(.1, (now - last) / 1000) / 3.5;
    setLights(lights.value + Math.max(-step, Math.min(step, lightsDue - lights.value)));
  }
  if (!room) streetLight(now);
  if (flight) fly((now - last) / 1000);
  else if (tour360 && !room) drone((now - last) / 1000);
  else if (glide && !room) shift((now - last) / 1000);
  else if (!room) closeUp((now - last) / 1000);
  last = now;
  if (!room && !flight) orbit.update();
  if (!dirty || !room && warming) return;                       // draw only when something changed: saves phone battery
  if (LITE && !room && building && !rise && coming >= parked.length) {          // average time per picture over a steady movement
    if (now - drawn > 400) slow = count = 0;
    else { slow += now - drawn; count++; }
    if (count === 40) {
      if (slow / count > 32 && fine > 1.2) { fine = Math.max(1.2, fine * .82); try { localStorage.setItem("fine", fine); } catch { /* storage is off */ } }
      slow = count = 0;
    }
  }
  drawn = now;
  dirty = false;
  if (!room) {
    disc.position.copy(cam.position).addScaledVector(sunAt(+$("clock").value), 280);
    clearView();
    if (shadowDue && now - shadowAt < (LITE ? 160 : 80)) dirty = true;
    else if (shadowDue) {
      renderer.shadowMap.needsUpdate = true;
      shadowDue = false;
      shadowAt = now;
    }
    const f = cam.getWorldDirection(new THREE.Vector3());
    $("needle").style.transform = `rotate(${-Math.atan2(f.x, -f.z)}rad)`;
    sharp(fine);
    focus.render();
    return;
  }
  sharp(FINE);
  eye.rotation.set(pitch, -yaw, 0, "YXZ");
  if (rooms[room]) $("me").setAttribute("transform", `translate(${east(rooms[room].eye[0])} ${-rooms[room].eye[1]}) rotate(${yaw * 180 / Math.PI})`);
  eye.updateMatrixWorld();
  renderer.render(inside, eye);
  for (const { b, dir } of spots) {
    v.copy(dir).multiplyScalar(5).project(eye);
    const on = v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1;
    b.style.visibility = on ? "visible" : "hidden";
    if (on) b.style.transform = `translate(${(v.x + 1) / 2 * innerWidth}px, ${(1 - v.y) / 2 * innerHeight}px) translate(-50%, -50%)`;
  }
});

setTime((Date.now() / 36e5 + 5.5) % 24);                  // open at the time it is now in Nashik (IST)
select(1, 1);
resize();
frame(undefined, true);
fetch(file("rooms.json"), { cache: "no-cache" }).then(r => { if (!r.ok) throw r.status; return r.json(); }).then(j => {
  tours = j;
  route();
}).catch(() => { $("enter").disabled = true; $("status").textContent = "The room list could not be loaded. Reload the page to try again."; });
// keeps the files on the device, so the next visit opens fast
if (location.protocol === "https:" && !window.FILES) navigator.serviceWorker?.register("sw.js").catch(() => {});
