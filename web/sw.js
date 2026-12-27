// Red primero; la copia guardada permite abrir la app sin internet.
const CACHE = 'remote-mouse-v2';
const FILES = ['./', 'manifest.webmanifest', 'icon.png', 'icon-512.png', 'icon-square.png', 'icon-maskable.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES))));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).then(response => {
    if (response.ok) { const copy = response.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
    return response;
  }).catch(() => caches.match(e.request, {ignoreSearch: true})));
});
