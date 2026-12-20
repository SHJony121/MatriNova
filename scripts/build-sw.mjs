import { readFile, readdir, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
const files = await readdir("dist/assets");
const audio = (await readdir("dist/audio")).filter((f) => f.endsWith(".mp3"));
const assets = [
  "/",
  "/index.html",
  "/icon.svg",
  "/icon-192.png",
  "/icon-512.png",
  "/manifest.webmanifest",
  ...files.map((f) => "/assets/" + f),
  ...audio.map((f) => "/audio/" + f),
];
const hash = createHash("sha256").update(JSON.stringify(assets));
// Audio names carry no content hash, so a new recording must change the version itself.
for (const f of audio) hash.update(await readFile("dist/audio/" + f));
const version = hash.digest("hex").slice(0, 12);
// Vite sets Vary: Origin; same-origin script requests can differ from
// precache requests. Normalize immutable app assets and ignore that header.
await writeFile(
  "dist/sw.js",
  `const CACHE='matrinova-${version}';const ASSETS=${JSON.stringify(assets)};
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('matrinova-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{const url=new URL(event.request.url);if(event.request.method!=='GET'||url.origin!==self.location.origin||url.pathname.startsWith('/api/'))return;
if(event.request.mode==='navigate'){event.respondWith(fetch(event.request).catch(()=>caches.open(CACHE).then(cache=>cache.match('/index.html',{ignoreVary:true}))));return;}
if(ASSETS.includes(url.pathname))event.respondWith(caches.open(CACHE).then(cache=>cache.match(url.pathname,{ignoreVary:true})).then(cached=>cached||fetch(event.request)));});`,
);
