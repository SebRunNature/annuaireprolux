#!/usr/bin/env python3
"""Importe un export Overpass (JSON) dans data/entreprises.json.

Usage : python3 -I tools/import_osm.py export.json
- classe chaque élément dans un groupe / métier du site (artisans du bâtiment, santé)
- fusionne les doublons d'une même commune (même nom, même site web ou même ref:caclr)
  sans fusionner des succursales de communes différentes
- ne garde dans le site que les fiches avec une commune (addr:city) ; les autres vont
  dans data/osm_a_completer.json pour être complétées plus tard
- conserve les fiches déjà présentes (hors exemples fictifs)
"""
import json
import os
import re
import sys
import unicodedata
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1]

CRAFT = {
    "plumber": ("batiment", "plombier"),
    "electrician": ("batiment", "electricien"),
    "hvac": ("batiment", "chauffagiste"),
    "painter": ("batiment", "peintre"),
    "carpenter": ("batiment", "menuisier"),
    "roofer": ("batiment", "couvreur"),
    "tiler": ("batiment", "carreleur"),
    "glaziery": ("batiment", "vitrier"),
    "plasterer": ("batiment", "platrier"),
    "builder": ("batiment", "construction"),
    "architect": ("batiment", "architecte"),
}
SINGULIER = {
    "plombier": "Plombier", "electricien": "Électricien", "chauffagiste": "Chauffagiste",
    "peintre": "Peintre", "menuisier": "Menuisier", "couvreur": "Couvreur",
    "carreleur": "Carreleur", "vitrier": "Vitrier", "platrier": "Plâtrier",
    "construction": "Entreprise de construction", "architecte": "Bureau d'architecture",
    "medecin-generaliste": "Médecin généraliste", "medecin-specialiste": "Médecin spécialiste",
    "medecin": "Médecin", "ophtalmologue": "Ophtalmologue", "dentiste": "Dentiste",
    "kinesitherapeute": "Kinésithérapeute", "pharmacie": "Pharmacie", "opticien": "Opticien",
    "laboratoire": "Laboratoire d'analyses", "clinique": "Clinique ou centre médical",
    "alimentation": "Commerce d'alimentation", "mode": "Magasin de mode", "maison": "Magasin maison et décoration",
    "fleuriste": "Fleuriste", "electronique": "Magasin d'électronique et informatique",
    "sport-loisirs": "Magasin de sport et loisirs", "librairie-cadeaux": "Librairie, papeterie ou cadeaux",
    "animaux": "Animalerie",
    "restaurant": "Restaurant", "cafe": "Café ou bar", "hotel": "Hôtel ou hébergement",
    "coiffeur": "Salon de coiffure", "institut-beaute": "Institut de beauté et bien-être",
    "salle-sport": "Salle de sport ou piscine", "loisirs": "Lieu de loisirs",
    "avocat": "Avocat", "notaire": "Notaire", "huissier": "Huissier de justice", "comptable": "Comptable",
    "fiduciaire": "Fiduciaire ou conseil fiscal", "assurance": "Assurance", "banque": "Banque",
    "conseil-financier": "Conseil financier",
    "agence-immobiliere": "Agence immobilière", "syndic": "Syndic de copropriété", "promoteur": "Promoteur immobilier",
    "services-informatiques": "Entreprise de services informatiques", "telecom": "Télécoms et réseaux",
    "depannage-informatique": "Dépannage informatique", "agence-web": "Agence web", "marketing": "Agence de marketing et communication",
    "conseil": "Cabinet de conseil", "ressources-humaines": "Agence de recrutement et d'intérim", "nettoyage": "Entreprise de nettoyage",
    "traduction": "Service de traduction", "coworking": "Espace de coworking",
    "creche": "Crèche ou garde d'enfants", "ecole-formation": "École ou centre de formation", "cours-particuliers": "Cours particuliers",
    "viticulture": "Vigneron", "brasserie": "Brasserie ou distillerie", "fabrication": "Fabricant", "logistique": "Entreprise de logistique", "energie": "Entreprise d'énergie",
    "garage": "Garage", "concessionnaire": "Concessionnaire", "pieces-auto": "Magasin de pièces auto", "auto-ecole": "Auto-école",
    "lavage-auto": "Station de lavage auto", "controle-technique": "Centre de contrôle technique", "taxi": "Taxi",
    "demenagement": "Entreprise de déménagement", "location-vehicules": "Location de véhicules",
    "psychotherapeute": "Psychothérapeute", "autre-sante": "Professionnel de santé",
}
SHOP = {
    "alimentation": {"supermarket", "convenience", "butcher", "bakery", "greengrocer", "deli", "cheese",
                     "chocolate", "confectionery", "wine", "alcohol", "beverages", "seafood", "pastry",
                     "farm", "health_food", "coffee", "tea", "general"},
    "mode": {"clothes", "shoes", "boutique", "jewelry", "bag", "fashion_accessories", "watches", "fabric",
             "tailor", "leather"},
    "maison": {"furniture", "doityourself", "hardware", "interior_decoration", "kitchen", "bed", "carpet",
               "lighting", "garden_centre", "houseware", "curtain", "bathroom_furnishing", "tiles",
               "paint", "flooring", "antiques"},
    "fleuriste": {"florist"},
    "electronique": {"electronics", "computer", "mobile_phone", "hifi", "appliance", "telecommunication"},
    "sport-loisirs": {"sports", "bicycle", "outdoor", "toys", "games", "musical_instrument", "art", "hobby",
                      "fishing", "video_games"},
    "librairie-cadeaux": {"books", "stationery", "gift", "newsagent", "variety_store", "second_hand",
                          "copyshop", "photo"},
    "animaux": {"pet", "pet_grooming"},
}
SHOP_INV = {v: k for k, vs in SHOP.items() for v in vs}
# Fournisseurs d'énergie, grossistes, fabricants : ce ne sont pas des artisans
EXCLUS = {"enovos", "metro", "van marcke", "viessmann", "societe electrique de l our", "dsd international contractors"}


