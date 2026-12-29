#!/usr/bin/env python3
"""Générateur du site Annuaire Pro Luxembourg.

Aucune dépendance : Python 3 suffit.
  python3 build.py
Lit data/*.json et écrit le site statique dans docs/ (servi par GitHub Pages).
"""
import horaires
import math
import base64
import hashlib
import html
import json
import subprocess
import os
import re
import shutil
import unicodedata
from urllib.parse import quote as urlquote, urlparse
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "docs")

# ---------------------------------------------------------------- config
with open(os.path.join(ROOT, "data", "config.json"), encoding="utf-8") as f:
    CFG = json.load(f)

SITE_NAME = CFG["nom_site"]
SITE_URL = CFG["url_site"].rstrip("/")          # ex. https://annuaireprolux.eu
BASE_PATH = CFG["base_path"].rstrip("/")        # "" avec domaine perso, "/annuaireprolux" sinon
FORM_ACTION = CFG["formulaire_action"]
FORM_ACTION_ANNONCES = CFG.get("formulaire_annonces_action", CFG["formulaire_action"])


ICO_TEL = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path d="M7 3H4.5A1.5 1.5 0 0 0 3 4.5C3 14 10 21 19.5 21a1.5 1.5 0 0 0 1.5-1.5V17l-4.5-1.8-2 2a12 12 0 0 1-6-6l2-2L9 5z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>')
ICO_MAIL = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></g></svg>')

ICO_ITIN = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"><path d="M12 3l8 8-8 8-8-8z"/><path d="M8.5 12.5V11a1.5 1.5 0 0 1 1.5-1.5h4.5M13 7.5l1.8 2-1.8 2"/></g></svg>')


def bouton_contact(genre, valeur, nom):
    """Bouton « Voir le numéro » / « Voir l'e-mail » : la valeur n'est pas écrite en clair dans la page (inversée puis encodée en base64), contact.js l'affiche au clic."""
    code = base64.b64encode(valeur[::-1].encode("utf-8")).decode()
    if genre == "g":  # GSM : même affichage que le fixe
        ico, libelle, aria = ICO_TEL, "Voir le GSM", f"Voir le numéro de GSM de {nom}"
    elif genre == "t":
        ico, libelle, aria = ICO_TEL, "Voir le numéro", f"Voir le numéro de téléphone de {nom}"
    else:
        ico, libelle, aria = ICO_MAIL, "Voir l'e-mail", f"Voir l'adresse e-mail de {nom}"
    return (f'<button type="button" class="reveal" data-k="{genre}" data-v="{code}" aria-label="{esc(aria)}">'
            f'{ico}<span>{libelle}</span></button><noscript> Activez JavaScript pour afficher cette information.</noscript>')



def esc(s):
    return html.escape(str(s or ""), quote=True)


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def url(path):
    return f"{BASE_PATH}{path}"


# ---------------------------------------------------------------- données
with open(os.path.join(ROOT, "data", "categories.json"), encoding="utf-8") as f:
    GROUPES = json.load(f)  # {slug: {"nom": ..., "metiers": {slug: libellé}}}
with open(os.path.join(ROOT, "data", "entreprises.json"), encoding="utf-8") as f:
    ENTREPRISES = json.load(f)

SEUIL = int(CFG.get("seuil_pages", 3))  # nb min. de fiches pour créer une page métier / localité

for e in ENTREPRISES:
    g, m = e["groupe"], e["metier"]
    if g not in GROUPES or m not in GROUPES[g]["metiers"]:
        raise SystemExit(f"Groupe/métier inconnu: {g}/{m} ({e['nom']})")
    e["groupe_nom"] = GROUPES[g]["nom"]
    e["metier_nom"] = GROUPES[g]["metiers"][m]
    e["slug"] = e.get("slug") or slugify(f"{e['nom']}-{e['ville']}")  # `slug` facultatif : deux fiches d'une même entreprise
    e["ville_slug"] = slugify(e["ville"])
    e["premium"] = bool(e.get("premium"))

_vus = {}
for e in ENTREPRISES:  # slugs uniques : un même nom dans une même localité reçoit l'adresse en suffixe
    if e["slug"] in _vus:
        e["slug"] = slugify(f"{e['nom']}-{e.get('adresse') or ''}-{e['ville']}")
        if e["slug"] in _vus:
            e["slug"] += f"-{len(_vus)}"
    _vus[e["slug"]] = True

PAR_PAGE = int(CFG.get("par_page", 20))  # nb max. de fiches par page de liste
SEUIL_INDEX = int(CFG.get("seuil_index", 3))  # nb d'informations pour qu'une fiche soit indexée par Google


def est_indexable(e):
    """Une fiche gratuite n'est indexée que si elle est assez complète (anti-contenu pauvre)."""
    if e.get("index") is not None:  # forçage manuel dans les données
        return bool(e["index"])
    if e["premium"]:
        return True
    score = sum(1 for k in ("email", "site", "horaires") if e.get(k))
    score += 1 if e.get("telephone") or e.get("gsm") else 0
    score += 1 if len(e.get("description", "")) > 60 else 0
    if e.get("enseigne_magasin") and e.get("adresse"):  # fiches magasin : l'adresse compte (17 déc. 2026)
        score += 1
    if len(e.get("description", "")) <= 60:  # texte type (« Restaurant à … ») : jamais indexée, même avec toutes ses coordonnées (22 déc. 2026)
        return False
    return score >= SEUIL_INDEX


for e in ENTREPRISES:
    e["indexable"] = est_indexable(e)

# Premium d'abord, puis ordre alphabétique
ENTREPRISES.sort(key=lambda e: (not e["premium"], e["nom"].lower()))

PAR_GROUPE = defaultdict(list)
PAR_METIER = defaultdict(list)
PAR_VILLE = defaultdict(list)
VILLES = {}
for e in ENTREPRISES:
    PAR_GROUPE[e["groupe"]].append(e)
    PAR_METIER[(e["groupe"], e["metier"])].append(e)
    # Catégories secondaires : la même fiche (une seule page) apparaît aussi dans ces listes
    for cg, cm in e.get("categories_sup", []):
        if cg not in GROUPES or cm not in GROUPES[cg]["metiers"]:
            raise SystemExit(f"Catégorie secondaire inconnue: {cg}/{cm} ({e['nom']})")
        if cg != e["groupe"] and e not in PAR_GROUPE[cg]:
            PAR_GROUPE[cg].append(e)
        PAR_METIER[(cg, cm)].append(e)
    PAR_VILLE[e["ville_slug"]].append(e)
    VILLES[e["ville_slug"]] = e["ville"]
for e in ENTREPRISES:  # localités secondaires (`localites_sup`) : la fiche apparaît aussi sur la page de sa commune
    for v in e.get("localites_sup", []):
        if slugify(v) not in VILLES:
            raise SystemExit(f"Localité secondaire inconnue: {v} ({e['nom']})")
        PAR_VILLE[slugify(v)].append(e)



def nb_infos(e):
    """Nombre d'informations d'une fiche : adresse, téléphone, e-mail, site, horaires, vraie description. Une page d'enseigne compte comme complète."""
    if e.get("page_enseigne"):
        return 6
    return (sum(1 for k in ("adresse", "email", "site", "horaires") if e.get(k)) + (1 if e.get("telephone") or e.get("gsm") else 0)
            + (1 if len(e.get("description", "")) > 60 else 0))


# Ordre des listes (22 déc. 2026) : Premium, puis fiches indexées, puis les mieux renseignées ; à égalité, ordre alphabétique
for _l in (*PAR_GROUPE.values(), *PAR_METIER.values(), *PAR_VILLE.values()):
    _l.sort(key=lambda e: (not e["premium"], not e["indexable"], -nb_infos(e), e["nom"].lower()))

PAGES_VILLE = {v for v, l in PAR_VILLE.items() if len(l) >= SEUIL}
# Petite localité ou petit métier (moins de 10 fiches) sans aucune fiche indexée : page de liste en noindex, sauf si Google l'affiche déjà (22 et 24 déc. 2026)
VILLES_NOINDEX = {v for v in PAGES_VILLE if len(PAR_VILLE[v]) < 10 and not any(e["indexable"] for e in PAR_VILLE[v])
                  and v not in CFG.get("localites_index", [])}
PAGES_METIER = {k for k, l in PAR_METIER.items() if len(l) >= SEUIL}
METIERS_NOINDEX = {k for k in PAGES_METIER if len(PAR_METIER[k]) < 10 and not any(e["indexable"] for e in PAR_METIER[k])
                   and "/".join(k) not in CFG.get("metiers_index", [])}


# ---------------------------------------------------------------- blog
AGENCE_DOMAINE = "agence-r-p-visibility.eu"


def est_agence(href):
    """Lien vers le site de l'agence (éditeur) : toujours en nofollow, sauf depuis sa fiche (champ `dofollow`)."""
    hote = (urlparse(href).hostname or "").lower()
    return hote == AGENCE_DOMAINE or hote.endswith("." + AGENCE_DOMAINE)


def article_fiche(e):
    """Ligne « À lire » vers un article du blog (champ facultatif `article: <slug>` sur une fiche) ; rien si l'article n'est pas publié."""
    s = e.get("article")
    a = next((x for x in ARTICLES if x["slug"] == s), None) if s else None
    if not a:
        return ""
    return f'<p class="lire-article">À lire : <a href="{url("/blog/" + a["slug"] + "/")}">{esc(a["titre"])}</a></p>\n'



ACTIVITES_REFUSEES = [
    "les jeux d'argent, les paris et les casinos en ligne",
    "les produits et services illicites (stupéfiants, armes, contrefaçons)",
    "les contenus et services pour adultes",
    "les arnaques et promesses d'argent facile (pyramides, « revenus garantis »)",
    "les crédits et placements financiers proposés sans autorisation",
    "les produits de santé aux promesses miraculeuses",
    "les faux avis, l'achat d'abonnés et les faux comptes",
    "les contenus haineux, discriminatoires ou violents",
]


def activites_refusees():
    """Liste (non exhaustive) des activités refusées, en une phrase : même texte partout sur le site."""
    return "; ".join(ACTIVITES_REFUSEES)


def encart_conditions():
    """Encart « Avant de vous inscrire » (page Référencer mon entreprise)."""
    return ('<div class="aj-conditions" id="conditions"><h2>Avant de vous inscrire</h2>'
            "<ul><li><strong>Entreprises établies au Luxembourg uniquement.</strong> Toute demande d'une entreprise d'un autre pays est supprimée.</li>"
            "<li><strong>Activités refusées</strong> (liste non exhaustive) :<ul class=\"refus\">"
            + "".join(f"<li>{x[0].upper() + x[1:]}</li>" for x in ACTIVITES_REFUSEES) + "</ul></li>"
            "<li>Nous nous réservons le droit de refuser ou de supprimer toute fiche, sans préavis.</li></ul></div>")



def rel_lien(href, rel, annonceur=None, rel_autres="noopener"):
    """rel d'un lien externe. Sans `annonceur` : `rel` pour tous (comportement historique).
    Avec `annonceur` (domaines séparés par des virgules) : `rel` (sponsored) seulement pour ces domaines,
    `rel_autres` (noopener) pour les autres liens externes (sources)."""
    if not annonceur:
        return rel
    hote = (urlparse(href).hostname or "").lower()
    hote = hote[4:] if hote.startswith("www.") else hote
    for d in annonceur.split(","):
        d = d.strip().lower()
        d = d[4:] if d.startswith("www.") else d
        if d and (hote == d or hote.endswith("." + d)):
            return rel
    return rel_autres


def md_html(texte, rel, annonceur=None, rel_autres="noopener", seul=False):
    """Mini-Markdown : ## et ### titres, - listes, 1. listes numérotées, <a id="…"></a> seul (ancre du titre suivant), **gras**, [texte](url), ![alt](fichier) seul dans son paragraphe. Les liens externes reçoivent `rel`
    (ou, si `annonceur` est donné, seuls les liens vers l'annonceur : les autres reçoivent `rel_autres`).
    `seul` (articles sponsorisés, 22 déc. 2026) : seuls les liens vers l'annonceur restent cliquables, les autres deviennent du texte."""
    def inline(t):
        t = esc(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)

        def lien(m):
            href = html.unescape(m.group(2))
            if seul and not href.startswith("tel:") and not (href.startswith(("http://", "https://")) and rel_lien(href, rel, annonceur, None) == rel):
                return m.group(1)
            if href.startswith(("http://", "https://")):
                r = "nofollow noopener" if est_agence(href) else rel_lien(href, rel, annonceur, rel_autres)
                return f'<a href="{esc(href)}" rel="{r}" target="_blank">{m.group(1)}</a>'
            return f'<a href="{esc(href)}">{m.group(1)}</a>'
        return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lien, t)

    sortie, ancre = [], ""
    for bloc in re.split(r"\n\s*\n", texte.strip()):
        lignes = bloc.strip().splitlines()
        image = re.fullmatch(r"!\[([^\]]+)\]\(([\w.-]+)\)", bloc.strip())
        m_ancre = re.fullmatch(r'<a id="([\w-]+)"></a>', bloc.strip())
        if m_ancre:
            ancre = f' id="{m_ancre.group(1)}"'
            continue
        if image:  # ![texte alternatif](fichier de assets/blog/)
            alt, fichier = image.groups()
            if not os.path.isfile(os.path.join(ROOT, "assets", "blog", fichier)):
                raise SystemExit(f"Image d'article introuvable : assets/blog/{fichier}")
            sortie.append(f'<p><img src="{url("/blog-img/" + fichier)}" alt="{esc(alt)}" loading="lazy" style="display:block;max-width:100%;height:auto"></p>')
        elif all(l.startswith(">") for l in lignes):  # encart mis en évidence : lignes commençant par « > »
            sortie.append('<aside class="encart-aide">' + inline(" ".join(l.lstrip(">").strip() for l in lignes)) + "</aside>")
        elif len(lignes) > 1 and all(l.startswith("|") and l.rstrip().endswith("|") for l in lignes):  # tableau : 1re ligne = titres des colonnes
            rangs = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lignes]
            tete = rangs[0]
            sortie.append('<table class="tab-article"><thead><tr>' + "".join(f'<th scope="col">{inline(c)}</th>' for c in tete) + "</tr></thead><tbody>" + "".join(
                f'<tr><th scope="row">{inline(r[0])}</th>' + "".join(f'<td data-titre="{esc(t)}">{inline(c)}</td>' for t, c in zip(tete[1:], r[1:])) + "</tr>"
                for r in rangs[1:]) + "</tbody></table>")
        elif all(l.startswith("- ") for l in lignes):
            sortie.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lignes) + "</ul>")
        elif all(re.match(r"\d+\. ", l) for l in lignes):
            sortie.append("<ol>" + "".join("<li>" + inline(l.split(". ", 1)[1]) + "</li>" for l in lignes) + "</ol>")
        elif bloc.startswith("### "):
            sortie.append(f"<h3>{inline(bloc[4:].strip())}</h3>")
        elif bloc.startswith("## "):
            sortie.append(f"<h2{ancre}>{inline(bloc[3:].strip())}</h2>")
            ancre = ""
        else:
            sortie.append(f"<p>{inline(' '.join(l.strip() for l in lignes))}</p>")
    return "\n".join(sortie)


def _date_ajout_git(chemin):
    """Horodatage du premier commit du fichier (0 si inconnu) : sert à départager deux articles de même date."""
    try:
        r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%ct", "--", chemin],
                           cwd=ROOT, capture_output=True, text=True, timeout=20)
        v = [int(x) for x in r.stdout.split()]
        return min(v) if v else 0
    except Exception:
        return 0


def charger_articles():
    dossier = os.path.join(ROOT, "data", "articles")
    res = []
    for nom in sorted(os.listdir(dossier)) if os.path.isdir(dossier) else []:
        if not nom.endswith(".md") or nom.startswith("_"):
            continue
        brut = open(os.path.join(dossier, nom), encoding="utf-8").read()
        entete, _, corps = brut.partition("\n---\n")
        meta = {}
        for l in entete.splitlines():
            if ":" in l:
                k, v = l.split(":", 1)
                meta[k.strip()] = v.strip()
        for k in ("titre", "date", "resume"):
            if not meta.get(k):
                raise SystemExit(f"Article {nom} : champ « {k} » manquant")
        meta["slug"] = meta.get("slug") or slugify(nom[:-3])
        meta["sponsorise"] = meta.get("sponsorise", "oui").lower() in ("oui", "true", "1")
        meta["corps"] = corps
        meta["_ajout"] = _date_ajout_git(os.path.join(dossier, nom))
        meta["_nom"] = nom
        res.append(meta)
    # Publication différée : un article daté dans le futur n'est pas publié avant sa date (build du jour, UTC en CI).
    # PUBLIER_TOUT=1 pour prévisualiser tous les articles en local.
    if not os.environ.get("PUBLIER_TOUT"):
        aujourdhui = date.today().isoformat()
        futurs = {a["slug"] for a in res if a["date"] > aujourdhui}
        res = [a for a in res if a["date"] <= aujourdhui]
        for a in res:  # pas de lien vers un article pas encore publié
            a["corps"] = re.sub(r"\[([^\]]+)\]\(/blog/([^/)]+)/\)",
                                lambda m: m.group(1) if m.group(2) in futurs else m.group(0), a["corps"])
            if a.get("articles_lies"):
                a["articles_lies"] = ", ".join(x.strip() for x in a["articles_lies"].split(",") if x.strip() and x.strip() not in futurs)
    # plus récent d'abord ; à date égale, le dernier ajouté au dépôt passe devant
    return sorted(res, key=lambda a: (a["date"], a["_ajout"], a["_nom"]), reverse=True)


_CFG_T = json.load(open(os.path.join(ROOT, "data", "themes.json"), encoding="utf-8"))
THEMES = [{"nom": n, "slug": slugify(n)} for n in _CFG_T["themes"]]
THEME_PAR_SLUG = {t["slug"]: t for t in THEMES}
PAYS_BLOG = _CFG_T["pays"]
PAYS_PAR_SLUG = {p["slug"]: p for p in PAYS_BLOG}
ARTICLES = charger_articles()
for _a in ARTICLES:
    _a["theme_slug"] = slugify(_a.get("theme", "Divers"))
    if _a["theme_slug"] not in THEME_PAR_SLUG:
        raise SystemExit(f"Article {_a['titre']} : thème « {_a.get('theme')} » inconnu (voir data/themes.json)")
    _a["pays_slug"] = slugify(_a.get("pays", "Luxembourg"))
    if _a["pays_slug"] not in PAYS_PAR_SLUG:
        raise SystemExit(f"Article {_a['titre']} : pays « {_a.get('pays')} » inconnu (Luxembourg, Belgique ou France)")
    _a["_ch"] = f"/blog/{_a['slug']}/"
    _a["_auteur_txt"] = _a.get("auteur", "")


# ---------------------------------------------------------------- bio d'auteur (encart de fin d'article)
BIO_FIXE = ("Au quotidien, nous travaillons avec GitHub, Cloudflare, HTML, CSS et nos amis les IA "
            "(Claude, Grok ou ChatGPT) : ils nous rendent plus productifs et nous aident à régler quelques problèmes. "
            "Pas tous, malheureusement. Vous souhaitez être plus visible ? N'hésitez pas à nous contacter.")
# Articles signés Agence R-P Visibility : prénom de l'auteur sous le titre de l'encart + texte fixe centré sur le référencement
BIO_RP = ("Le référencement, le SEO, le GEO, c'est au quotidien. "
          "Vous souhaitez être plus visible ? N'hésitez pas à nous contacter.")
_BIO_SVG = {
    "agence": '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "linkedin": '<path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6z"/><rect x="2" y="9" width="4" height="12"/><circle cx="4" cy="4" r="2"/>',
    "x": '<path d="M4 4l16 16M20 4 4 20"/>',
}
BIO_LIENS = [("agence", "Agence RP", "https://agence-r-p-visibility.eu/", "nofollow "),
             ("linkedin", "LinkedIn", "https://lu.linkedin.com/in/seb-lux-77792818", "me "),
             ("x", "X", "https://x.com/Seb_Run_Nature", "me ")]


def bio_auteur(phrase, auteur="", liens=True):
    """Encart « À propos de l'auteur » : phrase adaptée à l'article (champ `bio:`) + texte fixe sobre + liens courts à pictogrammes SVG (Agence RP, LinkedIn, X)."""
    if not phrase:
        return ""
    lis = "".join(
        f'<li><a href="{u}" rel="{r}noopener" target="_blank"><svg viewBox="0 0 24 24" aria-hidden="true">{_BIO_SVG[i]}</svg>{n}</a></li>'
        for i, n, u, r in BIO_LIENS)
    rp = "R-P Visibility" in (auteur or "")
    return (f'<aside class="auteur-bio" aria-label="À propos de l\'auteur"><h2>À propos de l\'auteur</h2>'
            f'<p>{html.escape(phrase)} {BIO_RP if rp else BIO_FIXE}</p>' + (f'<ul>{lis}</ul>' if liens else '') + '</aside>')


LIENS_SANTE = [
    ("Pharmacie.lu", "https://www.pharmacie.lu/", "Pharmacies de garde"),
    ("112.lu", "https://112.public.lu/fr.html", "Portail des secours au Grand-Duché"),
    ("Cns.lu", "https://cns.public.lu/fr.html", "Caisse nationale de santé"),
    ("Secu.lu", "https://www.secu.lu/", "Institutions de sécurité sociale"),
    ("Guichet.lu", "https://guichet.public.lu/fr.html", "Démarches et formulaires en ligne"),
]


def _lire_json(nom):
    with open(os.path.join(ROOT, "data", nom), encoding="utf-8") as f:
        return json.load(f)


GEO = _lire_json("geo.json")      # position de chaque localité (GeoNames), voir tools/geo.py
CARTE = _lire_json("carte.json")  # contour du Luxembourg (Natural Earth)


def _point(lat, lon):
    return (round(40 + (lon - CARTE["lon0"]) * CARTE["kx"], 1), round(12 + (CARTE["lat1"] - lat) * CARTE["ky"], 1))


def _distance(a, b):
    """Distance approchée en km entre deux localités ; 999 si l'une est inconnue."""
    if a == b:
        return 0.0
    if a not in GEO or b not in GEO:
        return 999.0
    return round(111 * math.hypot(GEO[a][0] - GEO[b][0], (GEO[a][1] - GEO[b][1]) * 0.646), 1)


def carte_fiche(e, adr):
    """Carte du pays avec la localité et bouton Itinéraire, seulement si la fiche a une adresse."""
    if not e.get("adresse") or e["ville"] not in GEO:
        return ""
    x, y = _point(*GEO[e["ville"]])
    repere = ""
    if _distance(e["ville"], "Luxembourg") > 3:
        lx, ly = _point(49.611, 6.130)
        repere = f'<circle cx="{lx}" cy="{ly}" r="4" fill="#9bb5a8"/><text x="{lx + 10}" y="{ly + 12}" font-size="12" fill="#5b7468">Luxembourg-Ville</text>'
    itin = f"https://www.google.com/maps/dir/?api=1&destination={urlquote(adr + ', Luxembourg')}"
    return (f'<div class="loc"><svg viewBox="30 0 230 250" role="img" aria-label="Carte du Luxembourg : {esc(e["ville"])}">'
            f'<path d="{CARTE["path"]}" fill="#fff" stroke="#21724e" stroke-width="2" stroke-linejoin="round"/>{repere}'
            f'<circle cx="{x}" cy="{y}" r="14" fill="#21724e" opacity=".18"/><circle cx="{x}" cy="{y}" r="6" fill="#21724e" stroke="#fff" stroke-width="2"/></svg>'
            f'<div><strong>{esc(e["ville"])}</strong><span>{esc(adr)}</span>'
            f'<a href="{itin}" rel="nofollow noopener" target="_blank">Itinéraire →</a></div></div>')


