/* Badge « Ouvert / Fermé » des fiches, à l'heure de Luxembourg, d'après les horaires indiqués.
   Rien ne s'affiche les jours fériés légaux ni les 24 et 31 décembre. */
(function () {
  var el = document.getElementById("ouvert");
  if (!el) return;
  var semaine = JSON.parse(el.getAttribute("data-h"));

  function paques(a) {
    var g = a % 19, c = Math.floor(a / 100), h = (c - Math.floor(c / 4) - Math.floor((8 * c + 13) / 25) + 19 * g + 15) % 30;
    var i = h - Math.floor(h / 28) * (1 - Math.floor(29 / (h + 1)) * Math.floor((21 - g) / 11));
    var j = (a + Math.floor(a / 4) + i + 2 - c + Math.floor(c / 4)) % 7;
    var l = i - j, m = 3 + Math.floor((l + 40) / 44);
    return Date.UTC(a, m - 1, l + 28 - 31 * Math.floor(m / 4));
  }

  function afficher() {
    var p = {};
    new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Luxembourg", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", hourCycle: "h23" })
      .formatToParts(new Date()).forEach(function (x) { p[x.type] = +x.value; });
    var date = Date.UTC(p.year, p.month - 1, p.day), t = p.hour * 60 + p.minute;
    var muet = ["1-1", "5-1", "5-9", "6-23", "8-15", "11-1", "12-24", "12-25", "12-26", "12-31"].indexOf(p.month + "-" + p.day) !== -1 ||
      [1, 39, 50].some(function (n) { return date === paques(p.year) + n * 864e5; });
    if (muet) { el.hidden = true; return; }
    var j = (new Date(date).getUTCDay() + 6) % 7;
    function heure(m) { m %= 1440; return ("0" + Math.floor(m / 60)).slice(-2) + ":" + ("0" + m % 60).slice(-2); }
    var fin = null, prochaine = null;
    semaine[(j + 6) % 7].forEach(function (r) { if (r[1] < r[0] && t < r[1]) fin = r[1]; });
    semaine[j].forEach(function (r) {
      var f = r[1] < r[0] ? r[1] + 1440 : r[1];
      if (t >= r[0] && t < f) fin = f;
      else if (r[0] > t && (prochaine === null || r[0] < prochaine)) prochaine = r[0];
    });
    el.className = "ouvert " + (fin !== null ? "oui" : "non");
    el.firstElementChild.textContent = fin !== null ? "Ouvert · jusqu'à " + heure(fin)
      : prochaine !== null ? "Fermé · ouvre à " + heure(prochaine) : "Fermé actuellement";
    el.hidden = false;
  }

  try { afficher(); setInterval(afficher, 60000); } catch (e) {}
})();