def classer(t):
    """Retourne (groupe, métier) ou None."""
    if t.get("office") == "architect":
        return ("batiment", "architecte")
    if t.get("craft") in CRAFT:
        return CRAFT[t["craft"]]
    hc, am, shop = t.get("healthcare", ""), t.get("amenity", ""), t.get("shop", "")
    spec = t.get("healthcare:speciality", "")
    specs = {s.strip() for s in spec.split(";") if s.strip()}
    if am == "pharmacy" or hc == "pharmacy":
        return ("sante", "pharmacie")
    if shop == "optician" or hc == "optometrist":
        return ("sante", "opticien")
    if am == "dentist" or hc == "dentist" or any(k in spec for k in ("dentist", "dental", "orthodont")):
        return ("sante", "dentiste")
    if hc == "physiotherapist":
        return ("sante", "kinesitherapeute")
    if hc == "laboratory" or am == "laboratory":
        return ("sante", "laboratoire")
    if hc == "psychotherapist":
        return ("sante", "psychotherapeute")
    if am == "clinic" or hc in ("clinic", "centre"):
        return ("sante", "clinique")
    if am == "doctors" or hc == "doctor":
        if "general" in specs:
            return ("sante", "medecin-generaliste")
        if "ophthalmology" in specs:
            return ("sante", "ophtalmologue")
        if specs:
            return ("sante", "medecin-specialiste")
        return ("sante", "medecin")
    if hc in ("midwife", "podiatrist", "medical_imaging", "audiologist", "speech_therapist",
              "occupational_therapist", "nutrition_counselling", "osteopath", "chiropractor"):
        return ("sante", "autre-sante")
    off_ = t.get("office", "")
    if shop in ("car_repair", "tyres") or t.get("craft") == "car_repair" or am == "car_repair":
        return ("auto-transport", "garage")
    if shop in ("car", "motorcycle", "caravan", "truck", "van"):
        return ("auto-transport", "concessionnaire")
    if shop in ("car_parts", "motorcycle_parts"):
        return ("auto-transport", "pieces-auto")
    if am == "driving_school":
        return ("auto-transport", "auto-ecole")
    if am == "car_wash":
        return ("auto-transport", "lavage-auto")
    if am == "vehicle_inspection":
        return ("auto-transport", "controle-technique")
    if am == "car_rental" or off_ == "car_rental":
        return ("auto-transport", "location-vehicules")
    if am == "taxi" or off_ == "taxi":
        return ("auto-transport", "taxi")
    if off_ == "moving_company" or shop == "moving_company":
        return ("auto-transport", "demenagement")
    if shop in SHOP_INV:
        return ("commerces", SHOP_INV[shop])
    tour, leis = t.get("tourism", ""), t.get("leisure", "")
    if am in ("restaurant", "fast_food", "food_court"):
        return ("restauration", "restaurant")
    if am in ("cafe", "bar", "pub", "biergarten", "ice_cream"):
        return ("restauration", "cafe")
    if tour in ("hotel", "guest_house", "hostel", "motel", "apartment", "chalet"):
        return ("restauration", "hotel")
    off = t.get("office", "")
    if off == "lawyer":
        return ("droit-finance", "avocat")
    if off == "notary":
        return ("droit-finance", "notaire")
    if off == "bailiff":
        return ("droit-finance", "huissier")
    if off == "accountant":
        return ("droit-finance", "comptable")
    if off == "tax_advisor":
        return ("droit-finance", "fiduciaire")
    if off == "insurance":
        return ("droit-finance", "assurance")
    if am == "bank" or off == "bank":
        return ("droit-finance", "banque")
    if off in ("financial", "financial_advisor", "mortgage_broker"):
        return ("droit-finance", "conseil-financier")
    if off == "it":
        return ("informatique-web", "services-informatiques")
    if off in ("telecommunication", "telecom"):
        return ("informatique-web", "telecom")
    if t.get("craft") == "electronics_repair":
        return ("informatique-web", "depannage-informatique")
    if off == "consulting":
        return ("services-entreprises", "conseil")
    if off in ("employment_agency", "recruitment", "human_resources"):
        return ("services-entreprises", "ressources-humaines")
    if off in ("cleaning", "cleaning_service") or t.get("craft") == "cleaning":
        return ("services-entreprises", "nettoyage")
    if off == "translator":
        return ("services-entreprises", "traduction")
    if off == "coworking":
        return ("services-entreprises", "coworking")
    if off in ("advertising_agency", "marketing", "graphic_design"):
        return ("services-entreprises", "marketing")
    ind = t.get("industrial", "")
    cr = t.get("craft", "")
    if am in ("childcare",) :
        return ("education", "creche")
    if am in ("language_school", "music_school", "dancing_school", "training", "prep_school", "tutoring") or off == "educational_institution":
        return ("education", "cours-particuliers" if am in ("prep_school", "tutoring") else "ecole-formation")
    if cr == "winery":
        return ("industrie", "viticulture")
    if cr in ("brewery", "distillery"):
        return ("industrie", "brasserie")
    if cr in ("cheese_maker", "sawmill", "metal_construction", "stonemason", "upholsterer", "blacksmith", "confectionery"):
        return ("industrie", "fabrication")
    if ind in ("factory", "manufacturing") or t.get("man_made") == "works":
        return ("industrie", "fabrication")
    if ind in ("warehouse", "logistics", "distributor") or off == "logistics":
        return ("industrie", "logistique")
    if off in ("energy_supplier", "energy"):
        return ("industrie", "energie")
    if off == "estate_agent" or shop == "estate_agent":
        return ("immobilier", "agence-immobiliere")
    if off in ("property_management", "syndic"):
        return ("immobilier", "syndic")
    if off in ("developer", "real_estate_developer") or t.get("craft") == "real_estate_developer":
        return ("immobilier", "promoteur")
    if shop == "hairdresser":
        return ("beaute-loisirs", "coiffeur")
    if shop in ("beauty", "nails", "massage", "tattoo", "cosmetics") or am == "spa" or leis == "sauna":
        return ("beaute-loisirs", "institut-beaute")
    if leis in ("fitness_centre", "sports_centre", "sports_hall", "swimming_pool") and t.get("name"):
        n = t["name"].lower()
        if re.search(r"bowling|laser game", n):
            return ("beaute-loisirs", "loisirs")
        if re.search(r"club|archery|boulodrome|d[eë]schtennis|[eé]questre|ver[aä]insbau|ancien", n):
            return None  # clubs et associations : hors annuaire (salles communales et salles pro conservées)
        return ("beaute-loisirs", "salle-sport")
    if am in ("cinema", "theatre", "arts_centre", "nightclub", "casino") or leis in ("bowling_alley", "escape_game", "amusement_arcade", "miniature_golf", "water_park", "trampoline_park", "adult_gaming_centre", "dance") or tour in ("museum", "zoo", "theme_park", "aquarium", "attraction"):
        return ("beaute-loisirs", "loisirs")
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(sarl|sarls|sa|s a|s a r l|cie|et|and)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def domaine(url):
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    h = (urlparse(url).netloc or "").lower()
    return h[4:] if h.startswith("www.") else h


