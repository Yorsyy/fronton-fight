/* FRIENDS COMBAT: guarda el juego en el móvil para que abra rápido y también sin conexión.
   - La página: antes de usar la guardada pregunta por version.txt (unos pocos bytes). Si hay versión nueva, se baja entera:
     nadie se queda jugando a una versión vieja mientras tenga internet.
   - Audio, mapas e iconos: sale lo guardado al momento y, por detrás, se comprueba una vez si ha cambiado.
   - Lo demás (sala, nube, la hora) pasa de largo, sin tocarlo. */
const BOX = 'friends-combat', PAGE = self.registration.scope, VER = PAGE + 'version.txt', WAIT = 2500;
const seen = new Set();

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

async function latest() {                                    // versión publicada, o '' si no hay red
  const stop = new AbortController(), t = setTimeout(() => stop.abort(), WAIT);
  try { const r = await fetch(VER + '?t=' + Date.now(), { cache: 'no-store', signal: stop.signal }); return r.ok ? (await r.text()).trim().slice(0, 12) : ''; }
  catch (err) { return ''; } finally { clearTimeout(t); }
}
async function keep(res) {                                   // se guarda con la versión que lleva escrita dentro
  try {
    const text = await res.text(), v = (text.match(/\n  version: (\d+), /) || [])[1];
    if (!v || !text.trimEnd().endsWith('</html>')) return;    // a medias no se guarda
    const box = await caches.open(BOX);
    await box.put(PAGE, new Response(text, { headers: { 'Content-Type': 'text/html; charset=utf-8', 'X-Game': v } }));
  } catch (err) { /* sin sitio: se juega igual, sin guardar */ }
}
async function page(e) {
  const box = await caches.open(BOX), had = await box.match(PAGE), now = await latest();
  if (had && (!now || had.headers.get('X-Game') === now)) return had;
  try {
    const res = await fetch(PAGE, { cache: 'no-cache' });
    if (res.ok) e.waitUntil(keep(res.clone())); else if (had) return had;
    return res;
  } catch (err) { if (had) return had; throw err; }
}
async function file(e) {
  const box = await caches.open(BOX), url = e.request.url.split(/[?#]/)[0], had = await box.match(url);
  const load = async () => {
    const res = await fetch(url, { cache: 'no-cache' });
    if (res.status === 200) { seen.add(url); await box.put(url, res.clone()).catch(() => {}); }
    return res;
  };
  if (!had) return load();
  if (!seen.has(url)) { seen.add(url); e.waitUntil(load().catch(() => seen.delete(url))); }
  return had;
}
self.addEventListener('fetch', e => {
  const r = e.request, url = r.url.split(/[?#]/)[0];
  if (r.method !== 'GET' || !url.startsWith(PAGE)) return;
  const path = url.slice(PAGE.length);
  if (r.mode === 'navigate' && (path === '' || path === 'index.html')) e.respondWith(page(e));
  else if (/^(audio|maps|icons)\//.test(path) && !r.headers.has('range')) e.respondWith(file(e));
});
self.addEventListener('message', e => {                      // la primera visita no pasa por aquí: se guarda después, con calma
  if (e.data !== 'keep') return;
  e.waitUntil((async () => {
    const box = await caches.open(BOX), had = await box.match(PAGE), now = await latest();
    if (!now || had && had.headers.get('X-Game') === now) return;
    const res = await fetch(PAGE); if (res.ok) await keep(res);
  })().catch(() => {}));
});
