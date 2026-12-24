/* Offline shell for the guided YUDX form.
 *
 * The generator itself runs in Pyodide, which is fetched from a versioned CDN
 * URL. The first online visit caches the page, the catalogs and the Python
 * sources; Pyodide and its assets are cached as they are fetched. After that the
 * form opens without a network. Same-origin files are network-first so editing
 * the form still updates, with the cache as the offline fallback; CDN URLs are
 * cache-first because the pinned version never changes.
 */

const CACHE = 'yudx-form-v1';

const SHELL = [
  './index.html',
  './styles.css',
  './app.js',
  './data/printers.json',
  './data/motion_motors.json',
  './data/boards.json',
  './data/can_adapters.json',
  './data/probes.json',
  './data/mains.json',
  './data/thermistors.json',
  './data/flags.json',
  './chat-knowledge.json',
  './generate.py',
  './yudxcfg/__init__.py',
  './yudxcfg/flags.py',
  './yudxcfg/model.py',
  './yudxcfg/render.py',
  './yudxcfg/validate.py',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  const sameOrigin = url.origin === self.location.origin;
  const pyodideAsset = url.hostname === 'cdn.jsdelivr.net';
  if (!sameOrigin && !pyodideAsset) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const cached = await cache.match(request);
    if (!sameOrigin && cached) return cached;
    try {
      const response = await fetch(request);
      if (response.ok) cache.put(request, response.clone());
      return response;
    } catch (error) {
      if (cached) return cached;
      if (request.mode === 'navigate') {
        const fallback = await cache.match('./index.html');
        if (fallback) return fallback;
      }
      throw error;
    }
  })());
});