JOURS = {"Mo": "Lun", "Tu": "Mar", "We": "Mer", "Th": "Jeu", "Fr": "Ven", "Sa": "Sam", "Su": "Dim", "PH": "jours fériés"}


def horaires_fr(h):
    h = (h or "").strip().replace('"', "")
    if not h or len(h) > 160:
        return ""
    if h == "24/7":
        return "24h/24, 7j/7"
    h = re.sub(r"\b(Mo|Tu|We|Th|Fr|Sa|Su|PH)\b", lambda m: JOURS[m.group(1)], h)
    h = re.sub(r"\boff\b", "fermé", h)
    h = re.sub(r",(?=\d)", ", ", h)
    return re.sub(r"\s*;\s*", " ; ", h)


def propre_tel(t):
    return re.sub(r"^00\s*352", "+352", (t or "").strip())


def lire(el):
    t = el.get("tags", {})
    cl = classer(t)
    nom = (t.get("name") or "").strip()
    if not cl or not nom or norm(nom) in EXCLUS:
        return None
    rue, num = t.get("addr:street", ""), t.get("addr:housenumber", "")
    site = (t.get("website") or t.get("contact:website") or "").strip()
    if site and "://" not in site:
        site = "https://" + site
    return {
        "nom": nom, "classe": cl,
        "ville": (t.get("addr:city") or "").strip(),
        "adresse": f"{num} {rue}".strip() if rue else "",
        "code_postal": ("L-" + t["addr:postcode"]) if t.get("addr:postcode") else "",
        "telephone": propre_tel(t.get("phone") or t.get("contact:phone") or t.get("mobile") or ""),
        "email": (t.get("email") or t.get("contact:email") or "").strip(),
        "site": site, "caclr": t.get("ref:caclr", ""),
        "horaires": horaires_fr(t.get("opening_hours", "")),
        "osm": f"{el['type']}/{el['id']}", "poids": len(t),
    }


