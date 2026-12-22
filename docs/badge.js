// Page /badge/ : choix de la fiche et du modèle, puis code à copier.
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var q = $("bdg-q"), res = $("bdg-res"), site = document.querySelector(".bdg").dataset.site;
  var TEXTE = "Retrouvez-nous sur Annuaire Pro Luxembourg", fiche = null, donnees = null;

  function charger() {
    if (!donnees) donnees = fetch(window.SITE_SEARCH).then(function (r) { return r.json(); });
    return donnees;
  }

  function couleur() { return document.querySelector("input[name=couleur]:checked").value; }

  function code() {
    var m = document.querySelector("input[name=modele]:checked");
    return '<a href="' + site + fiche.u + '" target="_blank" rel="nofollow noopener">' +
      '<img src="' + site + "/badge/" + m.value + "-" + couleur() + '.png" alt="' + TEXTE + '" width="' + m.dataset.l +
      '" height="' + m.dataset.h + '" style="border:0"></a>';
  }

  function afficher() {
    var m = document.querySelector("input[name=modele]:checked");
    $("bdg-etat").textContent = "";
    document.querySelectorAll(".bdg-choix").forEach(function (l) {
      var i = l.querySelector("img");
      i.src = i.src.replace(/-(gris|noir|blanc)\.png/, "-" + couleur() + ".png");
    });
    $("bdg-modeles").classList.toggle("sombre", couleur() === "blanc");
    $("bdg-sombre").hidden = couleur() !== "blanc";
    $("bdg-attente").hidden = !!fiche;
    $("bdg-fini").hidden = !fiche;
    $("bdg-cadeau").href = $("bdg-cadeau").href.split("?")[0] + "?sujet=badge" + (fiche ? "&fiche=" + encodeURIComponent(fiche.u.split("/").slice(-2)[0]) : "");
    if (!fiche) return;
    $("bdg-code").value = code();
    $("bdg-lien").textContent = site + fiche.u;
    $("bdg-image").href = m.parentNode.querySelector("img").src;
  }

  function choisir(e) {
    fiche = e; q.value = e.n; res.hidden = true;
    var a = document.createElement("a"), p = $("bdg-fiche");
    a.href = e.u; a.target = "_blank"; a.rel = "noopener"; a.textContent = "voir la fiche";
    p.textContent = "Le badge mènera à : " + e.n + ", " + e.v + " (";
    p.appendChild(a); p.appendChild(document.createTextNode(")"));
    afficher();
  }

  q.addEventListener("focus", charger);
  q.addEventListener("input", function () {
    // Le nom a changé : l'ancien code ne correspond plus à ce qui est affiché.
    if (fiche) { fiche = null; $("bdg-fiche").textContent = "Aucune fiche choisie pour l'instant."; afficher(); }
    var saisie = q.value.trim();
    if (saisie.length < 2) { res.hidden = true; return; }
    charger().then(function (d) {
      if (q.value.trim() !== saisie) return;
      var l = RECHERCHE.chercher(d, saisie).slice(0, 6);
      res.textContent = "";
      l.forEach(function (e) {
        var li = document.createElement("li"), b = document.createElement("button"), s = document.createElement("span");
        b.type = "button"; b.textContent = e.n; s.textContent = e.v; b.appendChild(s);
        b.addEventListener("click", function () { choisir(e); });
        li.appendChild(b); res.appendChild(li);
      });
      if (!l.length) { var v = document.createElement("li"); v.className = "vide"; v.textContent = "Aucune fiche à ce nom."; res.appendChild(v); }
      res.hidden = false;
    });
  });

  document.querySelectorAll("input[name=modele], input[name=couleur]").forEach(function (r) { r.addEventListener("change", afficher); });

  function copier(texte, ok) {
    function secours() {
      var t = document.createElement("textarea"), fait = false;
      t.value = texte; t.style.position = "fixed"; t.style.opacity = "0"; document.body.appendChild(t); t.select();
      try { fait = document.execCommand("copy"); } catch (e) {}
      t.remove();
      $("bdg-etat").textContent = fait ? ok : "La copie automatique n'a pas marché : sélectionnez le code ci-dessus et copiez-le.";
    }
    if (!navigator.clipboard) { secours(); return; }
    navigator.clipboard.writeText(texte).then(function () { $("bdg-etat").textContent = ok; }, secours);
  }
  $("bdg-code").addEventListener("focus", function () { this.select(); });
  $("bdg-copier").addEventListener("click", function () { copier(code(), "Code copié."); });
  $("bdg-message").addEventListener("click", function () {
    copier("Bonjour,\n\nPouvez-vous ajouter ce badge au pied de page de notre site ? Il mène à notre fiche sur Annuaire Pro Luxembourg.\n\n" +
      code() + "\n\nMerci !", "Message copié, prêt à coller dans un e-mail.");
  });

  afficher(); // le navigateur peut restaurer un ancien choix après un rechargement

  // /badge/?fiche=<slug> : fiche déjà choisie (lien à donner à une entreprise).
  var slug = new URLSearchParams(location.search).get("fiche");
  if (slug) charger().then(function (d) {
    var e = d.filter(function (x) { return x.u.split("/").slice(-2)[0] === slug; })[0];
    if (e) choisir(e);
  });
})();