def suggestions_fiche(e, par_metier):
    """Trois fiches du même métier, les plus proches. Jamais sur une fiche Premium (pas de concurrents chez un client)."""
    if e["premium"]:
        return ""
    autres = [a for a in par_metier[(e["groupe"], e["metier"])] if a["slug"] != e["slug"] and a["nom"] != e["nom"]]
    # fiches indexées à 10 km au plus d'abord (22 déc. 2026), puis les plus proches ; à égalité : Premium, puis un ordre qui varie d'une fiche à l'autre
    autres.sort(key=lambda a: (not (a["indexable"] and _distance(e["ville"], a["ville"]) <= 10), _distance(e["ville"], a["ville"]), not a["premium"], not a["indexable"], not a.get("adresse"),
                               hashlib.md5((e["slug"] + a["slug"]).encode()).hexdigest()))
    cartes, noms = [], set()
    for a in autres:
        if a["nom"] in noms:
            continue
        noms.add(a["nom"])
        adresse = f'<span>{esc(a["adresse"])}</span>' if a.get("adresse") else ""
        cartes.append(f'<li><a href="{url("/entreprise/" + a["slug"] + "/")}"><b>{esc(a["nom"])}</b>'
                      f'<span>{esc(a["metier_nom"])} · {esc(a["ville"])}</span>{adresse}<em>Voir la fiche →</em></a></li>')
        if len(cartes) == 3:
            break
    if not cartes:
        return ""
    return f'<section class="sug"><h2>D\'autres adresses qui pourraient vous intéresser</h2><ul>{"".join(cartes)}</ul></section>'


def pub_fiche(e):
    """Emplacement d'une publicité maison (assets/pub.js). Montre de Vie n’apparaît pas sur les fiches de santé."""
    sans = ' data-sans="mv"' if e["groupe"] == "sante" else ""
    return f'<div class="pub-maison"{sans}></div>'


# ---------------------------------------------------------------- pages d'enseigne (pilote Lidl, déc. 2026)
# Une fiche avec `page_enseigne: "<enseigne>"` devient la page de l'enseigne : elle liste toutes les fiches
# `enseigne_magasin: "<enseigne>"`, et chacune de ces fiches renvoie vers elle. Textes : data/enseignes.json.
ENSEIGNES = _lire_json("enseignes.json")
PAGE_ENSEIGNE = {e["page_enseigne"]: e for e in ENTREPRISES if e.get("page_enseigne")}
for _k in PAGE_ENSEIGNE:
    if _k not in ENSEIGNES:
        raise SystemExit(f"Enseigne absente de data/enseignes.json : {_k}")


def grandes_enseignes(g, m):
    """Liens vers les pages d'enseigne d'un métier, au-dessus de sa liste (22 déc. 2026)."""
    pages = sorted((e for e in PAGE_ENSEIGNE.values() if (e["groupe"], e["metier"]) == (g, m)), key=lambda e: ENSEIGNES[e["page_enseigne"]]["nom"].lower())
    if not pages:
        return ""
    liens = "".join(f'<a class="chip" href="{url("/entreprise/" + e["slug"] + "/")}">{esc(ENSEIGNES[e["page_enseigne"]]["nom"])}</a>' for e in pages)
    return f'<nav class="chips chips-liens" aria-label="Grandes enseignes"><strong>{"Grandes enseignes" if len(pages) > 1 else "Grande enseigne"} :</strong> {liens}</nav>'


def magasins_enseigne(cle):
    return sorted((a for a in ENTREPRISES if a.get("enseigne_magasin") == cle), key=lambda a: slugify(a["ville"]))


def lien_page_enseigne(e):
    """Sur une fiche magasin : lien vers la page de son enseigne, quand elle existe."""
    p = PAGE_ENSEIGNE.get(e.get("enseigne_magasin"))
    if not p:
        return ""
    nom = ENSEIGNES[e["enseigne_magasin"]]["nom"]
    return (f'<p class="v2-enseigne"><a href="{url("/entreprise/" + p["slug"] + "/")}">'
            f'{esc(ENSEIGNES[e["enseigne_magasin"]].get("lien") or f"Tous les magasins {nom} au Luxembourg")} →</a></p>')


def texte_lien(p):
    """Paragraphe : texte simple, ou [avant, texte du lien, adresse interne, après] pour y placer un lien interne."""
    if isinstance(p, str):
        return esc(p)
    avant, texte, chemin, apres = p
    return f'{esc(avant)}<a href="{url(chemin)}">{esc(texte)}</a>{esc(apres)}'


# Article du blog à signaler sous la liste d'un métier (clé "groupe/metier", ou "groupe" pour une catégorie) : articles de l'annuaire seulement, jamais un article sponsorisé (22 déc. 2026)
_CNVV = ["À lire sur le blog : ", "victime de violence au Luxembourg, qui appeler 24 h/24", "/blog/victime-de-violence-luxembourg-qui-appeler-cnvv/", "."]
ARTICLE_METIER = {
    "sante/psychotherapeute": _CNVV,
    "sante/medecin-generaliste": _CNVV,
    "commerces/alimentation": ["À lire sur le blog : ", "comment comparer les promotions des supermarchés avec moinscher.lu", "/blog/moinscher-lu-comparateur-promotions-luxembourg/", "."],
    "informatique-web/services-informatiques": ["À lire sur le blog : ", "quelles sont les plus grandes entreprises informatiques au Luxembourg", "/blog/plus-grandes-entreprises-informatiques-luxembourg/", "."],
    "informatique-web": ["À lire sur le blog : ", "à quoi sert une agence de référencement au Luxembourg", "/blog/agence-referencement-luxembourg-a-quoi-ca-sert/", "."],
}
# Guide PDF « Trouver un artisan » : catégorie Bâtiment et métiers d'artisans, sans les architectes (profession libérale) (22 déc. 2026)
_GUIDE = "/guide-artisan-luxembourg/"
ARTICLE_METIER.update({
    "batiment": ["Avant de signer un devis : ", "notre guide gratuit pour trouver un artisan au Luxembourg", _GUIDE, ", avec une fiche à imprimer pour comparer trois devis."],
    **{f"batiment/{m}": [avant, texte, _GUIDE, apres] for m, avant, texte, apres in (
        ("plombier", "Des travaux de plomberie en vue ? ", "Lisez le guide gratuit pour choisir un artisan", " : questions à poser, devis, garanties."),
        ("electricien", "Avant de confier votre installation électrique, ", "vérifiez l'entreprise avec notre guide gratuit", " : autorisation d'établissement, assurance, devis."),
        ("chauffagiste", "Une chaudière à remplacer ? ", "Le guide gratuit pour trouver un artisan", " explique le devis, l'acompte et la TVA à 3 %."),
        ("peintre", "Plusieurs devis de peinture à départager ? ", "Notre guide gratuit", " contient une fiche à imprimer pour en comparer trois."),
        ("menuisier", "Fenêtres, portes, escalier : ", "le guide gratuit pour lire un devis d'artisan", " vous aide à repérer ce qui manque avant de signer."),
        ("couvreur", "Une toiture ou une fenêtre de toit à refaire ? ", "Notre guide gratuit pour trouver un couvreur sans se faire avoir", " montre comment repérer un site trompeur et lire un devis."),
        ("carreleur", "Avant de verser un acompte, ", "consultez notre guide gratuit sur le choix d'un artisan", "."),
        ("vitrier", "Avant d'accepter un devis, ", "consultez notre guide gratuit sur le choix d'un artisan", "."),
        ("platrier", "Façade ou plâtrerie : ", "le guide gratuit pour bien choisir son artisan", " rappelle les vérifications à faire avant de signer."),
        ("construction", "Garantie de dix ans, réception, assurance : ", "le guide gratuit pour choisir une entreprise au Luxembourg", " explique ces règles simplement."),
        ("amenagement-interieur", "Vous rénovez votre logement ? ", "Le guide gratuit pour bien choisir ses artisans", " aborde aussi la TVA à 3 %."),
        ("jardinier-paysagiste", "Avant un aménagement extérieur, ", "le guide gratuit pour choisir un artisan", " liste les questions à poser et les points à vérifier dans le devis."),
    )},
})
for _p in ARTICLE_METIER.values():
    if any(_p[2] == f"/blog/{a['slug']}/" and a["sponsorise"] for a in ARTICLES):
        raise SystemExit(f"ARTICLE_METIER : article sponsorisé à ne pas relier ({_p[2]})")


def encart_comparatif(e):
    """Encart à bouton vers un comparatif externe (clé `comparatif` de data/enseignes.json), page d'enseigne et fiches magasin."""
    c = ENSEIGNES.get(e.get("page_enseigne") or e.get("enseigne_magasin"), {}).get("comparatif")
    if not c:
        return ""
    return (f'<aside class="ens-comparatif"><div><h2>{esc(c["titre"])}</h2><p>{esc(c["texte"])}</p></div>'
            f'<a href="{esc(c["url"])}" rel="nofollow noopener" target="_blank">{esc(c["bouton"])} <span aria-hidden="true">→</span></a></aside>')


def corps_enseigne(e):
    """Contenu propre à la page d'une enseigne : ses magasins, les ouvertures annoncées, puis les textes et leurs sources."""
    cle = e.get("page_enseigne")
    if not cle:
        return ""
    t, mags = ENSEIGNES[cle], magasins_enseigne(cle)
    lien = lambda a, texte: f'<a href="{url("/entreprise/" + a["slug"] + "/")}">{texte}</a>'
    cartes = "".join(
        f'<li>{lien(a, "<b>" + esc(a["nom"]) + "</b><span>" + esc(a["adresse"] + ", " + a["code_postal"] + " " + a["ville"]) + "</span>" + ("<small>" + esc(a["faits_magasin"]) + "</small>" if a.get("faits_magasin") else ""))}</li>'
        for a in mags)
    venir = "".join(f"<li><b>{esc(n)}</b> : {esc(x)}</li>" for n, x in t.get("a_venir", []))
    h = (f'<section class="ens-mags"><h2>{esc(t["h2_magasins"])}</h2><p>{esc(t["intro_magasins"])}</p><ul class="ens-liste">{cartes}</ul>'
         + (f'<h3>Travaux et ouvertures annoncés</h3><ul class="ens-venir">{venir}</ul>' if venir else "") + "</section>")
    blocs = ""
    for s in t["sections"]:
        proches = ""
        for v in s.get("proches", []):
            a = min(mags, key=lambda m: _distance(v, m.get("ville_carte") or m["ville"]))
            km = f'{_distance(v, a.get("ville_carte") or a["ville"]):.1f}'.replace(".", ",")
            proches += f"<li><b>{esc(v)}</b> : {lien(a, esc(a['nom']))}, à environ {km} km</li>"
        blocs += (f'<section><h2>{esc(s["titre"])}</h2>' + "".join(f"<p>{texte_lien(p)}</p>" for p in s["paragraphes"])
                  + (f'<ul class="ens-proches">{proches}</ul>' if proches else "") + "</section>")
    src = " · ".join(f'<a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(n)}</a>' for n, u in t["sources"])
    return f'{h}<div class="ens-texte">{blocs}<p class="ens-src">Informations vérifiées le {date_fr(t["verifie"])}. Sources : {src}.</p></div>'


def liens_sante(e):
    """Encart « Liens utiles » sous les fiches des métiers de santé seulement (médical et paramédical)."""
    if e.get("groupe") != "sante" or e.get("metier") in ("association-sante", "bien-etre"):
        return ""
    lis = "".join(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{n}</a><span>{t}</span></li>' for n, u, t in LIENS_SANTE)
    return ('<hr class="sep-liens"><aside class="liens-sante" aria-labelledby="ls-t"><h2 id="ls-t">Liens utiles santé</h2>'
            f'<ul>{lis}</ul></aside>')


LIENS_ALIMENTATION = [
    ("Moinscher.lu", "https://moinscher.lu/", "Comparateur de promotions", "moinscher"),
    ("ULC.lu", "https://www.ulc.lu/", "Union luxembourgeoise des consommateurs", "ulc"),
    ("Securite-alimentaire.lu", "https://securite-alimentaire.lu/", "Portail officiel de l'ALVA : rappels de produits", "alva"),
    ("CECluxembourg.lu", "https://www.cecluxembourg.lu/", "Centre européen des consommateurs", "cec"),
]


def rel_moinscher(e):
    """Lien moinscher.lu des encarts « Liens utiles » : toujours en nofollow (13 déc. 2026)."""
    return "nofollow noopener"


def liens_utiles(e):
    """Encart « Liens utiles » des enseignes alimentaires (champ `liens_utiles: true`) : moinscher.lu et ULC."""
    if not e.get("liens_utiles"):
        return ""
    lis = ""
    for n, u, t, k in LIENS_ALIMENTATION:
        rel = rel_moinscher(e) if k == "moinscher" else "nofollow noopener"
        lis += f'<li><a href="{u}" rel="{rel}" target="_blank">{n}</a><span>{t}</span></li>'
    return ('<hr class="sep-liens"><aside class="liens-sante liens-utiles" aria-labelledby="lu-t"><h2 id="lu-t">Liens utiles</h2>'
            f'<ul>{lis}</ul></aside>')


def date_fr(iso):
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
            "septembre", "octobre", "novembre", "décembre"]
    a, m, j = iso.split("-")
    return f"{int(j)} {mois[int(m) - 1]} {a}"


# ---------------------------------------------------------------- gabarits
_ICO = {
    "store": '<path d="M3 21h18M3 7v1a3 3 0 0 0 6 0V7m0 1a3 3 0 0 0 6 0V7m0 1a3 3 0 0 0 6 0V7H3l2-4h14l2 4M5 21V10.85M19 21V10.85M9 21v-4a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v4"/>',
    "annonce": '<path d="M18 8a3 3 0 0 1 0 6M10 8v11a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1v-5M12 8l4.5-3.8A.9.9 0 0 1 18 4.9v12.2a.9.9 0 0 1-1.5.7L12 14H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/>',
    "plus": '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    "blog": '<path d="M4 4h16v16H4zM8 9h8M8 13h8M8 17h5"/>',
    "tel": '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
    "maison": '<path d="M3 11l9-7 9 7M5 10v10h5v-6h4v6h5V10"/>',
    "visi": '<path d="M3 17l6-6 4 4 8-8M14 7h7v7"/>',
}


def ico(nom):
    return (f'<svg class="ico-nav" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICO[nom]}</svg>')


# Repli des apparitions au défilement de l'accueil pour les navigateurs sans animation-timeline (Safari, Firefox)
# Ligne du copyright : apparaît 1 s après l'arrivée en bas de page (sans JS ou avec moins d'animations : visible tout de suite)
SCRIPT_FOOT = """<script>(function(){var b=document.querySelector('.foot-bar');if(!b||!window.IntersectionObserver||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches))return;b.classList.add('fb-att');var o=new IntersectionObserver(function(es){if(es[0].isIntersecting){b.classList.add('vu');o.disconnect();}},{threshold:.5});o.observe(b);})();</script>"""
SCRIPT_SCROLL = """<script>(function(){if(!window.IntersectionObserver||(window.CSS&&CSS.supports&&CSS.supports('animation-timeline','view()'))||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches))return;var o=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('vu');o.unobserve(e.target);}});},{rootMargin:'0px 0px -12% 0px'});document.querySelectorAll('.categories-picto,.nouveaux').forEach(function(s){var r=s.getBoundingClientRect();if(r.top<innerHeight*.88)return;s.classList.add('sd-io');o.observe(s);});})();</script>"""
SCRIPT_PLX = """<script>(function(){var l=document.querySelectorAll('.plx-l');if(!l.length||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches))return;var t=false;function m(){t=false;var y=window.scrollY||0;for(var i=0;i<l.length;i++){l[i].style.transform='translate3d(0,'+(y*l[i].getAttribute('data-vitesse')).toFixed(1)+'px,0)';}}window.addEventListener('scroll',function(){if(!t){t=true;requestAnimationFrame(m);}},{passive:true});})();</script>"""



# Page /annuaire-inverse/ : même logique que la petite recherche de l'en-tête, résultat affiché en grand.
SCRIPT_INVERSE = """<script>(function(){var f=document.getElementById('inv-form'),n=document.getElementById('inv-num'),r=document.getElementById('inv-res'),base;
if(!f)return;
function dire(t){r.textContent='';var p=document.createElement('p');p.textContent=t;r.appendChild(p);}
f.addEventListener('submit',function(ev){ev.preventDefault();
var v=n.value.replace('(0)','').replace(/[^0-9+]/g,''),c=v.replace(/^([+]|00)352/,'').replace(/[^0-9]/g,'');
if(c.length>8&&c.indexOf('352')===0)c=c.slice(3);
if(c.length<5){dire('Ce numéro est trop court.');return;}
base=base||fetch('__JSON__').then(function(x){if(!x.ok)throw 0;return x.json();});
Promise.all([base,crypto.subtle.digest('SHA-256',new TextEncoder().encode(c))]).then(function(t){
var h=Array.prototype.map.call(new Uint8Array(t[1]),function(o){return ('0'+o.toString(16)).slice(-2);}).join(''),l=t[0][h];
if(!l){dire("Ce numéro ne figure sur aucune fiche de l'annuaire. Voyez plus bas que faire.");return;}
dire(l.length>1?'Ce numéro figure sur plusieurs fiches :':'Ce numéro figure sur la fiche de :');
var u=document.createElement('ul');l.slice(0,10).forEach(function(e){var li=document.createElement('li'),a=document.createElement('a');a.href=e[2];a.textContent=e[0]+' · '+e[1];li.appendChild(a);u.appendChild(li);});r.appendChild(u);
var p=document.createElement('p');p.className='small';p.textContent="Un numéro affiché peut être usurpé : au moindre doute, rappelez au numéro que vous connaissez déjà.";r.appendChild(p);
}).catch(function(){base=null;dire('La recherche est indisponible pour le moment.');});});})();</script>"""


def corps_inverse(nb):
    """Page outil « annuaire inversé » : recherche + explication. `nb` = numéros distincts, compté au build."""
    nb_txt = f"{nb:,}".replace(",", "\u202f")
    art = next((a for a in ARTICLES if a["_ch"].endswith("/numero-inconnu-luxembourg-qui-appelle/")), None)
    lien_art = (f'<p>Pour aller plus loin : <a href="{url(art["_ch"])}">numéro inconnu au Luxembourg, comment savoir qui appelle</a>.</p>' if art else "")
    ext = 'rel="nofollow noopener" target="_blank"'
    return f"""
<div class="inverse">
<h1>Annuaire inversé Luxembourg : qui m'a appelé ?</h1>
<p class="lead">Saisissez le numéro reçu. S'il figure sur une fiche de l'annuaire, vous voyez le nom du professionnel ou de l'entreprise et sa localité.</p>
<section class="inv-encart" aria-labelledby="inv-titre">
<h2 id="inv-titre">Quel numéro vous a contacté ?</h2>
<form id="inv-form" class="inv-form" role="search">
  <input id="inv-num" type="tel" inputmode="tel" placeholder="Exemple : +352 …" aria-label="Numéro de téléphone reçu" required>
  <button type="submit">Chercher</button>
</form>
<div id="inv-res" class="inv-res" role="status"></div>
<noscript><p>La recherche par numéro a besoin de JavaScript.</p></noscript>
<p class="small">La recherche porte sur {nb_txt} numéros de professionnels référencés, pas sur les particuliers. Elle se fait dans votre navigateur : le numéro saisi ne nous est pas envoyé.</p>
</section>

<h2>Comment fonctionne un annuaire inversé</h2>
<p>Un annuaire classique part d'un nom pour donner un numéro. Un annuaire inversé fait le chemin contraire : il part du numéro pour retrouver le nom. Il ne devine rien. Il compare le numéro saisi à ceux qu'il connaît déjà, et ne peut donc répondre que pour les numéros présents dans sa base.</p>
<ol>
  <li>Copiez le numéro depuis le journal d'appels. Les espaces et l'indicatif +352 ou 00352 sont acceptés.</li>
  <li>Lancez la recherche.</li>
  <li>Ouvrez la fiche pour vérifier l'activité et l'adresse avant de rappeler.</li>
</ol>

<h2>Reconnaître un numéro luxembourgeois</h2>
<p>L'indicatif du Luxembourg est le <strong>+352</strong>. Il n'y a ni indicatif régional à composer ni zéro à retirer.</p>
<ul>
  <li><strong>Commence par 6, neuf chiffres :</strong> mobile (GSM), par exemple 621, 661 ou 691.</li>
  <li><strong>800 :</strong> numéro gratuit.</li>
  <li><strong>801 :</strong> numéro à coûts partagés.</li>
  <li><strong>900, 901, 905 :</strong> numéro à revenus partagés, c'est-à-dire surtaxé. À ne pas rappeler sans savoir pourquoi.</li>
</ul>

<h2>Ce que la recherche ne dit pas</h2>
<ul>
  <li>Une absence de résultat ne rend pas un numéro suspect. Une ligne directe, un particulier ou une entreprise non référencée n'apparaissent pas.</li>
  <li>Un résultat ne prouve pas que cette entreprise vous a appelé. Des fraudeurs affichent parfois un numéro qui n'est pas le leur (<em>spoofing</em>).</li>
  <li>Une fiche peut être ancienne. Si un numéro n'est plus le bon, <a href="{url('/contact/')}">signalez-le nous</a>.</li>
</ul>

<h2>Aucun résultat : que faire ?</h2>
<ul>
  <li>Tapez le numéro entre guillemets dans un moteur de recherche : il figure peut-être sur le site de l'appelant.</li>
  <li>Essayez l'<a href="https://www.editus.lu/fr/annuaire-inverse" {ext}>annuaire inversé d'Editus</a>, qui cherche aussi parmi les lignes de particuliers non inscrites sur liste rouge.</li>
  <li>Laissez la messagerie répondre. Un appelant qui a une vraie raison de vous joindre laisse en général un message.</li>
  <li>Si l'appel vous presse d'agir ou demande des données, raccrochez. La <a href="https://police.public.lu/fr/prevention/arnaques/faux-appels.html" {ext}>Police grand-ducale</a> explique les faux appels les plus courants.</li>
</ul>

<h2>Professionnels : soyez reconnu quand vous appelez</h2>
<p>Si votre numéro figure sur votre fiche, la personne qui a manqué votre appel peut vous retrouver ici. L'inscription est gratuite et chaque demande est relue par un humain avant publication.</p>
<p><a class="btn" href="{url('/ajouter/')}">Référencer mon entreprise</a></p>

<h2>Questions fréquentes</h2>
<details><summary>La recherche est-elle gratuite ?</summary><p>Oui, sans compte ni inscription.</p></details>
<details><summary>Puis-je retrouver un particulier ?</summary><p>Pas ici. L'annuaire ne recense que des professionnels et des organisations.</p></details>
<details><summary>Fonctionne-t-elle avec un mobile ?</summary><p>Oui, si ce numéro de GSM figure sur une fiche.</p></details>
<details><summary>Comment faire retirer ou corriger un numéro ?</summary><p><a href="{url('/contact/')}">Écrivez-nous</a> en indiquant la fiche concernée.</p></details>
{lien_art}
</div>
{SCRIPT_INVERSE.replace("__JSON__", url("/appel.json"))}
<script>(function(){{var q=new URLSearchParams(location.search).get("n"),n=document.getElementById("inv-num"),f=document.getElementById("inv-form");if(q&&n&&f){{n.value=q;setTimeout(function(){{f.requestSubmit?f.requestSubmit():f.dispatchEvent(new Event("submit",{{cancelable:true}}));}},300);}}}})();</script>
"""


IMAGE_PARTAGE = "/partage/defaut.png"  # source : assets/partage/defaut.svg


def partage_fiche(e):
    """Image propre à une fiche (champ facultatif `image_partage` : PNG ou JPG 1200×630 dans assets/partage/)."""
    nom = e.get("image_partage")
    if not nom:
        return None
    if not os.path.isfile(os.path.join(ROOT, "assets", "partage", nom)):
        raise SystemExit(f"Image de partage introuvable : assets/partage/{nom} ({e['nom']})")
    return {"image": f"/partage/{nom}", "image_alt": e.get("image_partage_alt") or e["nom"]}


