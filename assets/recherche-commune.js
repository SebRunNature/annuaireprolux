// Correspondance partagée par la recherche de l'accueil et celle de l'en-tête.
// Tous les mots doivent être trouvés, dans n'importe quel ordre (« restaurant esch »).
var RECHERCHE = (function () {
  var IGNORES = { a: 1, au: 1, aux: 1, d: 1, de: 1, des: 1, du: 1, en: 1, et: 1, l: 1, la: 1, le: 1, les: 1, un: 1, une: 1, je: 1, cherche: 1, pour: 1, mon: 1, ma: 1, pres: 1 };
  // Mots de tous les jours par métier, écrits par build.py depuis data/recherche.json.
  var MOTS = /*MOTS*/{}, PROCHES = /*PROCHES*/{}, MARQUES = /*MARQUES*/"";
  var AUTO = ["Garages", "Concessionnaires et vente de véhicules"];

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

  // Mot entier : 2, début de mot (3 lettres au moins, ou texte du nom) : 1, sinon 0.
  function trouve(texte, m) {
    return (texte + " ").indexOf(" " + m + " ") !== -1 || (texte + " ").indexOf(" " + m + "s ") !== -1 ? 2 : texte.indexOf(" " + m) !== -1 ? 1 : 0;
  }

  // Chaque mot doit être trouvé : dans la localité, le métier (et ses mots courants) ou le nom.
  // Ordre : Premium, bonne localité, bon métier, puis simple ressemblance du nom.
  function chercher(data, saisie) {
    var ms = mots(saisie), phrase = norm(saisie);
    if (!ms.length) return data.slice();
    data.forEach(function (e) {
      if (e._n) return;
      var metier = e.c.split(" · ").pop();
      e._n = " " + norm(e.n); e._v = " " + norm(e.v);
      var parts = (MOTS[metier] || "").split("|");
      e._m = " " + norm(metier + " " + (parts[1] || "") + " " + parts[0] + " " + (e.k || ""));
      e._f = parts[1] ? " " + norm(metier + " " + parts[0]) : ""; // sans les mots secondaires
      e._t = e._n + e._v + e._m;
    });
    function metierDe(e) { return e.c.split(" · ").pop(); }
    function suite(l, message) { l.message = message; return l; }

    // Marque de voiture : ses fiches s'il y en a, sinon les garages, en le disant.
    function estMarque(m) { return trouve(" " + norm(MARQUES), m) === 2; }
    var marque = ms.filter(estMarque)[0];
    if (marque) {
      var autres = ms.filter(function (m) { return !estMarque(m); });
      var autos = data.filter(function (e) {
        return AUTO.indexOf(metierDe(e)) !== -1 && autres.every(function (m) { return trouve(e._t, m); });
      });
      var siennes = autos.filter(function (e) { return trouve(e._n + e._m, marque) === 2; });
      if (siennes.length) return siennes;
      if (autos.length) return suite(autos, "Aucune fiche ne cite cette marque. Voici les garages et concessionnaires (" + autos.length + ").");
    }

    // « dr » est un mot complet : il ne doit pas ramener tous les noms en « dr… ».
    var exacts = ms.map(function (m) { return m.length < 4 && data.some(function (e) { return trouve(e._m, m) === 2; }); });
    var res = [];
    data.forEach(function (e) {
      var total = e.p ? 1000 : 0;
      for (var i = 0; i < ms.length; i++) {
        var m = ms[i], v = trouve(e._v, m), t = m.length < 3 && !exacts[i] ? 0 : trouve(e._m, m), n = trouve(e._n, m);
        if (exacts[i]) { if (t < 2) t = 0; if (n < 2) n = 0; }
        if (!v && !t && !n) return;
        total += (v === 2 || v && m.length > 3 ? 20 : v) + (t ? 4 + 2 * t - (e._f && !trouve(e._f, m) ? 2.5 : 0) : 0) + n / (t ? 10 : 0.5);
      }
      if ((e._n + " ").indexOf(" " + phrase + " ") === 0) total += 2;
      res.push([total, e]);
    });
    if (!res.length) {
      Object.keys(PROCHES).forEach(function (k) {
        var cle = ms.filter(function (m) { return m.length > 3 && trouve(" " + norm(k), m); })[0];
        if (!cle || res.length) return;
        var reste = ms.filter(function (m) { return m !== cle; });
        data.forEach(function (e) {
          if (e.c.split(" · ").pop() === PROCHES[k] && reste.every(function (m) { return trouve(e._t, m); })) res.push([e.p ? 1000 : 0, e]);
        });
        if (res.length) res.proche = true;
      });
    }
    if (!res.length) data.forEach(function (e) { // en dernier recours, une partie de mot
      if (ms.every(function (m) { return m.length > 3 && e._t.indexOf(m) !== -1; })) res.push([e.p ? 1000 : 0, e]);
    });
    var liste = res.sort(function (a, b) { return b[0] - a[0]; }).map(function (x) { return x[1]; });
    return res.proche ? suite(liste, "Pas de fiche à ce nom exact. Voici le métier le plus proche.") : liste;
  }

  return { chercher: chercher };
})();
