/* Offline cache. Bump VERSION whenever app files change. */
const VERSION = "v10";
const SHELL = [
  "./", "index.html", "manifest.webmanifest", "icons/icon.svg",
  "css/tokens.css", "css/app.css",
  "js/app.js", "js/router.js", "js/store.js", "js/storage.js", "js/srs.js", "js/audio.js", "js/fx.js",
  "js/views/letters.js", "js/views/words.js", "js/views/wrong.js", "js/views/me.js",
  "data/letters.json", "data/words.json",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open("shell-" + VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("shell-") && k !== "shell-" + VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  // Audio, pictures + fonts: cache on first use, then serve offline forever.
  if (url.pathname.includes("/audio/") || url.pathname.includes("/images/") || url.host.includes("fonts.g")) {
    e.respondWith(
      caches.open("media").then(async (c) => {
        const hit = await c.match(e.request);
        if (hit) return hit;
        const res = await fetch(e.request);
        if (res.ok || res.type === "opaque") c.put(e.request, res.clone());
        return res;
      })
    );
    return;
  }
  // App shell: network first (so edits show up), cache as fallback.
  if (url.origin === location.origin) {
    e.respondWith(
      // no-cache: always revalidate with the server (cheap 304s), never a stale HTTP-cache copy.
      fetch(e.request, { cache: "no-cache" })
        .then((res) => { const copy = res.clone(); caches.open("shell-" + VERSION).then((c) => c.put(e.request, copy)); return res; })
        .catch(() => caches.match(e.request, { ignoreSearch: true }))
    );
  }
});
