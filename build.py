#!/usr/bin/env python3
"""Générateur du site Annuaire Pro Luxembourg.

Aucune dépendance : Python 3 suffit.
  python3 build.py
Lit data/*.json et écrit le site statique dans docs/ (servi par GitHub Pages).
"""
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


def bouton_contact(genre, valeur, nom):
    """Bouton « Voir le numéro » / « Voir l'e-mail » : la valeur n'est pas écrite en clair dans la page (inversée puis encodée en base64), contact.js l'affiche au clic."""
    code = base64.b64encode(valeur[::-1].encode("utf-8")).decode()
    if genre == "t":
        ico, libelle, aria = ICO_TEL, "Voir le numéro", f"Voir le numéro de téléphone de {nom}"
    else:
        ico, libelle, aria = ICO_MAIL, "Voir l'e-mail", f"Voir l'adresse e-mail de {nom}"
    return (f'<button type="button" class="reveal" data-k="{genre}" data-v="{code}" aria-label="{esc(aria)}">'
            f'{ico}<span>{libelle}</span></button><noscript> Activez JavaScript pour afficher cette information.</noscript>')


ICO_ETIQUETTE = ('<svg class="ico" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" '
                 'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/>'
                 '<circle cx="7.5" cy="7.5" r="1.5"/></svg>')


def bouton_promo(e):
    """Bouton « Comparateur de promotions » vers moinscher.lu (champ `bouton_promo: true`), lien nofollow (site du user, test du 4 déc. 2026)."""
    if not e.get("bouton_promo"):
        return ""
    return ('<p class="promo-cta"><a class="btn-promo" href="https://moinscher.lu/" rel="nofollow noopener" target="_blank">'
            f'{ICO_ETIQUETTE}<span>Comparateur de promotions</span></a></p>')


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
    score = sum(1 for k in ("telephone", "email", "site", "horaires") if e.get(k))
    score += 1 if len(e.get("description", "")) > 60 else 0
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

PAGES_VILLE = {v for v, l in PAR_VILLE.items() if len(l) >= SEUIL}
PAGES_METIER = {k for k, l in PAR_METIER.items() if len(l) >= SEUIL}


# ---------------------------------------------------------------- blog
AGENCE_DOMAINE = "agence-r-p-visibility.eu"


def est_agence(href):
    """Lien vers le site de l'agence (éditeur) : toujours en nofollow, sauf depuis sa fiche (champ `dofollow`)."""
    hote = (urlparse(href).hostname or "").lower()
    return hote == AGENCE_DOMAINE or hote.endswith("." + AGENCE_DOMAINE)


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


def md_html(texte, rel, annonceur=None, rel_autres="noopener"):
    """Mini-Markdown : ## titres, - listes, **gras**, [texte](url), ![alt](fichier) seul dans son paragraphe. Les liens externes reçoivent `rel`
    (ou, si `annonceur` est donné, seuls les liens vers l'annonceur : les autres reçoivent `rel_autres`)."""
    def inline(t):
        t = esc(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)

        def lien(m):
            href = html.unescape(m.group(2))
            if href.startswith(("http://", "https://")):
                r = "nofollow noopener" if est_agence(href) else rel_lien(href, rel, annonceur, rel_autres)
                return f'<a href="{esc(href)}" rel="{r}" target="_blank">{m.group(1)}</a>'
            return f'<a href="{esc(href)}">{m.group(1)}</a>'
        return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lien, t)

    sortie, liste_ouverte = [], False
    for bloc in re.split(r"\n\s*\n", texte.strip()):
        lignes = bloc.strip().splitlines()
        image = re.fullmatch(r"!\[([^\]]+)\]\(([\w.-]+)\)", bloc.strip())
        if image:  # ![texte alternatif](fichier de assets/blog/)
            alt, fichier = image.groups()
            if not os.path.isfile(os.path.join(ROOT, "assets", "blog", fichier)):
                raise SystemExit(f"Image d'article introuvable : assets/blog/{fichier}")
            sortie.append(f'<p><img src="{url("/blog-img/" + fichier)}" alt="{esc(alt)}" loading="lazy" style="display:block;max-width:100%;height:auto"></p>')
        elif all(l.startswith("- ") for l in lignes):
            sortie.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lignes) + "</ul>")
        elif bloc.startswith("## "):
            sortie.append(f"<h2>{inline(bloc[3:].strip())}</h2>")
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


def bio_auteur(phrase, auteur=""):
    """Encart « À propos de l'auteur » : phrase adaptée à l'article (champ `bio:`) + texte fixe sobre + liens courts à pictogrammes SVG (Agence RP, LinkedIn, X)."""
    if not phrase:
        return ""
    lis = "".join(
        f'<li><a href="{u}" rel="{r}noopener" target="_blank"><svg viewBox="0 0 24 24" aria-hidden="true">{_BIO_SVG[i]}</svg>{n}</a></li>'
        for i, n, u, r in BIO_LIENS)
    rp = "R-P Visibility" in (auteur or "")
    nom = '<p><strong>Sébastien</strong></p>' if rp else ""
    return (f'<aside class="auteur-bio" aria-label="À propos de l\'auteur"><h2>À propos de l\'auteur</h2>'
            f'{nom}<p>{html.escape(phrase)} {BIO_RP if rp else BIO_FIXE}</p><ul>{lis}</ul></aside>')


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
    "visi": '<path d="M3 17l6-6 4 4 8-8M14 7h7v7"/>',
}


def ico(nom):
    return (f'<svg class="ico-nav" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICO[nom]}</svg>')


SCRIPT_PLX = """<script>(function(){var l=document.querySelectorAll('.plx-l');if(!l.length||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches))return;var t=false;function m(){t=false;var y=window.scrollY||0;for(var i=0;i<l.length;i++){l[i].style.transform='translate3d(0,'+(y*l[i].getAttribute('data-vitesse')).toFixed(1)+'px,0)';}}window.addEventListener('scroll',function(){if(!t){t=true;requestAnimationFrame(m);}},{passive:true});})();</script>"""


def page(titre, description, chemin, corps, extra_head="", noindex=False, classe_body=""):
    canon = f"{SITE_URL}{chemin}"
    recherche_entete = "" if chemin == "/" else (
        f'<form class="hsearch" role="search" action="{url("/")}" method="get" autocomplete="off">'
        f'<input type="search" name="q" placeholder="Un métier, une ville…" aria-label="Rechercher une entreprise, un métier ou une ville">'
        f'<ul class="hs-list" hidden></ul></form>')
    script_entete = "" if chemin == "/" else (
        f'<script>window.SITE_SEARCH = "{url("/search.json")}";</script>\n<script src="{url("/recherche-entete.js")}?v={ASSET_V}" defer></script>\n')
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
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
{robots}
<link rel="icon" href="{url('/favicon.ico')}" sizes="any">
<link rel="icon" href="{url('/favicon.svg')}" type="image/svg+xml">
<link rel="icon" href="{url('/favicon-192.png')}" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="{url('/apple-touch-icon.png')}">
<link rel="stylesheet" href="{url('/style.css')}?v={ASSET_V}">
{extra_head}
</head>
<body{(f' class="{classe_body}"' if classe_body else "")}>
<header class="top">
  <div class="wrap">
    <a class="brand" href="{url('/')}"><img src="{url('/favicon.svg')}" alt="" width="32" height="32">{esc(SITE_NAME)}</a>
    <button class="burger" type="button" aria-label="Ouvrir le menu" aria-expanded="false" aria-controls="menu-principal"><span></span><span></span><span></span></button>
    {recherche_entete}
    <nav id="menu-principal">
      <a href="{url('/blog/')}">Blog</a>
      <a href="{url('/annonce/')}" class="o">{ico("annonce")}Ajouter mon annonce</a>
      <a href="{url('/ajouter/')}" class="cta">{ico("plus")}Référencer mon entreprise</a>
    </nav>
  </div>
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
        <li><a href="{url('/ajouter/')}">Référencer mon entreprise</a></li>
        <li><a href="{url('/annonce/')}">Ajouter mon annonce</a></li>
        <li><a href="{url('/visibilite/')}">Boostez votre visibilité</a></li>
        <li><a href="{url('/contact/')}">Contact</a></li>
        <li><a href="{url('/blog/')}">Blog</a></li>
        <li><a href="{url('/mentions-legales/')}">Mentions légales</a></li>
        <li><a href="{url('/confidentialite/')}">Confidentialité</a></li>
      </ul></div>
      <div><h2>Catégories</h2><ul>{foot_cats}</ul></div>
      <div><h2>Localités</h2><ul>{foot_villes}</ul></div>
      <div><h2><a href="https://agence-r-p-visibility.eu/" rel="nofollow noopener">Agence R-P Visibility</a></h2><ul>
        <li><a href="https://agence-r-p-visibility.eu/site-vitrine/" rel="nofollow noopener">Création de site vitrine</a></li>
        <li><a href="https://agence-r-p-visibility.eu/landing-page/" rel="nofollow noopener">Création de landing page</a></li>
        <li><a href="https://agence-r-p-visibility.eu/blog/creer-site-vitrine-github-pages/" rel="nofollow noopener">GitHub, c'est quoi ?</a></li>
        <li><a href="https://agence-r-p-visibility.eu/blog/cloudflare-c-est-quoi-site-web-luxembourg/" rel="nofollow noopener">Cloudflare, c'est quoi ?</a></li>
        <li><a href="https://agence-r-p-visibility.eu/claude-assistant-seo-luxembourg/" rel="nofollow noopener">Claude, votre assistant SEO</a></li>
      </ul></div>
    </div>
    <p class="foot-promesse">Pas de robot ici : chaque fiche est validée par un vrai humain (café inclus).</p>
    <p class="foot-bar">© {date.today().year} {esc(SITE_NAME)} · Édité par <a href="{esc(CFG["legal"]["editeur_url"])}" rel="nofollow noopener">{esc(CFG["legal"]["editeur"])}</a> · <a class="foot-fb" href="https://www.facebook.com/AnnuaireProLuxembourg/" rel="me noopener" target="_blank"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg>Suivez-nous sur Facebook</a></p>
  </div>
</footer>
</body>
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
            sum(1 for e in liste_e if e.get("telephone")),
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
        return "Les fiches Premium, signalées comme telles, passent en premier ; les autres suivent par ordre alphabétique."
    return "Les fiches sont classées par ordre alphabétique."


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
        t4 = "Ces fiches viennent d'inscriptions faites sur le site."
    else:
        t4 = f"{osm} de ces fiches viennent d'OpenStreetMap, les autres d'inscriptions faites sur le site."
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
        t4 = "Ces fiches viennent d'inscriptions faites sur le site."
    else:
        t4 = f"{osm} de ces fiches viennent d'OpenStreetMap, les autres d'inscriptions faites sur le site."
    t5 = (f'Vous exercez à {nom} et votre entreprise manque ? <a href="{url("/ajouter/")}">Ajoutez-la gratuitement</a>. '
          f'Pour comparer avec d\'autres localités, consultez la <a href="{url("/communes/")}">liste des localités</a>.')
    return f'<p class="intro">{t1} {t2} {t3} {t4}</p><p class="intro">{t5}</p>'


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
    for f in ("style.css", "search.js", "recherche-entete.js", "contact.js"):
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
                      f'<a class="plus-place" href="{url("/annonce/")}">Affichez votre annonce ici »</a></div>')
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


def banniere_accueil():
    """Accueil : UNE annonce en bannière cliquable (image fixée dans le code, défile avec la page).
    Prend la première annonce active qui a une `banniere` (fichier de assets/bannieres/) ; sinon un emplacement libre."""
    for a in ANNONCES:
        if a.get("banniere"):
            if not os.path.isfile(os.path.join(ROOT, "assets", "bannieres", a["banniere"])):
                raise SystemExit(f"Bannière d'annonce introuvable : assets/bannieres/{a['banniere']}")
            alt = a.get("banniere_alt") or a["titre"]
            return (f'<section class="annonce-accueil" aria-label="Annonce sponsorisée"><p class="spons">Annonce · contenu sponsorisé</p>'
                    f'<a href="{esc(a["url"])}" rel="sponsored noopener" target="_blank">'
                    f'<img src="{url("/bannieres/" + a["banniere"])}" alt="{esc(alt)}" width="1200" height="200"></a></section>\n')
    return (f'<section class="annonce-accueil libre" aria-label="Annonce sponsorisée"><p class="spons">Annonce · contenu sponsorisé</p>'
            f'<p class="libre">Cet emplacement est disponible pour votre entreprise. <a href="{url("/annonce/")}">Affichez votre annonce ici »</a></p></section>\n')


