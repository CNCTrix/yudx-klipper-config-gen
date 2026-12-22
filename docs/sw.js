// Service Worker for YUDX Klipper Config Gen - offline cache
const CACHE = 'yudx-config-gen-v1';
const SHELL = [
    './',
    './index.html',
    './app.js',
    './styles.css',
    './data/printers.json',
    './data/boards.json',
    './data/probes.json',
    './data/flags.json',
    './yudxcfg/__init__.py',
    './yudxcfg/flags.py',
    './yudxcfg/model.py',
    './yudxcfg/render.py',
    './yudxcfg/validate.py',
    './yudxcfg/generate.py',
];

self.addEventListener('install', (event) => {
    event.waitUntil(
        caches.open(CACHE).then((cache) => cache.addAll(SHELL))
    );
});

self.addEventListener('fetch', (event) => {
    event.respondWith(
        caches.match(event.request).then((response) => {
            return response || fetch(event.request);
        })
    );
});