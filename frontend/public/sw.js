const CACHE_NAME = "agrisaathi-v1";
const APP_SHELL = ["/", "/index.html", "/manifest.webmanifest", "/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "CLEAR_AUTH_CACHE") {
    caches.delete(CACHE_NAME);
  }
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;
  // Never cache authentication responses
  if (url.pathname.startsWith("/api/v1/auth/")) return;

  if (url.pathname.startsWith("/api/v1/")) {
    // Network-first for read-only data (cards, prices, weather), fallback to cache when offline
    if (
      url.pathname.startsWith("/api/v1/recommendations") ||
      url.pathname.startsWith("/api/v1/prices") ||
      url.pathname.startsWith("/api/v1/weather")
    ) {
      event.respondWith(
        fetch(event.request)
          .then((resp) => {
            if (resp.ok) {
              const copy = resp.clone();
              caches.open(CACHE_NAME).then((c) => c.put(event.request, copy));
            }
            return resp;
          })
          .catch(() => caches.match(event.request))
      );
    }
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cached) => cached || fetch(event.request))
  );
});