def balises_partage(titre, description, canon, image=None, image_alt=None, type_og="website"):
    """Aperçu affiché quand une page est partagée (Facebook, LinkedIn, X, WhatsApp…).
    `image` : chemin sur le site d'un PNG ou JPG 1200×630 ; sans image propre, celle de l'annuaire."""
    img = f"{SITE_URL}{image or IMAGE_PARTAGE}"
    alt = image_alt or (titre if image else SITE_NAME)
    balises = [("property", "og:type", type_og), ("property", "og:site_name", SITE_NAME),
               ("property", "og:locale", "fr_LU"), ("property", "og:title", titre),
               ("property", "og:description", description), ("property", "og:url", canon),
               ("property", "og:image", img), ("property", "og:image:width", "1200"),
               ("property", "og:image:height", "630"), ("property", "og:image:alt", alt),
               ("name", "twitter:card", "summary_large_image"), ("name", "twitter:title", titre),
               ("name", "twitter:description", description), ("name", "twitter:image", img),
               ("name", "twitter:image:alt", alt)]
    return "\n".join(f'<meta {attr}="{nom}" content="{esc(val)}">' for attr, nom, val in balises)


BOX_FB_EXCLUS = ("/badge/", "/guide-artisan-luxembourg/", "/annuaire-inverse/", "/ajouter/", "/annonce/", "/visibilite/", "/contact/", "/404/", "/offline/")


def badge_ouvert(e):
    """« Ouvert / Fermé » calculé dans le navigateur ; rien si les horaires ne sont pas lisibles à coup sûr."""
    h = horaires.semaine(e.get("horaires"))
    if not h:
        return ""
    return (f'<p id="ouvert" class="ouvert" data-h="{esc(json.dumps(h, separators=(",", ":")))}" hidden>'
            f'<strong></strong> <span>selon les horaires indiqués</span></p>'
            f'<script src="{url("/ouvert.js")}?v={ASSET_V}" defer></script>')


def encart_completer(e):
    """Sous les fiches gratuites : invite l'entreprise à compléter sa fiche (14 déc. 2026).
    Les fiches Premium et les organismes publics gardent la simple ligne de correction."""
    if e["premium"] or e["groupe"] == "organismes-publics":
        return (f'<p class="small">Une information est incorrecte ? <a href="{url("/ajouter/")}">Écrivez-nous</a> '
                'pour la corriger ou la supprimer.</p>')
    categorie = f"{e['groupe_nom']} – {e['metier_nom']}"
    return (f'<aside class="completer"><div><h2>C\'est votre entreprise ?</h2>'
            '<p>Complétez ou corrigez gratuitement votre fiche : description, horaires, coordonnées. '
            f'Pour la supprimer, <a href="{url("/contact/")}">écrivez-nous</a>.</p>'
            f'<p class="comp-badge">Vous avez un site ? Mettez-y <a href="{url(BADGE_CH)}?fiche={esc(e["slug"])}" rel="nofollow">notre petit badge</a>&nbsp;: '
            'vos visiteurs arrivent sur cette fiche en un clic. C\'est gratuit et facultatif.</p></div>'
            f'<a class="btn-completer" href="{url("/ajouter/")}?fiche={esc(e["slug"])}" data-nom="{esc(e["nom"])}" '
            f'data-adresse="{esc(e.get("adresse") or "")}" data-ville="{esc((e.get("code_postal", "") + " " + e["ville"]).strip())}" data-categorie="{esc(categorie)}" '
            "onclick=\"try{sessionStorage.setItem('apl_fiche',JSON.stringify(this.dataset))}catch(e){}\">"
            'Compléter ma fiche</a></aside>')


# Sur /ajouter/?fiche=… : mode « mise à jour », champs déjà connus préremplis.
SCRIPT_COMPLETER = """<script>(function(){
var slug = new URLSearchParams(location.search).get("fiche");
var f = document.querySelector(".aj-form form");
if (!slug || !f) return;
var d = null;
try { d = JSON.parse(sessionStorage.getItem("apl_fiche")); } catch (e) {}
function cache(nom, valeur) {
  var i = document.createElement("input"); i.type = "hidden"; i.name = nom; i.value = valeur; f.appendChild(i);
}
cache("fiche_a_completer", slug);
cache("_subject", "Mise à jour de fiche : " + ((d && d.nom) || slug));
document.querySelector("h1").textContent = "Compléter ma fiche";
if (!d) return;
["nom", "adresse", "ville", "categorie"].forEach(function (k) { if (d[k] && f.elements[k]) f.elements[k].value = d[k]; });
})();</script>
"""


# ---------------------------------------------------------------- fiche, nouvelle mise en page (essai du 17 déc. 2026)
# Croquis du user : 1 infos | 2 carte, 3 liens utiles, 4 suggestions (x3) | 5 « C'est votre entreprise ? », 6 publicité.
# Validée sur Lidl Pétange puis appliquée à toutes les fiches le 17 déc. 2026.

# Plusieurs fiches Premium dans une même liste : elles se partagent la tête, dans un ordre tiré au sort à chaque visite.
SCRIPT_PREMIUM = """<script>(function(){document.querySelectorAll('ul.list').forEach(function(u){var p=[],c=u.firstElementChild;while(c&&c.classList.contains('premium')){p.push(c);c=c.nextElementSibling;}if(p.length<2)return;for(var i=p.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),t=p[i];p[i]=p[j];p[j]=t;}p.forEach(function(x){u.insertBefore(x,c);});});})();</script>"""
SCRIPT_V2 = """<script>(function(){var r=document.querySelectorAll('.v2 .sd');if(!r.length)return;if(window.CSS&&CSS.supports&&CSS.supports('animation-timeline','view()'))return;if(!window.IntersectionObserver||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)){return;}document.documentElement.classList.add('v2-io');var o=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){x.target.classList.add('vu');o.unobserve(x.target);}});},{rootMargin:'0px 0px -10% 0px'});r.forEach(function(x){o.observe(x);});})();</script>"""


def metier_crumb(e):
    """Métier dans le fil d'Ariane d'une fiche (22 déc. 2026), seulement si sa page existe."""
    if (e["groupe"], e["metier"]) not in PAGES_METIER:
        return ""
    return f'<a href="{url("/categorie/" + e["groupe"] + "/" + e["metier"] + "/")}">{esc(e["metier_nom"])}</a> › '


def corps_fiche_v2(e, rel, lignes, adr, retour, ville_crumb, banniere, galerie, par_metier, barre_actions):
    sens = ["g", "h", "b", "d", "d"]
    liens = ""
    source = LIENS_SANTE if liens_sante(e) else ([(n, u, t) for n, u, t, k in LIENS_ALIMENTATION] if e.get("liens_utiles") else [])
    if source:
        lis = "".join(f'<li class="sd sd-{sens[i] if len(source) == 4 else ("g" if i == 0 else "d" if i == len(source) - 1 else "h" if i % 2 else "b")}">'
                      f'<a href="{u}" rel="nofollow noopener" target="_blank"><b>{esc(n)}</b><span>{esc(t)}</span><i aria-hidden="true">↗</i></a></li>'
                      for i, (n, u, t) in enumerate(source))
        titre = "Liens utiles santé" if liens_sante(e) else "Liens utiles"
        liens = f'<section class="v2-liens" aria-labelledby="v2-lu"><h2 id="v2-lu">{titre}</h2><ul class="n{len(source)}">{lis}</ul></section>'
    sug = suggestions_fiche(e, par_metier).replace('<section class="sug">', '<section class="v2-sug">')
    comp = ""
    if not e["premium"] and e["groupe"] != "organismes-publics":
        comp = encart_completer(e).replace('<aside class="completer">', '<aside class="v2-comp sd sd-d">').replace(
            '>Compléter ma fiche</a>', '><span class="q">C\'est la vôtre ?</span><span class="r">Compléter ma fiche →</span></a>')
    ligne = "" if comp else encart_completer(e)  # Premium et organismes publics : simple ligne de correction
    carte = carte_fiche(e, adr)
    classes = (" sans-sug" if not sug else "") + (" sans-comp" if not comp else "")
    bas = f'<div class="v2-bas{classes}">{sug}{comp}</div>' if (sug or comp) else ""
    return f"""
<div class="v2">
<p class="retour v2-retour">{retour}</p>
<div class="v2-haut{'' if carte else ' sans-carte'}">
<section class="v2-info">
<p class="crumbs"><a href="{url('/')}">Accueil</a> › <a href="{url('/categorie/' + e['groupe'] + '/')}">{esc(e['groupe_nom'])}</a> › {metier_crumb(e)}{ville_crumb}</p>
<div class="entete">{logo_html(e, "logo-box")}<div>
<h1>{esc(e['nom'])}{' <span class="badge">Premium</span>' if e['premium'] else ''}</h1>
<p class="meta">{esc(e['metier_nom'])} · {esc(e['ville'])}</p>
{badge_ouvert(e)}
</div></div>
{banniere}
<p class="v2-desc">{description_html(e, rel)}</p>
{galerie}
<dl class="infos">{''.join(lignes)}</dl>
{lien_page_enseigne(e)}{article_fiche(e)}{ligne}
</section>
{f'<div class="v2-carte">{carte}</div>' if carte else ''}
</div>
{encart_comparatif(e)}
{corps_enseigne(e)}
{liens}
{bas}
<div class="v2-pub sd">{pub_fiche(e)}</div>
</div>
{barre_actions}
{SCRIPT_V2}
{SCRIPT_PREMIUM}
"""


def ariane_ld(corps, chemin):
    """Fil d'Ariane balisé (BreadcrumbList, 24 déc. 2026), tiré du fil affiché en haut de la page : les deux disent toujours la même chose.
    Sur une fiche, le nom de l'entreprise termine le fil. Une étape sans page (petite localité) est omise : Google exige une adresse pour chaque étape sauf la dernière."""
    m = re.search(r'<p class="(?:crumbs|meta)">((?:(?!</p>).)*? › (?:(?!</p>).)*)</p>', corps)
    if not m:
        return ""
    texte = lambda h: html.unescape(re.sub(r"<[^>]+>", "", h)).strip()
    etapes = []
    for morceau in m.group(1).split(" › "):
        lien = re.search(r'href="([^"]+)"', morceau)
        etapes.append((texte(morceau), lien and SITE_URL + "/" + html.unescape(lien.group(1))[len(url("/")):]))
    if chemin.startswith("/entreprise/"):
        h1 = re.search(r"<h1>(.*?)</h1>", corps, re.S).group(1)
        etapes.append((texte(re.sub(r'<span class="badge">.*?</span>', "", h1)), None))
    etapes = [x for x in etapes[:-1] if x[1]] + [(etapes[-1][0], f"{SITE_URL}{chemin}")]
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
          "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(etapes, 1)]}
    return '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def page(titre, description, chemin, corps, extra_head="", noindex=False, classe_body="", partage=None):
    canon = f"{SITE_URL}{chemin}"
    meta_partage = balises_partage(**{"titre": titre, "description": description, "canon": canon, **(partage or {})})
    recherche_entete = "" if chemin == "/" else (
        f'<form class="hsearch" role="search" action="{url("/")}" method="get" autocomplete="off">'
        f'<input type="search" name="q" placeholder="Un métier, une ville…" aria-label="Rechercher une entreprise, un métier ou une ville">'
        f'<ul class="hs-list" hidden></ul></form>')
    script_entete = "" if chemin == "/" else (
        f'<script>window.SITE_SEARCH = "{url("/search.json")}";</script>\n<script src="{url("/recherche-entete.js")}?v={ASSET_V}" defer></script>\n')
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    if not noindex:  # inutile sur une page que Google n'affiche pas
        extra_head = "\n".join(x for x in (extra_head, ariane_ld(corps, chemin)) if x)
    # Box « Aimer notre page Facebook » : partout sauf sur les pages où le visiteur doit agir (inscription, annonce, Premium, contact) et les pages techniques.
    pub_js = f'<script src="{url("/pub.js")}?v={ASSET_V}" defer></script>\n' if 'class="pub-maison"' in corps else ""
    box_fb = "" if chemin.startswith(BOX_FB_EXCLUS) else f'<script src="{url("/box-facebook.js")}?v={ASSET_V}" defer></script>\n'
    foot_cats = "".join(
        f'<li><a href="{url("/categorie/" + g + "/")}">{esc(GROUPES[g]["nom"])}</a></li>'
        for g in sorted(GROUPES, key=lambda g: (-len(PAR_GROUPE.get(g, [])), GROUPES[g]["nom"]))[:7])
    foot_villes = "".join(
        (f'<li><a href="{url("/ville/" + v + "/")}">{esc(VILLES[v])}</a></li>' if v in PAGES_VILLE else f'<li><span>{esc(VILLES[v])}</span></li>')
        for v in sorted(PAR_VILLE, key=lambda v: (-len(PAR_VILLE[v]), VILLES[v]))[:7])
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titre)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canon)}">
{meta_partage}
{robots}
<link rel="icon" href="{url('/favicon.ico')}" sizes="any">
<link rel="icon" href="{url('/favicon-192.png')}" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="{url('/apple-touch-icon.png')}">
<link rel="manifest" href="{url('/manifest.webmanifest')}">
<meta name="theme-color" content="#21724e">
<link rel="stylesheet" href="{url('/style.css')}?v={ASSET_V}">
{extra_head}
</head>
<body{(f' class="{classe_body}"' if classe_body else "")}>
<header class="top{' top-accueil' if chemin == '/' else ''}">
  <div class="wrap">
    <a class="brand" href="{url('/')}"><img src="{url('/logo-annuaire-pro-luxembourg.png')}" alt="Annuaire Pro Luxembourg, annuaire des entreprises et des professionnels" width="265" height="52"></a>
    {recherche_entete}
    <a href="{url('/visibilite/')}" class="cta-top">{ico("plus")}<span>Référencer <span class="cta-long">mon entreprise</span></span></a>
    <button class="burger" type="button" aria-label="Ouvrir le menu" aria-expanded="false" aria-controls="menu-principal"><span></span><span></span><span></span></button>
    <nav id="menu-principal">
      <a href="{url('/')}" class="nav-acc">{ico("maison")}Accueil</a>
      <a href="{url('/blog/')}" class="blog">{ico("blog")}Blog</a>
      <a href="https://agence-r-p-visibility.eu/" rel="nofollow noopener" target="_blank" class="nav-boost">{ico("visi")}Booster mon business</a>
      <form class="hinv" action="{url('/annuaire-inverse/')}" method="get" role="search">
        <a class="hinv-lien" href="{url('/annuaire-inverse/')}">{ico("tel")}Qui m'a contacté ?</a>
        <input id="hinv-n" name="n" aria-label="Numéro à chercher" type="tel" inputmode="tel" placeholder="Entrer un numéro" required>
        <button type="submit" aria-label="Chercher ce numéro">→</button>
      </form>
    </nav>
  </header>
<script>(function(){{var b=document.querySelector('.burger'),h=document.querySelector('.top');if(!b)return;
b.addEventListener('click',function(){{var o=h.classList.toggle('menu-ouvert');b.setAttribute('aria-expanded',o);b.setAttribute('aria-label',o?'Fermer le menu':'Ouvrir le menu');}});}})();</script>
<main class="wrap">
{corps}
</main>
{script_entete}<footer class="foot">
  <div class="wrap">
    <div class="foot-punch">
      <p>Au Luxembourg, le bouche-à-oreille a maintenant <em>une adresse</em>.</p>
      <a href="{url('/ajouter/')}">Référencer mon entreprise</a>
    </div>
    <div class="foot-cols">
      <div><h2>L'annuaire</h2><ul>
        <li><a href="{url('/visibilite/')}#publicite">Ajouter mon annonce</a></li>
        <li><a href="{url('/visibilite/')}">Boostez votre visibilité</a></li>
        <li><a href="{url('/contact/')}">Contact</a></li>
        <li><a href="{url('/blog/')}">Blog</a></li>
      </ul></div>
      <div><h2><a class="foot-titre" href="{url('/categorie/')}">Catégories</a></h2><ul>{foot_cats}</ul></div>
      <div><h2><a class="foot-titre" href="{url('/communes/')}">Localités</a></h2><ul>{foot_villes}</ul></div>
      <div><h2>Agence R-P Visibility</h2><ul>
        <li><a href="https://agence-r-p-visibility.eu/site-vitrine/" rel="nofollow noopener">Création de site vitrine</a></li>
        <li><a href="https://agence-r-p-visibility.eu/landing-page/" rel="nofollow noopener">Création de landing page</a></li>
      </ul></div>
    </div>
    <p class="foot-legal"><a href="{url('/mentions-legales/')}">Mentions légales</a> · <a href="{url('/confidentialite/')}">Confidentialité</a></p>
    <p class="foot-promesse">Une erreur sur une fiche ? Écrivez-nous, un vrai humain vous répond (café inclus).</p>
    <p class="foot-bar">© {date.today().year} {esc(SITE_NAME)} · Édité par <a href="{esc(CFG["legal"]["editeur_url"])}" rel="nofollow noopener">{esc(CFG["legal"]["editeur"])}</a> · <a class="foot-fb" href="https://www.facebook.com/AnnuaireProLuxembourg/" rel="me noopener" target="_blank"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg>Suivez-nous sur Facebook</a></p>
  </div>
</footer>
{SCRIPT_FOOT}
<script>window.SW_URL = "{url('/sw.js')}";</script>
<script src="{url('/pwa.js')}?v={ASSET_V}" defer></script>
{pub_js}{box_fb}</body>
</html>
"""


def logo_html(e, classe):
    """Logo d'une fiche Premium : fichier dans assets/logos/, affiché dans une boîte fixe (toute taille acceptée)."""
    if not (e["premium"] and e.get("logo")):
        return ""
    if not os.path.isfile(os.path.join(ROOT, "assets", "logos", e["logo"])):
        raise SystemExit(f"Logo introuvable : assets/logos/{e['logo']} ({e['nom']})")
    return (f'<span class="{classe}"><img src="{url("/logos/" + e["logo"])}" '
            f'alt="Logo de {esc(e["nom"])}" loading="lazy"></span>')


def description_html(e, rel):
    """Description de fiche ; pour une fiche Premium, l'ancre (phrase présente dans le texte) devient un lien vers le site."""
    texte = esc(e.get("description", ""))
    if e["premium"]:
        nb = len(e.get("description", "").split())
        if not 100 <= nb <= 115:
            print(f"ATTENTION : description Premium de {e['nom']} = {nb} mots (cible : 100 à 115)")
        ancre = e.get("ancre", "")
        if ancre and e.get("site"):
            if esc(ancre) not in texte:
                raise SystemExit(f"L'ancre « {ancre} » doit figurer dans la description de {e['nom']}")
            texte = texte.replace(esc(ancre), f'<a href="{esc(e["site"])}" rel="{rel}" target="_blank">{esc(ancre)}</a>', 1)
        ancre2 = e.get("ancre2", "")
        if ancre2 and e.get("site"):
            if esc(ancre2) not in texte:
                raise SystemExit(f"L'ancre2 « {ancre2} » doit figurer dans la description de {e['nom']}")
            texte = texte.replace(esc(ancre2), f'<a href="{esc(e["site"])}" rel="{rel}" target="_blank">{esc(ancre2)}</a>', 1)
    return texte


def carte(e):
    lignes = [f'<h3>{logo_html(e, "logo-mini")}<a href="{url("/entreprise/" + e["slug"] + "/")}">{esc(e["nom"])}</a>'
              + (' <span class="badge">Premium</span>' if e["premium"] else "") + "</h3>"]
    lignes.append(f'<p class="meta">{esc(e["groupe_nom"])} · {esc(e["metier_nom"])} · {esc(e["ville"])}</p>')
    if e.get("description"):
        lignes.append(f'<p class="desc">{esc(e["description"])}</p>')
    lignes.append(f'<p class="voir"><a class="btn-fiche" href="{url("/entreprise/" + e["slug"] + "/")}" '
                  f'aria-label="Voir la fiche de {esc(e["nom"])}">Voir la fiche</a></p>')
    return f'<li class="card{" premium" if e["premium"] else ""}">' + "".join(lignes) + "</li>"


# ---------------------------------------------------------------- textes d'introduction (métiers et localités)
def _pl(n, un, plus):
    return f"{n} {un if n < 2 else plus}"


def _contacts(liste_e):
    """Compte réel des coordonnées disponibles dans une liste de fiches."""
    return (sum(1 for e in liste_e if e.get("site")),
            sum(1 for e in liste_e if e.get("telephone") or e.get("gsm")),
            sum(1 for e in liste_e if e.get("email")))


def _phrase_contacts(liste_e):
    n = len(liste_e)
    s, t, m = _contacts(liste_e)
    parts = []
    if s: parts.append(f"{s} ont un site web")
    if t: parts.append(f"{t} un numéro de téléphone")
    if m: parts.append(f"{m} une adresse e-mail")
    if not parts:
        return "Aucune de ces fiches n'affiche encore de coordonnées : si vous connaissez l'entreprise, vous pouvez nous les transmettre."
    return f"Côté coordonnées, sur {n} fiches : " + _liste_fr(parts) + "."


def _phrase_ordre(liste_e):
    if any(e.get("premium") for e in liste_e):
        return "Les fiches Premium, signalées comme telles, passent en premier, suivies des fiches les plus détaillées."
    return "Les fiches les plus détaillées passent en premier."


def _liste_fr(items):
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " et " + items[-1]


def _part_osm(liste_e):
    n = sum(1 for e in liste_e if e.get("source") == "OpenStreetMap")
    return n


def intro_metier(g, m):
    fiches = PAR_METIER[(g, m)]
    lib = GROUPES[g]["metiers"][m].lower()
    n = len(fiches)
    villes = defaultdict(int)
    for e in fiches:
        villes[e["ville_slug"]] += 1
    top = sorted(villes, key=lambda v: (-villes[v], VILLES[v]))[:3]
    top_txt = _liste_fr([
        (f'<a href="{url("/ville/" + v + "/")}">{esc(VILLES[v])}</a>' if v in PAGES_VILLE else esc(VILLES[v])) + f" ({villes[v]})"
        for v in top])
    nv = len(villes)
    osm = _part_osm(fiches)
    groupe = f'<a href="{url("/categorie/" + g + "/")}">{esc(GROUPES[g]["nom"].lower())}</a>'
    ajout = f'<a href="{url("/ajouter/")}">ajoutez votre entreprise gratuitement</a>'
    v = sum(ord(c) for c in f"{g}/{m}") % 3
    if v == 0:
        t1 = f"Cette page réunit {_pl(n, 'fiche', 'fiches')} classées parmi les {lib}, réparties dans {_pl(nv, 'localité', 'localités')}."
        t2 = f"Les localités les plus représentées sont {top_txt}." if nv > 1 else f"Toutes sont situées à {esc(VILLES[top[0]])}."
    elif v == 1:
        t1 = f"Vous cherchez parmi les {lib} au Luxembourg ? L'annuaire en compte {n} pour le moment, dans {_pl(nv, 'localité', 'localités')}."
        t2 = f"Les plus nombreux se trouvent à {top_txt}." if nv > 1 else f"Ils sont tous à {esc(VILLES[top[0]])}."
    else:
        t1 = f"{n} {lib} sont référencés ici, dans {_pl(nv, 'localité', 'localités')}."
        t2 = f"Par nombre de fiches : {top_txt}." if nv > 1 else f"Localité concernée : {esc(VILLES[top[0]])}."
    t3 = _phrase_contacts(fiches) + " " + _phrase_ordre(fiches) + " Chaque fiche ouvre une page détaillée, avec l'adresse, l'itinéraire et les horaires quand ils sont connus."
    if osm == n:
        t4 = "Les informations viennent d'OpenStreetMap et peuvent être incomplètes ou dépassées."
    elif osm == 0:
        t4 = "Ces fiches ont été rédigées par nous ou envoyées par les entreprises."
    else:
        t4 = f"{osm} de ces fiches viennent d'OpenStreetMap, les autres ont été rédigées par nous ou envoyées par les entreprises."
    autres = [mm for mm in GROUPES[g]["metiers"] if mm != m and (g, mm) in PAGES_METIER][:3]
    voisins = _liste_fr([f'<a href="{url("/categorie/" + g + "/" + mm + "/")}">{esc(GROUPES[g]["metiers"][mm].lower())}</a>' for mm in autres])
    t5 = (f"Une information est fausse ou manquante ? Signalez-la à l'éditeur, ou {ajout} si vous exercez ce métier. "
          f"Dans la même catégorie ({groupe}) : {voisins}." if voisins else
          f"Une information est fausse ou manquante ? Signalez-la à l'éditeur, ou {ajout}. Retrouvez aussi la catégorie {groupe}.")
    return f'<p class="intro">{t1} {t2} {t3} {t4}</p><p class="intro">{t5}</p>'


