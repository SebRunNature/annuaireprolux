// Correspondance partagée par la recherche de l'accueil et celle de l'en-tête.
// Tous les mots doivent être trouvés, dans n'importe quel ordre (« restaurant esch »).
var RECHERCHE = (function () {
  var IGNORES = { a: 1, au: 1, aux: 1, d: 1, de: 1, des: 1, du: 1, en: 1, et: 1, l: 1, la: 1, le: 1, les: 1, un: 1, une: 1 };

  function norm(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
  }

  function mots(saisie) {
    var tous = norm(saisie).split(" ").filter(Boolean);
    var utiles = tous.filter(function (m) { return !IGNORES[m]; });
    return (utiles.length ? utiles : tous).map(function (m) {
      return m.length > 3 ? m.replace(/[sx]$/, "") : m;
    });
  }

  // D'abord les débuts de mots ; si rien ne sort, n'importe quelle partie d'un mot.
  // Les fiches dont la localité correspond passent devant, les Premium restent en tête.
  function chercher(data, saisie) {
    var ms = mots(saisie);
    if (!ms.length) return data.slice();
    function filtre(prefixe) {
      return data.filter(function (e) {
        if (!e._t) { e._t = " " + norm(e.n + " " + e.c + " " + e.v + " " + (e.k || "")); e._v = " " + norm(e.v); }
        return ms.every(function (m) { return e._t.indexOf(prefixe + m) !== -1; });
      });
    }
    var res = filtre(" ");
    if (!res.length) res = filtre("");
    function score(e) {
      return (e.p ? 1000 : 0) + ms.filter(function (m) { return e._v.indexOf(" " + m) !== -1; }).length;
    }
    return res.sort(function (a, b) { return score(b) - score(a); });
  }

  return { chercher: chercher };
})();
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
