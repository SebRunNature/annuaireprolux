/* Service worker d'Annuaire Pro Luxembourg.
   Pages : réseau d'abord (contenu toujours à jour), repli sur la dernière page vue, puis sur /offline.html.
   Fichiers statiques (CSS, JS, images du site) : copie en cache, rafraîchie en arrière-plan.
   Rien d'autre n'est mis en cache : ni les milliers de fiches à l'avance, ni les données de recherche. */
const V = "apl-__V__";
const BASE = "__BASE__";
const PRECACHE = [BASE + "/offline/", BASE + "/logo-annuaire-pro-luxembourg.png", BASE + "/icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(V).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("apl-") && k !== V).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET") return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  if (/\.json$/.test(u.pathname) && !/manifest/.test(u.pathname)) return; // search.json, appel.json : toujours frais

  if (r.mode === "navigate") {
    e.respondWith(
      fetch(r).then((resp) => {
        if (resp.ok) { const copy = resp.clone(); caches.open(V).then((c) => c.put(r, copy)); }
        return resp;
      }).catch(() => caches.match(r).then((m) => m || caches.match(BASE + "/offline/")))
    );
    return;
  }

  if (/\.(css|js|png|svg|webp|ico|woff2?)$/.test(u.pathname)) {
    e.respondWith(
      caches.match(r).then((m) => {
        const net = fetch(r).then((resp) => {
          if (resp.ok) { const copy = resp.clone(); caches.open(V).then((c) => c.put(r, copy)); }
          return resp;
        }).catch(() => m);
        return m || net;
      })
    );
  }
});
