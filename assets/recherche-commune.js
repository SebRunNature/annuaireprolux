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
