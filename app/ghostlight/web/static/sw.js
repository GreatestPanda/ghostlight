// Keeps the pages themselves, and the last copy of two things: the building at a glance and the day's jobs.
// Papers, answers and anything else are never kept on the phone.
const KEEP = 'ghostlight-1', SHELL = ['/', '/static/look.css', '/static/app.js', '/static/scene.js', '/static/parts.js', '/static/rooms.js', '/static/fonts/atkinson-hyperlegible-next-400.woff2', '/static/fonts/atkinson-hyperlegible-next-600.woff2', '/static/fonts/atkinson-hyperlegible-next-700.woff2', '/static/fonts/atkinson-hyperlegible-mono-400.woff2', '/static/fonts/josefin-sans-600.woff2'];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(KEEP).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== KEEP).map((x) => caches.delete(x)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url), last = ['/now', '/today'].includes(u.pathname);
  if (e.request.method !== 'GET' || u.origin !== location.origin || !(last || SHELL.includes(u.pathname))) return;
  e.respondWith((async () => {
    const c = await caches.open(KEEP);
    try {
      const r = await fetch(e.request);
      if (r.ok) c.put(u.pathname, r.clone());
      return r;
    } catch (err) {
      const old = await c.match(u.pathname);
      if (!old) throw err;
      return last ? new Response(JSON.stringify({ ...(await old.json()), stale: true }), { headers: { 'Content-Type': 'application/json' } }) : old;
    }
  })());
});