def intro_ville(vs):
    fiches = PAR_VILLE[vs]
    nom = esc(VILLES[vs])
    n = len(fiches)
    mets = defaultdict(int)
    for e in fiches:
        mets[(e["groupe"], e["metier"])] += 1
    top = sorted(mets, key=lambda k: (-mets[k], GROUPES[k[0]]["metiers"][k[1]]))[:3]
    top_txt = _liste_fr([
        (f'<a href="{url("/categorie/" + g + "/" + m + "/")}">{esc(GROUPES[g]["metiers"][m].lower())}</a>' if (g, m) in PAGES_METIER
         else esc(GROUPES[g]["metiers"][m].lower())) + f" ({mets[(g, m)]})"
        for g, m in top])
    nm = len(mets)
    osm = _part_osm(fiches)
    v = sum(ord(c) for c in vs) % 3
    if v == 0:
        t1 = f"{_pl(n, 'entreprise est référencée', 'entreprises sont référencées')} à {nom}, dans {_pl(nm, 'métier', 'métiers')} différents." if nm > 1 else f"{_pl(n, 'entreprise est référencée', 'entreprises sont référencées')} à {nom}."
        t2 = f"Les plus représentés : {top_txt}." if nm > 1 else ""
    elif v == 1:
        t1 = f"Cette page présente les entreprises et professionnels installés à {nom} : {_pl(n, 'fiche', 'fiches')} pour le moment."
        t2 = f"On y trouve surtout {top_txt}." if nm > 1 else ""
    else:
        t1 = f"À {nom}, l'annuaire compte {_pl(n, 'fiche', 'fiches')}, réparties dans {_pl(nm, 'métier', 'métiers')}."
        t2 = f"Par nombre de fiches : {top_txt}." if nm > 1 else ""
    t3 = _phrase_contacts(fiches) + " " + _phrase_ordre(fiches) + " Chaque fiche ouvre une page détaillée, avec l'adresse, l'itinéraire et les horaires quand ils sont connus."
    if osm == n:
        t4 = "Les informations viennent d'OpenStreetMap et peuvent être incomplètes ou dépassées."
    elif osm == 0:
        t4 = "Ces fiches ont été rédigées par nous ou envoyées par les entreprises."
    else:
        t4 = f"{osm} de ces fiches viennent d'OpenStreetMap, les autres ont été rédigées par nous ou envoyées par les entreprises."
    t5 = (f'Vous exercez à {nom} et votre entreprise manque ? <a href="{url("/ajouter/")}">Ajoutez-la gratuitement</a>. '
          f'Pour comparer avec d\'autres localités, consultez la <a href="{url("/communes/")}">liste des localités</a>.')
    return f'<p class="intro">{t1} {t2} {t3} {t4}</p><p class="intro">{t5}</p>'


FAQ_ELECTRICIEN = ("Comment reconnaître un bon électricien ?",
    "Trois repères : le respect des règles (une entreprise en ordre sur le plan légal), un devis clair et détaillé, et le soin apporté à la sécurité de l'installation. "
    "Un site web soigné et une fiche Google bien présentée peuvent aussi donner une idée du sérieux de l'entreprise, tout comme un numéro luxembourgeois (+352). "
    "Ce sont des repères, pas une garantie : l'annuaire ne teste pas les entreprises.")
FAQ_PLOMBIER = ("Comment choisir un bon plombier au Luxembourg ?",
    "Commencez par vérifier qu'il dispose d'une autorisation d'établissement et qu'il est inscrit au Registre de commerce et des sociétés (RCS). "
    "Ces informations figurent normalement sur son site web, avec des mentions légales. Une adresse e-mail professionnelle et un numéro de téléphone luxembourgeois sont aussi bon signe. "
    "Là encore, ce sont des repères : l'annuaire ne teste pas les entreprises.")


