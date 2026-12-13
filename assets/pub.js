// Publicités maison (moinscher.lu, Agence R-P Visibility, Montre de Vie) : une au hasard à chaque affichage.
(function () {
  var dossier = document.currentScript.src.replace(/pub\.js.*$/, "");
  var pubs = {
    mc: ["https://moinscher.lu/", '<span class="logo"><img src="' + dossier + 'pub-moinscher.png" alt="moinscher.lu" width="440" height="194"></span>', "Le même produit.<em>Pas le même prix.</em>", "Chaque jeudi : 7 supermarchés comparés", "Je compare →"],
    rp: ["https://agence-r-p-visibility.eu/", '<span class="logo"><img src="' + dossier + 'pub-agence.png" alt="Agence R-P Visibility" width="520" height="136"></span>', "Être trouvé sur Google, <i>sans jargon</i>", "Référencement SEO et textes clairs, au Luxembourg", "Découvrir →"],
    mv: ["https://montre-de-vie.com/", '<span class="logo"><img src="' + dossier + 'pub-montre.png" alt="" width="64" height="64"><span>Montre<br>de Vie</span></span>', "Quel est réellement <i>votre âge biologique ?</i>", "Calculez-le gratuitement, sans inscription.", "Calculer mon âge →"]
  };
  Array.prototype.forEach.call(document.querySelectorAll(".pub-maison"), function (zone) {
    var cles = Object.keys(pubs).filter(function (c) { return c !== zone.getAttribute("data-sans"); });
    var c = cles[Math.floor(Math.random() * cles.length)], p = pubs[c];
    zone.innerHTML = '<a class="pub ' + c + '" href="' + p[0] + '" rel="nofollow noopener" target="_blank"><small>Publicité</small>' + p[1] +
      '<span class="txt"><b>' + p[2] + "</b><span>" + p[3] + '</span></span><span class="cta">' + p[4] + "</span></a>";
  });
})();
