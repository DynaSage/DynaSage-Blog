// This blog had a PWA offline page registered years ago (back when it still used the "DopeSatan"
// branding, before the DynaSage theme). That old service worker is still installed in some
// visitors' browsers and keeps serving its stale cached /offline.html on any network hiccup —
// an old blue page with a "Retry" link to the old domain, dopesatan.in. It could never update
// itself, because its precache list included /offline.html, which no longer exists, so every
// install attempt failed and the browser kept the years-old version forever.
//
// This file replaces it with a no-op "kill switch": any browser still running the old worker
// will fetch this (new bytes = triggers an update), install it, then immediately unregister
// itself, clear every cache this origin owns, and reload any open tab. After that, the site is
// no longer controlled by any service worker and loads normally, like any other page.
self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.map((k) => caches.delete(k)));
    await self.registration.unregister();
    const clientList = await self.clients.matchAll({ type: 'window' });
    clientList.forEach((client) => client.navigate(client.url));
  })());
});
