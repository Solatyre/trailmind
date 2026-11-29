// Offline-first PWA Service Worker for TrailMind. Zero external network requests.
const CACHE = 'trailmind-shell-v11';
const SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icon.svg',
  './css/app.css',
  './js/api.js',
  './js/app.js',
  './js/companion.js',
  './js/confetti.js',
  './js/dom.js',
  './js/icons.js',
  './js/mindmap.js',
  './js/modals.js',
  './js/store.js',
  './js/ui.js',
  './js/views.js',
  './js/voice.js',
];

self.addEventListener('install', (ev) => {
  ev.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (ev) => {
  ev.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (ev) => {
  const url = new URL(ev.request.url);
  if (url.origin !== self.location.origin) return;
  if (ev.request.method !== 'GET' || url.pathname.startsWith('/api/')) return;
  ev.respondWith(
    fetch(ev.request)
      .then((res) => {
        if (res.ok) {
          const clone = res.clone();
          caches.open(CACHE).then((c) => c.put(ev.request, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(ev.request).then((hit) => hit || caches.match('./index.html'))),
  );
});