with open(SRC, encoding="utf-8") as f:
    brut = json.load(f)
items = [x for x in (lire(e) for e in brut["elements"]) if x]
# fiches retirées à la demande de l'éditeur : ne jamais les réimporter
with open(os.path.join(ROOT, "data", "osm_exclus.json"), encoding="utf-8") as f:
    exclus = set(json.load(f))
items = [x for x in items if x["osm"] not in exclus]

# --- fusion : d'abord les éléments avec commune (clés limitées à la commune)
parent = list(range(len(items)))


def find(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


def adresses_compatibles(i, j):
    """Une fiche par magasin : deux adresses différentes ne sont jamais fusionnées."""
    a = {norm(items[k]["adresse"]) for k in range(len(items)) if find(k) == find(i)} - {""}
    b = {norm(items[k]["adresse"]) for k in range(len(items)) if find(k) == find(j)} - {""}
    return not a or not b or a == b


vus = {}
for i, it in enumerate(items):
    if not it["ville"]:
        continue
    cles = [("n", norm(it["nom"]), it["classe"][0], it["ville"])]
    if it["site"]:
        cles.append(("d", domaine(it["site"]), it["ville"]))
    if it["caclr"]:
        cles.append(("c", it["caclr"], it["ville"]))
    for c in cles:
        for j in vus.get(c, []):
            if adresses_compatibles(i, j):
                parent[find(i)] = find(j)
                break
        else:
            vus.setdefault(c, []).append(i)

# --- puis ceux sans commune : fusionnés seulement si une seule fiche correspond (même nom ou même site)
par_nom, par_dom = {}, {}
for i, it in enumerate(items):
    if it["ville"]:
        par_nom.setdefault(norm(it["nom"]), set()).add(find(i))
        if it["site"]:
            par_dom.setdefault(domaine(it["site"]), set()).add(find(i))
for i, it in enumerate(items):
    if it["ville"]:
        continue
    cands = set(par_nom.get(norm(it["nom"]), set()))
    if it["site"]:
        cands |= par_dom.get(domaine(it["site"]), set())
    if len(cands) == 1:
        parent[i] = next(iter(cands))

groupes = {}
for i, it in enumerate(items):
    groupes.setdefault(find(i), []).append(it)

fiches, a_completer = [], []
for membres in groupes.values():
    membres.sort(key=lambda m: (not m["ville"], -m["poids"]))
    base = dict(membres[0])
    for m in membres[1:]:
        for k in ("ville", "adresse", "code_postal", "telephone", "email", "site", "horaires"):
            if not base[k] and m[k]:
                base[k] = m[k]
    g, metier = base["classe"]
    fiche = {
        "nom": base["nom"], "groupe": g, "metier": metier, "ville": base["ville"],
        "adresse": base["adresse"], "code_postal": base["code_postal"],
        "telephone": base["telephone"], "email": base["email"], "site": base["site"],
        "horaires": base["horaires"],
        "description": f"{SINGULIER[metier]} à {base['ville']}." if base["ville"] else "",
        "source": "OpenStreetMap", "osm": base["osm"],
    }
    fiche = {k: v for k, v in fiche.items() if v != ""}
    (fiches if base["ville"] else a_completer).append(fiche)

chemin = os.path.join(ROOT, "data", "entreprises.json")
with open(chemin, encoding="utf-8") as f:
    existantes = json.load(f)
existantes = [e for e in existantes if "EXEMPLE" not in e.get("description", "")]
par_ville = {}
for e in existantes:
    par_ville.setdefault(norm(e["ville"]), []).append(e)


def fiche_existante(f_):
    """Même commerce déjà présent : même nom et adresses compatibles, ou même adresse et même enseigne."""
    n, a = norm(f_["nom"]), norm(f_.get("adresse", ""))
    for e in par_ville.get(norm(f_["ville"]), []):
        en, ea = norm(e["nom"]), norm(e.get("adresse", ""))
        if a and a == ea and n.split()[:1] == en.split()[:1]:
            return e
        # la fiche générale d'une enseigne (sans adresse) n'est pas un magasin
        if n == en and not (e.get("enseigne") and not ea) and (not a or not ea or a == ea):
            return e
    return None


nouvelles = []
for f_ in fiches:
    e_ = fiche_existante(f_)
    if e_ is None:
        nouvelles.append(f_)
    elif e_.get("source") == "OpenStreetMap":
        for k_, v_ in f_.items():
            if k_ not in e_ and k_ != "description":
                e_[k_] = v_
nouvelles.sort(key=lambda f: f["nom"].lower())

chemin_ac = os.path.join(ROOT, "data", "osm_a_completer.json")
ac_exist = json.load(open(chemin_ac, encoding="utf-8")) if os.path.exists(chemin_ac) else []
osm_deja = {x.get("osm") for x in ac_exist}
ac_exist += [x for x in a_completer if x.get("osm") not in osm_deja]

toutes = existantes + nouvelles
with open(chemin, "w", encoding="utf-8") as f:
    json.dump(toutes, f, ensure_ascii=False, indent=2)
with open(chemin_ac, "w", encoding="utf-8") as f:
    json.dump(ac_exist, f, ensure_ascii=False, indent=2)

print(f"éléments lus : {len(brut['elements'])}, retenus : {len(items)}, après fusion : {len(fiches) + len(a_completer)}")
print(f"ajoutées au site : {len(nouvelles)} ; sans commune (à compléter) : {len(a_completer)}")