def faq_bloc(questions):
    """Questions-réponses visibles + données structurées FAQPage (le texte du JSON-LD est identique au texte affiché)."""
    if not questions:
        return "", ""
    html = "".join(f'<details class="faq-q"><summary>{esc(q)}</summary><p>{esc(r)}</p></details>' for q, r in questions)
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in questions]}
    return (f'<h3>Questions fréquentes</h3>{html}',
            '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>")


def guide_metier(fichier):
    """Guide pratique sous la liste d'un métier (data/guides/, mini-Markdown). `[texte](FICHE:Nom de la fiche)` pointe vers une fiche ; le build échoue si elle n'existe plus."""
    with open(os.path.join(ROOT, "data", "guides", fichier), encoding="utf-8") as f:
        texte = f.read()

    def fiche(m):
        slugs = [e["slug"] for e in ENTREPRISES if e["nom"] == m.group(1)]
        if len(slugs) != 1:
            raise SystemExit(f"Guide {fichier} : fiche introuvable ou en double ({m.group(1)})")
        return "(" + url(f"/entreprise/{slugs[0]}/") + ")"
    return f'<section class="bas-page guide-metier" id="guide">{md_html(re.sub(r"[(]FICHE:([^)]+)[)]", fiche, texte), "noopener")}</section>'


def _top_metiers(fiches, k):
    mets = defaultdict(int)
    for e in fiches:
        mets[(e["groupe"], e["metier"])] += 1
    top = sorted(mets, key=lambda x: (-mets[x], GROUPES[x[0]]["metiers"][x[1]]))[:k]
    return [((g, m), mets[(g, m)]) for g, m in top], len(mets)


def intro_groupe(g):
    fiches = PAR_GROUPE[g]
    nom = esc(GROUPES[g]["nom"])
    if g == "organismes-publics":
        return ('<h2>Les organismes publics au Luxembourg</h2>'
                '<p class="intro">Cette catégorie réunit les organismes publics présents dans l\'annuaire, avec leurs coordonnées et leur site officiel.</p>')
    top, nm = _top_metiers(fiches, 3)
    top_txt = _liste_fr([
        (f'<a href="{url("/categorie/" + k[0] + "/" + k[1] + "/")}">{esc(GROUPES[k[0]]["metiers"][k[1]].lower())}</a>' if k in PAGES_METIER
         else esc(GROUPES[k[0]]["metiers"][k[1]].lower())) + f" ({c})" for k, c in top])
    nv = len({e["ville_slug"] for e in fiches})
    return (f'<h2>Trouver un professionnel : {nom.lower()}</h2>'
            f'<p class="intro">Cette catégorie réunit {_pl(len(fiches), "fiche", "fiches")} dans {_pl(nm, "métier", "métiers")} et {_pl(nv, "localité", "localités")}. '
            f'Les plus représentés : {top_txt}. {_phrase_contacts(fiches)} '
            f'Chaque fiche ouvre une page détaillée, avec l\'adresse et les coordonnées affichées au clic.</p>')


def bas_groupe(g):
    fiches = PAR_GROUPE[g]
    nom = esc(GROUPES[g]["nom"]).lower()
    metiers = [f'<a href="{url("/categorie/" + g + "/" + m + "/")}">{esc(lib.lower())}</a>' for m, lib in GROUPES[g]["metiers"].items() if (g, m) in PAGES_METIER]
    if g == "organismes-publics":
        return (f'<section class="bas-page"><h2>Avant de vous déplacer</h2>'
                f'<p>L\'annuaire n\'est pas un site officiel : vérifiez les horaires et les démarches sur le site de l\'organisme. '
                f'Voir aussi <a href="{url("/categorie/")}">toutes les catégories</a>.</p></section>'), ""
    qs = [FAQ_PLOMBIER, FAQ_ELECTRICIEN] if g == "batiment" else []
    faq, ld = faq_bloc(qs)
    liste_m = f" Vous y trouverez notamment : {_liste_fr(metiers)}." if metiers else ""
    exemples = (" Un plombier pour dépanner vos toilettes, un électricien pour brancher un lustre dans votre salon : c'est le genre de recherche que l'annuaire sert."
                if g == "batiment" else "")
    html = (f'<section class="bas-page"><h2>Ce que vous trouverez dans la catégorie {nom}</h2>'
            f'<p>Cet annuaire gratuit rassemble des entreprises et des professionnels du Luxembourg.{liste_m}{exemples} '
            f'Utilisez la barre de recherche de l\'accueil pour affiner par métier ou par localité, ou parcourez <a href="{url("/categorie/")}">toutes les catégories</a>. '
            f'Votre entreprise manque ? <a href="{url("/ajouter/")}">Ajoutez-la gratuitement</a>.</p>{faq}</section>')
    return html, ld


def villes_voisines(vs, k=4):
    """Les k localités les plus proches qui ont une page indexée."""
    d = sorted((_distance(VILLES[vs], VILLES[v]), VILLES[v], v) for v in PAGES_VILLE - VILLES_NOINDEX if v != vs)
    return [v for km, _, v in d[:k] if km < 999]


def bas_ville(vs):
    fiches = PAR_VILLE[vs]
    nom = esc(VILLES[vs])
    top, _ = _top_metiers(fiches, 5)
    liens = _liste_fr([
        (f'<a href="{url("/categorie/" + k[0] + "/" + k[1] + "/")}">{esc(GROUPES[k[0]]["metiers"][k[1]].lower())}</a>' if k in PAGES_METIER
         else esc(GROUPES[k[0]]["metiers"][k[1]].lower())) for k, c in top])
    voisines = "".join(f'<a class="chip" href="{url("/ville/" + v + "/")}">{esc(VILLES[v])}</a>' for v in villes_voisines(vs))
    voisines = f'<h3>Localités voisines</h3><nav class="chips chips-liens" aria-label="Localités voisines">{voisines}</nav>' if voisines else ""
    return (f'<section class="bas-page"><h2>Ce que vous trouverez à {nom}</h2>'
            f'<p>Cette page rassemble les entreprises de {nom} présentes dans l\'annuaire, par exemple {liens}. '
            f'Besoin d\'un professionnel dans une autre commune ? Consultez la <a href="{url("/communes/")}">liste des localités</a> '
            f'ou parcourez <a href="{url("/categorie/")}">toutes les catégories</a>.</p>{voisines}</section>')


def intro_categories():
    n_g = sum(1 for g in GROUPES if PAR_GROUPE.get(g))
    n_m = len(PAGES_METIER)
    n = len(ENTREPRISES)
    return (f'<p class="intro">Cette page rassemble les {n_g} catégories de l\'annuaire, de la santé au bâtiment, de la restauration à l\'immobilier. '
            f'Chaque catégorie est découpée en métiers ({n_m} au total pour l\'instant), et le chiffre à côté de son nom indique le nombre de fiches qu\'elle contient. '
            f'L\'annuaire compte aujourd\'hui {n} fiches d\'entreprises installées au Luxembourg.</p>'
            f'<p class="intro">Elle sert à trouver ce que vous cherchez dans le domaine qui vous intéresse. Une panne d\'électricité, une fuite sous l\'évier, '
            f'un rendez-vous chez le dentiste, une table pour samedi soir, un garage pour la voiture ou une agence pour vendre votre maison : '
            f'choisissez la catégorie, puis le métier, et vous arrivez directement sur la liste des entreprises concernées, avec leurs coordonnées et leur site web quand ils sont connus.</p>'
            f'<p class="intro">Vous préférez chercher par commune ? Voyez la <a href="{url("/communes/")}">liste des localités</a>. '
            f'Votre métier n\'apparaît pas, ou votre entreprise n\'y figure pas ? <a href="{url("/ajouter/")}">Ajoutez-la gratuitement</a>.</p>')


def intro_communes():
    n_loc = len(PAR_VILLE)
    n = sum(len(v) for v in PAR_VILLE.values())
    ex = "bereldange" if "bereldange" in PAR_VILLE else max(PAR_VILLE, key=lambda v: len(PAR_VILLE[v]))
    top, _ = _top_metiers(PAR_VILLE[ex], 4)
    mets = _liste_fr([esc(GROUPES[k[0]]["metiers"][k[1]].lower()) for k, c in top])
    lien_ex = f'<a href="{url("/ville/" + ex + "/")}">{esc(VILLES[ex])}</a>' if ex in PAGES_VILLE else esc(VILLES[ex])
    return (f'<p class="intro">Voici la liste des {n_loc} localités du Luxembourg qui ont au moins une entreprise dans l\'annuaire. '
            f'Le petit chiffre à côté du nom indique le nombre de fiches inscrites dans la localité. '
            f'Cliquez sur votre commune ou sur votre village pour voir toutes les entreprises qui y sont installées, du plombier à l\'électricien en passant par le restaurant du coin. '
            f'Par exemple, {lien_ex} compte {_pl(len(PAR_VILLE[ex]), "fiche", "fiches")}, notamment {mets}.</p>'
            f'<p class="intro">Vous cherchez plutôt par métier ? Voyez <a href="{url("/categorie/")}">toutes les catégories</a>. '
            f'Votre localité manque, ou votre entreprise n\'y figure pas ? <a href="{url("/ajouter/")}">Ajoutez-la gratuitement</a>.</p>')


def liste(entreprises):
    if not entreprises:
        return "<p>Aucune entreprise pour le moment.</p>"
    return '<ul class="list">' + "".join(carte(e) for e in entreprises) + "</ul>"


def pagination(ch, n, total):
    """Boutons de pagination : Précédent, numéros (fenêtre autour de la page courante), Suivant."""
    if total <= 1:
        return ""
    def href(i):
        return url(ch if i == 1 else f"{ch}page/{i}/")
    nums = sorted({1, total} | set(range(max(1, n - 2), min(total, n + 2) + 1)))
    out, prec = [], 0
    for i in nums:
        if prec and i - prec > 1:
            out.append('<span class="gap">…</span>')
        if i == n:
            out.append(f'<span class="cur" aria-current="page">{i}</span>')
        else:
            out.append(f'<a href="{href(i)}" aria-label="Page {i}">{i}</a>')
        prec = i
    prev = f'<a class="nav" href="{href(n - 1)}" rel="prev">‹ Précédent</a>' if n > 1 else ""
    suiv = f'<a class="nav suiv" href="{href(n + 1)}" rel="next">Suivant ›</a>' if n < total else ""
    return f'<nav class="pager" aria-label="Pagination">{prev}{"".join(out)}{suiv}</nav>'


def charger_annonces():
    """Annonces payantes (data/annonces.json) : {titre, ligne1, ligne2, url, fin: AAAA-MM-JJ}. Une annonce expirée n'est plus affichée."""
    chemin = os.path.join(ROOT, "data", "annonces.json")
    if not os.path.isfile(chemin):
        return []
    with open(chemin, encoding="utf-8") as f:
        toutes = json.load(f)
    aujourdhui = date.today().isoformat()
    for a in toutes:
        for k in ("titre", "url", "fin"):
            if not a.get(k):
                raise SystemExit(f"Annonce sans « {k} » : {a}")
    return [a for a in toutes if a["fin"] >= aujourdhui]


ANNONCES = charger_annonces()


def _version_assets():
    import hashlib
    h = hashlib.md5()
    for f in ("style.css", "recherche-commune.js", "search.js", "recherche-entete.js", "contact.js", "pwa.js", "box-facebook.js", "pub.js", "ouvert.js", "badge.js"):
        p = os.path.join(ROOT, "assets", f)
        if os.path.isfile(p):
            h.update(open(p, "rb").read())
    return h.hexdigest()[:8]


ASSET_V = _version_assets()

ICONES_GROUPES = {
    "sante": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    "batiment": '<path d="M5 15a7 7 0 0 1 14 0"/><path d="M3 15h18v3H3z"/><path d="M12 8v7"/>',
    "restauration": '<path d="M5 3v6a3 3 0 0 0 6 0V3"/><path d="M8 12v9"/><path d="M17 21V3c-2 1.5-3 4-3 7h3"/>',
    "commerces": '<path d="M5 8h14l-1 12H6L5 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    "droit-finance": '<path d="M12 4v16"/><path d="M7 20h10"/><path d="M5 7h14"/><path d="M5 7l-3 7a3 3 0 0 0 6 0L5 7z"/><path d="M19 7l-3 7a3 3 0 0 0 6 0l-3-7z"/>',
    "immobilier": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "informatique-web": '<path d="M3 5h18v11H3z"/><path d="M9 20h6"/><path d="M12 16v4"/>',
    "auto-transport": '<path d="M4 14l1.5-5a2 2 0 0 1 2-1.5h9a2 2 0 0 1 2 1.5L20 14"/><path d="M3 14h18v4H3z"/><path d="M6 18v2"/><path d="M18 18v2"/><path d="M7 16h.01"/><path d="M17 16h.01"/>',
    "services-entreprises": '<path d="M3 8h18v12H3z"/><path d="M9 8V5h6v3"/><path d="M3 13h18"/>',
    "education": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/><path d="M22 9v6"/>',
    "beaute-loisirs": '<circle cx="6" cy="7" r="3"/><circle cx="6" cy="17" r="3"/><path d="M8.5 8.5L20 18"/><path d="M8.5 15.5L20 6"/>',
    "industrie": '<path d="M3 20V10l6 4v-4l6 4V5h3v15H3z"/>',
    "organismes-publics": '<path d="M3 9l9-5 9 5z"/><path d="M6 12v6M10 12v6M14 12v6M18 12v6"/><path d="M3 21h18"/>',
}


NB_PLACES = 3  # annonces affichées en même temps


def annonces_html(items=None, bandeau=False):
    """Encart « Annonces » : NB_PLACES places, uniquement des annonces payantes (signalées, en rel="sponsored").
    Les places non occupées affichent « Cet emplacement est disponible ». `bandeau` = version large (accueil)."""
    blocs = ""
    for i in range(NB_PLACES):
        if i < len(ANNONCES):
            a = ANNONCES[i]
            site = re.sub(r"^https?://(www\.)?", "", a["url"]).rstrip("/")
            lignes = "".join(f"<p>{esc(a[k])}</p>" for k in ("ligne1", "ligne2") if a.get(k))
            blocs += (f'<div class="annonce"><a class="t" href="{esc(a["url"])}" rel="sponsored noopener" target="_blank">{esc(a["titre"])}</a>'
                      f'{lignes}<a class="u" href="{esc(a["url"])}" rel="sponsored noopener" target="_blank">{esc(site)}</a></div>')
        else:
            blocs += (f'<div class="annonce libre-place"><p class="libre">Cet emplacement est disponible pour votre entreprise.</p>'
                      f'<a class="plus-place" href="{url("/visibilite/")}#publicite">Affichez votre annonce ici »</a></div>')
    classe = "annonces annonces-bandeau" if bandeau else "annonces"
    return (f'<aside class="{classe}" aria-label="Annonces sponsorisées"><h2>Annonces</h2><p class="spons">Contenus sponsorisés</p>'
            f'<div class="places">{blocs}</div></aside>')


def banniere_modele(e):
    """Bannière passe-partout 928×120 d'une fiche Premium sans bannière sur mesure.
    Nom, métier et localité viennent de la fiche. Facultatif : `banniere_texte`, `banniere_couleur` (#rrggbb), `logo`."""
    fond = e.get("banniere_couleur") or "#14352a"
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", fond):
        raise SystemExit(f"banniere_couleur invalide : {fond} ({e['nom']})")
    r, v, b = (int(fond[i:i + 2], 16) for i in (1, 3, 5))
    encre = "#111827" if 0.299 * r + 0.587 * v + 0.114 * b > 150 else "#ffffff"

    x, logo = 32, ""
    if e.get("logo"):
        chemin = os.path.join(ROOT, "assets", "logos", e["logo"])
        mime = {"svg": "image/svg+xml", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}[e["logo"].rsplit(".", 1)[-1].lower()]
        with open(chemin, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        logo = ('<rect x="24" y="18" width="150" height="82" rx="10" fill="#fff"/>'
                f'<image x="34" y="26" width="130" height="66" preserveAspectRatio="xMidYMid meet" href="data:{mime};base64,{data}"/>')
        x = 198

    def ligne(texte, y, taille, gras):
        # réduit la taille si le texte est long, pour qu'il ne dépasse jamais
        place = 790 - x
        taille = min(taille, int(place / (max(len(texte), 1) * (0.62 if gras == 800 else 0.52))))
        return f'<text x="{x}" y="{y}" font-size="{taille}" font-weight="{gras}" fill="{encre}">{esc(texte)}</text>'

    sous = e.get("banniere_texte") or f"{e['metier_nom']} · {e['ville']}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 928 120" width="928" height="120" font-family="Arial, Helvetica, sans-serif">'
            f'<rect width="928" height="120" fill="{fond}"/>'
            f'<g fill="{encre}" opacity=".10"><circle cx="880" cy="8" r="96"/><circle cx="800" cy="128" r="58"/></g>'
            f'{logo}{ligne(e["nom"], 62, 42, 800)}{ligne(sous, 94, 22, 400)}</svg>')


GUIDE_CH = "/guide-artisan-luxembourg/"           # page de présentation du guide PDF
GUIDE_PAYHIP = "https://payhip.com/b/LeMJO"     # téléchargement (0 €, Payhip recueille l'e-mail)


def encart_guide():
    """Encart « Guide gratuit » de la colonne de droite des articles : mène à la page de présentation, jamais directement à Payhip."""
    return (f'<aside class="encart-guide" aria-label="Guide gratuit"><a href="{url(GUIDE_CH)}">'
            f'<img src="{url("/guide/couverture-guide-artisan-luxembourg.webp")}" alt="Couverture du guide Trouver un artisan au Luxembourg, sans se faire avoir" width="640" height="960" loading="lazy">'
            f'<strong>Trouver un artisan sans se faire avoir</strong>'
            f'<span class="eg-txt">Le guide gratuit de 18 pages pour vos travaux au Luxembourg.</span>'
            f'<span class="eg-btn">Découvrir le guide</span></a></aside>')


def corps_guide():
    b = "/categorie/batiment/"
    img = lambda f, alt: f'<img src="{url("/guide/" + f + ".webp")}" alt="{alt}" width="662" height="936" loading="lazy">'
    return f"""
<div class="guide">
<div class="guide-tete">
<div>
<p class="guide-sur">Guide gratuit · PDF de 18 pages</p>
<h1>Trouver un artisan au Luxembourg sans se faire avoir</h1>
<p class="guide-chapo">Une toiture, une chaudière, une salle de bain : avant de signer, quelques vérifications simples évitent beaucoup d'ennuis. Ce guide les réunit, avec les règles qui s'appliquent au Luxembourg.</p>
<p>Il se lit en une vingtaine de minutes. Voici ce qu'il contient, et trois conseils à utiliser dès maintenant.</p>
</div>
<img class="guide-couv" src="{url('/guide/couverture-guide-artisan-luxembourg.webp')}" alt="Couverture du guide : Trouver un artisan au Luxembourg, sans se faire avoir" width="640" height="960">
</div>

<h2>Pourquoi ce guide</h2>
<p>L'idée vient d'une fenêtre de toit à changer. Le site le mieux placé sur Google avait l'air sérieux. En y regardant de près, ses photos étaient générées par une IA, une page avait été créée pour chaque ville du pays et aucune mention légale ne disait à qui l'on avait affaire.</p>
<p>Les bonnes informations existent, mais elles sont dispersées entre plusieurs sites officiels et souvent écrites pour des spécialistes. Le guide les reprend en langage courant, avec les sources à la fin.</p>

<h2>Trois conseils à appliquer tout de suite</h2>
<ol class="guide-conseils">
<li><h3>Cherchez l'autorisation d'établissement</h3><p>La plupart des métiers du bâtiment en ont besoin. L'<a href="https://guichet.public.lu/fr/entreprises/outils/autorisations.html" rel="nofollow noopener" target="_blank">outil public de Guichet.lu</a> permet de vérifier une entreprise par son nom ou sa localité.</p></li>
<li><h3>Demandez l'attestation d'assurance</h3><p>Au Luxembourg, l'assurance décennale n'est en règle générale pas obligatoire pour les entrepreneurs de construction. La garantie de dix ans existe, mais mieux vaut savoir qui paiera.</p></li>
<li><h3>Parlez de la TVA à 3 % avant les travaux</h3><p>Pour rénover une habitation principale, le taux réduit est possible sous conditions. S'il est appliqué directement, l'accord doit être obtenu avant le début du chantier.</p></li>
</ol>

<h2>Un aperçu des pages</h2>
<div class="guide-pages">
<figure>{img("site-trompeur", "Page du guide sur les signes d'un site trompeur")}<figcaption>Les signes d'un site trompeur</figcaption></figure>
<figure>{img("devis-explique", "Page du guide avec un exemple de devis annoté de repères numérotés")}<figcaption>Un devis annoté, repère par repère</figcaption></figure>
<figure>{img("fiche-comparer-trois-devis", "Fiche à imprimer pour comparer trois devis, avec 16 critères")}<figcaption>La fiche à imprimer pour comparer</figcaption></figure>
</div>
<p>Le guide aborde aussi les questions à poser au téléphone, les entreprises venues de l'étranger, l'acompte, le droit de rétractation, la réception des travaux et les recours en cas de litige.</p>

<section class="guide-dl" id="telecharger">
<img src="{url('/guide/couverture-guide-artisan-luxembourg.webp')}" alt="" width="640" height="960" loading="lazy">
<div>
<h2>Recevoir le guide</h2>
<p>Le PDF est gratuit. Le téléchargement passe par Payhip, qui vous demande une adresse e-mail.</p>
<p><a class="btn-of plein" href="{GUIDE_PAYHIP}" rel="nofollow noopener" target="_blank">Télécharger le guide gratuit</a></p>
<p class="small">Informations générales, vérifiées en décembre 2026. Elles ne remplacent pas un conseil juridique.</p>
</div>
</section>

<h2>Vous cherchez déjà une entreprise ?</h2>
<p>Parcourez les <a href="{url(b)}">professionnels du bâtiment au Luxembourg</a>, ou allez droit au métier : <a href="{url(b + 'couvreur/')}">couvreurs</a>, <a href="{url(b + 'plombier/')}">plombiers</a>, <a href="{url(b + 'chauffagiste/')}">chauffagistes</a>, <a href="{url(b + 'electricien/')}">électriciens</a>. Une fiche dans l'annuaire aide à trouver une entreprise ; elle ne remplace pas les vérifications du guide.</p>
</div>
"""


BADGE_CH = "/badge/"                                # badge « Retrouvez-nous sur… » pour le site des entreprises
BADGES = [("complet", "Complet", "Avec « Retrouvez-nous sur ».", 254, 44),
          ("discret", "Discret", "Une seule ligne, petit format.", 202, 24),
          ("discret-plus", "Discret plus", "Le logo et nos initiales.", 94, 36)]
BADGES_COULEURS = [("gris", "Gris", "#6e6e6e"), ("noir", "Noir", "#111"), ("blanc", "Blanc", "#fff")]


def corps_badge():
    """Page /badge/ : l'entreprise choisit sa fiche, une couleur et un modèle, puis copie le code. /badge/?fiche=<slug> ouvre la page avec la fiche déjà choisie."""
    couleurs = "".join(
        f'<label><input type="radio" name="couleur" value="{c}"{" checked" if i == 0 else ""}><span class="bdg-pastille" style="background:{x}"></span>{n}</label>'
        for i, (c, n, x) in enumerate(BADGES_COULEURS))
    choix = "".join(
        f'<label class="bdg-choix"><input type="radio" name="modele" value="{c}" data-l="{l}" data-h="{h}"{" checked" if i == 0 else ""}>'
        f'<span class="bdg-img"><img src="{url("/badge/" + c + "-gris.png")}" alt="Badge Annuaire Pro Luxembourg" width="{l}" height="{h}"></span>'
        f'<strong>{n}</strong><span class="bdg-txt">{t}</span></label>'
        for i, (c, n, t, l, h) in enumerate(BADGES))
    return f"""
<div class="bdg" data-site="{SITE_URL}">
<h1>Le badge de votre fiche</h1>
<p class="bdg-chapo">Vous êtes dans l'annuaire ? Ajoutez ce badge au pied de page de votre site. Un clic, et vos visiteurs arrivent sur votre fiche, avec vos coordonnées et vos horaires s'ils y sont indiqués.</p>
<p class="bdg-merci"><strong>Pour vous remercier :</strong> une fois le badge posé, nous rédigeons gratuitement la description détaillée de votre fiche.</p>

<h2>1. Votre entreprise</h2>
<div class="bdg-cherche">
<input id="bdg-q" type="search" placeholder="Nom de votre entreprise" aria-label="Nom de votre entreprise" autocomplete="off">
<ul id="bdg-res" hidden></ul>
</div>
<p id="bdg-fiche" class="bdg-fiche" aria-live="polite">Aucune fiche choisie pour l'instant.</p>

<h2>2. Le modèle</h2>
<p>Une seule couleur et un fond transparent : le badge se fond dans votre pied de page.</p>
<div class="bdg-couleurs" role="radiogroup" aria-label="Couleur du badge">{couleurs}</div>
<div class="bdg-modeles" id="bdg-modeles" role="radiogroup" aria-label="Modèle de badge">{choix}</div>
<p id="bdg-sombre" class="bdg-attente" hidden>Le fond sombre sert seulement à voir le blanc. Il ne fait pas partie du badge.</p>

<h2>3. Le code à copier</h2>
<p id="bdg-attente" class="bdg-attente">Choisissez d'abord votre entreprise : le code apparaîtra ici.</p>
<div id="bdg-fini" hidden>
<textarea id="bdg-code" readonly rows="4" aria-label="Code du badge" spellcheck="false"></textarea>
<div class="bdg-actions">
<button type="button" class="btn-of plein" id="bdg-copier">Copier le code</button>
<button type="button" class="btn-of" id="bdg-message">Copier un message pour mon webmaster</button>
</div>
<p id="bdg-etat" class="bdg-etat" aria-live="polite"></p>
<h3>Votre site accepte le code</h3>
<p>Collez-le dans le pied de page, dans un bloc «&nbsp;HTML&nbsp;» ou «&nbsp;Code intégré&nbsp;». C'est tout : l'image s'affiche et le lien vers votre fiche est déjà dedans. Vous n'avez rien à régler.</p>
<h3>Votre site n'accepte pas le code</h3>
<p><a id="bdg-image" href="{url('/badge/complet-gris.png')}" download>Téléchargez l'image</a>, placez-la dans votre pied de page, puis ajoutez-lui ce lien : <span id="bdg-lien" class="bdg-lien"></span></p>
</div>

<h2>4. Votre cadeau</h2>
<p>Le badge est en place ? Dites-le-nous, avec quelques mots sur votre activité. Nous écrirons avec plaisir une description détaillée pour votre fiche, à partir de vos informations.</p>
<p><a id="bdg-cadeau" class="btn-of" href="{url('/contact/')}?sujet=badge">J'ai posé le badge</a></p>

<h2>Bon à savoir</h2>
<ul class="bdg-savoir">
<li>Le badge est facultatif. Votre fiche reste gratuite et visible, avec ou sans lui.</li>
<li>C'est une image et un lien : ni script, ni cookie.</li>
<li>Pour le retirer, effacez le code de votre site. Rien d'autre à faire.</li>
<li>Pas encore de fiche ? <a href="{url('/ajouter/')}">Référencez votre entreprise</a>, c'est gratuit.</li>
</ul>
</div>
<script src="{url('/badge.js')}?v={ASSET_V}" defer></script>
"""


def ecrire_liste(ch, items, titre, description, crumbs, h1, intro, noindex=False, bas="", extra_head=""):
    """Écrit une page de liste, découpée en pages de PAR_PAGE fiches (/…/page/2/, etc.).
    Mise en page : colonne de liste (fil d'Ariane, titre, nombre d'entreprises) + colonne « Annonces ».
    `intro` = textes d'introduction, affichés seulement sur la page 1."""
    total = max(1, -(-len(items) // PAR_PAGE))
    tete = (f'<div class="tete"><div><p class="crumbs">{crumbs}</p><h1>{h1}</h1></div>'
            f'<p class="compte">{_pl(len(items), "entreprise", "entreprises")}</p></div>')
    for n in range(1, total + 1):
        chemin = ch if n == 1 else f"{ch}page/{n}/"
        morceau = items[(n - 1) * PAR_PAGE: n * PAR_PAGE]
        milieu = intro if n == 1 else f'<p class="small">Page {n} sur {total}</p>'
        corps = (f'<div class="mise-en-page"><div class="col-liste">{tete}{milieu}{liste(morceau)}{pagination(ch, n, total)}{bas if n == 1 else ""}</div>'
                 f'{annonces_html(items)}</div>')
        t = titre if n == 1 else f"{titre} (page {n})"
        d = description if n == 1 else f"{description} Page {n} sur {total}."
        # page de suite sans aucune fiche indexée : noindex (22 déc. 2026)
        vide_google = n > 1 and not any(e["indexable"] for e in morceau)
        ecrire(chemin, page(f"{t} – {SITE_NAME}", d, chemin, corps, extra_head=extra_head if n == 1 else "", noindex=noindex or vide_google, classe_body="liste"))


def ecrire(chemin, contenu):
    dest = os.path.join(OUT, chemin.strip("/"), "index.html") if chemin != "/" else os.path.join(OUT, "index.html")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(contenu)


# ---------------------------------------------------------------- pages
def build():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    urls = ["/"]

    # CSS + recherche
    shutil.copy(os.path.join(ROOT, "assets", "style.css"), os.path.join(OUT, "style.css"))
    shutil.copy(os.path.join(ROOT, "assets", "hero-pont-adolphe.webp"), os.path.join(OUT, "hero-pont-adolphe.webp"))
    shutil.copy(os.path.join(ROOT, "assets", "logo-annuaire-pro-luxembourg.png"), os.path.join(OUT, "logo-annuaire-pro-luxembourg.png"))
    # Les deux recherches partagent la même règle de correspondance (assets/recherche-commune.js).
    commune = open(os.path.join(ROOT, "assets", "recherche-commune.js"), encoding="utf-8").read()
    for f in ("search.js", "recherche-entete.js"):
        with open(os.path.join(ROOT, "assets", f), encoding="utf-8") as src, open(os.path.join(OUT, f), "w", encoding="utf-8") as dst:
            dst.write(commune + src.read())
    shutil.copy(os.path.join(ROOT, "assets", "contact.js"), os.path.join(OUT, "contact.js"))
    shutil.copy(os.path.join(ROOT, "assets", "box-facebook.js"), os.path.join(OUT, "box-facebook.js"))
    for f in ("ouvert.js", "pub.js", "pub-moinscher.png", "pub-agence.png", "pub-montre.png"):
        shutil.copy(os.path.join(ROOT, "assets", f), os.path.join(OUT, f))
    fav_src = os.path.join(ROOT, "assets", "favicon")
    if os.path.isdir(fav_src):
        for f in os.listdir(fav_src):
            shutil.copy(os.path.join(fav_src, f), os.path.join(OUT, f))
    logo_src = os.path.join(ROOT, "assets", "logos")
    if os.path.isdir(logo_src):
        shutil.copytree(logo_src, os.path.join(OUT, "logos"))
    bann_src = os.path.join(ROOT, "assets", "bannieres")
    if os.path.isdir(bann_src):
        shutil.copytree(bann_src, os.path.join(OUT, "bannieres"))
    photos_src = os.path.join(ROOT, "assets", "photos")
    if os.path.isdir(photos_src):
        shutil.copytree(photos_src, os.path.join(OUT, "photos"))
    blog_src = os.path.join(ROOT, "assets", "blog")
    if os.path.isdir(blog_src):
        shutil.copytree(blog_src, os.path.join(OUT, "blog-img"))
    shutil.copytree(os.path.join(ROOT, "assets", "partage"), os.path.join(OUT, "partage"))
    shutil.copytree(os.path.join(ROOT, "assets", "guide"), os.path.join(OUT, "guide"))
    shutil.copytree(os.path.join(ROOT, "assets", "badge"), os.path.join(OUT, "badge"))
    shutil.copy(os.path.join(ROOT, "assets", "badge.js"), os.path.join(OUT, "badge.js"))
    if CFG.get("domaine_perso"):
        with open(os.path.join(OUT, "CNAME"), "w") as f:
            f.write(CFG["domaine_perso"] + "\n")
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    # PWA : manifest, service worker, icônes, page hors ligne
    pwa_src = os.path.join(ROOT, "assets", "pwa")
    shutil.copy(os.path.join(ROOT, "assets", "pwa.js"), os.path.join(OUT, "pwa.js"))
    for f in ("icon-192.png", "icon-512.png", "icon-maskable-512.png"):
        shutil.copy(os.path.join(pwa_src, f), os.path.join(OUT, f))
    shutil.copy(os.path.join(pwa_src, "apple-touch-icon.png"), os.path.join(OUT, "apple-touch-icon.png"))
    manifest = {
        "name": SITE_NAME,
        "short_name": "Annuaire Pro LU",
        "description": "L'annuaire gratuit des entreprises et des professionnels au Luxembourg.",
        "lang": "fr",
        "start_url": url("/") + "?source=pwa",
        "scope": url("/"),
        "id": url("/"),
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#21724e",
        "icons": [
            {"src": url("/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": url("/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": url("/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    with open(os.path.join(OUT, "manifest.webmanifest"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open(os.path.join(ROOT, "assets", "sw.js"), encoding="utf-8") as f:
        sw = f.read().replace("__V__", ASSET_V).replace("__BASE__", BASE_PATH)
    with open(os.path.join(OUT, "sw.js"), "w", encoding="utf-8") as f:
        f.write(sw)
    ecrire("/offline/", page(
        f"Hors connexion – {SITE_NAME}", "Vous êtes hors connexion.", "/offline/",
        '<main class="wrap"><h1>Vous êtes hors connexion</h1>'
        '<p>Cette page n\'a pas encore été ouverte sur cet appareil. Reconnectez-vous à Internet, puis <a href="' + url("/") + '">retournez à l\'accueil</a>.</p></main>',
        noindex=True))

    index = [
        {
            "n": e["nom"], "c": f"{e['groupe_nom']} · {e['metier_nom']}", "v": e["ville"],
            "w": bool(e.get("site")), "m": bool(e.get("email")), "t": bool(e.get("telephone") or e.get("gsm")),
            "p": e["premium"], "u": url(f"/entreprise/{e['slug']}/"),
            **({"k": e["mots_cles"]} if e.get("mots_cles") else {}),
        }
        for e in ENTREPRISES
    ]
    with open(os.path.join(OUT, "search.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False)

    def lien_ville(v, avec_nb=True):
        nb = f' <span>({len(PAR_VILLE[v])})</span>' if avec_nb else ""
        if v in PAGES_VILLE:
            return f'<li><a href="{url("/ville/" + v + "/")}">{esc(VILLES[v])}</a>{nb}</li>'
        return f"<li>{esc(VILLES[v])}{nb}</li>"

    def carte_blog(a, avec_pays=False):
        th = THEME_PAR_SLUG[a["theme_slug"]]
        pays = PAYS_PAR_SLUG[a["pays_slug"]]
        vign = ""
        if a.get("image"):
            vign = f'<a class="vign" href="{url(a["_ch"])}" tabindex="-1" aria-hidden="true"><img src="{url("/blog-img/" + a["image"])}" alt="" width="240" height="126" loading="lazy"></a>'
        etiq = (f'<a href="{url("/blog/" + pays["slug"] + "/")}">{esc(pays["nom"])}</a> · ' if avec_pays else "")
        return (f'<li class="card carte-blog">{vign}<div><p class="th">{etiq}<a href="{url("/blog/" + pays["slug"] + "/" + th["slug"] + "/")}">{esc(th["nom"])}</a>'
                + (' <span class="badge">Sponsorisé</span>' if a["sponsorise"] else "")
                + f'</p><h3><a href="{url(a["_ch"])}">{esc(a["titre"])}</a></h3><p>{esc(a["resume"])}</p>'
                + (f'<p class="meta">Par {esc(a["_auteur_txt"])}</p>' if a["_auteur_txt"] else "") + '</div></li>')

    def liste_cartes(arts, avec_pays=False):
        return ('<ul class="list">' + "".join(carte_blog(a, avec_pays) for a in arts) + "</ul>") if arts else "<p>Les premiers articles arrivent bientôt.</p>"

    def articles_proches(a, n=3):
        """Encart « À lire aussi » : d'abord les articles choisis à la main (`articles_lies:`), puis même pays + même thème,
        puis même pays, puis les plus récents. L'article lui-même est exclu."""
        par_slug = {x["slug"]: x for x in ARTICLES}
        choix = []
        for sl in [t.strip() for t in a.get("articles_lies", "").split(",") if t.strip()]:
            if sl not in par_slug:
                raise SystemExit(f"Article {a['_nom']} : articles_lies « {sl} » introuvable")
            if par_slug[sl] is not a and par_slug[sl] not in choix:
                choix.append(par_slug[sl])
        for crit in (lambda x: x["pays_slug"] == a["pays_slug"] and x["theme_slug"] == a["theme_slug"],
                     lambda x: x["pays_slug"] == a["pays_slug"],
                     lambda x: True):
            for x in ARTICLES:  # déjà trié du plus récent au plus ancien
                if len(choix) >= n:
                    break
                if x is not a and x not in choix and crit(x):
                    choix.append(x)
        return choix[:n]

    # Accueil
    # Bandeau article : un article publié tiré au sort à chaque visite (le premier sans JavaScript)
    arts_bandeau = [{"t": a["titre"], "u": url(a["_ch"]), "i": url("/blog-img/" + a["image"]), "s": bool(a["sponsorise"])}
                    for a in ARTICLES if a.get("image")]
    bandeau_article = ""
    if arts_bandeau:
        p0 = arts_bandeau[0]
        donnees = json.dumps(arts_bandeau, ensure_ascii=False).replace("<", "\\u003c")
        bandeau_article = (
            f'<aside class="bandeau-art" aria-label="Un article du blog"><img id="ba-img" src="{esc(p0["i"])}" alt="" width="120" height="63">'
            f'<p><span id="ba-etq">{"Article sponsorisé" if p0["s"] else "À lire sur le blog"}</span><strong id="ba-titre">{esc(p0["t"])}</strong></p>'
            f'<a id="ba-lien" href="{esc(p0["u"])}">Lire l\'article</a></aside>\n'
            f'<script>(function(){{var l={donnees},d=-1;try{{d=+localStorage.getItem("ba")}}catch(e){{}}'
            'var n=Math.floor(Math.random()*l.length);if(n===d)n=(n+1)%l.length;try{localStorage.setItem("ba",n)}catch(e){}'
            'var a=l[n],g=function(i){return document.getElementById(i)};g("ba-img").src=a.i;g("ba-titre").textContent=a.t;'
            'g("ba-etq").textContent=a.s?"Article sponsorisé":"À lire sur le blog";g("ba-lien").href=a.u;})();</script>\n')
    # Nouveaux sur l'annuaire : fiches avec `ajout` (AAAA-MM-JJ), les plus récentes d'abord, une localité différente tant que possible
    # les organismes publics ne sont pas mis en avant ici : la vitrine est réservée aux entreprises
    recents = sorted((e for e in ENTREPRISES if e.get("ajout") and e["groupe"] != "organismes-publics"),
                     key=lambda e: e["ajout"], reverse=True)
    choix, villes_vues = [], set()
    for e in recents:
        if e["ville"] not in villes_vues:
            choix.append(e)
            villes_vues.add(e["ville"])
    choix = (choix + [e for e in recents if e not in choix])[:3]

    def carte_nouveau(e):
        # `vignette` : dessin SVG propre à la société (assets/vignettes/) ; sinon pictogramme de sa catégorie
        if e.get("vignette"):
            with open(os.path.join(ROOT, "assets", "vignettes", e["vignette"]), encoding="utf-8") as f:
                dessin = f.read().strip()
        else:
            dessin = ('<svg viewBox="-24 -6 72 36" fill="none" stroke="#12372a" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">'
                      f'<circle cx="12" cy="12" r="15" fill="#fff" stroke="none"/>{ICONES_GROUPES.get(e["groupe"], "")}</svg>')
        texte = re.split(r"(?<=\.)\s", (e.get("description") or "").strip())[0]
        return (f'<li><a href="{url("/entreprise/" + e["slug"] + "/")}"><span class="vig" aria-hidden="true">{dessin}</span>'
                f'<span class="corps"><span class="met">{esc(GROUPES[e["groupe"]]["metiers"][e["metier"]])} · {esc(e["ville"])}</span>'
                f'<strong>{esc(e["nom"])}</strong>' + (f'<span class="txt">{esc(texte)}</span>' if texte else "")
                + '<span class="voir">Voir la fiche →</span></span></a></li>')

    bloc_nouveaux = ("<section class=\"nouveaux\"><h2>Nouveaux sur l'annuaire</h2><ul>"
                     + "".join(carte_nouveau(e) for e in choix) + "</ul></section>\n") if choix else ""
    # Qui m'a appelé ? Les numéros ne sont pas écrits en clair : le fichier ne contient que leurs empreintes SHA-256
    appels = {}
    for e in ENTREPRISES:
        for num in re.split(r"[;,/]", ";".join(x for x in (e.get("telephone"), e.get("gsm")) if x)):
            c = re.sub(r"\D", "", num.replace("(0)", ""))
            c = re.sub(r"^(00352|352)", "", c) if num.strip().startswith(("+352", "00352")) else c
            if len(c) >= 5:
                fiche = [e["nom"], e["ville"], url("/entreprise/" + e["slug"] + "/")]
                liste = appels.setdefault(hashlib.sha256(c.encode()).hexdigest(), [])
                if fiche not in liste:
                    liste.append(fiche)
    with open(os.path.join(OUT, "appel.json"), "w", encoding="utf-8") as f:
        json.dump(appels, f, ensure_ascii=False, separators=(",", ":"))
    urls.append("/annuaire-inverse/")
    ecrire("/annuaire-inverse/", page("Annuaire inversé Luxembourg : qui m'a appelé ?",
                                      "Retrouvez le professionnel derrière un numéro luxembourgeois (+352). Recherche inversée gratuite, sans compte, avec les limites expliquées clairement.",
                                      "/annuaire-inverse/", corps_inverse(len(appels))))
    pictos = "".join(
        f'<li style="--i:{i}"><a href="{url("/categorie/" + g + "/")}"><span class="ico"><svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONES_GROUPES.get(g, "")}</svg></span>'
        f'<span class="lab">{esc(GROUPES[g]["nom"])}</span></a></li>'
        # six catégories parmi les plus recherchées (choix éditorial) ; les 12 sont liées dans le texte « à propos »
        for i, g in enumerate(("restauration", "sante", "batiment", "auto-transport", "beaute-loisirs", "immobilier"))
    )
    autres_cats = "".join(f'<li><a href="{url("/categorie/" + g + "/")}">{esc(GROUPES[g]["nom"])}</a></li>'
                          for g in ("commerces", "droit-finance", "informatique-web", "services-entreprises", "education", "industrie", "organismes-publics") if PAR_GROUPE.get(g))
    top_villes = sorted(PAR_VILLE, key=lambda v: (-len(PAR_VILLE[v]), VILLES[v]))[:10]
    par_ville = "".join(lien_ville(v, False) for v in sorted(top_villes, key=lambda v: VILLES[v]))
    with open(os.path.join(ROOT, "assets", "skyline.svg"), encoding="utf-8") as f:
        skyline = f.read()
    # Arrière-plan lointain de la skyline : silhouettes pâles qui défilent moins vite que le premier plan
    blocs = "".join(f"M{x} 250V{250 - h}h{w * .5:.0f}l{w * .5:.0f} 8V250z" for x, w, h in
                    ((0, 46, 96), (58, 34, 124), (150, 50, 108), (262, 40, 90), (352, 30, 132), (462, 54, 100), (560, 36, 118),
                     (640, 48, 94), (720, 32, 136), (850, 44, 104), (934, 30, 140), (1020, 56, 98), (1110, 38, 128)))
    lointain = f'<svg viewBox="0 0 1200 250" preserveAspectRatio="xMidYMax slice"><path d="{blocs}" fill="#fff" fill-opacity=".28"/></svg>'
    # Chiffres comptés au build, jamais estimés
    nb_fiches = f"{len(ENTREPRISES):,}".replace(",", "\u00a0")
    nb_osm = f"{_part_osm(ENTREPRISES):,}".replace(",", "\u00a0")
    corps = f"""
{bandeau_article}<section class="hero hero-plx">
<div class="plx" aria-hidden="true">
  <div class="plx-l plx-photo" data-vitesse="0.30"></div>
  <div class="plx-l" data-vitesse="0.05">{lointain}</div>
  <div class="plx-l" data-vitesse="0.14">{skyline}</div>
</div>
  <h1>Trouvez le <mark>bon pro</mark> au Luxembourg</h1>
  <div class="searchbox">
    <span class="fleche" aria-hidden="true"><span class="fl-txt">Un métier,<br>une ville…</span><svg viewBox="0 0 150 110" width="150" height="110" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M92 6C128 18 144 48 124 76C108 98 68 100 22 88"/><path d="M44 72C36 78 28 84 20 88C30 92 38 98 44 106"/></svg></span>
    <svg class="loupe" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
    <input id="q" type="search" placeholder="Métier, nom ou ville…" aria-label="Rechercher une entreprise, un métier ou une ville" autocomplete="off">
  </div>
  <div class="filters">
    <label><input id="f-web" type="checkbox"> Avec site web</label>
    <label><input id="f-mail" type="checkbox"> Avec e-mail</label>
    <label><input id="f-tel" type="checkbox"> Avec téléphone</label>
  </div>
  <ul id="results" class="list"></ul>
  <p class="inscrire">Votre entreprise n'y est pas ? <a href="{url('/ajouter/')}">Inscription gratuite</a>.</p>
</section>
<section class="categories-picto" aria-label="Catégories"><ul class="picto-grid">{pictos}</ul></section>
<div class="pub-maison"></div>
{bloc_nouveaux}<section class="parcourir parcourir-2">
  <div class="boite"><h2>Parcourir par catégorie</h2><ul class="villes-ligne">{autres_cats}</ul><p><a class="btn-toutes" href="{url('/categorie/')}">Toutes les catégories →</a></p></div>
  <div class="boite"><h2>Parcourir par localité</h2><ul class="villes-ligne">{par_ville}</ul><p><a class="btn-toutes" href="{url('/communes/')}">Toutes les localités →</a></p></div>
</section>
<section class="about">
  <h2>L'annuaire des entreprises et des professionnels au Luxembourg</h2>
  <p>{esc(SITE_NAME)} est un annuaire gratuit qui permet de trouver rapidement une entreprise, un artisan ou un prestataire de services au Luxembourg. Chaque fiche rassemble les informations utiles : adresse, numéro de téléphone, adresse e-mail et site web.</p>
  <p>Sur {nb_fiches} fiches, {nb_osm} viennent d'<a href="https://www.openstreetmap.org/copyright" rel="nofollow noopener" target="_blank">OpenStreetMap</a>, une base de données ouverte : elles peuvent être incomplètes ou dépassées. Les autres ont été rédigées par nous ou envoyées par les entreprises. Chaque inscription reçue est relue par un humain avant publication (oui, oui, il en reste, derrière un écran). Une erreur sur une fiche ? Nous la corrigeons ou la supprimons <a href="{url('/contact/')}">sur simple demande</a>.</p>
  <p>Utilisez la barre de recherche ou parcourez les catégories : <a href="{url('/categorie/sante/')}">santé et bien-être</a>, <a href="{url('/categorie/batiment/')}">bâtiment et artisans</a> (plombiers, électriciens, chauffagistes), <a href="{url('/categorie/restauration/')}">restauration et hôtellerie</a>, <a href="{url('/categorie/droit-finance/')}">droit, comptabilité et finance</a> (avocats, comptables, fiduciaires), <a href="{url('/categorie/immobilier/')}">immobilier</a>, <a href="{url('/categorie/informatique-web/')}">informatique et web</a>, <a href="{url('/categorie/auto-transport/')}">auto et transport</a>, <a href="{url('/categorie/commerces/')}">commerces et magasins</a>, <a href="{url('/categorie/beaute-loisirs/')}">beauté, mode et loisirs</a>, <a href="{url('/categorie/services-entreprises/')}">services aux entreprises</a>, <a href="{url('/categorie/education/')}">éducation et enfance</a>, <a href="{url('/categorie/industrie/')}">industrie</a> et <a href="{url('/categorie/organismes-publics/')}">organismes publics</a>. Vous pouvez aussi filtrer par localité, ou ne garder que les entreprises qui ont un site web, un e-mail ou un téléphone.</p>
  <p>Un numéro inconnu vous a appelé ? Cherchez-le dans l'<a href="{url('/annuaire-inverse/')}">annuaire inversé des professionnels</a> : si l'entreprise est référencée, sa fiche s'affiche.</p>
  <p>Vous dirigez une entreprise au Luxembourg ? <a href="{url('/ajouter/')}">L'inscription est 100 % gratuite</a>. Pour gagner en visibilité auprès des clients du Luxembourg, de la France et de la Belgique, découvrez la <a href="{url('/visibilite/')}">fiche Premium et les articles sponsorisés</a>.</p>
</section>
<script>window.SITE_SEARCH = "{url('/search.json')}";</script>
<script src="{url('/search.js')}?v={ASSET_V}" defer></script>
{SCRIPT_PLX}
{SCRIPT_SCROLL}
"""
    ecrire("/", page(f"{SITE_NAME} – L'annuaire des professionnels au Luxembourg",
                     "Trouvez une entreprise au Luxembourg par métier ou par localité : coordonnées, site web et e-mail.",
                     "/", corps))

    # Page « Toutes les catégories » (liste simple, comme /communes/)
    items_cat = ""
    for g, info in GROUPES.items():
        if not PAR_GROUPE.get(g):
            continue
        ms = " · ".join(f'<a href="{url("/categorie/" + g + "/" + m + "/")}">{esc(lib)}</a>'
                        for m, lib in info["metiers"].items() if (g, m) in PAGES_METIER)
        items_cat += (f'<li><h2><svg class="ico-cat" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONES_GROUPES.get(g, "")}</svg>'
                      f'<a href="{url("/categorie/" + g + "/")}">{esc(info["nom"])}</a> <span>({len(PAR_GROUPE[g])})</span></h2>'
                      f'<p>{ms}</p></li>')
    urls.append("/categorie/")
    ecrire("/categorie/", page(f"Toutes les catégories – {SITE_NAME}",
                               "Toutes les catégories de l'annuaire des entreprises et des professionnels du Luxembourg : santé, bâtiment, restauration, commerces, immobilier et plus.",
                               "/categorie/",
                               f'<p class="crumbs"><a href="{url("/")}">Accueil</a> › Catégories</p><h1>Toutes les catégories</h1>' + intro_categories() +
                               f'<ul class="cats-liste">{items_cat}</ul>'))

    # Groupes (catégories principales)
    for g, info in GROUPES.items():
        ch = f"/categorie/{g}/"
        items = PAR_GROUPE.get(g, [])
        vide = not items
        if not vide:
            urls.append(ch)
        chips = "".join(
            f'<a class="chip" href="{url("/categorie/" + g + "/" + m + "/")}">{esc(lib)} ({len(PAR_METIER[(g, m)])})</a>'
            for m, lib in info["metiers"].items() if (g, m) in PAGES_METIER
        )
        haut = f'<h1>{esc(info["nom"])} au Luxembourg</h1>'
        desc = f"Annuaire des entreprises : {info['nom'].lower()} au Luxembourg. Coordonnées et site web."
        if vide:
            corps = haut + (f'<p class="chips">{chips}</p>' if chips else "") + f'<p>Les premières entreprises arrivent bientôt. <a href="{url("/ajouter/")}">Ajoutez la vôtre gratuitement.</a></p>'
            ecrire(ch, page(f"{info['nom']} au Luxembourg – {SITE_NAME}", desc, ch, corps, noindex=True))
        else:
            bas, ld = bas_groupe(g)
            if g in ARTICLE_METIER:
                bas = bas.replace("</section>", f"<p>{texte_lien(ARTICLE_METIER[g])}</p></section>")
            ecrire_liste(ch, items, f"{info['nom']} au Luxembourg", desc,
                         f'<a href="{url("/")}">Accueil</a> › <a href="{url("/categorie/")}">Catégories</a> › {esc(info["nom"])}', f'{esc(info["nom"])} au Luxembourg',
                         (f'<p class="chips">{chips}</p>' if chips else "") + intro_groupe(g), bas=bas, extra_head=ld)

    # Métiers (seulement à partir de SEUIL fiches)
    # Textes sur mesure facultatifs (data/intros.json, clé "groupe/metier")
    with open("data/intros.json", encoding="utf-8") as fi:
        intros = json.load(fi)
    for (g, m) in PAGES_METIER:
        ch = f"/categorie/{g}/{m}/"
        if (g, m) not in METIERS_NOINDEX:
            urls.append(ch)
        faq_m, ld_m = faq_bloc([{"plombier": FAQ_PLOMBIER, "electricien": FAQ_ELECTRICIEN}[m]] if g == "batiment" and m in ("plombier", "electricien") else [])
        if f"{g}/{m}" in ARTICLE_METIER:
            faq_m += f'<p>{texte_lien(ARTICLE_METIER[f"{g}/{m}"])}</p>'
        lib = GROUPES[g]["metiers"][m]
        perso = intros.get(f"{g}/{m}", {})
        bas_m = (guide_metier(perso["guide"]) if perso.get("guide") else "") + (f'<section class="bas-page">{faq_m}</section>' if faq_m else "")
        ecrire_liste(ch, PAR_METIER[(g, m)], perso.get("titre", f"{lib} au Luxembourg"),
                     perso.get("desc", f"Annuaire : {lib.lower()} au Luxembourg. Coordonnées, téléphone et site web."),
                     f'<a href="{url("/")}">Accueil</a> › <a href="{url("/categorie/" + g + "/")}">{esc(GROUPES[g]["nom"])}</a> › {esc(lib)}',
                     f"{esc(lib)} au Luxembourg",
                     ("".join(f'<p class="intro">{esc(t)}</p>' for t in perso["paragraphes"]) + (f'<p class="intro"><a href="#guide">{esc(perso["guide_lien"])} ↓</a></p>' if perso.get("guide") else "") if perso else intro_metier(g, m)) + grandes_enseignes(g, m),
                     bas=bas_m, extra_head=ld_m, noindex=(g, m) in METIERS_NOINDEX)

    # Localités (seulement à partir de SEUIL fiches)
    for v in PAGES_VILLE:
        ch = f"/ville/{v}/"
        if v not in VILLES_NOINDEX:
            urls.append(ch)
        ecrire_liste(ch, PAR_VILLE[v], f"Entreprises à {VILLES[v]}",
                     f"Annuaire des entreprises et professionnels à {VILLES[v]} (Luxembourg).",
                     f'<a href="{url("/")}">Accueil</a> › <a href="{url("/communes/")}">Localités</a> › {esc(VILLES[v])}',
                     f"Entreprises à {esc(VILLES[v])}", f"<h2>Les entreprises à {esc(VILLES[v])}</h2>" + intro_ville(v), bas=bas_ville(v), noindex=v in VILLES_NOINDEX)

    # Liste de toutes les localités
    toutes = "".join(lien_ville(v) for v in sorted(PAR_VILLE, key=lambda v: VILLES[v]))
    urls.append("/communes/")
    ecrire("/communes/", page(f"Toutes les localités – {SITE_NAME}",
                              "Liste des localités du Luxembourg ayant des entreprises référencées.",
                              "/communes/", f'<p class="crumbs"><a href="{url("/")}">Accueil</a> › Localités</p><h1>Toutes les localités</h1>' + intro_communes() +
                              f'<ul class="plain">{toutes}</ul>'))

    # Fiches
    par_metier = {}
    for a in ENTREPRISES:
        par_metier.setdefault((a["groupe"], a["metier"]), []).append(a)
    for e in ENTREPRISES:
        ch = f"/entreprise/{e['slug']}/"
        if e["indexable"]:
            urls.append(ch)
        # `dofollow: true` : lien normal (sites édités par Agence R-P Visibility, rien de payé) ; sinon sponsored (Premium) ou nofollow
        rel = "noopener" if e.get("dofollow") else ("sponsored noopener" if e["premium"] else "nofollow noopener")
        # Toutes les fiches (Premium comprises) : le téléphone et l'e-mail ne s'affichent qu'au clic ;
        # ils ne doivent pas être recopiés dans la description. Seule l'adresse du site reste visible.
        desc_brute = e.get("description") or ""
        if e.get("email") and e["email"].lower() in desc_brute.lower():
            raise SystemExit(f"E-mail recopié dans la description : {e['nom']} (il s'affiche déjà via « Voir l'e-mail »)")
        numeros = [re.sub(r"\D", "", e.get(k) or "") for k in ("telephone", "gsm")]
        if any(len(c) >= 8 and c in re.sub(r"\D", "", desc_brute) for c in numeros):
            raise SystemExit(f"Téléphone recopié dans la description : {e['nom']} (il s'affiche déjà via « Voir le numéro »)")
        lignes = []
        adr = ", ".join(x for x in [e.get("adresse"), f"{e.get('code_postal', '')} {e['ville']}".strip()] if x)
        itin = ""
        if e.get("adresse"):
            q = urlquote(f"{adr}, Luxembourg")
            itin = f' · <a href="https://www.google.com/maps/search/?api=1&query={q}" rel="nofollow noopener" target="_blank">Itinéraire</a>'
        lignes.append(f"<dt>Adresse</dt><dd>{esc(adr)}{itin}</dd>")
        if e.get("commune"):
            lignes.append(f"<dt>Commune</dt><dd>{esc(e['commune'])}</dd>")
        if e.get("fax"):
            lignes.append(f"<dt>Fax</dt><dd>{esc(e['fax'])}</dd>")
        if e.get("horaires"):
            lignes.append(f"<dt>Horaires</dt><dd>{esc(e['horaires'])}</dd>")
        if e.get("telephone"):
            libelle_tel = "Téléphone fixe" if e.get("gsm") else "Téléphone"
            lignes.append(f'<dt>{libelle_tel}</dt><dd>{bouton_contact("t", e["telephone"], e["nom"])}</dd>')
        if e.get("gsm"):
            lignes.append(f'<dt>GSM</dt><dd>{bouton_contact("g", e["gsm"], e["nom"])}</dd>')
        if e.get("email"):
            lignes.append(f'<dt>E-mail</dt><dd>{bouton_contact("m", e["email"], e["nom"])}</dd>')
        if e.get("site"):
            lignes.append(f'<dt>Site web</dt><dd><a href="{esc(e["site"])}" rel="{rel}" target="_blank">{esc(e["site"])}</a></dd>')
        elif e.get("site_texte"):  # adresse affichée en simple texte, sans lien (domaine pas encore actif)
            lignes.append(f'<dt>Site web</dt><dd>{esc(e["site_texte"])}</dd>')
        ld = {
            "@context": "https://schema.org", "@type": "LocalBusiness", "name": e["nom"],
            "address": {"@type": "PostalAddress", "streetAddress": e.get("adresse", ""),
                        "postalCode": e.get("code_postal", ""), "addressLocality": e["ville"],
                        "addressCountry": "LU"},
        }
        # Pas de téléphone dans les données structurées : il ne s'affiche qu'au clic, sur toutes les fiches.
        if e.get("site"):
            ld["url"] = e["site"]
        if e.get("page_enseigne"):  # page d'enseigne : la liste de ses magasins, pas un commerce sans adresse
            ld = {"@context": "https://schema.org", "@type": "ItemList", "name": ENSEIGNES[e["page_enseigne"]]["h2_magasins"],
                  "itemListElement": [{"@type": "ListItem", "position": i, "name": a["nom"], "url": f'{SITE_URL}/entreprise/{a["slug"]}/'}
                                      for i, a in enumerate(magasins_enseigne(e["page_enseigne"]), 1)]}
        extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
        if e.get("telephone") or e.get("gsm") or e.get("email"):
            extra += f'\n<script src="{url("/contact.js")}?v={ASSET_V}" defer></script>'
        ville_crumb = (f'<a href="{url("/ville/" + e["ville_slug"] + "/")}">{esc(e["ville"])}</a>'
                       if e["ville_slug"] in PAGES_VILLE else esc(e["ville"]))
        # Barre d'actions fixée en bas de l'écran sur mobile : Itinéraire (gauche) et Appeler (droite), chacun seulement s'il y a la donnée.
        # Le numéro reste inversé puis encodé en base64 : contact.js compose le numéro au clic (jamais écrit en clair dans la page).
        actions = []
        if e.get("adresse"):
            q_dir = urlquote(f"{adr}, Luxembourg")
            actions.append(f'<a class="btn-act btn-itin" href="https://www.google.com/maps/dir/?api=1&destination={q_dir}" rel="nofollow noopener" target="_blank">{ICO_ITIN}<span>Itinéraire</span></a>')
        numero_appel = e.get("telephone") or e.get("gsm")  # le fixe en priorité
        if numero_appel:
            code_tel = base64.b64encode(numero_appel[::-1].encode("utf-8")).decode()
            actions.append(f'<button type="button" class="btn-act btn-appel reveal-appel" data-v="{code_tel}" aria-label="Appeler {esc(e["nom"])}">{ICO_TEL}<span>Appeler</span></button>')
        barre_actions = (f'<nav class="actions-mobile" aria-label="Actions rapides">{"".join(actions)}</nav>' if actions else "")
        banniere = ""
        if e["premium"]:
            fichier = e.get("banniere")
            if not fichier:
                fichier = f"auto-{e['slug']}.svg"
                os.makedirs(os.path.join(OUT, "bannieres"), exist_ok=True)
                with open(os.path.join(OUT, "bannieres", fichier), "w", encoding="utf-8") as f:
                    f.write(banniere_modele(e))
            elif not os.path.isfile(os.path.join(ROOT, "assets", "bannieres", fichier)):
                raise SystemExit(f"Bannière introuvable : assets/bannieres/{fichier} ({e['nom']})")
            alt = e.get("banniere_alt") or f"{e['nom']} – {e['metier_nom']} à {e['ville']}"
            banniere = f'<img class="banniere" src="{url("/bannieres/" + fichier)}" alt="{esc(alt)}" width="928" height="120">'
        galerie = ""
        if e["premium"] and e.get("photos"):
            vignettes = []
            for ph in e["photos"][:4]:
                if not os.path.isfile(os.path.join(ROOT, "assets", "photos", ph["fichier"])):
                    raise SystemExit(f"Photo introuvable : assets/photos/{ph['fichier']} ({e['nom']})")
                src = url("/photos/" + ph["fichier"])
                vignettes.append(f'<a href="{src}"><img src="{src}" alt="{esc(ph["alt"])}" width="700" height="400" loading="lazy"></a>')
            galerie = f'<div class="galerie">{"".join(vignettes)}</div>'
        if (e["groupe"], e["metier"]) in PAGES_METIER:
            retour = f'<a class="btn-retour" href="{url("/categorie/" + e["groupe"] + "/" + e["metier"] + "/")}">← Retour à la liste : {esc(e["metier_nom"])}</a>'
        else:
            retour = f'<a class="btn-retour" href="{url("/categorie/" + e["groupe"] + "/")}">← Retour à la liste : {esc(e["groupe_nom"])}</a>'
        corps = f"""
<p class="retour">{retour}</p>
<p class="crumbs"><a href="{url('/')}">Accueil</a> › <a href="{url('/categorie/' + e['groupe'] + '/')}">{esc(e['groupe_nom'])}</a> › {metier_crumb(e)}{ville_crumb}</p>
<div class="entete">{logo_html(e, "logo-box")}<div>
<h1>{esc(e['nom'])}{' <span class="badge">Premium</span>' if e['premium'] else ''}</h1>
<p class="meta">{esc(e['metier_nom'])} · {esc(e['ville'])}</p>
{badge_ouvert(e)}
</div></div>
{banniere}
<div class="fiche-bloc">
<p>{description_html(e, rel)}</p>
{galerie}
<dl class="infos">{''.join(lignes)}</dl>
{article_fiche(e)}{encart_completer(e)}
{liens_sante(e)}{liens_utiles(e)}
</div>
{carte_fiche(e, adr)}
{suggestions_fiche(e, par_metier)}
{pub_fiche(e)}
{barre_actions}
"""
        if True:  # nouvelle mise en page sur toutes les fiches (17 déc. 2026)
            corps = corps_fiche_v2(e, rel, lignes, adr, retour, ville_crumb, banniere, galerie, par_metier, barre_actions)
        ecrire(ch, page(e.get("titre_seo") or f"{e['nom']} – {e['metier_nom']} à {e['ville']}",
                        e.get("desc_seo") or f"{e['nom']} : {e['metier_nom'].lower()} à {e['ville']}. Adresse, téléphone et site web.",
                        ch, corps, extra_head=extra, noindex=not e["indexable"],
                        classe_body="avec-actions" if actions else "", partage=partage_fiche(e)))

    # Page « Médecins » (fourre-tout de l'import) : remplacée par « Médecins généralistes » (24 déc. 2026)
    if ("sante", "medecin") not in PAGES_METIER:
        cible = "/categorie/sante/medecin-generaliste/"
        ecrire("/categorie/sante/medecin/", f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Page déplacée</title>'
               f'<link rel="canonical" href="{SITE_URL}{cible}"><meta http-equiv="refresh" content="0; url={url(cible)}"></head>'
               f'<body><p><a href="{url(cible)}">Voir les médecins généralistes</a></p></body></html>')

    # Fiches retirées : simple redirection vers la fiche qui les remplace (data/redirections.json), hors sitemap
    slugs = {e["slug"] for e in ENTREPRISES}
    for ancien, nouveau in _lire_json("redirections.json").items():
        if ancien in slugs or nouveau not in slugs:
            raise SystemExit(f"Redirection de fiche invalide : {ancien} → {nouveau}")
        cible = f"/entreprise/{nouveau}/"
        ecrire(f"/entreprise/{ancien}/", f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Fiche déplacée</title>'
               f'<link rel="canonical" href="{SITE_URL}{cible}"><meta http-equiv="refresh" content="0; url={url(cible)}"></head>'
               f'<body><p><a href="{url(cible)}">Voir la nouvelle fiche</a></p></body></html>')

    # Ajouter
    options_cat = '<option value="">Choisissez une catégorie…</option>' + "".join(
        f'<optgroup label="{esc(info["nom"])}">'
        + "".join(f'<option value="{esc(info["nom"])} – {esc(lib)}">{esc(lib)}</option>' for lib in info["metiers"].values())
        + "</optgroup>"
        for info in GROUPES.values()
    ) + '<optgroup label="Autre"><option value="Autre (précisé dans la description)">Autre (précisez dans la description)</option></optgroup>'
    corps = f"""
<h1>Référencer mon entreprise</h1>
<p>L'inscription est <strong>gratuite</strong>. Chaque demande est vérifiée manuellement avant publication. La validation prend 48 h maximum. Avant de remplir la description, vous pouvez lire <a href="{url('/blog/decrire-son-entreprise-dans-un-annuaire-que-mettre/')}">comment bien décrire votre entreprise</a>.</p>
<div class="aj-grid">
<div class="aj-form">
<form action="{esc(FORM_ACTION)}" method="POST" class="form">
  <fieldset class="formules">
    <legend>Choisissez votre fiche</legend>
    <label class="formule"><input type="radio" name="formule" value="Gratuite" checked>
      <strong>Gratuite</strong> <span class="prix">0 €</span>
      <span class="det">Fiche vérifiée à la main. Plus elle est détaillée, mieux elle est placée dans les listes, après les fiches Premium.</span></label>
    <label class="formule premium-choix"><input type="radio" name="formule" value="Premium">
      <strong>Premium</strong> <span class="prix">{esc(CFG["offres"][0]["prix"])}, une seule fois</span>
      <span class="det">Traitée en priorité, en tête des listes de votre catégorie et de votre localité avec le badge Premium. Votre logo, une bannière à vos couleurs et jusqu'à 4 images. Une description étendue de 100 à 115 mots avec 2 liens vers votre site, sur les intitulés de votre choix (liens balisés « sponsored »). Aucun concurrent suggéré sous votre fiche. <a href="{url('/visibilite/')}#fiche">Tout le détail</a></span></label>
  </fieldset>
  <label>Nom de l'entreprise <input name="nom" required></label>
  <label>Catégorie <select name="categorie" required>{options_cat}</select></label>
  <label>Adresse <input name="adresse" required></label>
  <label>Code postal et ville <input name="ville" required></label>
  <label>Téléphone fixe <input name="telephone" type="tel"></label>
  <label>GSM <input name="gsm" type="tel"></label>
  <label>E-mail <input name="email" type="email" required></label>
  <label>Site web <input name="site" type="url" placeholder="https://"></label>
  <label>Horaires <span class="aide">(facultatif)</span> <input name="horaires" placeholder="Exemple : lundi au vendredi, 8 h à 18 h"></label>
  <label>Description <span class="aide">(2 phrases ; 100 à 115 mots en Premium)</span> <textarea name="description" rows="4"></textarea></label>
  <div class="champs-premium">
    <h2>Votre fiche Premium</h2>
    <label>Couleur de votre marque (facultatif) <input name="couleur" placeholder="Exemple : bleu foncé ou #1d3a8a"></label>
    <label>Phrase pour la bannière (facultatif) <input name="phrase_banniere" maxlength="60"></label>
    <label>Intitulé du lien n° 1 <span class="aide">(par exemple « plombier à Esch-sur-Alzette »)</span> <input name="ancre_1" maxlength="60"></label>
    <label>Intitulé du lien n° 2 <input name="ancre_2" maxlength="60"></label>
    <p class="aide">Vos deux intitulés seront placés dans votre description, chacun avec un lien vers votre site. Comme Google le demande pour les liens payants, ils sont balisés « sponsored ». Court et descriptif : nous pouvons refuser un intitulé trompeur ou fait uniquement de mots-clés.</p>
    <fieldset class="images-choix">
      <legend>Logo et images</legend>
      <label><input type="radio" name="images" value="J'envoie mon logo et mes images"> J'envoie mon logo et mes images (4 maximum)</label>
      <label><input type="radio" name="images" value="Faites-le pour moi"> Faites-le pour moi : 4 captures de mon site et la bannière</label>
    </fieldset>
    <p class="aide">Vos fichiers sont à envoyer à {esc(CFG["legal"]["contact"])}. Aucun paiement en ligne : après vérification de votre demande, nous vous indiquons comment régler (Wero, Bitcoin ou USDC).</p>
  </div>
  <button type="submit">Envoyer</button>
</form>
</div>
<aside class="aj-fun">
  {encart_conditions()}
  <div class="aj-svg"><svg viewBox="0 0 680 380" role="img" aria-labelledby="aj-t aj-d"><title id="aj-t">Deux boutiques côte à côte</title><desc id="aj-d">À gauche, une boutique grise au visage perplexe, avec un point d'interrogation. À droite, une boutique verte souriante, présente dans l'annuaire, avec une épingle de localisation et des pots de fleurs.</desc>
<rect x="14" y="330" width="652" height="6" rx="3" fill="#cfd8d3"/>
<rect x="52" y="150" width="260" height="180" rx="14" fill="#f1f1ef" stroke="#7c817e" stroke-width="3"/>
<rect x="40" y="126" width="284" height="30" rx="10" fill="#7c817e"/>
<rect x="87" y="76" width="190" height="40" rx="12" fill="#e3e4e2" stroke="#7c817e" stroke-width="2"/>
<text x="182.0" y="103" text-anchor="middle" font-size="21" font-weight="600" fill="#5b605d">Votre entreprise</text>
<line x1="122" y1="116" x2="122" y2="128" stroke="#7c817e" stroke-width="3"/><line x1="242" y1="116" x2="242" y2="128" stroke="#7c817e" stroke-width="3"/>
<path d="M52.0 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#c9ccca" stroke="#7c817e" stroke-width="2"/>
<path d="M95.3 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#ffffff" stroke="#7c817e" stroke-width="2"/>
<path d="M138.7 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#c9ccca" stroke="#7c817e" stroke-width="2"/>
<path d="M182.0 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#ffffff" stroke="#7c817e" stroke-width="2"/>
<path d="M225.3 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#c9ccca" stroke="#7c817e" stroke-width="2"/>
<path d="M268.7 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#ffffff" stroke="#7c817e" stroke-width="2"/>
<circle cx="130" cy="244" r="30" fill="#fff" stroke="#7c817e" stroke-width="3"/>
<circle cx="122" cy="248" r="9" fill="#5b605d"/>
<circle cx="234" cy="244" r="30" fill="#fff" stroke="#7c817e" stroke-width="3"/>
<circle cx="226" cy="248" r="9" fill="#5b605d"/>
<path d="M104 206 L148 214" stroke="#5b605d" stroke-width="4" stroke-linecap="round"/><path d="M260 206 L216 214" stroke="#5b605d" stroke-width="4" stroke-linecap="round"/>
<path d="M152.0 300 q10 -10 20 0 t20 0 t20 0" fill="none" stroke="#5b605d" stroke-width="4" stroke-linecap="round"/>
<text x="276" y="226" font-size="34" font-weight="600" fill="#7c817e">?</text>
<rect x="82" y="326" width="200" height="8" rx="4" fill="#c9ccca"/>
<rect x="376" y="150" width="260" height="180" rx="14" fill="#eef6f1" stroke="#21724e" stroke-width="3"/>
<rect x="364" y="126" width="284" height="30" rx="10" fill="#21724e"/>
<rect x="411" y="76" width="190" height="40" rx="12" fill="#f2a65a" stroke="#21724e" stroke-width="2"/>
<text x="506.0" y="103" text-anchor="middle" font-size="21" font-weight="600" fill="#12372a">Le concurrent</text>
<line x1="446" y1="116" x2="446" y2="128" stroke="#21724e" stroke-width="3"/><line x1="566" y1="116" x2="566" y2="128" stroke="#21724e" stroke-width="3"/>
<path d="M376.0 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#21724e" stroke="#21724e" stroke-width="2"/>
<path d="M419.3 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#ffffff" stroke="#21724e" stroke-width="2"/>
<path d="M462.7 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#21724e" stroke="#21724e" stroke-width="2"/>
<path d="M506.0 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#ffffff" stroke="#21724e" stroke-width="2"/>
<path d="M549.3 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#21724e" stroke="#21724e" stroke-width="2"/>
<path d="M592.7 156 h43.3 v26 a21.7 21.7 0 0 1 -43.3 0 z" fill="#ffffff" stroke="#21724e" stroke-width="2"/>
<circle cx="454" cy="244" r="30" fill="#fff" stroke="#21724e" stroke-width="3"/>
<circle cx="454" cy="244" r="11" fill="#12372a"/><circle cx="458" cy="240" r="3.5" fill="#fff"/>
<circle cx="558" cy="244" r="30" fill="#fff" stroke="#21724e" stroke-width="3"/>
<circle cx="558" cy="244" r="11" fill="#12372a"/><circle cx="562" cy="240" r="3.5" fill="#fff"/>
<path d="M464.0 288 Q506.0 322 548.0 288" fill="none" stroke="#12372a" stroke-width="5" stroke-linecap="round"/>
<circle cx="406" cy="276" r="9" fill="#f2a65a" opacity=".55"/><circle cx="606" cy="276" r="9" fill="#f2a65a" opacity=".55"/>
<rect x="406" y="326" width="200" height="8" rx="4" fill="#7fb99d"/>
<rect x="354" y="302" width="18" height="28" rx="4" fill="#d98a4a"/><path d="M363 302 q-14 -20 -4 -34 q10 12 4 34 q14 -22 4 -36 q-6 14 -4 36" fill="#21724e" stroke="#21724e" stroke-width="2" stroke-linejoin="round"/>
<rect x="640" y="302" width="18" height="28" rx="4" fill="#d98a4a"/><path d="M649 302 q-14 -20 -4 -34 q10 12 4 34 q14 -22 4 -36 q-6 14 -4 36" fill="#21724e" stroke="#21724e" stroke-width="2" stroke-linejoin="round"/>
<g transform="translate(636 10)"><path d="M0 8 C-18 8 -30 22 -30 38 C-30 58 0 84 0 84 C0 84 30 58 30 38 C30 22 18 8 0 8 Z" fill="#21724e"/><circle cx="0" cy="36" r="10" fill="#fff"/></g>
<rect x="318" y="230" width="52" height="26" rx="13" fill="#fff" stroke="#21724e" stroke-width="1.5"/>
<text x="344" y="248" text-anchor="middle" font-size="16" fill="#12372a">chut…</text>
<text x="182" y="364" text-anchor="middle" font-size="18" fill="#5b605d">Pas encore</text>
<text x="506" y="364" text-anchor="middle" font-size="18" fill="#5b605d">Dans l'annuaire</text>
</svg></div>
  <p class="aj-cit">« Votre concurrent est déjà dans l'annuaire. Il ne dira rien, mais il sourit. »</p>
  <ol class="aj-etapes">
    <li><strong>Vous remplissez le formulaire</strong> (2 minutes).</li>
    <li><strong>Nous vérifions votre fiche.</strong></li>
    <li><strong>Votre entreprise est en ligne.</strong></li>
  </ol>
</aside>
</div>
"""
    corps += """<script>if(/[?&]formule=premium/i.test(location.search)){var r=document.querySelector('input[name=formule][value=Premium]');if(r){r.checked=true;}}</script>"""
    urls.append("/ajouter/")
    ecrire("/ajouter/", page(f"Référencer mon entreprise – {SITE_NAME}",
                             "Inscrivez gratuitement votre entreprise dans l'annuaire des professionnels au Luxembourg.",
                             "/ajouter/", corps + SCRIPT_COMPLETER))

    # Contact (page fun, formulaire Formspree ; ?sujet=article présélectionne l'article invité)
    corps = f"""
<h1>Contact</h1>
<p>Une question, une fiche à corriger, un article à proposer ? Écrivez-nous : un humain lit chaque message (et il a même un café).</p>
<div class="aj-grid">
<div class="aj-form">
<form action="{esc(FORM_ACTION)}" method="POST" class="form" id="form-contact">
  <label>Votre nom <input name="nom" required autocomplete="name"></label>
  <label>Votre e-mail <input name="email" type="email" required autocomplete="email"></label>
  <label>Votre sujet <select name="sujet" id="sujet-contact">
    <option value="Question générale">Une question générale</option>
    <option value="Proposition d'article invité">Proposer un article invité</option>
    <option value="Correction ou suppression d'une fiche">Corriger ou supprimer une fiche</option>
    <option value="Offres de visibilité">Les offres de visibilité</option>
    <option value="Badge posé sur mon site">J'ai posé le badge sur mon site</option>
    <option value="Autre">Autre chose</option>
  </select></label>
  <label>Votre message <textarea name="message" rows="6" required></textarea></label>
  <button type="submit">Envoyer</button>
</form>
<script>(function(){{try{{var q=new URLSearchParams(location.search).get("sujet");if(q==="article"){{document.getElementById("sujet-contact").value="Proposition d'article invité";}}if(q==="badge"){{document.getElementById("sujet-contact").value="Badge posé sur mon site";var b=document.querySelector("#form-contact textarea"),f=new URLSearchParams(location.search).get("fiche");if(b&&!b.value){{b.value="Bonjour, j'ai posé le badge sur mon site.\\n\\nMa fiche : "+(f||"").slice(0,120)+"\\nAdresse de mon site : \\nMon activité en quelques mots : ";}}}}var o=new URLSearchParams(location.search).get("offre");if(o){{document.getElementById("sujet-contact").value="Offres de visibilité";var t=document.querySelector("#form-contact textarea");if(t&&!t.value){{t.value="Bonjour, je souhaite commander : "+o.slice(0,80)+".\\n\\n";}}}}}}catch(e){{}}}})();</script>
</div>
<aside class="aj-fun">
  <div class="aj-svg"><svg viewBox="0 0 680 380" role="img" aria-labelledby="ct-t ct-d"><title id="ct-t">Une boîte aux lettres qui attend votre message</title><desc id="ct-d">Une boîte aux lettres verte au visage souriant, un drapeau orange levé, et une enveloppe qui s'envole vers elle avec une petite horloge.</desc>
<rect x="30" y="330" width="620" height="6" rx="3" fill="#cfd8d3"/>
<rect x="318" y="238" width="30" height="94" rx="4" fill="#8a8f8c"/>
<rect x="190" y="110" width="300" height="140" rx="70" fill="#21724e"/>
<rect x="190" y="160" width="300" height="90" fill="#21724e"/>
<rect x="215" y="150" width="170" height="14" rx="7" fill="#12372a"/>
<circle cx="300" cy="200" r="9" fill="#fff"/><circle cx="350" cy="200" r="9" fill="#fff"/>
<circle cx="302" cy="202" r="4" fill="#12372a"/><circle cx="352" cy="202" r="4" fill="#12372a"/>
<path d="M298 226 Q325 246 352 226" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/>
<rect x="470" y="70" width="8" height="90" rx="3" fill="#8a8f8c"/>
<path d="M478 72 L540 90 L478 110 Z" fill="#f2a65a" stroke="#12372a" stroke-width="2"/>
<g transform="rotate(-14 150 90)"><rect x="70" y="60" width="110" height="74" rx="6" fill="#fff" stroke="#12372a" stroke-width="2.5"/><path d="M72 64 L125 104 L178 64" fill="none" stroke="#12372a" stroke-width="2.5" stroke-linejoin="round"/></g>
<path d="M190 150 Q230 130 250 148" fill="none" stroke="#8a8f8c" stroke-width="2.5" stroke-dasharray="6 6" stroke-linecap="round"/>
<rect x="515" y="190" width="120" height="44" rx="22" fill="#fff" stroke="#21724e" stroke-width="2"/>
<text x="575" y="218" text-anchor="middle" font-size="19" fill="#12372a">On répond !</text>
<text x="340" y="365" text-anchor="middle" font-size="18" fill="#5b605d">Ici, aucun message ne reste sans réponse</text>
</svg></div>
  <p class="aj-cit">« Pas de robot, pas de répondeur : juste quelqu'un qui lit votre message. »</p>
  <ul class="aj-etapes">
    <li><strong>Articles invités :</strong> texte original, 600 mots minimum, pour le Luxembourg, la Belgique ou la France. Article signalé comme sponsorisé, avec 2 liens vers votre site, balisés « sponsored ». 5 € écrit par vous, 10 € écrit par nous.</li>
    <li><strong>Fiche à corriger ?</strong> Indiquez le nom de l'entreprise et ce qui doit changer.</li>
    <li><strong>Délai :</strong> nous répondons dès que possible.</li>
  </ul>
</aside>
</div>
"""
    urls.append("/contact/")
    ecrire("/contact/", page(f"Contact – {SITE_NAME}",
                             "Contactez l'équipe de l'annuaire : question, correction d'une fiche, article invité ou offre de visibilité.",
                             "/contact/", corps))

    # Page 404 (GitHub Pages la sert à la racine du domaine ; noindex, hors sitemap)
    svg404 = (
        '<svg viewBox="0 0 520 220" role="img" aria-labelledby="e4-t e4-d"><title id="e4-t">Erreur 404</title>'
        '<desc id="e4-d">Les chiffres 4, 0 et 4. Le 0 est une loupe orange qui cherche en vain, avec un point d\'interrogation à l\'intérieur.</desc>'
        '<g font-family="Inter, system-ui, sans-serif" font-weight="800" font-size="170" fill="#21724e">'
        '<text x="30" y="170">4</text><text x="370" y="170">4</text></g>'
        '<circle cx="260" cy="104" r="62" fill="#eef6f1" stroke="#f2a65a" stroke-width="14"/>'
        '<path d="M306 150 L350 196" stroke="#f2a65a" stroke-width="18" stroke-linecap="round"/>'
        '<text x="260" y="128" text-anchor="middle" font-family="Inter, system-ui, sans-serif" font-weight="800" font-size="76" fill="#12372a">?</text></svg>')
    liens404 = [("/", "Retour à l'accueil", True), ("/ajouter/", "Référencer mon entreprise", False),
                ("/blog/", "Le blog", False), ("/contact/", "Nous écrire", False)]
    boutons404 = " ".join(f'<a class="btn{"" if p else " btn-sec"}" href="{url(u)}">{t}</a>' for u, t, p in liens404)
    corps404 = (
        '<section class="e404"><div class="e404-svg">' + svg404 + '</div>'
        '<h1>Cette entreprise est introuvable (et cette page aussi)</h1>'
        '<p class="lead">Elle est peut-être partie prendre un café, ou l\'adresse a été mal recopiée. '
        'Pour un annuaire, c\'est un peu gênant : nous allons nous faire discrets.</p>'
        '<p class="e404-btns">' + boutons404 + '</p>'
        '<p class="e404-auto" id="e404-auto" hidden>Retour automatique à l\'accueil dans <strong id="e404-n">15</strong> s. '
        '<button type="button" class="lien-btn" id="e404-stop">Rester ici</button></p>'
        '<p class="small">Un ancien lien ou une fiche manquante ? <a href="' + url("/contact/") + '">Dites-le-nous</a>, nous corrigerons.</p></section>'
        '<script>(function(){var a=document.getElementById("e404-auto"),n=document.getElementById("e404-n"),s=document.getElementById("e404-stop");'
        'if(!a||!n||!s)return;var t=15;a.hidden=false;var h=setInterval(function(){t--;n.textContent=t;if(t<=0){clearInterval(h);location.replace("' + url("/") + '");}},1000);'
        's.addEventListener("click",function(){clearInterval(h);a.hidden=true;});})();</script>')
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        f.write(page(f"Page introuvable – {SITE_NAME}", "Cette page n'existe pas.", "/404/", corps404, noindex=True))

    # Visibilité (offres payantes) — tarifs et contenu dans data/config.json
    from urllib.parse import quote
    contact = CFG["legal"]["contact"]

    def cta(nom):
        # Formulaire de contact prérempli (un lien mailto ne fait rien sans logiciel de messagerie)
        return f'<a class="btn" href="{url("/contact/")}?offre={quote(nom)}">Commander</a>'

    durees = CFG["annonce"]["durees"]
    def usdc(eur):
        # Équivalent indicatif en USDC (taux de référence dans data/config.json), arrondi au demi-dollar
        v = round(eur * CFG["usdc_par_euro"] * 2) / 2
        return (f"{v:.1f}".replace(".", ",") if v % 1 else f"{int(v)}") + " USDC"
    def _lib(m):
        return "1 mois" if m == 1 else f"{m} mois"

    # Page unique des offres (17 déc. 2026) : 1 fiche, 2 publicité, 3 sponsor de catégorie, 4 article, pack agences.
    prem = CFG["offres"][0]
    art = CFG["offres"][1]
    art_vous, art_nous = CFG["article"]["vous"], CFG["article"]["nous"]
    pack = CFG["offres"][2]
    pa = CFG["pub_accueil"]
    sp = CFG["sponsor_categorie"]

    def lis(items):
        return '<ul class="of-liste">' + "".join(f"<li>{x}</li>" for x in items) + "</ul>"

    def carte(classe, sd, etiquette, titre, prix, sous_prix, items, bouton):
        return (f'<article class="of-carte {classe} sd {sd}"><p class="of-etiq">{etiquette}</p><h3>{titre}</h3>'
                f'<p class="of-prix">{prix}</p><p class="of-sous">{sous_prix}</p>{lis(items)}<p class="of-cta">{bouton}</p></article>')

    lignes_annonce = "".join(f'<li><span>{_lib(d["mois"])}</span><strong>{d["prix"]} €</strong><em>{usdc(d["prix"])}</em></li>' for d in durees)
    lignes_pa = "".join(f'<li><span>{_lib(d["mois"])}</span><strong>{d["prix"]} €</strong><em>{usdc(d["prix"])}</em></li>' for d in pa["durees"])

    podium = "".join(
        f'<article class="of-carte of-{t["cle"]} sd {sd}"><p class="of-medaille" aria-hidden="true"></p>'
        f'<h3>{esc(t["nom"])}</h3><p class="of-prix">{t["prix"]} €<small> / mois</small></p><p class="of-sous">ou {usdc(t["prix"])}</p>'
        f'<p class="of-sous">{esc(t["ou"])}</p><p class="of-cta">{cta("Sponsor de catégorie " + t["nom"])}</p></article>'
        for t, sd in zip(sp["niveaux"], ("sd-g", "sd-b", "sd-d")))

    corps = f"""
<div class="v2 offres">
<header class="of-tete">
<h1>Offres et tarifs : qui paie quoi ?</h1>
<p class="lead">Figurer dans l'annuaire est <strong>gratuit</strong>, et le restera. Tout le reste est facultatif et tient en quatre familles, présentées ici dans l'ordre : votre fiche, la publicité, le sponsoring d'une catégorie et l'article sur le blog. Vous prenez ce qui vous sert, rien de plus.</p>
<ol class="of-sommaire">
  <li class="sd sd-h"><a href="#fiche"><span>1</span><strong>Votre fiche</strong><em>0 € ou {esc(str(prem["prix_simple"]))} € une fois</em></a></li>
  <li class="sd sd-h"><a href="#publicite"><span>2</span><strong>Publicité</strong><em>dès {durees[0]["prix"]} € par mois</em></a></li>
  <li class="sd sd-h"><a href="#sponsor"><span>3</span><strong>Sponsor de catégorie</strong><em>or, argent, bronze</em></a></li>
  <li class="sd sd-h"><a href="#article"><span>4</span><strong>Article sur le blog</strong><em>{art_vous["prix"]} € ou {art_nous["prix"]} € l'article</em></a></li>
</ol>
</header>

<section id="fiche" class="of-etape">
<p class="of-num">Étape 1</p>
<h2>Votre fiche entreprise</h2>
<p>C'est la base : votre entreprise, ses coordonnées et un lien vers votre site. La fiche gratuite suffit pour exister. La fiche Premium sert à passer devant, avec une vraie vitrine.</p>
<div class="of-duo">
{carte("of-gratuit", "sd-g", "Pour tout le monde", "Fiche gratuite", "0 €", "Gratuite, sans engagement", [
    "Fiche vérifiée à la main, en ligne sous 48 h maximum",
    "Nom, adresse, téléphone, e-mail, horaires et carte",
    "Lien vers votre site (en nofollow)",
    "Placée après les fiches Premium, les fiches les plus détaillées en premier",
], f'<a class="btn-of" href="{url("/ajouter/")}">Référencer mon entreprise</a>')}
{carte("of-premium", "sd-d", "Le plus complet", "Fiche Premium", f'{esc(str(prem["prix_simple"]))} €', f'payé une seule fois, pour toute la durée de vie de l\'annuaire (ou {usdc(prem["prix_simple"])})', [
    "<strong>Traitée en priorité</strong>, avant les fiches gratuites",
    "<strong>En tête des listes</strong> de votre catégorie et de votre localité, avec le badge Premium. S'il y a plusieurs fiches Premium, elles se partagent la tête de liste, dans un ordre tiré au sort à chaque visite",
    "<strong>Votre logo</strong> sur la fiche et dans les listes",
    "<strong>Une bannière à vos couleurs</strong>, avec la couleur de votre marque et votre phrase",
    "<strong>Jusqu'à 4 images</strong> de votre entreprise",
    "<strong>Description étendue</strong> de 100 à 115 mots, rédigée ou relue par nos soins",
    "<strong>2 liens vers votre site</strong> dans votre description, avec l'intitulé de votre choix",
    "Liens balisés « sponsored », comme Google le demande pour les liens payants",
    "<strong>Aucun concurrent suggéré</strong> sous votre fiche",
    "<strong>Modifiable à tout moment</strong> : écrivez-nous, nous mettons votre fiche à jour",
], f'<a class="btn-of plein" href="{url("/ajouter/")}?formule=premium">Passer en Premium</a>')}
</div>
<p class="of-note sd sd-b"><strong>Vous gérez plusieurs entreprises ?</strong> Agences, freelances, solopreneurs : {esc(pack["prix"])}. Un seul interlocuteur, et la liste des pages publiées à la livraison. {cta(pack["nom"])}</p>
</section>

<section id="publicite" class="of-etape">
<p class="of-num">Étape 2</p>
<h2>Publicité sur le site</h2>
<p>Vous voulez être vu ailleurs que sur votre fiche ? Deux emplacements, signalés comme publicité, avec un lien vers votre site.</p>
<div class="of-duo">
<article class="of-carte sd sd-g"><p class="of-etiq">Colonne de droite</p><h3>Annonce « Annonces »</h3>
<p>Votre annonce (un titre, deux lignes de texte et votre site) dans la colonne de droite des pages de catégories, de métiers, de localités et du blog. Trois annonces au plus en même temps.</p>
<ul class="of-tarifs">{lignes_annonce}</ul><p class="of-sous">Prix pour toute la durée, équivalent en USDC sous chaque prix</p>
<p class="of-cta">{cta("Annonce colonne de droite")}</p></article>
<article class="of-carte sd sd-d"><p class="of-etiq">Un seul annonceur à la fois</p><h3>Publicité en page d'accueil</h3>
<p>Le grand encart illustré de la page d'accueil, sous les catégories, à votre image : votre logo, votre phrase et un bouton vers votre site. Aujourd'hui, il affiche nos propres sites : le premier annonceur prend leur place.</p>
<ul class="of-tarifs">{lignes_pa}</ul><p class="of-sous">Prix pour toute la durée, équivalent en USDC sous chaque prix</p>
<p class="of-cta">{cta("Publicité page d'accueil")}</p></article>
</div>
</section>

<section id="sponsor" class="of-etape">
<p class="of-num">Étape 3</p>
<h2>Sponsor de catégorie : or, argent, bronze</h2>
<p>Vous voulez être le premier nom que l'on voit en ouvrant « Plombiers », « Restaurants » ou « Agences web » ? Chaque catégorie a trois places de sponsor, une par niveau, et une seule entreprise par place.</p>
<div class="of-podium">{podium}</div>
</section>

<section id="article" class="of-etape">
<p class="of-num">Étape 4</p>
<h2>Article sur le blog</h2>
<p>Un article qui présente votre entreprise, votre métier ou celui de votre client, signalé « Article sponsorisé ». Vous l'écrivez, ou nous l'écrivons pour vous. Sujets acceptés : entreprises du Luxembourg, de Belgique et de France.</p>
<div class="of-duo">
{carte("of-gratuit", "sd-g", "Vous avez déjà le texte", "Article écrit par vous", f'{art_vous["prix"]} €', f'par article (ou {usdc(art_vous["prix"])})', [
    "Votre texte original, 600 mots minimum",
    "Relu et mis en page par nos soins avant publication",
    "<strong>2 liens vers votre site</strong>, avec l'intitulé de votre choix",
    "Liens balisés « sponsored », comme Google le demande pour les liens payants",
    "Une image d'illustration fournie par nous",
], f'<a class="btn-of" href="{url("/contact/")}?sujet=article">Proposer mon article</a>')}
{carte("of-premium of-nobadge", "sd-d", "Nous écrivons pour vous", "Article écrit par nous", f'{art_nous["prix"]} €', f'par article (ou {usdc(art_nous["prix"])})', [
    "Rédigé par notre équipe à partir de vos informations, sans rien inventer",
    "Vous relisez et validez avant publication",
    "<strong>2 liens vers votre site</strong>, avec l'intitulé de votre choix",
    "Liens balisés « sponsored », comme Google le demande pour les liens payants",
    "Une image d'illustration créée pour l'article",
], f'<a class="btn-of plein" href="{url("/contact/")}?offre={quote("Article écrit par nous")}">Commander mon article</a>')}
</div>
</section>

<section class="of-etape of-fin">
<h2>Comment ça marche</h2>
<ol class="of-pas">
  <li class="sd sd-b"><strong>Vous choisissez</strong> une offre et vous nous écrivez (bouton de l'offre).</li>
  <li class="sd sd-b"><strong>Nous confirmons</strong> le contenu et le prix, puis nous envoyons les informations de paiement.</li>
  <li class="sd sd-b"><strong>C'est en ligne</strong> à réception du paiement, et vous recevez le lien.</li>
</ol>
<p>Prix en euros, nets : TVA non applicable. Paiement par <strong>Wero</strong>, <strong>virement</strong> (IBAN fourni sur demande), <strong>USDC</strong> ou <strong>Bitcoin</strong>. Les montants en USDC sont indicatifs (taux du {CFG["usdc_taux_date"]}) : pour une cryptomonnaie, le montant exact est calculé le jour de notre confirmation ; respectez le réseau indiqué, un envoi sur un mauvais réseau est perdu.</p>

<h2>Questions fréquentes</h2>
<details><summary>L'inscription est-elle vraiment gratuite ?</summary><p>Oui. Toutes les offres de cette page sont facultatives : <a href="{url('/ajouter/')}">ajoutez votre entreprise</a> gratuitement.</p></details>
<details><summary>Plusieurs fiches Premium dans la même catégorie : qui passe devant ?</summary><p>Personne en particulier. Les fiches Premium se partagent la tête de la liste et leur ordre est tiré au sort à chaque visite : chacune a la même chance d'être vue la première.</p></details>
<details><summary>Quels liens contient la fiche Premium ?</summary><p>Deux liens vers votre site, placés dans votre description sur des intitulés que vous choisissez (courts, descriptifs, jamais une simple liste de mots-clés). Comme Google le demande pour les liens payants, tous les liens de la fiche vers votre site sont balisés « sponsored ». L'adresse complète de votre site reste affichée dans vos coordonnées.</p></details>
<details><summary>Cela améliore-t-il mon classement sur Google ?</summary><p>Nous ne promettons aucun classement. Vous achetez de la visibilité sur l'annuaire, des visiteurs qui cherchent votre métier et une citation de votre entreprise sur un site luxembourgeois.</p></details>
<details><summary>Quelles entreprises acceptez-vous ?</summary><p>Des entreprises réelles, établies au Luxembourg (Luxembourg, Belgique et France pour les articles). Nous refusons, de façon non exhaustive : {activites_refusees()}.</p></details>
<details><summary>Quel logo et quelles images envoyer ?</summary><p>Votre logo en PNG, SVG, WebP ou JPG, au moins 300 pixels de large, fond transparent de préférence. Pour les images, envoyez-en jusqu'à 4, ou demandez-nous de les préparer à partir de votre site.</p></details>
<details><summary>Puis-je combiner plusieurs offres ?</summary><p>Oui. Une fiche Premium et une place de sponsor de catégorie, par exemple, se complètent : l'une vous met en tête de la liste, l'autre au-dessus.</p></details>
</section>
</div>
"""
    # /annonce/ fusionnée dans /visibilite/ (17 déc. 2026) : simple redirection, hors sitemap
    ecrire("/annonce/", f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Offres et tarifs</title>'
           f'<meta name="robots" content="noindex"><link rel="canonical" href="{SITE_URL}/visibilite/">'
           f'<meta http-equiv="refresh" content="0; url={url("/visibilite/")}#publicite"></head>'
           f'<body><p><a href="{url("/visibilite/")}#publicite">Offres et tarifs</a></p></body></html>')

    urls.append("/visibilite/")
    ecrire("/visibilite/", page(f"Offres et tarifs : fiche Premium, publicité, sponsor, article – {SITE_NAME}",
                                "Qui paie quoi ? Fiche gratuite ou Premium, publicité, sponsor de catégorie or, argent, bronze et article sur le blog : toutes les offres sur une seule page.",
                                "/visibilite/", corps))

    # Guide PDF « Trouver un artisan » (22 déc. 2026)
    urls.append(GUIDE_CH)
    ecrire(GUIDE_CH, page(f"Trouver un artisan au Luxembourg : le guide gratuit – {SITE_NAME}",
                          "Vérifier une entreprise, lire un devis, comprendre les garanties et la TVA à 3 % : un guide PDF gratuit de 18 pages pour vos travaux au Luxembourg.",
                          GUIDE_CH, corps_guide(),
                          partage={"image": "/partage/guide-artisan-luxembourg.png", "image_alt": "Guide gratuit : trouver un artisan au Luxembourg, sans se faire avoir"}))

    # Badge pour le site des entreprises : page outil, en noindex et hors sitemap
    ecrire(BADGE_CH, page(f"Le badge de votre fiche – {SITE_NAME}",
                          "Ajoutez à votre site un badge qui mène à votre fiche sur Annuaire Pro Luxembourg : choisissez un modèle et copiez le code.",
                          BADGE_CH, corps_badge(), noindex=True))

    # Pages légales
    L = CFG["legal"]
    editeur = (f'<a href="{esc(L["editeur_url"])}" rel="nofollow noopener" target="_blank">{esc(L["editeur"])}</a>'
               if L.get("editeur_url") else esc(L["editeur"]))
    mail = f'<a href="mailto:{esc(L["contact"])}">{esc(L["contact"])}</a>'
    corps = f"""
<h1>Mentions légales</h1>
<h2>1. Éditeur du site</h2>
<p>Le site {esc(SITE_NAME)} est édité par {editeur}, depuis le {esc(L['lieu'])}. Pour toute question, écrivez à {mail}.</p>
<p>L'éditeur dispose d'une autorisation d'établissement délivrée par le ministère de l'Économie du Luxembourg. Il n'est pas assujetti à la TVA (régime de franchise, sous le seuil de chiffre d'affaires applicable).</p>
<h2>2. Hébergement</h2>
<p>Le site est hébergé par GitHub Pages (GitHub, Inc., San Francisco, États-Unis). Le nom de domaine est enregistré chez EuroDNS.</p>
<h2>3. Objet du site</h2>
<p>{esc(SITE_NAME)} est un annuaire gratuit d'entreprises et de professionnels installés au Luxembourg. Il permet de les trouver par catégorie ou par localité et d'accéder à leurs coordonnées professionnelles.</p>
<p>L'inscription d'une entreprise est gratuite. Des options payantes (fiche Premium, publicité, sponsor de catégorie, article sponsorisé) existent : la fiche, la publicité ou l'article est signalé comme tel. Un contenu sponsorisé n'est pas une recommandation de l'éditeur.</p>
<h2>4. Exactitude des informations</h2>
<p>Les fiches reprennent des informations professionnelles publiques (nom, adresse, téléphone, e-mail, site web) fournies par les entreprises ou collectées dans des sources publiques. L'éditeur s'efforce de les tenir à jour mais ne garantit ni leur exactitude ni leur exhaustivité. Une information erronée peut être corrigée ou supprimée sur simple demande à {mail}.</p>
<p>Certaines données des fiches proviennent d'OpenStreetMap : © <a href="https://www.openstreetmap.org/copyright" rel="noopener" target="_blank">contributeurs OpenStreetMap</a>, publiées sous licence ODbL.</p>
<p>Position des localités sur la carte des fiches : <a href="https://www.geonames.org/" rel="nofollow noopener" target="_blank">GeoNames</a>, licence CC BY 4.0. Contour du pays : Natural Earth.</p>
<h2>5. Propriété intellectuelle</h2>
<p>La structure du site, ses textes et ses éléments graphiques appartiennent à l'éditeur, sauf mention contraire. Les noms, marques et coordonnées des entreprises référencées restent la propriété de leurs titulaires. Toute reproduction non autorisée est interdite ; une courte citation accompagnée d'un lien vers la page d'origine est tolérée.</p>
<h2>6. Données personnelles et cookies</h2>
<p>Le site n'utilise ni outil d'analyse d'audience, ni cookie publicitaire, ni cookie de suivi. Les détails figurent dans la <a href="{url('/confidentialite/')}">politique de confidentialité</a>.</p>
<h2>7. Responsabilité</h2>
<p>L'éditeur ne peut être tenu responsable des décisions prises à partir des informations de l'annuaire, ni du contenu des sites externes vers lesquels les fiches renvoient. Ces liens sont fournis à titre indicatif, sans contrôle de l'éditeur sur leur contenu.</p>
<h2>8. Contact</h2>
<p>{mail}</p>
<p class="small">Dernière mise à jour : {esc(L['maj'])}.</p>
"""
    ecrire("/mentions-legales/", page(f"Mentions légales – {SITE_NAME}", "Mentions légales de l'annuaire.", "/mentions-legales/", corps, noindex=True))
    corps = f"""
<h1>Politique de confidentialité</h1>
<h2>Données publiées dans l'annuaire</h2>
<p>Les fiches contiennent des informations professionnelles : nom de l'entreprise, adresse, téléphone, e-mail, site web et description. Elles sont publiées à des fins d'annuaire, à partir d'informations fournies par les entreprises ou issues de sources publiques.</p>
<h2>Vos droits</h2>
<p>Vous pouvez demander l'accès, la rectification ou la suppression d'une fiche, ou vous opposer à sa publication, à tout moment : écrivez à {mail}. La demande est traitée dans les meilleurs délais. Vous pouvez aussi saisir l'autorité de contrôle luxembourgeoise, la CNPD (Commission nationale pour la protection des données).</p>
<h2>Formulaire d'inscription</h2>
<p>Les informations saisies dans le formulaire « Référencer mon entreprise » sont transmises par un service tiers de formulaires (Formspree) à l'éditeur. Elles servent uniquement à créer, modifier ou supprimer la fiche concernée et à répondre à votre demande.</p>
<h2>Cookies et mesure d'audience</h2>
<p>Le site n'utilise pas de cookies de suivi ni d'outil de mesure d'audience. Comme tout site web, il est hébergé par GitHub Pages, dont les serveurs peuvent enregistrer techniquement l'adresse IP des visiteurs.</p>
<p class="small">Dernière mise à jour : {esc(L['maj'])}. Éditeur : {editeur}.</p>
"""
    ecrire("/confidentialite/", page(f"Confidentialité – {SITE_NAME}", "Politique de confidentialité de l'annuaire.", "/confidentialite/", corps, noindex=True))

    # blog
    L = CFG["legal"]
    mail_contact = L["contact"]
    blog_indexe = bool(ARTICLES)
    cartes = ""
    for a in ARTICLES:
        ch = f"/blog/{a['slug']}/"
        rel = "sponsored noopener" if a["sponsorise"] else ("nofollow noopener" if a.get("liens_externes", "").lower() == "nofollow" else "noopener")
        if a["sponsorise"]:
            bandeau = '<p class="art-badge"><span class="badge">Article sponsorisé</span></p>'
        else:
            bandeau = ""
        auteur = esc(a.get("auteur", "")) if a.get("auteur") else ""
        if a.get("auteur") and a.get("auteur_url") and not a["sponsorise"]:  # article sponsorisé : aucun autre lien que l'annonceur
            r_aut = "nofollow noopener" if est_agence(a["auteur_url"]) else rel
            auteur = f'<a href="{esc(a["auteur_url"])}" rel="{r_aut}" target="_blank">{auteur}</a>'
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": a["titre"],
              "datePublished": a["date"], "description": a["resume"],
              "mainEntityOfPage": f"{SITE_URL}{ch}",
              "publisher": {"@type": "Organization", "name": SITE_NAME}}
        if a.get("auteur"):
            ld["author"] = {"@type": "Person", "name": a["auteur"].split(",")[0]}  # « Nom, fonction » : le nom seul
        if a.get("auteur_code"):  # personne citée comme auteur dans les données structurées ; la signature visible reste `auteur`
            ld["author"] = {"@type": "Person", "name": a["auteur_code"]}
            if a.get("auteur"):
                ld["author"]["worksFor"] = {"@type": "Organization", "name": a["auteur"], **({"url": a["auteur_url"]} if a.get("auteur_url") else {})}
        img_html, partage = "", {"titre": a["titre"], "type_og": "article"}
        if a.get("image"):
            if not os.path.isfile(os.path.join(ROOT, "assets", "blog", a["image"])):
                raise SystemExit(f"Image introuvable : assets/blog/{a['image']} ({a['titre']})")
            png = os.path.splitext(a["image"])[0] + ".png"  # X/LinkedIn/Facebook n'acceptent pas le SVG pour l'aperçu
            og = png if os.path.isfile(os.path.join(ROOT, "assets", "blog", png)) else a["image"]
            img_url = f"{SITE_URL}/blog-img/{og}"
            ld["image"] = img_url
            alt = esc(a.get("image_alt", a["titre"]))
            img_html = f'<p><img class="art-img" src="{url("/blog-img/" + a["image"])}" alt="{alt}" width="1200" height="630"></p>'
            partage.update(image=f"/blog-img/{og}", image_alt=a.get("image_alt", a["titre"]))
        proches = articles_proches(a)
        lire_aussi = (f'<section class="a-lire-aussi"><h2>À lire aussi</h2>{liste_cartes(proches, True)}</section>' if proches else "")
        corps = f"""
<p class="meta"><a href="{url('/blog/')}">Blog</a> › <a href="{url('/blog/' + a['pays_slug'] + '/')}">{esc(PAYS_PAR_SLUG[a['pays_slug']]['nom'])}</a> › {esc(a['titre'])}</p>
<article>
{bandeau}
<h1>{esc(a['titre'])}</h1>
<p class="meta"><a href="{url('/blog/' + a['pays_slug'] + '/' + a['theme_slug'] + '/')}">{esc(THEME_PAR_SLUG[a['theme_slug']]['nom'])}</a>{(' · Par ' + auteur) if auteur else ''}</p>
{img_html}
{md_html(a['corps'], rel, a.get('annonceur') if a['sponsorise'] else None, 'nofollow noopener' if a.get('liens_externes','').lower()=='nofollow' else 'noopener', seul=a['sponsorise'] and not a.get('liens_externes'))}
</article>
{bio_auteur(a.get('bio'), a.get('auteur'), liens=not a['sponsorise'])}
{lire_aussi}
<p class="small">Vous souhaitez publier un article sur l'annuaire ? <a href="{url('/blog/')}#publier">Découvrez les conditions</a>.</p>
"""
        # Colonne de droite : guide gratuit partout, puis encart « Annonces » sur les articles non sponsorisés
        colonne = f'<div class="col-article-droite">{encart_guide()}{"" if a["sponsorise"] else annonces_html()}</div>'
        corps = f'<div class="mise-en-page mise-article"><div class="col-liste">{corps}</div>{colonne}</div>'
        ecrire(ch, page(f"{a.get('titre_seo') or a['titre']} – {SITE_NAME}", a["resume"], ch, corps,
                        extra_head='<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>", partage=partage))
        urls.append(ch)
        a["_ch"] = ch
        a["_auteur_txt"] = a.get("auteur", "")
    def nb_pays(ps):
        return sum(1 for a in ARTICLES if a["pays_slug"] == ps)

    def menu_pays(actif=None):
        pastilles = []
        for p in PAYS_BLOG:
            n = nb_pays(p["slug"])
            lib = f'{esc(p["nom"])} ({n})'
            pastilles.append(f'<a class="chip{" on" if actif == p["slug"] else ""}" href="{url("/blog/" + p["slug"] + "/")}">{lib}</a>')
        return '<nav class="chips pays" aria-label="Blogs par pays">' + " ".join(pastilles) + "</nav>"

    def menu_themes(ps, actif=None):
        n = defaultdict(int)
        for a in ARTICLES:
            if a["pays_slug"] == ps:
                n[a["theme_slug"]] += 1
        pastilles = [f'<a class="chip{" on" if actif is None else ""}" href="{url("/blog/" + ps + "/")}">Tous les articles ({nb_pays(ps)})</a>']
        for t in THEMES:
            if n[t["slug"]]:
                pastilles.append(f'<a class="chip{" on" if actif == t["slug"] else ""}" href="{url("/blog/" + ps + "/" + t["slug"] + "/")}">{esc(t["nom"])} ({n[t["slug"]]})</a>')
            else:
                pastilles.append(f'<span class="chip off">{esc(t["nom"])}</span>')
        return '<nav class="chips themes" aria-label="Thèmes du blog">' + " ".join(pastilles) + "</nav>"

    tuiles_pays = "".join(
        f'<li><a href="{url("/blog/" + p["slug"] + "/")}"><strong>Blog {esc(p["nom"])}</strong></a><br>{esc(p["intro"])}<br><span class="small">{nb_pays(p["slug"])} article{"s" if nb_pays(p["slug"]) > 1 else ""}</span><span class="tuile-btn"><a class="btn" href="{url("/blog/" + p["slug"] + "/")}">Voir le blog {esc(p["nom"])} →</a></span></li>'
        for p in PAYS_BLOG)
    sujet = urlquote("Proposition d'article invité")
    corps = f"""
<h1>Blog : actualités et conseils pour les professionnels au Luxembourg</h1>
<p>Articles sur la vie des entreprises, le référencement local et la visibilité en ligne au Luxembourg, la Belgique et la France.</p>
<div class="v2"><aside class="encart-invite sd sd-b" id="publier">
<p class="of-num">Blog invité</p>
<h2>Publier un article invité</h2>
<p>Vous êtes une entreprise, une agence ou un indépendant et souhaitez publier un article sur {esc(SITE_NAME)} ? Nous acceptons des articles utiles pour nos lecteurs, sur des sujets en lien avec les entreprises, les métiers et les services au Luxembourg.</p>
<p class="invite-pays"><strong>Pays acceptés</strong> : Luxembourg, Belgique et France.</p>
<p><a class="btn-of plein" href="{url('/visibilite/')}#article">Proposer un article</a></p>
</aside></div>
<h2>Trois blogs, un par pays</h2>
<ul class="tiles pays-tiles">{tuiles_pays}</ul>
<h2>Derniers articles</h2>
{liste_cartes(ARTICLES, True)}
"""
    if blog_indexe:
        urls.append("/blog/")
    corps = f'<div class="mise-en-page"><div class="col-liste">{corps}</div>{annonces_html()}</div>'
    ecrire("/blog/", page(f"Blog – {SITE_NAME}",
                          "Articles et conseils pour les professionnels au Luxembourg : visibilité, référencement local, vie des entreprises.",
                          "/blog/", corps, noindex=not blog_indexe, classe_body="liste"))

    for p in PAYS_BLOG:
        arts_p = [a for a in ARTICLES if a["pays_slug"] == p["slug"]]
        ch = f"/blog/{p['slug']}/"
        corps = f"""
<p class="meta"><a href="{url('/blog/')}">Blog</a> › {esc(p['nom'])}</p>
<h1>Blog {esc(p['nom'])} : actualités et conseils pour les professionnels</h1>
<p>{esc(p['intro'])}</p>
{menu_pays(p['slug'])}
{menu_themes(p['slug'])}
{liste_cartes(arts_p)}
"""
        ecrire(ch, page(f"Blog {p['nom']} – {SITE_NAME}", f"Articles et conseils pour les professionnels en {p['nom'] if p['slug'] != 'france' else 'France'} : {SITE_NAME}.", ch, corps, noindex=not arts_p))
        if arts_p:
            urls.append(ch)
        for t in THEMES:
            arts = [a for a in arts_p if a["theme_slug"] == t["slug"]]
            if not arts:
                continue
            ch = f"/blog/{p['slug']}/{t['slug']}/"
            corps = f"""
<p class="meta"><a href="{url('/blog/')}">Blog</a> › <a href="{url('/blog/' + p['slug'] + '/')}">{esc(p['nom'])}</a> › {esc(t['nom'])}</p>
<h1>Blog {esc(p['nom'])} : {esc(t['nom'])}</h1>
<p>{len(arts)} article{'s' if len(arts) > 1 else ''} dans le thème « {esc(t['nom'])} ».</p>
{menu_themes(p['slug'], t['slug'])}
{liste_cartes(arts)}
"""
            ecrire(ch, page(f"Blog {p['nom']} : {t['nom']} – {SITE_NAME}", f"Articles du blog {p['nom']} de {SITE_NAME} sur le thème {t['nom']}.", ch, corps))
            urls.append(ch)

    # sitemap + robots
    today = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{SITE_URL}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(sm))
    with open(os.path.join(OUT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")

    print(f"OK : {len(ENTREPRISES)} fiches, {len(GROUPES)} groupes, {len(PAGES_METIER)} pages métier, {len(PAGES_VILLE)} pages localité, {len(urls)} URLs dans le sitemap, {sum(1 for e in ENTREPRISES if e['indexable'])} fiches indexables sur {len(ENTREPRISES)}.")


if __name__ == "__main__":
    build()
