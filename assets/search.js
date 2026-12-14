// Recherche côté navigateur sur search.json (aucun serveur nécessaire).
(function () {
  var q = document.getElementById("q");
  var fw = document.getElementById("f-web");
  var fm = document.getElementById("f-mail");
  var ft = document.getElementById("f-tel");
  var out = document.getElementById("results");
  if (!q || !out) return;
  var data = [];

  function message(texte) {
    var li = document.createElement("li");
    li.className = "card res-info";
    li.textContent = texte;
    return li.outerHTML;
  }

  function render() {
    var saisie = q.value.trim();
    if (!saisie && !fw.checked && !fm.checked && !ft.checked) { out.innerHTML = ""; return; }
    var res = RECHERCHE.chercher(data, saisie).filter(function (e) {
      return !(fw.checked && !e.w) && !(fm.checked && !e.m) && !(ft.checked && !e.t);
    });
    if (!res.length) {
      out.innerHTML = message("Aucun résultat. Essayez avec moins de mots ou une localité voisine.");
      return;
    }
    var total = res.length > 50 ? message(res.length + " résultats, les 50 premiers sont affichés. Ajoutez un mot pour affiner.")
      : message(res.length + (res.length > 1 ? " résultats" : " résultat"));
    out.innerHTML = total + res.slice(0, 50).map(function (e) {
      var li = document.createElement("li");
      li.className = "card";
      var h = document.createElement("h3");
      var a = document.createElement("a");
      a.href = e.u; a.textContent = e.n; h.appendChild(a);
      var p = document.createElement("p");
      p.className = "meta"; p.textContent = e.c + " · " + e.v;
      li.appendChild(h); li.appendChild(p);
      return li.outerHTML;
    }).join("");
  }

  fetch(window.SITE_SEARCH).then(function (r) { return r.json(); }).then(function (d) {
    data = d;
    var pre = new URLSearchParams(location.search).get("q");
    if (pre) { q.value = pre; render(); }
    // Pas de « change » sur le champ texte : il se déclenche quand on quitte le champ, donc au moment du clic
    // sur un résultat, et redessiner la liste à cet instant fait perdre le clic.
    q.addEventListener("input", render);
    [fw, fm, ft].forEach(function (el) { el.addEventListener("change", render); });
  });
})();
