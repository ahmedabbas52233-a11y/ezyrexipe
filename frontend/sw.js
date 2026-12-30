// Service worker: the app shell works offline; recipes you have opened are served from cache
// when the network is down. Bump VERSION to invalidate everything on deploy.
const VERSION = 'v2';
const SHELL = `ezyrexipe-shell-${VERSION}`;
const API = `ezyrexipe-api-${VERSION}`;
const IMAGES = `ezyrexipe-img-${VERSION}`;
const KEEP = new Set([SHELL, API, IMAGES]);

const SHELL_FILES = [
  './', 'index.html', 'manifest.webmanifest', 'css/styles.css',
  'js/theme-init.js', 'js/main.js', 'js/api.js', 'js/store.js', 'js/dom.js', 'js/views.js',
  'js/recipe.js', 'js/cook.js', 'js/timer.js', 'js/panels.js', 'js/measure.js',
  'icons/favicon.svg', 'icons/icon-192.png', 'icons/icon-512.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL).then((cache) => cache.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => !KEEP.has(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

const offlineJson = () =>
  new Response(JSON.stringify({ detail: 'You are offline.' }), { status: 503, headers: { 'Content-Type': 'application/json' } });

async function networkFirst(request, cacheName) {
  const cache = await caches.open(cacheName);
  try {
    const response = await fetch(request);
    if (response.ok) cache.put(request, response.clone());
    return response;
  } catch {
    return (await cache.match(request)) ?? offlineJson();
  }
}

async function staleWhileRevalidate(request) {
  const cache = await caches.open(SHELL);
  const cached = await cache.match(request);
  const refresh = fetch(request)
    .then((response) => {
      if (response.ok) cache.put(request, response.clone());
      return response;
    })
    .catch(() => undefined);
  return cached ?? (await refresh) ?? (await cache.match('index.html')) ?? Response.error();
}

async function cacheFirstImage(request) {
  const cache = await caches.open(IMAGES);
  const cached = await cache.match(request);
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response.ok || response.type === 'opaque') {
      cache.put(request, response.clone());
      const keys = await cache.keys();
      if (keys.length > 150) await Promise.all(keys.slice(0, keys.length - 150).map((k) => cache.delete(k)));
    }
    return response;
  } catch {
    return Response.error();
  }
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);

  if (url.origin === self.location.origin) {
    if (url.pathname.includes('/api/')) {
      if (/\/api\/(random|health)$/.test(url.pathname)) return; // never cache these
      event.respondWith(url.pathname.endsWith('/api/image') ? cacheFirstImage(request) : networkFirst(request, API));
    } else {
      event.respondWith(staleWhileRevalidate(request));
    }
  } else if (request.destination === 'image') {
    event.respondWith(cacheFirstImage(request));
  }
});
