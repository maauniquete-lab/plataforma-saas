/// <reference lib="webworker" />
// Service worker: guarda el armazón de la app para abrir sin conexión. La API nunca se guarda en caché.
const sw = self as unknown as ServiceWorkerGlobalScope;
const CACHE = "checar-v1";
const ARMAZON = ["/checar/", "/checar/manifest.webmanifest"];

sw.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ARMAZON)).then(() => sw.skipWaiting()));
});

sw.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((claves) => Promise.all(claves.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => sw.clients.claim()),
  );
});

sw.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || !url.pathname.startsWith("/checar/")) return;
  // Red primero (para recibir versiones nuevas); caché si no hay conexión.
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        const copia = r.clone();
        if (r.ok) caches.open(CACHE).then((c) => c.put(e.request, copia));
        return r;
      })
      .catch(async () => (await caches.match(e.request)) ?? (await caches.match("/checar/")) ?? Response.error()),
  );
});
