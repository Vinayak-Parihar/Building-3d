// Runs the neighbourhood part of web/app.js outside a browser and writes its shapes for Blender (metres, z up).
import * as THREE from "../web/lib/three.module.min.js";
import fs from "fs";
const here = f => new URL(f, import.meta.url);
const src = fs.readFileSync(here("../web/app.js"), "utf8").replace(/\r\n/g, "\n");
const a = src.indexOf("const hood = new THREE.Group();"), b = src.indexOf("const aims = [], lowAims");
if (a < 0 || b < 0) throw "neighbourhood not found in app.js";
const ctx = new Proxy({}, { get: () => () => ({ addColorStop() {} }), set: () => true });
const document = { createElement: () => ({ getContext: () => ctx }) };
const FT = .3048, W = 43.875, at = (x, y, z) => new THREE.Vector3(x * FT, z * FT, -y * FT), outside = { add() {} };
const { hood, VEHICLES, ROAD, FOOTPATH } = new Function("THREE", "document", "FT", "W", "at", "outside", "LITE", src.slice(a, b) + "\nreturn { hood, VEHICLES, ROAD, FOOTPATH };")(THREE, document, FT, W, at, outside, false);
const out = [];
for (const m of hood.children) {
  if (!m.isInstancedMesh) continue;
  const g = m.geometry, idx = g.index ? [...g.index.array] : [...Array(g.attributes.position.count).keys()];
  out.push({ kind: g.type, pos: [...g.attributes.position.array], uv: [...g.attributes.uv.array], idx, n: m.count,
    mat: [...m.instanceMatrix.array].map(v => +v.toFixed(4)), col: [...m.instanceColor.array].map(v => +v.toFixed(4)) });
}
fs.writeFileSync(here("hood.json"), JSON.stringify(out));
fs.writeFileSync(here("vehicles.json"), JSON.stringify(VEHICLES.map(v => [...v.slice(0, 5), new THREE.Color(v[5]).toArray()])));
fs.writeFileSync(here("street.json"), JSON.stringify({ ROAD, FOOTPATH }));
console.log(out.map(o => o.kind + " " + o.n).join(", "));
