// Correspondance partagée par la recherche de l'accueil et celle de l'en-tête.
// Tous les mots doivent être trouvés, dans n'importe quel ordre (« restaurant esch »).
var RECHERCHE = (function () {
  var IGNORES = { a: 1, au: 1, aux: 1, d: 1, de: 1, des: 1, du: 1, en: 1, et: 1, l: 1, la: 1, le: 1, les: 1, un: 1, une: 1, je: 1, cherche: 1, pour: 1, mon: 1, ma: 1, pres: 1 };
  // Mots de tous les jours par métier, écrits par build.py depuis data/recherche.json.
  var MOTS = {"Médecins généralistes":"santé soins docteur dr médecin généraliste doc toubib cabinet médical","Ophtalmologues":"santé soins ophtalmo oculiste yeux médecin docteur dr","Dentistes":"santé soins dentiste dentaire dents orthodontiste","Kinésithérapeutes":"santé soins kiné kinésithérapeute rééducation","Pharmacies":"santé soins pharmacie pharmacien médicaments apdikt","Associations de santé":"santé soins","Médecins":"santé soins docteur dr médecin doc toubib cabinet médical","Médecins spécialistes":"santé soins docteur dr médecin spécialiste cabinet médical","Opticiens":"santé soins opticien optique lunettes lentilles","Laboratoires d'analyses":"santé soins laboratoire analyses prise de sang labo","Cliniques et centres médicaux":"santé soins clinique centre médical","Psychothérapeutes":"santé soins psy psychologue psychothérapeute thérapeute","Autres professionnels de santé":"santé soins","Bien-être et soins alternatifs":"santé soins naturopathe reiki bien-être","Prévention et outils santé":"santé soins","Plombiers":"bâtiment artisan travaux rénovation chantier plombier plomberie sanitaire fuite eau","Électriciens":"bâtiment artisan travaux rénovation chantier électricien électricité","Chauffagistes":"bâtiment artisan travaux rénovation chantier chauffagiste chauffage chaudière","Peintres":"bâtiment artisan travaux rénovation chantier peintre peinture","Menuisiers":"bâtiment artisan travaux rénovation chantier menuisier menuiserie bois fenêtres portes","Serruriers":"bâtiment artisan travaux rénovation chantier serrurier serrurerie serrure clé clef clés cylindre porte claquée bloquée coffre-fort ouverture dépannage","Couvreurs et charpentiers":"bâtiment artisan travaux rénovation chantier couvreur toit toiture charpente charpentier","Carreleurs":"bâtiment artisan travaux rénovation chantier carreleur carrelage","Vitriers":"bâtiment artisan travaux rénovation chantier vitrier vitrerie vitre","Plâtriers et façadiers":"bâtiment artisan travaux rénovation chantier plâtrier plâtre façade façadier","Architectes":"bâtiment artisan travaux rénovation chantier architecte plans","Entreprises de construction":"bâtiment artisan travaux rénovation chantier construction maçon maçonnerie constructeur","Aménagement d'intérieur":"bâtiment artisan travaux rénovation chantier intérieur bricolage","Jardiniers et paysagistes":"bâtiment artisan travaux rénovation chantier jardinier jardin jardinage paysagiste","Restaurants":"restauration restaurant resto manger brasserie","Cafés et bars":"restauration café bar bistrot pub","Hôtels":"restauration hôtel hôtellerie hébergement dormir chambre","Traiteurs et restauration mobile":"restauration traiteur buffet food truck","Alimentation":"commerce magasin boutique alimentation courses épicerie nourriture","Vêtements et mode":"commerce magasin boutique mode vêtements habits","Maison et décoration":"commerce magasin boutique maison décoration déco ameublement","Fleuristes":"commerce magasin boutique fleuriste fleurs bouquet","Électronique et informatique":"commerce magasin boutique électronique informatique électroménager","Sport et loisirs":"commerce magasin boutique sport","Librairie, papeterie et cadeaux":"commerce magasin boutique librairie livres papeterie cadeau","Animaleries":"commerce magasin boutique animalerie animaux","Vétérinaires et soins animaliers":"commerce magasin boutique vétérinaire véto animaux","Avocats":"finance avocat juriste droit","Comptables":"finance comptable comptabilité impôts","Fiduciaires":"finance fiduciaire comptable comptabilité impôts","Assurances":"finance assurance assureur mutuelle","Notaires":"finance notaire notariat","Huissiers de justice":"finance huissier","Banques":"finance banque compte bancaire","Conseil financier et courtage":"finance placement courtier patrimoine","Agences immobilières":"immobilier immeuble agence immobilière appartement maison logement louer acheter vendre location","Promoteurs immobiliers":"immobilier immeuble promoteur appartement maison logement","Syndics de copropriété":"immobilier immeuble syndic copropriété","Dépannage informatique":"informatique dépannage réparation ordinateur pc","Agences web":"informatique site internet web création seo référencement","Hébergement et cloud":"informatique","Services informatiques":"informatique ordinateur logiciel","Télécoms et réseaux":"informatique télécom internet téléphone téléphonie","Applications et logiciels":"informatique","Garages":"transport garage garagiste voiture auto automobile mécanicien mécanique réparation véhicule entretien révision","Taxis":"transport taxi","Déménagement":"transport déménagement déménageur","Location de véhicules":"transport location louer | voiture auto véhicule camionnette","Concessionnaires et vente de véhicules":"transport concessionnaire voiture auto automobile vendeur vente achat occasion véhicule","Pièces et accessoires auto":"transport pièces auto | voiture automobile","Auto-écoles":"transport auto-école permis conduire conduite","Lavage auto":"transport lavage carwash | nettoyage voiture auto","Contrôle technique":"transport contrôle technique | voiture auto","Nettoyage":"nettoyage ménage femme de ménage propreté","Conseil":"conseil consultant","Marketing et communication":"marketing communication publicité pub","Ressources humaines":"recrutement intérim emploi rh travail","Traduction":"traducteur traduction","Espaces de coworking":"coworking bureau","Écoles et formations":"éducation enfant formation école formation cours","Crèches et garde d'enfants":"éducation enfant formation crèche garderie nounou bébé","Cours particuliers":"éducation enfant formation cours soutien professeur prof","Coiffeurs":"coiffeur coiffeuse coiffure cheveux salon barbier","Instituts de beauté":"beauté esthéticienne institut épilation soin","Salles de sport":"sport salle de sport fitness gym musculation","Loisirs":"loisirs sortie culture","Sport et plein air":"sport club","Fabricants et producteurs":"industrie usine","Logistique et entrepôts":"industrie usine logistique transport entrepôt","Énergie et environnement":"industrie usine","Agriculture et sylviculture":"industrie usine agriculteur ferme fermier","Vignerons et caves":"industrie usine vigneron vin cave domaine crémant","Brasseries et distilleries":"industrie usine bière brasserie brasseur distillerie","Administrations et établissements publics":"administration état ministère service public commune mairie"}, PROCHES = {"cardiologue dermatologue pédiatre gynécologue neurologue rhumatologue urologue gastro orl radiologue allergologue endocrinologue chirurgien":"Médecins spécialistes","hôpital urgence":"Cliniques et centres médicaux","mal malade consultation":"Médecins généralistes"}, MARQUES = "abarth alfa romeo audi benz bentley bmw bmv byd chevrolet chrysler citroen cupra dacia ferrari fiat ford honda hyundai iveco jaguar jeep kia lamborghini lancia lexus maserati mazda mercedes mg mini mitsubishi nissan opel peugeot polestar porsche renault rover range land seat skoda smart subaru suzuki tesla toyota volkswagen wolkswagen vw volvo";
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
