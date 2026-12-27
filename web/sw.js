// Keeps the demo's files on the device. The page and its code are asked from the server first, so changes show at once.
// The 3D models, room photos and library open from the device and are refreshed in the background for the next visit.
const NAME = "building-3d";
const CORE = ["./", "style.css", "app.js", "rooms.json", "map.json", "building.glb", "vehicles.glb", "lib/three.module.min.js",
  "lib/loaders/GLTFLoader.js", "lib/controls/OrbitControls.js", "lib/utils/BufferGeometryUtils.js"];      // room photos are kept as they are opened
self.addEventListener("install", e => {
  self.skipWaiting();
  e.waitUntil(caches.open(NAME).then(c => Promise.allSettled(CORE.map(f => c.add(f)))));
});
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const key = url.origin + url.pathname, big = /\.(glb|jpg)$|\/lib\//.test(url.pathname);
  const fresh = fetch(key, { cache: "no-cache" }).then(async r => {
    if (r.ok) await (await caches.open(NAME)).put(key, r.clone()).catch(() => {});      // a full device still shows the page
    return r;
  });
  const kept = () => caches.open(NAME).then(c => c.match(key));
  if (big) {
    e.waitUntil(fresh.catch(() => {}));
    e.respondWith(kept().then(r => r || fresh));
  } else e.respondWith(fresh.catch(async err => { const r = await kept(); if (r) return r; throw err; }));
});
