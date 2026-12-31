// The offline page: when a page can't be loaded, readers see /offline.html instead of the browser's error.
// Nothing else is saved. Pages always come from the network, so nobody gets stuck on an old version.
//
// layouts/baseof.html loads this file as /serviceworker.js?v=<hash of offline.html>, so a changed offline page
// is saved again by itself. FILES must match what offline.html uses.
//
// Keep this file's name and place. Years ago (as "DopeSatan") the blog had a worker here that showed an old
// blue page linking to dopesatan.in. Browsers that still have it look for updates at this address: this file
// replaces it, deletes what it saved and reloads the tabs it controlled.
const CACHE = 'offline-' + (new URL(self.location).searchParams.get('v') || '0');
const PAGE = '/offline.html';
const FILES = [PAGE, '/brand/android-icon-192x192.png?offline', '/fonts/google-sans-latin-normal.woff2?offline'];

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: 'reload' })))));
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const old = (await caches.keys()).filter((k) => k !== CACHE);
    await Promise.all(old.map((k) => caches.delete(k)));
    // the browser asks for the page while this worker is still starting: no delay for readers
    if (self.registration.navigationPreload) await self.registration.navigationPreload.enable();
    await self.clients.claim();
    if (old.some((k) => !k.startsWith('offline-'))) {
      const tabs = await self.clients.matchAll({ type: 'window' });
      tabs.forEach((tab) => tab.navigate(tab.url).catch(() => {}));
    }
  })());
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (request.mode === 'navigate' && request.destination === 'document') {
    event.respondWith((async () => {
      try {
        return (await event.preloadResponse) || (await fetch(request));
      } catch (e) {
        return (await caches.match(PAGE)) || Response.error();
      }
    })());
  } else if (url.search === '?offline' && FILES.includes(url.pathname + url.search)) {
    event.respondWith(caches.match(url.pathname + url.search).then((r) => r || fetch(request)));
  }
});
