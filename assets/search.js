// Recherche de l'accueil et de la barre des autres pages, dans le navigateur, sur search.json (aucun serveur nécessaire).
(function () {
  var q = document.getElementById("q"), res = document.getElementById("res"), hero = document.querySelector(".hero");
  if (!q || !res) return;
  var attente = null, complet = false;

  function charger() {
    if (!attente) attente = fetch(window.SITE_SEARCH).then(function (r) { return r.json(); })
      .catch(function (e) { attente = null; throw e; });
    return attente;
  }

  function fermer() { res.hidden = true; complet = false; res.classList.remove("complet"); if (hero) hero.classList.remove("liste"); }

  function element(balise, texte) { var x = document.createElement(balise); x.textContent = texte; return x; }

  // 5 fiches pendant la frappe ; la liste (50 au plus) après « Chercher » ou « Voir tout ».
  function afficher(tout) {
    var saisie = q.value.trim();
    if (saisie.length < 2) { fermer(); return; }
    charger().then(function (data) {
      if (q.value.trim() !== saisie) return;
      var l = RECHERCHE.chercher(data, saisie), max = tout ? 50 : 5;
      complet = tout;
      res.replaceChildren();
      res.appendChild(element("p", !l.length ? "Aucun résultat. Essayez avec moins de mots ou une localité voisine."
        : l.message ? l.message
        : l.length === 1 ? "1 résultat"
        : l.length + " résultats" + (tout && l.length > max ? ", les 50 premiers sont affichés. Ajoutez un mot pour affiner." : "")));
      l.slice(0, max).forEach(function (e) {
        var a = document.createElement("a");
        a.href = e.u;
        a.appendChild(element("b", e.n));
        a.appendChild(element("span", e.c.split(" · ").pop() + ", " + e.v));
        res.appendChild(a);
      });
      if (!tout && l.length > max) {
        var b = element("button", "Voir tous les résultats");
        b.type = "button"; b.className = "tout";
        b.addEventListener("click", function (ev) { ev.stopPropagation(); afficher(true); });
        res.appendChild(b);
      }
      res.classList.toggle("complet", tout);
      if (hero) hero.classList.toggle("liste", tout);
      res.scrollTop = 0;
      res.hidden = false;
      if (tout && hero) q.form.scrollIntoView({ block: "start" });
    }, function () {
      res.replaceChildren(element("p", "La recherche ne répond pas. Vérifiez votre connexion, puis réessayez."));
      res.hidden = false;
    });
  }

  q.addEventListener("focus", function () { charger().catch(function () {}); });
  q.addEventListener("input", function () { afficher(false); });
  q.form.addEventListener("submit", function (ev) { ev.preventDefault(); afficher(true); });
  document.querySelectorAll(".essais button").forEach(function (b) {
    b.addEventListener("click", function () { q.value = b.textContent; afficher(true); });
  });
  document.addEventListener("click", function (ev) { if (!(complet && hero) && !ev.target.closest(".cherche,.essais")) fermer(); });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") fermer(); });

  var pre = new URLSearchParams(location.search).get("q"); // venu de la recherche de l'en-tête
  if (pre) { q.value = pre; afficher(true); }
})();
