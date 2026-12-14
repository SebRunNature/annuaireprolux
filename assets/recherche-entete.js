// Recherche dans l'en-tête (pages autres que l'accueil) : suggestions à partir de search.json,
// chargé seulement au premier clic dans le champ.
(function () {
  var form = document.querySelector(".hsearch");
  if (!form) return;
  var q = form.querySelector("input[type=search]");
  var list = form.querySelector(".hs-list");
  var data = null, loading = false, actif = -1;

  function charger(cb) {
    if (data) { cb(); return; }
    if (loading) return;
    loading = true;
    fetch(window.SITE_SEARCH).then(function (r) { return r.json(); }).then(function (d) { data = d; loading = false; cb(); });
  }

  function fermer() { list.hidden = true; list.innerHTML = ""; actif = -1; }

  function afficher() {
    if (q.value.trim().length < 2) { fermer(); return; }
    var tous = RECHERCHE.chercher(data, q.value);
    list.innerHTML = "";
    tous.slice(0, 6).forEach(function (e) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = e.u;
      var n = document.createElement("strong"); n.textContent = e.n;
      var m = document.createElement("span"); m.textContent = e.c + " · " + e.v;
      a.appendChild(n); a.appendChild(m); li.appendChild(a); list.appendChild(li);
    });
    var li = document.createElement("li");
    li.className = "hs-tous";
    var a = document.createElement("a");
    a.href = form.getAttribute("action") + "?q=" + encodeURIComponent(q.value.trim());
    a.textContent = tous.length ? "Tous les résultats (" + tous.length + ") →" : "Aucun résultat : voir la recherche complète →";
    li.appendChild(a); list.appendChild(li);
    list.hidden = false; actif = -1;
  }

  q.addEventListener("focus", function () { charger(function () {}); });
  q.addEventListener("input", function () { charger(afficher); });
  q.addEventListener("keydown", function (ev) {
    var liens = list.querySelectorAll("a");
    if (ev.key === "Escape") { fermer(); return; }
    if (!liens.length) return;
    if (ev.key === "ArrowDown") { ev.preventDefault(); actif = Math.min(actif + 1, liens.length - 1); liens[actif].focus(); }
  });
  list.addEventListener("keydown", function (ev) {
    var liens = list.querySelectorAll("a");
    if (ev.key === "ArrowDown") { ev.preventDefault(); actif = Math.min(actif + 1, liens.length - 1); liens[actif].focus(); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); actif -= 1; if (actif < 0) { actif = -1; q.focus(); } else liens[actif].focus(); }
    else if (ev.key === "Escape") { fermer(); q.focus(); }
  });
  document.addEventListener("click", function (ev) { if (!form.contains(ev.target)) fermer(); });
})();
