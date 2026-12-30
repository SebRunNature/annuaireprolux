// Bandeau « Suivez l'annuaire » (Facebook et Instagram) : après 8 s ou 30 % de défilement.
// Fermé, il ne revient pas avant 30 jours (localStorage, aucun cookie, aucun script des réseaux).
(function () {
  var CLE = "apl_box_fb_ferme", DUREE = 30 * 24 * 3600 * 1000;
  try {
    var t = parseInt(localStorage.getItem(CLE), 10);
    if (t && Date.now() - t < DUREE) return;
  } catch (e) {}

  var b = document.createElement("aside"), pied = document.querySelector("body>footer"), pret = false, ferme = false, enBas = false;
  b.className = "suivre";
  b.inert = true;
  b.setAttribute("aria-label", "Suivre l'annuaire sur les réseaux");
  b.innerHTML = '<p><b>Suivez l\'annuaire</b><span>Nouvelles entreprises et articles du blog.</span></p>' +
    '<a class="fb" href="https://www.facebook.com/AnnuaireProLuxembourg/" target="_blank" rel="noopener">Facebook</a>' +
    '<a class="ig" href="https://www.instagram.com/annuaireprolux/" target="_blank" rel="noopener">Instagram</a>' +
    '<button type="button" aria-label="Fermer"></button>';
  document.body.appendChild(b);

  // Jamais pendant une saisie, ni devant le pied de page, qui a déjà les deux logos.
  function maj() {
    var saisie = /^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName || "");
    var res = document.getElementById("res"), liste = res && !res.hidden;
    var on = pret && !ferme && !enBas && !saisie && !liste;
    b.classList.toggle("on", on);
    b.inert = !on;
  }
  function memoriser() { try { localStorage.setItem(CLE, String(Date.now())); } catch (e) {} }
  function montrer() { pret = true; removeEventListener("scroll", defile); maj(); }
  function defile() {
    var h = document.documentElement.scrollHeight - innerHeight;
    if (h > 0 && scrollY / h > 0.3) montrer();
  }

  b.querySelector("button").addEventListener("click", function () { memoriser(); ferme = true; maj(); });
  b.querySelectorAll("a").forEach(function (a) { a.addEventListener("click", memoriser); });
  document.addEventListener("focusin", maj);
  document.addEventListener("focusout", function () { setTimeout(maj, 50); });
  document.addEventListener("click", function () { setTimeout(maj, 50); });
  if (pied && window.IntersectionObserver) new IntersectionObserver(function (l) { enBas = l[l.length - 1].isIntersecting; maj(); }).observe(pied);
  addEventListener("scroll", defile, { passive: true });
  setTimeout(montrer, 8000);
})();