def ecrire_liste(ch, items, titre, description, crumbs, h1, intro, noindex=False):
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
        corps = (f'<div class="mise-en-page"><div class="col-liste">{tete}{milieu}{liste(morceau)}{pagination(ch, n, total)}</div>'
                 f'{annonces_html(items)}</div>')
        t = titre if n == 1 else f"{titre} (page {n})"
        d = description if n == 1 else f"{description} Page {n} sur {total}."
        ecrire(chemin, page(f"{t} – {SITE_NAME}", d, chemin, corps, noindex=noindex, classe_body="liste"))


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
    shutil.copy(os.path.join(ROOT, "assets", "search.js"), os.path.join(OUT, "search.js"))
    shutil.copy(os.path.join(ROOT, "assets", "contact.js"), os.path.join(OUT, "contact.js"))
    shutil.copy(os.path.join(ROOT, "assets", "recherche-entete.js"), os.path.join(OUT, "recherche-entete.js"))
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
    if CFG.get("domaine_perso"):
        with open(os.path.join(OUT, "CNAME"), "w") as f:
            f.write(CFG["domaine_perso"] + "\n")
    open(os.path.join(OUT, ".nojekyll"), "w").close()

    index = [
        {
            "n": e["nom"], "c": f"{e['groupe_nom']} · {e['metier_nom']}", "v": e["ville"],
            "w": bool(e.get("site")), "m": bool(e.get("email")), "t": bool(e.get("telephone")),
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
    # Raccourcis par métier
    raccourcis = "".join(
        f'<li><a href="{url("/categorie/" + g + "/" + m + "/")}">{lib}</a></li>'
        for g, m, lib in (("restauration", "restaurant", "Restaurant"), ("sante", "dentiste", "Dentiste"), ("auto-transport", "garage", "Garage"),
                          ("beaute-loisirs", "coiffeur", "Coiffeur"), ("batiment", "plombier", "Plombier"), ("batiment", "electricien", "Électricien"),
                          ("sante", "pharmacie", "Pharmacie"), ("sante", "opticien", "Opticien"))
        if (g, m) in PAGES_METIER)
    # Nouveaux sur l'annuaire : fiches avec `ajout` (AAAA-MM-JJ), les plus récentes d'abord, une localité différente tant que possible
    recents = sorted((e for e in ENTREPRISES if e.get("ajout")), key=lambda e: e["ajout"], reverse=True)
    choix, villes_vues = [], set()
    for e in recents:
        if e["ville"] not in villes_vues:
            choix.append(e)
            villes_vues.add(e["ville"])
    choix = (choix + [e for e in recents if e not in choix])[:6]
    bloc_nouveaux = ("<section class=\"nouveaux\"><h2>Nouveaux sur l'annuaire</h2><ul>" + "".join(
        f'<li><a href="{url("/entreprise/" + e["slug"] + "/")}"><span>{esc(GROUPES[e["groupe"]]["metiers"][e["metier"]])}</span>'
        f'<strong>{esc(e["nom"])}</strong><em>{esc(e["ville"])}</em></a></li>' for e in choix) + "</ul></section>\n") if choix else ""
    # Qui m'a appelé ? Les numéros ne sont pas écrits en clair : le fichier ne contient que leurs empreintes SHA-256
    appels = {}
    for e in ENTREPRISES:
        for num in re.split(r"[;,/]", e.get("telephone") or ""):
            c = re.sub(r"\D", "", num.replace("(0)", ""))
            c = re.sub(r"^(00352|352)", "", c) if num.strip().startswith(("+352", "00352")) else c
            if len(c) >= 5:
                fiche = [e["nom"], e["ville"], url("/entreprise/" + e["slug"] + "/")]
                liste = appels.setdefault(hashlib.sha256(c.encode()).hexdigest(), [])
                if fiche not in liste:
                    liste.append(fiche)
    with open(os.path.join(OUT, "appel.json"), "w", encoding="utf-8") as f:
        json.dump(appels, f, ensure_ascii=False, separators=(",", ":"))
    bloc_appel = f'''<section class="appel">
<div><h2>Qui m'a appelé ?</h2><p>Saisissez le numéro : s'il figure sur une fiche de l'annuaire, nous vous disons de qui il s'agit.</p></div>
<form id="appel-form"><input id="appel-num" type="tel" inputmode="tel" placeholder="Ex. : 26 12 34 56" aria-label="Numéro de téléphone" required><button type="submit">Chercher</button></form>
<div id="appel-res" role="status"></div>
</section>
<script>(function(){{var f=document.getElementById('appel-form'),r=document.getElementById('appel-res'),base;
function dire(t){{r.textContent=t;}}
f.addEventListener('submit',function(ev){{ev.preventDefault();
var v=document.getElementById('appel-num').value.replace('(0)','').replace(/[^0-9+]/g,''),c=v.replace(/^(\\+|00)352/,'').replace(/[^0-9]/g,'');
if(c.length>8&&c.indexOf('352')===0)c=c.slice(3);
if(c.length<5){{dire('Ce numéro est trop court.');return;}}
base=base||fetch('{url("/appel.json")}').then(function(x){{if(!x.ok)throw 0;return x.json();}});
Promise.all([base,crypto.subtle.digest('SHA-256',new TextEncoder().encode(c))]).then(function(t){{
var h=Array.prototype.map.call(new Uint8Array(t[1]),function(o){{return ('0'+o.toString(16)).slice(-2);}}).join(''),l=t[0][h];
if(!l){{dire('Ce numéro ne figure sur aucune fiche de l\\'annuaire.');return;}}
r.textContent='';l.slice(0,5).forEach(function(e){{var a=document.createElement('a');a.href=e[2];a.textContent=e[0]+' · '+e[1];r.appendChild(a);}});
}}).catch(function(){{base=null;dire('La recherche est indisponible pour le moment.');}});}});}})();</script>
'''
    pictos = "".join(
        f'<li><a href="{url("/categorie/" + g + "/")}"><span class="ico"><svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONES_GROUPES.get(g, "")}</svg></span>'
        f'<span class="lab">{esc(GROUPES[g]["nom"])}</span><span class="n">{len(PAR_GROUPE.get(g, []))}</span></a></li>'
        for g in sorted(GROUPES, key=lambda g: -len(PAR_GROUPE.get(g, [])))[:6]
    )
    tuiles = "".join(
        f'<li><a href="{url("/categorie/" + g + "/")}">{esc(GROUPES[g]["nom"])}</a> <span>({len(PAR_GROUPE.get(g, []))})</span></li>'
        for g in GROUPES
    )
    top_villes = sorted(PAR_VILLE, key=lambda v: (-len(PAR_VILLE[v]), VILLES[v]))[:10]
    par_ville = "".join(lien_ville(v) for v in sorted(top_villes, key=lambda v: VILLES[v]))
    corps = f"""
{bandeau_article}<section class="hero hero-plx">
<div class="plx" aria-hidden="true">
  <div class="plx-l" data-vitesse="0.05"><svg viewBox="0 0 1200 260" preserveAspectRatio="xMidYMax slice"><circle cx="1000" cy="74" r="44" fill="#21724e" fill-opacity=".12"/><g fill="#dfe5e2"><path d="M0 260 V176 C120 150 200 170 300 160 C420 148 500 172 620 160 C740 148 820 166 940 150 C1040 138 1120 150 1200 140 V260 Z"/></g></svg></div>
  <div class="plx-l" data-vitesse="0.10"><svg viewBox="0 0 1200 260" preserveAspectRatio="xMidYMax slice"><g transform="translate(0 8)"><g fill="#a7b2ad"><path d="M0 232 V155 L2.28 148.5875 Q3.04 146.45 5.7 146.45 H13.299999999999999 Q15.959999999999999 146.45 16.72 148.5875 L19 155 V232 Z"/><rect x="9.5" y="142.2" width="4" height="10.3"/><path d="M16 232 V192 L28.5 173.25 L41 192 V232 Z"/><rect x="23.9" y="171.0" width="4" height="15.4"/><path d="M41 232 V157 L53.0 139.0 L65 157 V232 Z"/><rect x="56.1" y="136.6" width="4" height="15.0"/><path d="M63 232 V159 L77.5 137.25 L92 159 V232 Z"/><path d="M89 232 V155 L98.0 141.5 L107 155 V232 Z"/><rect x="92.9" y="138.2" width="4" height="12.8"/><path d="M107 232 V168 L119.5 149.25 L132 168 V232 Z"/><rect x="122.0" y="147.0" width="4" height="15.4"/><path d="M130 232 V169 L145.0 146.5 L160 169 V232 Z"/><rect x="143.4" y="145.0" width="4" height="17.2"/><path d="M162 232 V173 L173.0 156.5 L184 173 V232 Z"/><rect x="170.6" y="153.8" width="4" height="14.2"/><path d="M185 232 V155 L187.64 147.575 Q188.52 145.1 191.6 145.1 H200.4 Q203.48 145.1 204.36 147.575 L207 155 V232 Z"/><path d="M204 232 V175 L207.48 165.2125 Q208.64 161.95 212.7 161.95 H224.3 Q228.36 161.95 229.52 165.2125 L233 175 V232 Z"/><rect x="214.5" y="158.6" width="4" height="12.5"/><path d="M234 232 V186 L237.0 177.5625 Q238.0 174.75 241.5 174.75 H251.5 Q255.0 174.75 256.0 177.5625 L259 186 V232 Z"/><rect x="251.4" y="171.0" width="4" height="11.6"/><path d="M256 232 V162 L264.5 149.25 L273 162 V232 Z"/><rect x="266.2" y="145.8" width="4" height="12.4"/><path d="M271 232 V174 L279.0 162.0 L287 174 V232 Z"/><path d="M284 232 V190 L296.5 171.25 L309 190 V232 Z"/><path d="M308 232 V177 L320.0 159.0 L332 177 V232 Z"/><rect x="313.7" y="156.6" width="4" height="15.0"/><path d="M329 232 V166 L333.75 156.5 H343.25 L348 166 V232 Z"/><rect x="334.3" y="152.4" width="4" height="10.8"/><path d="M347 232 V169 L349.52 161.9125 Q350.36 159.55 353.3 159.55 H361.7 Q364.64 159.55 365.48 161.9125 L368 169 V232 Z"/><path d="M368 232 V159 L382.5 137.25 L397 159 V232 Z"/><rect x="382.4" y="135.6" width="4" height="16.9"/><path d="M398 232 V160 L405.0 146.0 H419.0 L426 160 V232 Z"/><rect x="413.7" y="142.8" width="4" height="13.0"/><path d="M425 232 V176 L430.5 165.0 H441.5 L447 176 V232 Z"/><rect x="429.5" y="161.2" width="4" height="11.5"/><path d="M448 232 V191 L458.5 175.25 L469 191 V232 Z"/><rect x="458.8" y="172.4" width="4" height="13.9"/><path d="M471 232 V163 L476.25 152.5 H486.75 L492 163 V232 Z"/><rect x="478.9" y="148.6" width="4" height="11.2"/><path d="M494 232 V191 L505.5 173.75 L517 191 V232 Z"/><path d="M516 232 V163 L521.0 153.0 H531.0 L536 163 V232 Z"/><rect x="523.2" y="149.0" width="4" height="11.0"/><path d="M535 232 V169 L542.0 155.0 H556.0 L563 169 V232 Z"/><rect x="545.9" y="151.8" width="4" height="13.0"/><path d="M560 232 V184 L566.25 171.5 H578.75 L585 184 V232 Z"/><rect x="573.2" y="168.0" width="4" height="12.2"/><path d="M584 232 V165 L593.0 151.5 L602 165 V232 Z"/><rect x="590.5" y="148.2" width="4" height="12.8"/><path d="M600 232 V182 L611.5 164.75 L623 182 V232 Z"/><rect x="612.1" y="162.2" width="4" height="14.6"/><path d="M623 232 V178 L633.0 163.0 L643 178 V232 Z"/><rect x="636.6" y="160.0" width="4" height="13.5"/><path d="M644 232 V175 L648.5 166.0 H657.5 L662 175 V232 Z"/><path d="M663 232 V155 L665.52 147.9125 Q666.36 145.55 669.3 145.55 H677.7 Q680.64 145.55 681.48 147.9125 L684 155 V232 Z"/><rect x="672.6" y="141.4" width="4" height="10.7"/><path d="M684 232 V166 L689.25 155.5 H699.75 L705 166 V232 Z"/><rect x="692.5" y="151.6" width="4" height="11.2"/><path d="M703 232 V192 L712.5 177.75 L722 192 V232 Z"/><path d="M723 232 V157 L725.64 149.575 Q726.52 147.1 729.6 147.1 H738.4 Q741.48 147.1 742.36 149.575 L745 157 V232 Z"/><rect x="732.4" y="143.1" width="4" height="10.9"/><path d="M747 232 V174 L753.0 162.0 H765.0 L771 174 V232 Z"/><path d="M772 232 V185 L774.4 178.25 Q775.2 176.0 778.0 176.0 H786.0 Q788.8 176.0 789.6 178.25 L792 185 V232 Z"/><rect x="785.0" y="171.8" width="4" height="10.5"/><path d="M790 232 V165 L805.0 142.5 L820 165 V232 Z"/><rect x="807.2" y="141.0" width="4" height="17.2"/><path d="M819 232 V191 L828.5 176.75 L838 191 V232 Z"/><rect x="831.5" y="173.6" width="4" height="13.1"/><path d="M836 232 V158 L846.0 143.0 L856 158 V232 Z"/><path d="M854 232 V185 L863.5 170.75 L873 185 V232 Z"/><rect x="865.3" y="167.6" width="4" height="13.1"/><path d="M871 232 V192 L885.5 170.25 L900 192 V232 Z"/><rect x="889.3" y="168.6" width="4" height="16.9"/><path d="M214.0 170 V122.96000000000001 H226.0 V170 Z"/><path d="M213.0 122.96000000000001 H227.0 V119.96000000000001 H213.0 Z"/><path d="M215.44 119.96000000000001 L219.4 58 L220.6 58 L224.56 119.96000000000001 Z"/><path d="M212.5 119.96000000000001 L214.0 108.96000000000001 L215.5 119.96000000000001 Z"/><path d="M224.5 119.96000000000001 L226.0 108.96000000000001 L227.5 119.96000000000001 Z"/><rect x="219.4" y="50" width="1.2" height="8"/><rect x="217" y="52" width="6" height="1.2"/><path d="M604.5 168 V128.52 H615.5 V168 Z"/><path d="M603.5 128.52 H616.5 V125.52000000000001 H603.5 Z"/><path d="M605.82 125.52000000000001 L609.4 74 L610.6 74 L614.18 125.52000000000001 Z"/><path d="M603.0 125.52000000000001 L604.5 114.52000000000001 L606.0 125.52000000000001 Z"/><path d="M614.0 125.52000000000001 L615.5 114.52000000000001 L617.0 125.52000000000001 Z"/><rect x="609.4" y="66" width="1.2" height="8"/><rect x="607" y="68" width="6" height="1.2"/><path d="M880 232 V150 H912 V232 Z"/><path d="M1036 232 V62 L1058 56 V232 Z"/><path d="M1064 232 V56 L1086 62 V232 Z"/><path d="M1100 232 V96 H1130 V232 Z"/><path d="M1136 232 V124 C1150 116 1166 116 1180 124 V232 Z"/><path d="M1184 232 V140 H1200 V232 Z"/><path d="M960 232 V132 H990 V232 Z"/><path d="M994 232 V112 H1020 V232 Z"/><rect x="928.5" y="204.0" width="3" height="32.0"/><circle cx="930.0" cy="199.7" r="7.5"/><circle cx="932.2" cy="196.8" r="8.5"/><circle cx="933.5" cy="192.7" r="6.0"/><circle cx="933.3" cy="197.1" r="6.0"/><circle cx="929.1" cy="193.3" r="7.4"/><circle cx="930.3" cy="196.5" r="7.1"/><circle cx="928.3" cy="197.3" r="6.7"/><rect x="1208.5" y="204.0" width="3" height="32.0"/><circle cx="1213.3" cy="195.4" r="6.7"/><circle cx="1215.6" cy="195.7" r="9.1"/><circle cx="1209.7" cy="195.5" r="7.9"/><circle cx="1207.6" cy="192.9" r="8.5"/><circle cx="1216.6" cy="197.1" r="6.5"/><circle cx="1205.9" cy="192.2" r="7.4"/><circle cx="1213.1" cy="194.8" r="6.4"/></g><g fill="#c5cdc9" fill-opacity=".9"><rect x="6.0" y="161.0" width="3.2" height="6" rx=".8"/><rect x="6.0" y="174.0" width="3.2" height="6" rx=".8"/><rect x="6.0" y="187.0" width="3.2" height="6" rx=".8"/><rect x="6.0" y="200.0" width="3.2" height="6" rx=".8"/><rect x="6.0" y="213.0" width="3.2" height="6" rx=".8"/><rect x="22.0" y="198.0" width="3.2" height="6" rx=".8"/><rect x="29.5" y="198.0" width="3.2" height="6" rx=".8"/><rect x="22.0" y="211.0" width="3.2" height="6" rx=".8"/><rect x="29.5" y="211.0" width="3.2" height="6" rx=".8"/><rect x="47.0" y="163.0" width="3.2" height="6" rx=".8"/><rect x="54.0" y="163.0" width="3.2" height="6" rx=".8"/><rect x="47.0" y="176.0" width="3.2" height="6" rx=".8"/><rect x="54.0" y="176.0" width="3.2" height="6" rx=".8"/><rect x="47.0" y="189.0" width="3.2" height="6" rx=".8"/><rect x="54.0" y="189.0" width="3.2" height="6" rx=".8"/><rect x="47.0" y="202.0" width="3.2" height="6" rx=".8"/><rect x="54.0" y="202.0" width="3.2" height="6" rx=".8"/><rect x="47.0" y="215.0" width="3.2" height="6" rx=".8"/><rect x="54.0" y="215.0" width="3.2" height="6" rx=".8"/><path d="M50.0 155.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="69.0" y="165.0" width="3.2" height="6" rx=".8"/><rect x="78.5" y="165.0" width="3.2" height="6" rx=".8"/><rect x="69.0" y="178.0" width="3.2" height="6" rx=".8"/><rect x="78.5" y="178.0" width="3.2" height="6" rx=".8"/><rect x="69.0" y="191.0" width="3.2" height="6" rx=".8"/><rect x="78.5" y="191.0" width="3.2" height="6" rx=".8"/><rect x="69.0" y="204.0" width="3.2" height="6" rx=".8"/><rect x="78.5" y="204.0" width="3.2" height="6" rx=".8"/><rect x="95.0" y="161.0" width="3.2" height="6" rx=".8"/><rect x="95.0" y="174.0" width="3.2" height="6" rx=".8"/><rect x="95.0" y="187.0" width="3.2" height="6" rx=".8"/><rect x="95.0" y="200.0" width="3.2" height="6" rx=".8"/><rect x="95.0" y="213.0" width="3.2" height="6" rx=".8"/><rect x="113.0" y="174.0" width="3.2" height="6" rx=".8"/><rect x="120.5" y="174.0" width="3.2" height="6" rx=".8"/><rect x="113.0" y="187.0" width="3.2" height="6" rx=".8"/><rect x="120.5" y="187.0" width="3.2" height="6" rx=".8"/><rect x="113.0" y="200.0" width="3.2" height="6" rx=".8"/><rect x="120.5" y="200.0" width="3.2" height="6" rx=".8"/><rect x="113.0" y="213.0" width="3.2" height="6" rx=".8"/><rect x="120.5" y="213.0" width="3.2" height="6" rx=".8"/><path d="M116.5 166.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="136.0" y="175.0" width="3.2" height="6" rx=".8"/><rect x="146.0" y="175.0" width="3.2" height="6" rx=".8"/><rect x="136.0" y="188.0" width="3.2" height="6" rx=".8"/><rect x="146.0" y="188.0" width="3.2" height="6" rx=".8"/><rect x="136.0" y="201.0" width="3.2" height="6" rx=".8"/><rect x="146.0" y="201.0" width="3.2" height="6" rx=".8"/><rect x="136.0" y="214.0" width="3.2" height="6" rx=".8"/><rect x="146.0" y="214.0" width="3.2" height="6" rx=".8"/><path d="M142.0 167.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="168.0" y="179.0" width="3.2" height="6" rx=".8"/><rect x="168.0" y="192.0" width="3.2" height="6" rx=".8"/><rect x="168.0" y="205.0" width="3.2" height="6" rx=".8"/><path d="M170.0 171.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="191.0" y="161.0" width="3.2" height="6" rx=".8"/><rect x="191.0" y="174.0" width="3.2" height="6" rx=".8"/><rect x="191.0" y="187.0" width="3.2" height="6" rx=".8"/><rect x="191.0" y="200.0" width="3.2" height="6" rx=".8"/><rect x="191.0" y="213.0" width="3.2" height="6" rx=".8"/><rect x="210.0" y="181.0" width="3.2" height="6" rx=".8"/><rect x="219.5" y="181.0" width="3.2" height="6" rx=".8"/><rect x="210.0" y="194.0" width="3.2" height="6" rx=".8"/><rect x="219.5" y="194.0" width="3.2" height="6" rx=".8"/><rect x="210.0" y="207.0" width="3.2" height="6" rx=".8"/><rect x="219.5" y="207.0" width="3.2" height="6" rx=".8"/><path d="M215.5 173.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="240.0" y="192.0" width="3.2" height="6" rx=".8"/><rect x="247.5" y="192.0" width="3.2" height="6" rx=".8"/><rect x="240.0" y="205.0" width="3.2" height="6" rx=".8"/><rect x="247.5" y="205.0" width="3.2" height="6" rx=".8"/><path d="M243.5 184.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="262.0" y="168.0" width="3.2" height="6" rx=".8"/><rect x="262.0" y="181.0" width="3.2" height="6" rx=".8"/><rect x="262.0" y="194.0" width="3.2" height="6" rx=".8"/><rect x="262.0" y="207.0" width="3.2" height="6" rx=".8"/><path d="M261.5 160.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="277.0" y="180.0" width="3.2" height="6" rx=".8"/><rect x="277.0" y="193.0" width="3.2" height="6" rx=".8"/><rect x="277.0" y="206.0" width="3.2" height="6" rx=".8"/><rect x="290.0" y="196.0" width="3.2" height="6" rx=".8"/><rect x="297.5" y="196.0" width="3.2" height="6" rx=".8"/><rect x="290.0" y="209.0" width="3.2" height="6" rx=".8"/><rect x="297.5" y="209.0" width="3.2" height="6" rx=".8"/><path d="M293.5 188.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="314.0" y="183.0" width="3.2" height="6" rx=".8"/><rect x="321.0" y="183.0" width="3.2" height="6" rx=".8"/><rect x="314.0" y="196.0" width="3.2" height="6" rx=".8"/><rect x="321.0" y="196.0" width="3.2" height="6" rx=".8"/><rect x="314.0" y="209.0" width="3.2" height="6" rx=".8"/><rect x="321.0" y="209.0" width="3.2" height="6" rx=".8"/><path d="M317.0 175.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="335.0" y="172.0" width="3.2" height="6" rx=".8"/><rect x="335.0" y="185.0" width="3.2" height="6" rx=".8"/><rect x="335.0" y="198.0" width="3.2" height="6" rx=".8"/><rect x="335.0" y="211.0" width="3.2" height="6" rx=".8"/><path d="M335.5 164.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="353.0" y="175.0" width="3.2" height="6" rx=".8"/><rect x="353.0" y="188.0" width="3.2" height="6" rx=".8"/><rect x="353.0" y="201.0" width="3.2" height="6" rx=".8"/><rect x="353.0" y="214.0" width="3.2" height="6" rx=".8"/><path d="M354.5 167.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="374.0" y="165.0" width="3.2" height="6" rx=".8"/><rect x="383.5" y="165.0" width="3.2" height="6" rx=".8"/><rect x="374.0" y="178.0" width="3.2" height="6" rx=".8"/><rect x="383.5" y="178.0" width="3.2" height="6" rx=".8"/><rect x="374.0" y="191.0" width="3.2" height="6" rx=".8"/><rect x="383.5" y="191.0" width="3.2" height="6" rx=".8"/><rect x="374.0" y="204.0" width="3.2" height="6" rx=".8"/><rect x="383.5" y="204.0" width="3.2" height="6" rx=".8"/><path d="M379.5 157.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="404.0" y="166.0" width="3.2" height="6" rx=".8"/><rect x="413.0" y="166.0" width="3.2" height="6" rx=".8"/><rect x="404.0" y="179.0" width="3.2" height="6" rx=".8"/><rect x="413.0" y="179.0" width="3.2" height="6" rx=".8"/><rect x="404.0" y="192.0" width="3.2" height="6" rx=".8"/><rect x="413.0" y="192.0" width="3.2" height="6" rx=".8"/><rect x="404.0" y="205.0" width="3.2" height="6" rx=".8"/><rect x="413.0" y="205.0" width="3.2" height="6" rx=".8"/><path d="M409.0 158.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="431.0" y="182.0" width="3.2" height="6" rx=".8"/><rect x="431.0" y="195.0" width="3.2" height="6" rx=".8"/><rect x="431.0" y="208.0" width="3.2" height="6" rx=".8"/><path d="M433.0 174.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="454.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="454.0" y="210.0" width="3.2" height="6" rx=".8"/><path d="M455.5 189.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="477.0" y="169.0" width="3.2" height="6" rx=".8"/><rect x="477.0" y="182.0" width="3.2" height="6" rx=".8"/><rect x="477.0" y="195.0" width="3.2" height="6" rx=".8"/><rect x="477.0" y="208.0" width="3.2" height="6" rx=".8"/><rect x="500.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="500.0" y="210.0" width="3.2" height="6" rx=".8"/><path d="M502.5 189.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="522.0" y="169.0" width="3.2" height="6" rx=".8"/><rect x="522.0" y="182.0" width="3.2" height="6" rx=".8"/><rect x="522.0" y="195.0" width="3.2" height="6" rx=".8"/><rect x="522.0" y="208.0" width="3.2" height="6" rx=".8"/><path d="M523.0 161.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="541.0" y="175.0" width="3.2" height="6" rx=".8"/><rect x="550.0" y="175.0" width="3.2" height="6" rx=".8"/><rect x="541.0" y="188.0" width="3.2" height="6" rx=".8"/><rect x="550.0" y="188.0" width="3.2" height="6" rx=".8"/><rect x="541.0" y="201.0" width="3.2" height="6" rx=".8"/><rect x="550.0" y="201.0" width="3.2" height="6" rx=".8"/><rect x="541.0" y="214.0" width="3.2" height="6" rx=".8"/><rect x="550.0" y="214.0" width="3.2" height="6" rx=".8"/><rect x="566.0" y="190.0" width="3.2" height="6" rx=".8"/><rect x="573.5" y="190.0" width="3.2" height="6" rx=".8"/><rect x="566.0" y="203.0" width="3.2" height="6" rx=".8"/><rect x="573.5" y="203.0" width="3.2" height="6" rx=".8"/><path d="M569.5 182.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="590.0" y="171.0" width="3.2" height="6" rx=".8"/><rect x="590.0" y="184.0" width="3.2" height="6" rx=".8"/><rect x="590.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="590.0" y="210.0" width="3.2" height="6" rx=".8"/><path d="M590.0 163.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="606.0" y="188.0" width="3.2" height="6" rx=".8"/><rect x="606.0" y="201.0" width="3.2" height="6" rx=".8"/><rect x="606.0" y="214.0" width="3.2" height="6" rx=".8"/><rect x="629.0" y="184.0" width="3.2" height="6" rx=".8"/><rect x="629.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="629.0" y="210.0" width="3.2" height="6" rx=".8"/><path d="M630.0 176.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="650.0" y="181.0" width="3.2" height="6" rx=".8"/><rect x="650.0" y="194.0" width="3.2" height="6" rx=".8"/><rect x="650.0" y="207.0" width="3.2" height="6" rx=".8"/><rect x="669.0" y="161.0" width="3.2" height="6" rx=".8"/><rect x="669.0" y="174.0" width="3.2" height="6" rx=".8"/><rect x="669.0" y="187.0" width="3.2" height="6" rx=".8"/><rect x="669.0" y="200.0" width="3.2" height="6" rx=".8"/><rect x="669.0" y="213.0" width="3.2" height="6" rx=".8"/><rect x="690.0" y="172.0" width="3.2" height="6" rx=".8"/><rect x="690.0" y="185.0" width="3.2" height="6" rx=".8"/><rect x="690.0" y="198.0" width="3.2" height="6" rx=".8"/><rect x="690.0" y="211.0" width="3.2" height="6" rx=".8"/><rect x="709.0" y="198.0" width="3.2" height="6" rx=".8"/><rect x="709.0" y="211.0" width="3.2" height="6" rx=".8"/><rect x="729.0" y="163.0" width="3.2" height="6" rx=".8"/><rect x="729.0" y="176.0" width="3.2" height="6" rx=".8"/><rect x="729.0" y="189.0" width="3.2" height="6" rx=".8"/><rect x="729.0" y="202.0" width="3.2" height="6" rx=".8"/><rect x="729.0" y="215.0" width="3.2" height="6" rx=".8"/><rect x="753.0" y="180.0" width="3.2" height="6" rx=".8"/><rect x="760.0" y="180.0" width="3.2" height="6" rx=".8"/><rect x="753.0" y="193.0" width="3.2" height="6" rx=".8"/><rect x="760.0" y="193.0" width="3.2" height="6" rx=".8"/><rect x="753.0" y="206.0" width="3.2" height="6" rx=".8"/><rect x="760.0" y="206.0" width="3.2" height="6" rx=".8"/><rect x="778.0" y="191.0" width="3.2" height="6" rx=".8"/><rect x="778.0" y="204.0" width="3.2" height="6" rx=".8"/><rect x="796.0" y="171.0" width="3.2" height="6" rx=".8"/><rect x="806.0" y="171.0" width="3.2" height="6" rx=".8"/><rect x="796.0" y="184.0" width="3.2" height="6" rx=".8"/><rect x="806.0" y="184.0" width="3.2" height="6" rx=".8"/><rect x="796.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="806.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="796.0" y="210.0" width="3.2" height="6" rx=".8"/><rect x="806.0" y="210.0" width="3.2" height="6" rx=".8"/><path d="M802.0 163.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="825.0" y="197.0" width="3.2" height="6" rx=".8"/><rect x="825.0" y="210.0" width="3.2" height="6" rx=".8"/><path d="M825.5 189.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="842.0" y="164.0" width="3.2" height="6" rx=".8"/><rect x="842.0" y="177.0" width="3.2" height="6" rx=".8"/><rect x="842.0" y="190.0" width="3.2" height="6" rx=".8"/><rect x="842.0" y="203.0" width="3.2" height="6" rx=".8"/><path d="M843.0 156.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="860.0" y="191.0" width="3.2" height="6" rx=".8"/><rect x="860.0" y="204.0" width="3.2" height="6" rx=".8"/><rect x="877.0" y="198.0" width="3.2" height="6" rx=".8"/><rect x="886.5" y="198.0" width="3.2" height="6" rx=".8"/><rect x="877.0" y="211.0" width="3.2" height="6" rx=".8"/><rect x="886.5" y="211.0" width="3.2" height="6" rx=".8"/><path d="M882.5 190.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="1039" y="70" width="16" height="2"/><rect x="1039" y="77" width="16" height="2"/><rect x="1039" y="84" width="16" height="2"/><rect x="1039" y="91" width="16" height="2"/><rect x="1039" y="98" width="16" height="2"/><rect x="1039" y="105" width="16" height="2"/><rect x="1039" y="112" width="16" height="2"/><rect x="1039" y="119" width="16" height="2"/><rect x="1039" y="126" width="16" height="2"/><rect x="1039" y="133" width="16" height="2"/><rect x="1039" y="140" width="16" height="2"/><rect x="1039" y="147" width="16" height="2"/><rect x="1039" y="154" width="16" height="2"/><rect x="1039" y="161" width="16" height="2"/><rect x="1039" y="168" width="16" height="2"/><rect x="1039" y="175" width="16" height="2"/><rect x="1039" y="182" width="16" height="2"/><rect x="1039" y="189" width="16" height="2"/><rect x="1039" y="196" width="16" height="2"/><rect x="1039" y="203" width="16" height="2"/><rect x="1039" y="210" width="16" height="2"/><rect x="1039" y="217" width="16" height="2"/><rect x="1039" y="224" width="16" height="2"/><rect x="1067" y="70" width="16" height="2"/><rect x="1067" y="77" width="16" height="2"/><rect x="1067" y="84" width="16" height="2"/><rect x="1067" y="91" width="16" height="2"/><rect x="1067" y="98" width="16" height="2"/><rect x="1067" y="105" width="16" height="2"/><rect x="1067" y="112" width="16" height="2"/><rect x="1067" y="119" width="16" height="2"/><rect x="1067" y="126" width="16" height="2"/><rect x="1067" y="133" width="16" height="2"/><rect x="1067" y="140" width="16" height="2"/><rect x="1067" y="147" width="16" height="2"/><rect x="1067" y="154" width="16" height="2"/><rect x="1067" y="161" width="16" height="2"/><rect x="1067" y="168" width="16" height="2"/><rect x="1067" y="175" width="16" height="2"/><rect x="1067" y="182" width="16" height="2"/><rect x="1067" y="189" width="16" height="2"/><rect x="1067" y="196" width="16" height="2"/><rect x="1067" y="203" width="16" height="2"/><rect x="1067" y="210" width="16" height="2"/><rect x="1067" y="217" width="16" height="2"/><rect x="1067" y="224" width="16" height="2"/><rect x="1103" y="106" width="24" height="2"/><rect x="1103" y="113" width="24" height="2"/><rect x="1103" y="120" width="24" height="2"/><rect x="1103" y="127" width="24" height="2"/><rect x="1103" y="134" width="24" height="2"/><rect x="1103" y="141" width="24" height="2"/><rect x="1103" y="148" width="24" height="2"/><rect x="1103" y="155" width="24" height="2"/><rect x="1103" y="162" width="24" height="2"/><rect x="1103" y="169" width="24" height="2"/><rect x="1103" y="176" width="24" height="2"/><rect x="1103" y="183" width="24" height="2"/><rect x="1103" y="190" width="24" height="2"/><rect x="1103" y="197" width="24" height="2"/><rect x="1103" y="204" width="24" height="2"/><rect x="1103" y="211" width="24" height="2"/><rect x="1103" y="218" width="24" height="2"/><rect x="1103" y="225" width="24" height="2"/><rect x="997" y="122" width="20" height="2"/><rect x="997" y="129" width="20" height="2"/><rect x="997" y="136" width="20" height="2"/><rect x="997" y="143" width="20" height="2"/><rect x="997" y="150" width="20" height="2"/><rect x="997" y="157" width="20" height="2"/><rect x="997" y="164" width="20" height="2"/><rect x="997" y="171" width="20" height="2"/><rect x="997" y="178" width="20" height="2"/><rect x="997" y="185" width="20" height="2"/><rect x="997" y="192" width="20" height="2"/><rect x="997" y="199" width="20" height="2"/><rect x="997" y="206" width="20" height="2"/><rect x="997" y="213" width="20" height="2"/><rect x="997" y="220" width="20" height="2"/><rect x="997" y="227" width="20" height="2"/></g></g></svg></div>
  <div class="plx-l" data-vitesse="0.16"><svg viewBox="0 0 1200 260" preserveAspectRatio="xMidYMax slice" style="color:#2b3a33"><g transform="translate(0 12)"><g fill="#2b3a33"><path d="M0 262 V196 C14 192 20 180 34 178 C46 176 50 168 62 166 C76 164 80 172 94 170 C108 168 112 158 126 160 C140 162 146 174 158 180 L164 262 Z"/><path d="M40 178 V158 H44 V154 H48 V158 H54 V152 H58 V158 H64 V156 H68 V166 Z"/><path d="M96 170 V138 H110 V170 Z"/><path d="M94 138 L103 120 L112 138 Z"/><path d="M122 162 V146 H126 V142 H130 V146 H134 V142 H138 V162 Z"/><rect x="8.5" y="196.0" width="3" height="40.0"/><circle cx="9.6" cy="189.5" r="7.4"/><circle cx="13.2" cy="190.0" r="6.5"/><circle cx="13.1" cy="189.8" r="5.5"/><circle cx="9.6" cy="188.9" r="5.7"/><circle cx="5.1" cy="190.8" r="5.8"/><circle cx="10.7" cy="192.1" r="8.2"/><circle cx="7.7" cy="187.8" r="8.3"/><rect x="22.5" y="190.0" width="3" height="46.0"/><circle cx="28.5" cy="185.1" r="5.2"/><circle cx="24.4" cy="184.4" r="5.3"/><circle cx="24.4" cy="183.3" r="6.0"/><circle cx="22.7" cy="182.7" r="5.9"/><circle cx="24.3" cy="184.1" r="5.0"/><circle cx="23.0" cy="182.3" r="5.3"/><circle cx="21.9" cy="183.0" r="5.2"/><rect x="148.5" y="184.0" width="3" height="52.0"/><circle cx="151.2" cy="174.1" r="5.6"/><circle cx="147.2" cy="176.3" r="7.4"/><circle cx="149.8" cy="176.0" r="7.6"/><circle cx="151.9" cy="178.8" r="7.0"/><circle cx="151.7" cy="179.3" r="5.1"/><circle cx="147.7" cy="174.2" r="6.5"/><circle cx="151.3" cy="176.3" r="6.9"/><path d="M160 232 V192 L171.0 175.5 L182 192 V232 Z"/><rect x="170.8" y="172.8" width="4" height="14.2"/><path d="M182 232 V180 L184.16 173.925 Q184.88 171.9 187.4 171.9 H194.6 Q197.12 171.9 197.84 173.925 L200 180 V232 Z"/><path d="M200 232 V188 L206.0 176.0 H218.0 L224 188 V232 Z"/><rect x="212.8" y="172.4" width="4" height="12.0"/><path d="M224 232 V174 L234.0 159.0 L244 174 V232 Z"/><path d="M244 232 V184 L247.12 175.225 Q248.16 172.3 251.8 172.3 H262.2 Q265.84 172.3 266.88 175.225 L270 184 V232 Z"/><path d="M272 232 V170 L282 160 H376 L384 170 V232 Z"/><path d="M284 160 L330 140 L376 160 Z"/><path d="M277.0 172 V138.4 H291.0 V172 Z"/><path d="M276.0 138.4 H292.0 V135.4 H276.0 Z"/><path d="M278.68 135.4 L283.4 92 L284.6 92 L289.32 135.4 Z"/><path d="M275.5 135.4 L277.0 124.4 L278.5 135.4 Z"/><path d="M289.5 135.4 L291.0 124.4 L292.5 135.4 Z"/><rect x="283.4" y="84" width="1.2" height="8"/><rect x="281" y="86" width="6" height="1.2"/><path d="M321.0 160 V114.64 H339.0 V160 Z"/><path d="M320.0 114.64 H340.0 V111.64 H320.0 Z"/><path d="M323.16 111.64 L329.4 52 L330.6 52 L336.84 111.64 Z"/><path d="M319.5 111.64 L321.0 100.64 L322.5 111.64 Z"/><path d="M337.5 111.64 L339.0 100.64 L340.5 111.64 Z"/><rect x="329.4" y="44" width="1.2" height="8"/><rect x="327" y="46" width="6" height="1.2"/><path d="M365.5 172 V141.76 H378.5 V172 Z"/><path d="M364.5 141.76 H379.5 V138.76 H364.5 Z"/><path d="M367.06 138.76 L371.4 100 L372.6 100 L376.94 138.76 Z"/><path d="M364.0 138.76 L365.5 127.75999999999999 L367.0 138.76 Z"/><path d="M377.0 138.76 L378.5 127.75999999999999 L380.0 138.76 Z"/><rect x="371.4" y="92" width="1.2" height="8"/><rect x="369" y="94" width="6" height="1.2"/><path d="M392 232 V176 L402 156 H462 L472 176 V232 Z"/><path d="M408 166 v-8 l4 -5 l4 5 v8 Z"/><path d="M428 166 v-8 l4 -5 l4 5 v8 Z"/><path d="M448 166 v-8 l4 -5 l4 5 v8 Z"/><path d="M390 204 V160 H402 V204 Q396 210 390 204 Z"/><path d="M389 160 C389 150 394 146 396 132 C398 146 403 150 403 160 Z"/><rect x="395.5" y="126" width="1" height="7"/><path d="M460 204 V160 H472 V204 Q466 210 460 204 Z"/><path d="M459 160 C459 150 464 146 466 132 C468 146 473 150 473 160 Z"/><rect x="465.5" y="126" width="1" height="7"/><path d="M478 232 V222 H508 V232 Z"/><path d="M482 222 V214 H504 V222 Z"/><path d="M487 214 L489.5 110 H496.5 L499 214 Z"/><path d="M489 110 L493 102 L497 110 Z"/><path d="M490.5 102 C490 96 491 92 493 90 C495 92 496 96 495.5 102 Z"/><circle cx="493" cy="87" r="2.6"/><path d="M491.5 92 L487 78 L488.6 77.5 L493 90 Z"/><path d="M494.5 92 L497 79 L498.6 79.5 L495.5 92 Z"/><ellipse cx="492.5" cy="74" rx="6" ry="3.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M518 150 H802 V156 H518 Z"/><path d="M518 150 V147 H802 V150 Z"/><rect x="520" y="143" width="1.6" height="4"/><rect x="526" y="143" width="1.6" height="4"/><rect x="532" y="143" width="1.6" height="4"/><rect x="538" y="143" width="1.6" height="4"/><rect x="544" y="143" width="1.6" height="4"/><rect x="550" y="143" width="1.6" height="4"/><rect x="556" y="143" width="1.6" height="4"/><rect x="562" y="143" width="1.6" height="4"/><rect x="568" y="143" width="1.6" height="4"/><rect x="574" y="143" width="1.6" height="4"/><rect x="580" y="143" width="1.6" height="4"/><rect x="586" y="143" width="1.6" height="4"/><rect x="592" y="143" width="1.6" height="4"/><rect x="598" y="143" width="1.6" height="4"/><rect x="604" y="143" width="1.6" height="4"/><rect x="610" y="143" width="1.6" height="4"/><rect x="616" y="143" width="1.6" height="4"/><rect x="622" y="143" width="1.6" height="4"/><rect x="628" y="143" width="1.6" height="4"/><rect x="634" y="143" width="1.6" height="4"/><rect x="640" y="143" width="1.6" height="4"/><rect x="646" y="143" width="1.6" height="4"/><rect x="652" y="143" width="1.6" height="4"/><rect x="658" y="143" width="1.6" height="4"/><rect x="664" y="143" width="1.6" height="4"/><rect x="670" y="143" width="1.6" height="4"/><rect x="676" y="143" width="1.6" height="4"/><rect x="682" y="143" width="1.6" height="4"/><rect x="688" y="143" width="1.6" height="4"/><rect x="694" y="143" width="1.6" height="4"/><rect x="700" y="143" width="1.6" height="4"/><rect x="706" y="143" width="1.6" height="4"/><rect x="712" y="143" width="1.6" height="4"/><rect x="718" y="143" width="1.6" height="4"/><rect x="724" y="143" width="1.6" height="4"/><rect x="730" y="143" width="1.6" height="4"/><rect x="736" y="143" width="1.6" height="4"/><rect x="742" y="143" width="1.6" height="4"/><rect x="748" y="143" width="1.6" height="4"/><rect x="754" y="143" width="1.6" height="4"/><rect x="760" y="143" width="1.6" height="4"/><rect x="766" y="143" width="1.6" height="4"/><rect x="772" y="143" width="1.6" height="4"/><rect x="778" y="143" width="1.6" height="4"/><rect x="784" y="143" width="1.6" height="4"/><rect x="790" y="143" width="1.6" height="4"/><rect x="796" y="143" width="1.6" height="4"/><path d="M542 232 A118.0 74 0 0 1 778 232" fill="none" stroke="currentColor" stroke-width="11"/><rect x="550.4" y="157" width="3.2" height="47.2"/><path d="M545.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="563.4" y="157" width="3.2" height="33.1"/><path d="M558.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="576.4" y="157" width="3.2" height="23.8"/><path d="M571.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="589.4" y="157" width="3.2" height="17.0"/><path d="M584.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="602.4" y="157" width="3.2" height="11.9"/><path d="M597.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="615.4" y="157" width="3.2" height="8.1"/><path d="M610.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="693.4" y="157" width="3.2" height="6.3"/><path d="M688.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="706.4" y="157" width="3.2" height="9.4"/><path d="M701.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="719.4" y="157" width="3.2" height="13.7"/><path d="M714.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="732.4" y="157" width="3.2" height="19.4"/><path d="M727.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="745.4" y="157" width="3.2" height="27.0"/><path d="M740.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><rect x="758.4" y="157" width="3.2" height="37.7"/><path d="M753.5 163 a6.5 5 0 0 1 13 0 v-6 h-13 Z"/><path d="M519 157 H537 L540 232 H516 Z"/><path d="M783 157 H801 L804 232 H780 Z"/><rect x="558.5" y="214.0" width="3" height="22.0"/><circle cx="559.4" cy="208.4" r="8.0"/><circle cx="563.3" cy="206.6" r="6.4"/><circle cx="560.3" cy="206.4" r="8.3"/><circle cx="561.2" cy="207.2" r="7.1"/><circle cx="560.4" cy="205.9" r="7.3"/><circle cx="554.0" cy="204.7" r="8.5"/><circle cx="561.3" cy="205.0" r="7.2"/><rect x="580.5" y="210.0" width="3" height="26.0"/><circle cx="578.6" cy="206.7" r="7.6"/><circle cx="582.6" cy="204.1" r="5.6"/><circle cx="582.3" cy="205.7" r="6.6"/><circle cx="582.0" cy="203.4" r="6.1"/><circle cx="579.7" cy="205.4" r="7.6"/><circle cx="580.9" cy="201.1" r="6.6"/><circle cx="581.9" cy="203.2" r="7.4"/><rect x="604.5" y="216.0" width="3" height="20.0"/><circle cx="607.1" cy="204.3" r="7.8"/><circle cx="603.9" cy="210.1" r="5.7"/><circle cx="605.7" cy="208.6" r="5.6"/><circle cx="606.3" cy="209.6" r="6.4"/><circle cx="606.0" cy="208.8" r="5.9"/><circle cx="607.9" cy="209.9" r="5.5"/><circle cx="608.9" cy="206.5" r="5.8"/><rect x="638.5" y="212.0" width="3" height="24.0"/><circle cx="640.0" cy="205.7" r="7.6"/><circle cx="644.7" cy="207.2" r="9.8"/><circle cx="636.4" cy="204.2" r="6.6"/><circle cx="642.1" cy="204.9" r="7.2"/><circle cx="640.6" cy="202.7" r="6.4"/><circle cx="643.9" cy="202.6" r="6.8"/><circle cx="639.8" cy="203.6" r="8.1"/><rect x="674.5" y="214.0" width="3" height="22.0"/><circle cx="681.6" cy="206.2" r="7.5"/><circle cx="675.8" cy="208.7" r="5.9"/><circle cx="676.5" cy="204.0" r="7.7"/><circle cx="675.3" cy="207.8" r="7.8"/><circle cx="681.6" cy="206.4" r="7.8"/><circle cx="678.0" cy="203.2" r="6.1"/><circle cx="673.7" cy="206.6" r="5.5"/><rect x="704.5" y="210.0" width="3" height="26.0"/><circle cx="708.0" cy="202.5" r="6.7"/><circle cx="703.6" cy="197.1" r="7.3"/><circle cx="712.5" cy="200.0" r="9.0"/><circle cx="705.0" cy="203.1" r="6.6"/><circle cx="706.5" cy="203.3" r="7.9"/><circle cx="710.9" cy="199.4" r="7.4"/><circle cx="702.7" cy="198.4" r="6.1"/><rect x="732.5" y="215.0" width="3" height="21.0"/><circle cx="731.1" cy="204.7" r="7.1"/><circle cx="734.0" cy="206.1" r="5.4"/><circle cx="734.5" cy="206.8" r="7.2"/><circle cx="736.4" cy="208.1" r="6.1"/><circle cx="738.1" cy="207.2" r="5.4"/><circle cx="734.6" cy="208.9" r="7.4"/><circle cx="734.3" cy="207.7" r="7.2"/><rect x="754.5" y="212.0" width="3" height="24.0"/><circle cx="760.3" cy="204.4" r="6.5"/><circle cx="755.2" cy="204.6" r="5.4"/><circle cx="760.2" cy="204.2" r="7.0"/><circle cx="758.6" cy="203.9" r="8.0"/><circle cx="756.6" cy="203.8" r="6.2"/><circle cx="755.6" cy="206.0" r="7.2"/><circle cx="755.8" cy="207.0" r="5.8"/><path d="M620 232 V210 C613 208 615.8 190 620 184 C624.2 190 627 208 620 210 Z"/><path d="M700 232 V206 C693 204 695.8 186 700 180 C704.2 186 707 204 700 206 Z"/><path d="M822 232 V186 L830 176 H880 L888 186 V232 Z"/><path d="M842 186 V108 H860 V186 Z"/><path d="M840 108 H862 V102 H840 Z"/><path d="M844 102 C844 92 848 90 851 76 C854 90 858 92 858 102 Z"/><path d="M849 82 H853 V70 L851 56 L849 70 Z"/><path d="M900 232 L906 204 H1004 L1010 232 Z"/><path d="M909 204 V172 H931 V204 Z"/><path d="M908 172 C908 158 914 152 920 152 C926 152 932 158 932 172 Z"/><ellipse cx="920" cy="146" rx="4.5" ry="6.5"/><path d="M915 147 Q920 140 925 147 Z"/><path d="M944 204 V172 H966 V204 Z"/><path d="M943 172 C943 158 949 152 955 152 C961 152 967 158 967 172 Z"/><ellipse cx="955" cy="146" rx="4.5" ry="6.5"/><path d="M950 147 Q955 140 960 147 Z"/><path d="M979 204 V172 H1001 V204 Z"/><path d="M978 172 C978 158 984 152 990 152 C996 152 1002 158 1002 172 Z"/><ellipse cx="990" cy="146" rx="4.5" ry="6.5"/><path d="M985 147 Q990 140 995 147 Z"/><path d="M1024 232 V184 Q1088 176 1152 184 V232 Z"/><rect x="1010.5" y="206.0" width="3" height="30.0"/><circle cx="1014.0" cy="197.8" r="6.8"/><circle cx="1006.8" cy="196.4" r="6.7"/><circle cx="1014.9" cy="197.5" r="7.0"/><circle cx="1011.9" cy="198.8" r="6.7"/><circle cx="1012.0" cy="198.8" r="7.8"/><circle cx="1013.5" cy="201.0" r="7.6"/><circle cx="1010.0" cy="198.2" r="7.0"/><rect x="1164.5" y="202.0" width="3" height="34.0"/><circle cx="1160.3" cy="192.0" r="6.7"/><circle cx="1164.2" cy="193.0" r="7.3"/><circle cx="1166.5" cy="190.5" r="8.3"/><circle cx="1166.4" cy="188.0" r="7.9"/><circle cx="1163.0" cy="191.6" r="8.1"/><circle cx="1164.8" cy="191.0" r="8.2"/><circle cx="1158.8" cy="194.4" r="8.7"/><rect x="1186.5" y="208.0" width="3" height="28.0"/><circle cx="1192.1" cy="198.2" r="5.7"/><circle cx="1182.7" cy="199.7" r="7.3"/><circle cx="1188.5" cy="201.8" r="6.2"/><circle cx="1189.3" cy="201.9" r="5.2"/><circle cx="1185.7" cy="198.1" r="7.4"/><circle cx="1190.4" cy="204.3" r="6.8"/><circle cx="1191.3" cy="204.7" r="7.6"/><path d="M1016 232 V196 C1010 194 1012.4 176 1016 170 C1019.6 176 1022 194 1016 196 Z"/><path d="M0 232 H1200 V260 H0 Z"/></g><g fill="#dfe5e2"><rect x="166.0" y="198.0" width="3.2" height="6" rx=".8"/><rect x="166.0" y="211.0" width="3.2" height="6" rx=".8"/><path d="M168.0 190.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="188.0" y="186.0" width="3.2" height="6" rx=".8"/><rect x="188.0" y="199.0" width="3.2" height="6" rx=".8"/><rect x="188.0" y="212.0" width="3.2" height="6" rx=".8"/><rect x="206.0" y="194.0" width="3.2" height="6" rx=".8"/><rect x="213.0" y="194.0" width="3.2" height="6" rx=".8"/><rect x="206.0" y="207.0" width="3.2" height="6" rx=".8"/><rect x="213.0" y="207.0" width="3.2" height="6" rx=".8"/><path d="M209.0 186.0 v-5 l3 -4 l3 4 v5 Z"/><rect x="230.0" y="180.0" width="3.2" height="6" rx=".8"/><rect x="230.0" y="193.0" width="3.2" height="6" rx=".8"/><rect x="230.0" y="206.0" width="3.2" height="6" rx=".8"/><rect x="250.0" y="190.0" width="3.2" height="6" rx=".8"/><rect x="258.0" y="190.0" width="3.2" height="6" rx=".8"/><rect x="250.0" y="203.0" width="3.2" height="6" rx=".8"/><rect x="258.0" y="203.0" width="3.2" height="6" rx=".8"/><path d="M300 196 v-12 a3 3 0 0 1 6 0 v12 Z"/><path d="M312 196 v-12 a3 3 0 0 1 6 0 v12 Z"/><path d="M348 196 v-12 a3 3 0 0 1 6 0 v12 Z"/><path d="M360 196 v-12 a3 3 0 0 1 6 0 v12 Z"/><circle cx="330" cy="150" r="4.5"/><rect x="406" y="182" width="4" height="8" rx="1"/><rect x="416" y="182" width="4" height="8" rx="1"/><rect x="426" y="182" width="4" height="8" rx="1"/><rect x="436" y="182" width="4" height="8" rx="1"/><rect x="446" y="182" width="4" height="8" rx="1"/><rect x="456" y="182" width="4" height="8" rx="1"/><rect x="406" y="196" width="4" height="8" rx="1"/><rect x="416" y="196" width="4" height="8" rx="1"/><rect x="426" y="196" width="4" height="8" rx="1"/><rect x="436" y="196" width="4" height="8" rx="1"/><rect x="446" y="196" width="4" height="8" rx="1"/><rect x="456" y="196" width="4" height="8" rx="1"/><rect x="406" y="210" width="4" height="8" rx="1"/><rect x="416" y="210" width="4" height="8" rx="1"/><rect x="426" y="210" width="4" height="8" rx="1"/><rect x="436" y="210" width="4" height="8" rx="1"/><rect x="446" y="210" width="4" height="8" rx="1"/><rect x="456" y="210" width="4" height="8" rx="1"/><path d="M428 232 v-12 a4 4 0 0 1 8 0 v12 Z"/><circle cx="851" cy="124" r="5"/><rect x="828" y="194" width="4" height="8" rx="1"/><rect x="840" y="194" width="4" height="8" rx="1"/><rect x="852" y="194" width="4" height="8" rx="1"/><rect x="864" y="194" width="4" height="8" rx="1"/><rect x="876" y="194" width="4" height="8" rx="1"/><rect x="828" y="210" width="4" height="8" rx="1"/><rect x="840" y="210" width="4" height="8" rx="1"/><rect x="852" y="210" width="4" height="8" rx="1"/><rect x="864" y="210" width="4" height="8" rx="1"/><rect x="876" y="210" width="4" height="8" rx="1"/><rect x="916" y="182" width="8" height="3" rx="1.5"/><rect x="951" y="182" width="8" height="3" rx="1.5"/><rect x="986" y="182" width="8" height="3" rx="1.5"/><rect x="1030" y="190" width="2" height="42"/><rect x="1035" y="190" width="2" height="42"/><rect x="1040" y="190" width="2" height="42"/><rect x="1045" y="190" width="2" height="42"/><rect x="1050" y="190" width="2" height="42"/><rect x="1055" y="190" width="2" height="42"/><rect x="1060" y="190" width="2" height="42"/><rect x="1065" y="190" width="2" height="42"/><rect x="1070" y="190" width="2" height="42"/><rect x="1075" y="190" width="2" height="42"/><rect x="1080" y="190" width="2" height="42"/><rect x="1085" y="190" width="2" height="42"/><rect x="1090" y="190" width="2" height="42"/><rect x="1095" y="190" width="2" height="42"/><rect x="1100" y="190" width="2" height="42"/><rect x="1105" y="190" width="2" height="42"/><rect x="1110" y="190" width="2" height="42"/><rect x="1115" y="190" width="2" height="42"/><rect x="1120" y="190" width="2" height="42"/><rect x="1125" y="190" width="2" height="42"/><rect x="1130" y="190" width="2" height="42"/><rect x="1135" y="190" width="2" height="42"/><rect x="1140" y="190" width="2" height="42"/><rect x="1145" y="190" width="2" height="42"/></g></g></svg></div>
</div>
  <h1>Trouvez le <mark>bon pro</mark> au Luxembourg</h1>
  <p class="band"><span><strong>100 % gratuit</strong> pour inscrire votre entreprise</span><span>Audience : <strong>Luxembourg · France · Belgique</strong></span></p>
  <div class="searchbox">
    <span class="fleche" aria-hidden="true"><span class="fl-txt">Un métier,<br>une ville…</span><svg viewBox="0 0 150 110" width="150" height="110" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M92 6C128 18 144 48 124 76C108 98 68 100 22 88"/><path d="M44 72C36 78 28 84 20 88C30 92 38 98 44 106"/></svg></span>
    <svg class="loupe" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
    <input id="q" type="search" placeholder="Je cherche… un plombier, un restaurant, une ville" aria-label="Rechercher une entreprise, un métier ou une ville" autocomplete="off">
  </div>
  <div class="filters">
    <label><input id="f-web" type="checkbox"> Avec site web</label>
    <label><input id="f-mail" type="checkbox"> Avec e-mail</label>
    <label><input id="f-tel" type="checkbox"> Avec téléphone</label>
  </div>
  <ul id="results" class="list"></ul>
  <ul class="raccourcis" aria-label="Recherches fréquentes">{raccourcis}</ul>
</section>
<section class="categories-picto" aria-label="Catégories"><ul class="picto-grid">{pictos}</ul></section>
{banniere_accueil()}{bloc_nouveaux}{bloc_appel}<section class="parcourir">
  <h2>Parcourir par catégorie</h2><ul class="tiles">{tuiles}</ul>
  <h2>Parcourir par localité</h2><ul class="villes-ligne">{par_ville}<li class="toutes"><a href="{url('/communes/')}">Toutes les localités →</a></li></ul>
</section>
<section class="about">
  <h2>L'annuaire des entreprises et des professionnels au Luxembourg</h2>
  <p>{esc(SITE_NAME)} est un annuaire gratuit qui permet de trouver rapidement une entreprise, un artisan ou un prestataire de services au Luxembourg. Chaque fiche rassemble les informations utiles : adresse, numéro de téléphone, adresse e-mail et site web.</p>
  <p>Chaque fiche est relue et validée par un humain. Oui, oui, il en reste, derrière un écran.</p>
  <p>Utilisez la barre de recherche ou parcourez les catégories : <a href="{url('/categorie/sante/')}">santé et bien-être</a>, <a href="{url('/categorie/batiment/')}">bâtiment et artisans</a> (plombiers, électriciens, chauffagistes), <a href="{url('/categorie/restauration/')}">restauration et hôtellerie</a>, <a href="{url('/categorie/droit-finance/')}">droit, comptabilité et finance</a> (avocats, comptables, fiduciaires), <a href="{url('/categorie/immobilier/')}">immobilier</a>, <a href="{url('/categorie/informatique-web/')}">informatique et web</a>, <a href="{url('/categorie/auto-transport/')}">auto et transport</a> et bien d'autres. Vous pouvez aussi filtrer par localité, ou ne garder que les entreprises qui ont un site web, un e-mail ou un téléphone.</p>
  <p>Vous dirigez une entreprise au Luxembourg ? <a href="{url('/ajouter/')}">L'inscription est 100 % gratuite</a>. Pour gagner en visibilité auprès des clients du Luxembourg, de la France et de la Belgique, découvrez la <a href="{url('/visibilite/')}">fiche Premium et les articles sponsorisés</a>.</p>
</section>
<script>window.SITE_SEARCH = "{url('/search.json')}";</script>
<script src="{url('/search.js')}?v={ASSET_V}" defer></script>
{SCRIPT_PLX}
"""
    ecrire("/", page(f"{SITE_NAME} – L'annuaire des professionnels au Luxembourg",
                     "Trouvez une entreprise au Luxembourg par métier ou par localité : coordonnées, site web et e-mail.",
                     "/", corps))

    # Groupes (12 catégories principales)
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
            ecrire_liste(ch, items, f"{info['nom']} au Luxembourg", desc,
                         f'<a href="{url("/")}">Accueil</a> › {esc(info["nom"])}', f'{esc(info["nom"])} au Luxembourg',
                         f'<p class="chips">{chips}</p>' if chips else "")

    # Métiers (seulement à partir de SEUIL fiches)
    for (g, m) in PAGES_METIER:
        ch = f"/categorie/{g}/{m}/"
        urls.append(ch)
        lib = GROUPES[g]["metiers"][m]
        ecrire_liste(ch, PAR_METIER[(g, m)], f"{lib} au Luxembourg",
                     f"Annuaire : {lib.lower()} au Luxembourg. Coordonnées, téléphone et site web.",
                     f'<a href="{url("/")}">Accueil</a> › <a href="{url("/categorie/" + g + "/")}">{esc(GROUPES[g]["nom"])}</a> › {esc(lib)}',
                     f"{esc(lib)} au Luxembourg", intro_metier(g, m))

    # Localités (seulement à partir de SEUIL fiches)
    for v in PAGES_VILLE:
        ch = f"/ville/{v}/"
        urls.append(ch)
        ecrire_liste(ch, PAR_VILLE[v], f"Entreprises à {VILLES[v]}",
                     f"Annuaire des entreprises et professionnels à {VILLES[v]} (Luxembourg).",
                     f'<a href="{url("/")}">Accueil</a> › <a href="{url("/communes/")}">Localités</a> › {esc(VILLES[v])}',
                     f"Entreprises à {esc(VILLES[v])}", intro_ville(v))

    # Liste de toutes les localités
    toutes = "".join(lien_ville(v) for v in sorted(PAR_VILLE, key=lambda v: VILLES[v]))
    urls.append("/communes/")
    ecrire("/communes/", page(f"Toutes les localités – {SITE_NAME}",
                              "Liste des localités du Luxembourg ayant des entreprises référencées.",
                              "/communes/", f'<h1>Toutes les localités</h1><ul class="plain">{toutes}</ul>'))

    # Fiches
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
        chiffres = re.sub(r"\D", "", e.get("telephone") or "")
        if len(chiffres) >= 8 and chiffres in re.sub(r"\D", "", desc_brute):
            raise SystemExit(f"Téléphone recopié dans la description : {e['nom']} (il s'affiche déjà via « Voir le numéro »)")
        lignes = []
        adr = ", ".join(x for x in [e.get("adresse"), f"{e.get('code_postal', '')} {e['ville']}".strip()] if x)
        itin = ""
        if e.get("adresse"):
            q = urlquote(f"{adr}, Luxembourg")
            itin = f' · <a href="https://www.google.com/maps/search/?api=1&query={q}" rel="nofollow noopener" target="_blank">Itinéraire</a>'
        lignes.append(f"<dt>Adresse</dt><dd>{esc(adr)}{itin}</dd>")
        if e.get("horaires"):
            lignes.append(f"<dt>Horaires</dt><dd>{esc(e['horaires'])}</dd>")
        if e.get("telephone"):
            lignes.append(f'<dt>Téléphone</dt><dd>{bouton_contact("t", e["telephone"], e["nom"])}</dd>')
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
        extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
        if e.get("telephone") or e.get("email"):
            extra += f'\n<script src="{url("/contact.js")}?v={ASSET_V}" defer></script>'
        ville_crumb = (f'<a href="{url("/ville/" + e["ville_slug"] + "/")}">{esc(e["ville"])}</a>'
                       if e["ville_slug"] in PAGES_VILLE else esc(e["ville"]))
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
<p class="crumbs"><a href="{url('/')}">Accueil</a> › <a href="{url('/categorie/' + e['groupe'] + '/')}">{esc(e['groupe_nom'])}</a> › {ville_crumb}</p>
<div class="entete">{logo_html(e, "logo-box")}<div>
<h1>{esc(e['nom'])}{' <span class="badge">Premium</span>' if e['premium'] else ''}</h1>
<p class="meta">{esc(e['metier_nom'])} · {esc(e['ville'])}</p>
</div>{bouton_promo(e)}</div>
{banniere}
<p>{description_html(e, rel)}</p>
{galerie}
<dl class="infos">{''.join(lignes)}</dl>
<p class="small">Une information est incorrecte ? <a href="{url('/ajouter/')}">Écrivez-nous</a> pour la corriger ou la supprimer.</p>
"""
        ecrire(ch, page(f"{e['nom']} – {e['metier_nom']} à {e['ville']}",
                        f"{e['nom']} : {e['metier_nom'].lower()} à {e['ville']}. Adresse, téléphone et site web.",
                        ch, corps, extra_head=extra, noindex=not e["indexable"]))

    # Ajouter
    options_cat = '<option value="">Choisissez une catégorie…</option>' + "".join(
        f'<optgroup label="{esc(info["nom"])}">'
        + "".join(f'<option value="{esc(info["nom"])} – {esc(lib)}">{esc(lib)}</option>' for lib in info["metiers"].values())
        + "</optgroup>"
        for info in GROUPES.values()
    ) + '<optgroup label="Autre"><option value="Autre (précisé dans la description)">Autre (précisez dans la description)</option></optgroup>'
    corps = f"""
<h1>Référencer mon entreprise</h1>
<p>L'inscription est <strong>gratuite</strong>. Chaque fiche est vérifiée manuellement avant publication, pour garantir des informations fiables et un annuaire de qualité.</p>
<div class="aj-grid">
<div class="aj-form">
<form action="{esc(FORM_ACTION)}" method="POST" class="form">
  <fieldset class="formules">
    <legend>Choisissez votre fiche</legend>
    <label class="formule"><input type="radio" name="formule" value="Gratuite" checked>
      <strong>Gratuite</strong> <span class="prix">0 €</span>
      <span class="det">Fiche vérifiée à la main, classée par ordre alphabétique.</span></label>
    <label class="formule premium-choix"><input type="radio" name="formule" value="Premium">
      <strong>Premium</strong> <span class="prix">{esc(CFG["offres"][0]["prix"])}, une seule fois</span>
      <span class="det">Traitée en priorité, en tête des listes avec badge, logo, bannière, 4 images et description de 100 à 115 mots.</span></label>
  </fieldset>
  <label>Nom de l'entreprise <input name="nom" required></label>
  <label>Catégorie <select name="categorie" required>{options_cat}</select></label>
  <label>Adresse <input name="adresse" required></label>
  <label>Code postal et ville <input name="ville" required></label>
  <label>Téléphone <input name="telephone"></label>
  <label>E-mail <input name="email" type="email" required></label>
  <label>Site web <input name="site" type="url" placeholder="https://"></label>
  <label>Description <span class="aide">(2 phrases ; 100 à 115 mots en Premium)</span> <textarea name="description" rows="4"></textarea></label>
  <div class="champs-premium">
    <h2>Votre fiche Premium</h2>
    <label>Couleur de votre marque (facultatif) <input name="couleur" placeholder="Exemple : bleu foncé ou #1d3a8a"></label>
    <label>Phrase pour la bannière (facultatif) <input name="phrase_banniere" maxlength="60"></label>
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
  <div class="aj-svg"><svg viewBox="0 0 680 380" role="img" aria-labelledby="aj-t aj-d"><title id="aj-t">Deux boutiques côte à côte</title><desc id="aj-d">À gauche, une boutique grise au visage perplexe. À droite, une boutique verte présente dans l'annuaire, avec une épingle de localisation et un sourire discret.</desc>
<rect x="30" y="322" width="620" height="6" rx="3" fill="#cfd8d3"/>
<rect x="50" y="150" width="240" height="172" rx="6" fill="#f1f1ef" stroke="#8a8f8c" stroke-width="2"/>
<path d="M38 150 L56 100 L284 100 L302 150 Z" fill="#fff" stroke="#8a8f8c" stroke-width="2"/>
<path d="M56 100 L86 100 L78 150 L38 150 Z" fill="#c9ccca"/><path d="M126 100 L186 100 L182 150 L122 150 Z" fill="#c9ccca"/><path d="M226 100 L284 100 L302 150 L222 150 Z" fill="#c9ccca"/>
<rect x="85" y="62" width="170" height="30" rx="6" fill="#e3e4e2"/>
<text x="170" y="83" text-anchor="middle" font-size="20" font-weight="500" fill="#5b605d">Votre entreprise</text>
<rect x="80" y="178" width="100" height="90" rx="4" fill="#fff" stroke="#8a8f8c" stroke-width="2"/>
<circle cx="112" cy="215" r="6" fill="#5b605d"/><circle cx="148" cy="215" r="6" fill="#5b605d"/>
<line x1="102" y1="200" x2="120" y2="204" stroke="#5b605d" stroke-width="3" stroke-linecap="round"/><line x1="158" y1="204" x2="140" y2="200" stroke="#5b605d" stroke-width="3" stroke-linecap="round"/>
<path d="M114 244 Q130 238 146 244" fill="none" stroke="#5b605d" stroke-width="3" stroke-linecap="round"/>
<text x="205" y="222" font-size="36" font-weight="500" fill="#8a8f8c">?</text>
<rect x="210" y="200" width="55" height="122" rx="4" fill="#c9ccca"/>
<rect x="390" y="150" width="240" height="172" rx="6" fill="#eef6f1" stroke="#21724e" stroke-width="2"/>
<path d="M378 150 L396 100 L624 100 L642 150 Z" fill="#fff" stroke="#21724e" stroke-width="2"/>
<path d="M396 100 L426 100 L418 150 L378 150 Z" fill="#21724e"/><path d="M466 100 L526 100 L522 150 L462 150 Z" fill="#21724e"/><path d="M566 100 L624 100 L642 150 L562 150 Z" fill="#21724e"/>
<rect x="425" y="62" width="170" height="30" rx="6" fill="#f2a65a"/>
<text x="510" y="83" text-anchor="middle" font-size="20" font-weight="500" fill="#12372a">Le concurrent</text>
<rect x="420" y="178" width="100" height="90" rx="4" fill="#fff" stroke="#21724e" stroke-width="2"/>
<circle cx="452" cy="215" r="6" fill="#12372a"/><circle cx="488" cy="215" r="6" fill="#12372a"/>
<path d="M444 240 Q470 258 496 240" fill="none" stroke="#12372a" stroke-width="3" stroke-linecap="round"/>
<rect x="550" y="200" width="55" height="122" rx="4" fill="#21724e"/>
<g transform="translate(58,0)"><path d="M580 20 C560 20 548 34 548 50 C548 70 580 96 580 96 C580 96 612 70 612 50 C612 34 600 20 580 20 Z" fill="#21724e"/><circle cx="580" cy="48" r="10" fill="#fff"/></g>
<rect x="300" y="248" width="80" height="24" rx="12" fill="#fff" stroke="#21724e" stroke-width="1.5"/>
<text x="340" y="265" text-anchor="middle" font-size="18" fill="#12372a">chut…</text>
<text x="510" y="350" text-anchor="middle" font-size="18" fill="#5b605d">Dans l'annuaire</text>
<text x="170" y="350" text-anchor="middle" font-size="18" fill="#5b605d">Pas encore</text>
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
    urls.append("/ajouter/")
    ecrire("/ajouter/", page(f"Référencer mon entreprise – {SITE_NAME}",
                             "Inscrivez gratuitement votre entreprise dans l'annuaire des professionnels au Luxembourg.",
                             "/ajouter/", corps))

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
    <option value="Autre">Autre chose</option>
  </select></label>
  <label>Votre message <textarea name="message" rows="6" required></textarea></label>
  <button type="submit">Envoyer</button>
</form>
<script>(function(){{try{{var q=new URLSearchParams(location.search).get("sujet");if(q==="article"){{document.getElementById("sujet-contact").value="Proposition d'article invité";}}}}catch(e){{}}}})();</script>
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
    <li><strong>Articles invités :</strong> texte original, 600 mots minimum. Lien d'annonceur signalé comme sponsorisé.</li>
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
        sujet = quote(f"Commande - {nom}")
        return f'<a class="btn" href="mailto:{esc(contact)}?subject={sujet}">Commander</a>'

    durees = CFG["annonce"]["durees"]
    def _lib(m):
        return "1 mois" if m == 1 else f"{m} mois" + (" (2 mois offerts)" if m == 12 else "")
    lignes_prix = "\n".join(
        f'<li><strong>{_lib(d["mois"])} :</strong> {d["prix"]} € <span class="meta">({d["crypto"]} € en BTC ou USDC)</span></li>' for d in durees)
    options_duree = "".join(
        f'<option value="{_lib(d["mois"])}" data-prix="{d["prix"]}" data-crypto="{d["crypto"]}">{_lib(d["mois"])} : {d["prix"]} € ({d["crypto"]} € en BTC ou USDC)</option>'
        for d in durees)

    offres = "".join(
        f'<li class="card"><h3>{esc(o["nom"])}</h3>'
        f'<p class="meta">{esc(o["public"])} · {esc(o["prix"])}</p>'
        f'<p>{esc(o["detail"])}</p>'
        '<ul class="check">' + "".join(f"<li>{esc(x)}</li>" for x in o["inclus"]) + "</ul>"
        f"<p>{cta(o['nom'])}</p></li>"
        for o in CFG["offres"]
    )
    corps = f"""
<h1>Gagner en visibilité au Luxembourg : fiche Premium, article sponsorisé et annonce</h1>
<p class="lead">Pour être plus visible auprès des clients qui cherchent un professionnel au Luxembourg, l'annuaire propose trois offres payantes : une <strong>fiche Premium</strong> (paiement unique), un <strong>article sponsorisé</strong> sur le blog et une <strong>annonce</strong> affichée sur les pages du site. Elles s'adressent aux entreprises, aux agences SEO, aux freelances et aux solopreneurs, et complètent l'inscription gratuite.</p>
<p>Chaque offre répond à un besoin différent : être présent en tête de sa catégorie et de sa localité (fiche Premium), être présenté dans un contenu rédigé (article sponsorisé), ou apparaître sur plusieurs pages pendant une durée choisie (annonce). Vous n'êtes pas encore dans l'annuaire ? <a href="{url('/ajouter/')}">Ajoutez gratuitement votre entreprise</a>. Pour comprendre l'intérêt d'une présence en ligne, lisez notre article <a href="{url('/blog/faut-il-inscrire-son-entreprise-sur-un-annuaire-en-ligne/')}">Faut-il inscrire son entreprise sur un annuaire en ligne ?</a>.</p>

<h2>Ce que vous obtenez</h2>
<ul class="check">
  <li><strong>De la visibilité locale :</strong> votre entreprise apparaît en tête de sa catégorie et de sa localité.</li>
  <li><strong>Des visiteurs qualifiés :</strong> des internautes qui cherchent justement votre métier et peuvent cliquer vers votre site.</li>
  <li><strong>Une citation d'entreprise :</strong> vos coordonnées (nom, adresse, téléphone) publiées de façon cohérente sur un annuaire luxembourgeois.</li>
  <li><strong>Votre logo :</strong> avec la fiche Premium, votre logo s'affiche en tête de votre fiche et dans les listes, quelle que soit sa taille ou sa forme.</li>
  <li><strong>Un lien dans le texte de votre fiche :</strong> la description Premium (100 à 115 mots) contient un lien vers votre site avec l'intitulé que vous choisissez, en plus de l'adresse complète de votre site. Les deux liens sont balisés <code>rel="sponsored"</code>.</li>
  <li><strong>Une mention de marque :</strong> votre nom associé à un site spécialisé sur les professionnels du Luxembourg.</li>
</ul>

<h2>Nos offres</h2>
<ul class="list">{offres}</ul>

<h2>Annonce sur les listes, le blog et l'accueil</h2>
<p>L'annonce s'affiche dans l'encart « Annonces » des pages de listes, du blog et des articles non sponsorisés, et sur la page d'accueil. Elle coûte à partir de {durees[0]["prix"]} € pour {_lib(durees[0]["mois"])}. Les emplacements, les tarifs et le formulaire de réservation sont sur la page <a href="{url('/annonce/')}">Ajouter mon annonce</a>.</p>
<p>Pour comprendre comment ces offres s'inscrivent dans une démarche de visibilité en ligne, lisez notre article <a href="{url('/blog/agence-referencement-luxembourg-a-quoi-ca-sert/')}">Agence de référencement au Luxembourg : à quoi ça sert ?</a>.</p>

<h2>Transparence sur les liens</h2>
<p>Les liens des fiches Premium et des articles sponsorisés sont balisés <code>rel="sponsored"</code>, conformément aux consignes de Google, et les contenus concernés sont signalés comme tels. Nous ne vendons pas de liens cachés et nous ne garantissons aucun classement dans les moteurs de recherche : ce que vous achetez, c'est de la visibilité et de l'audience.</p>

<h2>Comment ça marche</h2>
<ol>
  <li>Vous nous écrivez en indiquant l'offre qui vous intéresse.</li>
  <li>Nous confirmons le contenu et le prix, puis nous vous envoyons les coordonnées de paiement.</li>
  <li>Après réception du paiement, nous publions la fiche ou l'article et nous vous envoyons le lien de la page en ligne.</li>
</ol>

<h2>Moyens de paiement</h2>
<p>Les prix sont en euros, nets : TVA non applicable. Vous pouvez payer par <strong>Wero</strong>, par <strong>virement bancaire</strong> (l'IBAN est fourni sur demande), ou en cryptomonnaie, <strong>Bitcoin (BTC)</strong> ou <strong>USDC</strong>, avec <strong>20 % de remise</strong>.</p>
<p>Pour une cryptomonnaie, le montant est calculé à l'équivalent en euros le jour où nous confirmons votre commande, et nous vous l'indiquons avant le paiement. Respectez le réseau indiqué dans notre message : un envoi sur un mauvais réseau est perdu. Pour Wero, écrivez-nous : nous vous envoyons la demande de paiement.</p>
<p>Le paiement d'une fiche Premium est unique et vaut pour toute la durée de vie de l'annuaire.</p>

<h2>Questions fréquentes</h2>
<details><summary>Les liens sont-ils « dofollow » ?</summary><p>Non. Les liens payants portent l'attribut <code>rel="sponsored"</code>. C'est ce que demande Google pour les liens sponsorisés.</p></details>
<details><summary>Cela améliore-t-il mon classement sur Google ?</summary><p>Nous ne promettons aucun classement. Une fiche ou un article sponsorisé apporte de la visibilité, des visiteurs et une citation locale, qui complètent un travail de référencement.</p></details>
<details><summary>Quelles entreprises acceptez-vous ?</summary><p>Des entreprises et des professionnels réels, avec un contenu légal et pertinent pour l'annuaire. Nous refusons les contenus trompeurs, illégaux ou sans rapport avec l'activité de l'entreprise.</p></details>
<details><summary>Je suis une agence ou un indépendant, puis-je commander pour mes clients ?</summary><p>Oui, le pack agences et indépendants est prévu pour cela. Écrivez-nous avec le nombre de clients ou de projets concernés.</p></details>
<details><summary>Quel logo dois-je envoyer ?</summary><p>Le logo que vous avez, en PNG, SVG, WebP ou JPG, de préférence avec un fond transparent et d'au moins 300 pixels de large. Nous l'adaptons à la fiche, quelles que soient ses proportions. Il est affiché sans déformation.</p></details>
<details><summary>Puis-je choisir le texte du lien vers mon site ?</summary><p>Oui, avec la fiche Premium. Votre description (100 à 115 mots) contient un lien dont vous choisissez l'intitulé : court, descriptif, en rapport avec votre activité. L'adresse complète de votre site reste affichée dans vos informations. Nous pouvons refuser un intitulé trompeur ou composé uniquement de mots-clés.</p></details>
<details><summary>Quelle est la différence entre une fiche Premium, un article sponsorisé et une annonce ?</summary><p>La fiche Premium met votre entreprise en avant dans sa catégorie et sa localité, avec un paiement unique. L'article sponsorisé présente votre entreprise dans un texte publié sur le blog. L'annonce s'affiche dans l'encart « Annonces » des pages du site pendant 1 à 12 mois. Vous pouvez en combiner plusieurs.</p></details>
<details><summary>L'inscription dans l'annuaire est-elle gratuite ?</summary><p>Oui, l'inscription d'une fiche standard est gratuite : <a href="{url('/ajouter/')}">ajoutez votre entreprise</a>. Les offres de cette page sont facultatives.</p></details>
<details><summary>Où trouver les tarifs et réserver une annonce ?</summary><p>Sur la page <a href="{url('/annonce/')}">Ajouter mon annonce</a>, qui contient les tarifs de 1 à 12 mois et le formulaire de réservation.</p></details>
<details><summary>L'annuaire couvre-t-il uniquement le Luxembourg ?</summary><p>Il se concentre sur les professionnels du Luxembourg. Le blog traite aussi de la Belgique et de la France.</p></details>
<details><summary>Quels sont les tarifs ?</summary><p>Ils sont indiqués sur chaque offre ci-dessus. Pour un volume plus important ou un besoin particulier, écrivez-nous : <a href="mailto:{esc(contact)}">{esc(contact)}</a>.</p></details>
<details><summary>Comment puis-je payer ?</summary><p>Par Wero, virement bancaire (IBAN fourni sur demande), Bitcoin ou USDC, avec 20 % de remise pour les deux cryptomonnaies. Nous vous envoyons les informations de paiement par e-mail après confirmation de la commande, et la page est publiée à réception du paiement.</p></details>

<p style="margin-top:28px">{cta("Fiche Premium ou article sponsorisé")}</p>
"""
    corps_annonce = f"""
<h1>Ajouter mon annonce</h1>
<p class="lead">Une annonce affiche votre entreprise dans l'encart « Annonces » du site, avec un titre, deux lignes de texte et un lien vers votre site. Elle est signalée comme annonce et son lien est balisé <code>rel="sponsored"</code>.</p>

<h2>Où s'affiche l'annonce et combien elle coûte</h2>
<p>Votre annonce s'affiche dans l'encart « Annonces » des pages de listes (groupes, métiers et localités), de la page Blog, des articles non sponsorisés, et, sur la page d'accueil, sous forme d'une bannière cliquable (une seule place). Trois annonces sont affichées en même temps sur les listes et le blog. Elle contient un titre, deux lignes de texte et un lien vers votre site. Elle est signalée comme annonce, et son lien est balisé <code>rel="sponsored"</code>.</p>
<ul class="check">
{lignes_prix}
</ul>
<p class="small">Prix nets, TVA non applicable. Nous ne communiquons aucun chiffre de visites : une annonce achète de la visibilité, pas un nombre de clics garanti. Nous refusons les annonces trompeuses, illégales ou sans rapport avec l'activité de l'entreprise.</p>

<h2 id="reserver">Réserver une annonce</h2>
<form action="{esc(FORM_ACTION_ANNONCES)}" method="POST" class="form" id="form-annonce">
  <input type="hidden" name="_subject" value="Réservation d'annonce">
  <label>Nom ou société <input name="nom" required></label>
  <label>E-mail <input name="email" type="email" required></label>
  <label>Titre de l'annonce <input name="titre" maxlength="60" required></label>
  <label>Texte, ligne 1 (facultatif) <input name="ligne1" maxlength="90"></label>
  <label>Texte, ligne 2 (facultatif) <input name="ligne2" maxlength="90"></label>
  <label>Adresse du site (lien de l'annonce) <input name="url" type="url" placeholder="https://" required></label>
  <label>Durée <select name="duree" id="duree" required>{options_duree}</select></label>
  <label>Moyen de paiement <select name="paiement" id="paiement" required>
    <option value="Wero">Wero</option>
    <option value="Bitcoin (BTC)">Bitcoin (BTC), 20 % de remise</option>
    <option value="USDC">USDC, 20 % de remise</option>
    <option value="Virement (IBAN sur demande)">Virement bancaire (IBAN sur demande)</option>
  </select></label>
  <p class="small" id="recap" aria-live="polite"></p>
  <button type="submit">Réserver mon annonce</button>
  <p class="small">Après votre réservation, nous vous écrivons avec les informations de paiement. L'annonce est publiée à réception du paiement. Pour une cryptomonnaie, le montant est calculé à l'équivalent en euros le jour de notre réponse, et respecter le réseau indiqué est indispensable : un envoi sur un mauvais réseau est perdu.</p>
</form>
<script>
(function(){{var d=document.getElementById('duree'),p=document.getElementById('paiement'),r=document.getElementById('recap');
if(!d||!p||!r)return;
function maj(){{var o=d.options[d.selectedIndex];if(!o||!o.dataset.prix){{r.textContent='';return;}}
var c=p.value.indexOf('Bitcoin')===0||p.value==='USDC';
r.textContent='Total : '+(c?o.dataset.crypto:o.dataset.prix)+' €'+(c?' (équivalent en '+p.value.split(' ')[0]+')':'')+', prix nets.';}}
d.addEventListener('change',maj);p.addEventListener('change',maj);maj();}})();
</script>

<h2>Comment ça marche</h2>
<ol>
  <li>Vous remplissez le formulaire ci-dessus avec le texte de votre annonce, la durée et le moyen de paiement.</li>
  <li>Nous vous écrivons avec les informations de paiement.</li>
  <li>À réception du paiement, nous publions l'annonce pour la durée choisie.</li>
</ol>

<h2>Moyens de paiement</h2>
<p>Les prix sont en euros, nets : TVA non applicable. Vous pouvez payer par <strong>Wero</strong>, par <strong>virement bancaire</strong> (l'IBAN est fourni sur demande), ou en cryptomonnaie, <strong>Bitcoin (BTC)</strong> ou <strong>USDC</strong>, avec <strong>20 % de remise</strong>.</p>

<h2>Autres offres</h2>
<p>Vous cherchez plutôt une fiche Premium, un article sponsorisé ou le pack agences ? Découvrez la page <a href="{url('/visibilite/')}">Boostez votre visibilité</a>.</p>
"""
    urls.append("/annonce/")
    ecrire("/annonce/", page(f"Ajouter mon annonce – {SITE_NAME}",
                             "Affichez votre annonce dans l'annuaire des professionnels du Luxembourg : emplacements, tarifs de 1 à 12 mois et formulaire de réservation.",
                             "/annonce/", corps_annonce))

    urls.append("/visibilite/")
    ecrire("/visibilite/", page(f"Visibilité au Luxembourg : fiche Premium, article, annonce – {SITE_NAME}",
                                "Fiche Premium, article sponsorisé et annonce : gagnez en visibilité locale auprès des clients du Luxembourg, de la France et de la Belgique.",
                                "/visibilite/", corps))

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
<p>L'inscription d'une entreprise est gratuite. Des options payantes (fiche Premium, article sponsorisé) existent : les liens correspondants portent l'attribut <code>rel="sponsored"</code> et la fiche ou l'article est signalé comme tel. Un contenu sponsorisé n'est pas une recommandation de l'éditeur.</p>
<h2>4. Exactitude des informations</h2>
<p>Les fiches reprennent des informations professionnelles publiques (nom, adresse, téléphone, e-mail, site web) fournies par les entreprises ou collectées dans des sources publiques. L'éditeur s'efforce de les tenir à jour mais ne garantit ni leur exactitude ni leur exhaustivité. Une information erronée peut être corrigée ou supprimée sur simple demande à {mail}.</p>
<p>Certaines données des fiches proviennent d'OpenStreetMap : © <a href="https://www.openstreetmap.org/copyright" rel="noopener" target="_blank">contributeurs OpenStreetMap</a>, publiées sous licence ODbL.</p>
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
        if a.get("auteur") and a.get("auteur_url"):
            r_aut = "nofollow noopener" if est_agence(a["auteur_url"]) else rel
            auteur = f'<a href="{esc(a["auteur_url"])}" rel="{r_aut}" target="_blank">{auteur}</a>'
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": a["titre"],
              "datePublished": a["date"], "description": a["resume"],
              "mainEntityOfPage": f"{SITE_URL}{ch}",
              "publisher": {"@type": "Organization", "name": SITE_NAME}}
        if a.get("auteur"):
            ld["author"] = {"@type": "Person", "name": a["auteur"]}
        img_html, img_head = "", ""
        if a.get("image"):
            if not os.path.isfile(os.path.join(ROOT, "assets", "blog", a["image"])):
                raise SystemExit(f"Image introuvable : assets/blog/{a['image']} ({a['titre']})")
            png = os.path.splitext(a["image"])[0] + ".png"  # X/LinkedIn/Facebook n'acceptent pas le SVG pour l'aperçu
            og = png if os.path.isfile(os.path.join(ROOT, "assets", "blog", png)) else a["image"]
            img_url = f"{SITE_URL}/blog-img/{og}"
            ld["image"] = img_url
            alt = esc(a.get("image_alt", a["titre"]))
            img_html = f'<p><img class="art-img" src="{url("/blog-img/" + a["image"])}" alt="{alt}" width="1200" height="630"></p>'
            img_head = f'<meta property="og:image" content="{esc(img_url)}">\n<meta property="og:title" content="{esc(a["titre"])}">\n<meta name="twitter:card" content="summary_large_image">\n'
        proches = articles_proches(a)
        lire_aussi = (f'<section class="a-lire-aussi"><h2>À lire aussi</h2>{liste_cartes(proches, True)}</section>' if proches else "")
        corps = f"""
<p class="meta"><a href="{url('/blog/')}">Blog</a> › <a href="{url('/blog/' + a['pays_slug'] + '/')}">{esc(PAYS_PAR_SLUG[a['pays_slug']]['nom'])}</a> › {esc(a['titre'])}</p>
<article>
{bandeau}
<h1>{esc(a['titre'])}</h1>
<p class="meta"><a href="{url('/blog/' + a['pays_slug'] + '/' + a['theme_slug'] + '/')}">{esc(THEME_PAR_SLUG[a['theme_slug']]['nom'])}</a>{(' · Par ' + auteur) if auteur else ''}</p>
{img_html}
{md_html(a['corps'], rel, a.get('annonceur') if a['sponsorise'] else None, 'nofollow noopener' if a.get('liens_externes','').lower()=='nofollow' else 'noopener')}
</article>
{bio_auteur(a.get('bio'), a.get('auteur'))}
{lire_aussi}
<p class="small">Vous souhaitez publier un article sur l'annuaire ? <a href="{url('/blog/')}#publier">Découvrez les conditions</a>.</p>
"""
        if not a["sponsorise"]:  # encart « Annonces » seulement sur les articles non sponsorisés
            corps = f'<div class="mise-en-page"><div class="col-liste">{corps}</div>{annonces_html()}</div>'
        ecrire(ch, page(f"{a['titre']} – {SITE_NAME}", a["resume"], ch, corps,
                        classe_body="" if a["sponsorise"] else "liste",
                        extra_head=img_head + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>"))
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
<aside class="encart" id="publier">
<h2>Publier un article invité</h2>
<p>Vous êtes une entreprise, une agence ou un indépendant et souhaitez publier un article sur {esc(SITE_NAME)} ? Nous acceptons des articles utiles pour nos lecteurs, sur des sujets en lien avec les entreprises, les métiers et les services au Luxembourg.</p>
<ul class="plain">
<li><strong>Article original</strong> : texte inédit, rédigé en français, de 600 mots minimum, sans contenu copié.</li>
<li><strong>Lien sponsorisé</strong> : les articles proposés par des annonceurs sont signalés comme sponsorisés et le lien vers l'annonceur porte l'attribut rel="sponsored", conformément aux recommandations de Google.</li>
<li><strong>Validation éditoriale</strong> : nous relisons chaque article et nous réservons le droit de le refuser ou de demander des modifications.</li>
</ul>
<p><a class="btn" href="{url('/contact/?sujet=article')}">Proposer un article</a> · <a href="{url('/visibilite/')}">Voir les offres de visibilité</a></p>
</aside>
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
