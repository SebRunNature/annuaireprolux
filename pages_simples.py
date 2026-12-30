"""Accueil, inscription (/ajouter/), tarifs (/visibilite/) et liste du blog (/blog/) : quatre pages volontairement simples (demande du user, 29 déc. 2026).
Style et scripts à part : assets/simple.css, assets/simple.js, assets/search.js. `b` = l'espace de noms de build.py."""
import re


# ---------------------------------------------------------------- dessins
def boutique(x,ens,mur,store,vitrine):
    st=''.join(f'<path d="M{x+36+i*26} 150h26v22a13 13 0 0 1-26 0z" fill="{store if i%2==0 else "#fff"}"/>' for i in range(8))
    return f'<g><rect x="{x+36}" y="112" width="208" height="180" rx="6" fill="{mur}"/><rect x="{x+36}" y="112" width="208" height="38" rx="6" fill="#0b2a1f"/><text x="{x+140}" y="138" text-anchor="middle" font-family="Onest" font-weight="800" font-size="19" fill="#ffb566">{ens}</text>{vitrine}{st}</g>'
FLEURS = ''.join(f'<path d="M{x} 262v-26" stroke="#21724e" stroke-width="4"/><circle cx="{x}" cy="228" r="13" fill="{c}"/><circle cx="{x}" cy="228" r="5" fill="#fff"/><path d="M{x-12} 252h24l-4 26h-16z" fill="#a8602a"/>' for x,c in((74,'#e8685a'),(108,'#ffb566'),(142,'#d76f9d')))


VITRINE_FLEURS = f'<rect x="54" y="196" width="108" height="84" rx="4" fill="#dff1e6"/>{FLEURS}<rect x="180" y="192" width="46" height="100" rx="4" fill="#21724e"/><rect x="188" y="202" width="30" height="46" rx="3" fill="#bfe3cf"/>'
VITRINE_GARAGE = '<rect x="332" y="190" width="176" height="102" rx="4" fill="#33473d"/><path d="M332 204h176M332 218h176" stroke="#4c6457" stroke-width="3"/><path d="M352 276v-20l12-24q4-7 12-7h60q8 0 12 7l12 24h12q8 0 8 10v10z" transform="translate(-6 0)" fill="#e8685a"/><path d="M372 254l9-17q2-4 7-4h19v21zM415 233h14q5 0 7 4l9 17h-30z" fill="#dff1e6"/><circle cx="372" cy="278" r="13" fill="#10281d"/><circle cx="372" cy="278" r="5" fill="#bfe3cf"/><circle cx="450" cy="278" r="13" fill="#10281d"/><circle cx="450" cy="278" r="5" fill="#bfe3cf"/>'
VITRINE_COIFFEUR = '<rect x="614" y="196" width="108" height="84" rx="4" fill="#fff"/><rect x="630" y="206" width="36" height="44" rx="18" fill="#bfe3cf"/><path d="M684 280v-16m-16 16h32" stroke="#33473d" stroke-width="4"/><path d="M668 222v26q0 8 8 8h28v-12h-24v-22z" fill="#e8685a"/><rect x="740" y="192" width="46" height="100" rx="4" fill="#a8602a"/><rect x="748" y="202" width="30" height="46" rx="3" fill="#ffe0b5"/>'
FOND = ''.join(f'<path d="M{x} 300v-120h34v-34l24-30 24 30v54h38v-30h44v40h60v-60l20-46 20 46v150z" fill="#2f8a61" opacity=".4"/>' for x in(-10,270,550))
RUE = f'<svg viewBox="0 0 840 440" aria-hidden="true">{FOND}{boutique(0,"Fleuriste","#fff6ea","#e8685a",VITRINE_FLEURS)}{boutique(280,"Garage","#dfeee5","#21724e",VITRINE_GARAGE)}{boutique(560,"Coiffeur","#ffe3bf","#ffb566",VITRINE_COIFFEUR)}<path d="M0 292h840v148H0z" fill="#14472f"/><path d="M0 292h840v12H0z" fill="#bfe3cf"/><path d="M10 350h830" stroke="#ffb566" stroke-width="4" stroke-dasharray="40 30"/></svg>'
LOUPE = '<svg viewBox="0 0 24 24" fill="none" stroke="#21724e" stroke-width="3" stroke-linecap="round" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="M15.500 15.500 21 21"/></svg>'


def telephone(champ, nom, ou, texte="", enseigne=""):
    rue = RUE.replace(">Fleuriste<", f' id="ens">{enseigne}<', 1) if enseigne else RUE
    return (f'<div class="scene" aria-hidden="true"><div class="tel"><div class="ecran"><span class="heure">9:41</span>'
            f'<div class="champ">{LOUPE}<span id="{"champ" if enseigne else "frappe"}">{champ}</span></div><div class="rue" id="rue">{rue}</div>'
            f'<div class="fiche"><b id="fnom">{nom}</b><p id="fou">{ou}</p>{texte}<div class="act"><span>Appeler</span><span>Itinéraire</span></div></div>'
            f'</div></div></div>')


# ---------------------------------------------------------------- en-tête et pied de page
SANS_BARRE = ("/blog/", "/contact/", "/visibilite/", "/ajouter/", "/confidentialite/", "/mentions-legales/")


def avec_barre(chemin):
    """Deuxième barre (recherche) : partout sauf sur l'accueil, qui a la sienne, et là où l'on ne vient pas chercher (30 déc. 2026)."""
    return chemin != "/" and not chemin.startswith(SANS_BARRE)


def entete(b, chemin):
    """Menu de tout le site."""
    u = b.url
    liens = [(u("/"), "Accueil"), (u("/categorie/"), "Catégories"), (u("/blog/"), "Blog"), (u("/annuaire-inverse/"), "Qui m'a appelé ?"), (u("/visibilite/"), "Tarifs")]
    menu = "".join(f'<a href="{h}"{" aria-current=page" if h == u(chemin) else ""}>{t}</a>' for h, t in liens)
    menu += f'<a class="m-ins" href="{u("/ajouter/")}">Inscrire mon entreprise</a>'
    loupe = barre = ""
    if avec_barre(chemin):
        loupe = f'<button id="loupe" class="btn" type="button" aria-label="Chercher une entreprise">{LOUPE.replace("#21724e", "currentColor")}<span>Chercher</span></button>'
        barre = f"""
<div class="w barre"><div class="cherche"><form role="search" action="{u('/')}" method="get">{LOUPE}<input id="q" name="q" type="search" autocomplete="off" aria-label="Rechercher une entreprise, un métier ou une ville" placeholder="Métier, nom ou ville"><button>Chercher</button></form><div id="res" aria-live="polite" hidden></div></div><a href="{u('/communes/')}">Par localité</a></div>"""
    return f"""<header class="nav{' i' if barre else ''}"><div class="w menu1">
  <a class="marque" href="{u('/')}" aria-label="Annuaire Pro Luxembourg, accueil"><img src="{u('/favicon-192.png')}" alt="" width="42" height="42"><span><small>Annuaire Pro</small>Luxembourg</span></a>
  <nav id="menu-principal" aria-label="Menu principal">{menu}</nav>
  <a class="btn" href="{u('/ajouter/')}">Inscrire<span class="long">&nbsp;mon entreprise</span></a>{loupe}
  <button id="menu" type="button" aria-label="Ouvrir le menu" aria-expanded="false" aria-controls="menu-principal"><i></i><i></i></button>
</div>{barre}</header>"""


def pied(b):
    """Pied de page de tout le site."""
    u, legal = b.url, b.CFG["legal"]
    return f"""<footer><div class="w pied">
  <nav class="l" aria-label="Annuaire"><a href="{u('/categorie/')}">Catégories</a><a href="{u('/communes/')}">Localités</a><a href="{u('/blog/')}">Blog</a><a href="{u('/visibilite/')}">Tarifs</a></nav>
  <div class="m">
    <p class="g">Annuaire gratuit des entreprises et des professionnels au Luxembourg</p>
    <p>Une grande partie des fiches vient d'OpenStreetMap et peut être incomplète. Une erreur ? <a href="{u('/contact/')}">Écrivez-nous</a>, nous corrigeons.</p>
    <a class="avis" href="https://fr.trustpilot.com/evaluate/annuaireproluxembourg.eu" target="_blank" rel="nofollow noopener">Donnez votre avis sur <img src="{u('/trustpilot.svg')}" alt="Trustpilot" width="98" height="24" loading="lazy"></a>
  </div>
  <nav class="l d" aria-label="Informations"><a href="{u('/contact/')}">Contact</a><a href="{u('/mentions-legales/')}">Mentions légales</a><a href="{u('/confidentialite/')}">Confidentialité</a><span class="r"><a class="fb" href="https://www.facebook.com/AnnuaireProLuxembourg/" rel="me noopener" target="_blank" aria-label="Facebook" title="Facebook"></a><a class="ig" href="https://www.instagram.com/annuaireprolux/" rel="me noopener" target="_blank" aria-label="Instagram" title="Instagram"></a></span></nav>
  <p class="e">Édité par <a href="{b.esc(legal['editeur_url'])}" rel="nofollow noopener">{b.esc(legal['editeur'])}</a></p>
</div></footer>"""


# Pages sans le bandeau des réseaux : fiches (sobres), pages où le visiteur agit, pages légales et techniques.
SANS_SUIVRE = ("/entreprise/", "/ajouter/", "/visibilite/", "/annonce/", "/contact/", "/annuaire-inverse/", "/badge/",
               "/guide-artisan-luxembourg/", "/mentions-legales/", "/confidentialite/", "/404", "/offline/")


def bas(b, chemin, scripts=""):
    u = b.url
    if not chemin.startswith(SANS_SUIVRE):
        scripts += f'<script src="{u("/suivre.js")}?v={b.ASSET_V}" defer></script>\n'
    if avec_barre(chemin):
        scripts += f'<script>window.SITE_SEARCH = "{u("/search.json")}";</script>\n<script src="{u("/search.js")}?v={b.ASSET_V}" defer></script>\n'
    return f"""{scripts}<script src="{u('/simple.js')}?v={b.ASSET_V}" defer></script>
<script>window.SW_URL = "{u('/sw.js')}";</script>
<script src="{u('/pwa.js')}?v={b.ASSET_V}" defer></script>"""


def page(b, titre, description, chemin, corps, scripts="", noindex=False, partage=None, extra_head=""):
    if not noindex:
        extra_head += b.ariane_ld(corps, chemin)
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
{b.tete(titre, description, chemin, noindex, partage, feuille="/simple.css")}
<link rel="preload" href="{b.url('/onest.woff2')}" as="font" type="font/woff2" crossorigin>
{extra_head}
</head>
<body>
{entete(b, chemin)}
<main>
{corps}
</main>
{pied(b)}
{bas(b, chemin, scripts)}
</body>
</html>
"""


# ---------------------------------------------------------------- accueil
ORDRE = ("restauration", "sante", "batiment", "commerces", "beaute-loisirs", "auto-transport", "immobilier", "droit-finance",
         "informatique-web", "services-entreprises", "education", "industrie", "organismes-publics")


def accueil(b):
    u = b.url
    svg = lambda d: (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
                     f'stroke-linejoin="round" aria-hidden="true">{d}</svg>')
    groupes = [g for g in ORDRE if b.PAR_GROUPE.get(g)] + [g for g in b.GROUPES if g not in ORDRE and b.PAR_GROUPE.get(g)]
    cats = "".join(f'<li><a href="{u("/categorie/" + g + "/")}">{svg(b.ICONES_GROUPES.get(g, ""))}{b.esc(b.GROUPES[g]["nom"])}</a></li>' for g in groupes)
    cats += f'<li><a href="{u("/categorie/")}">{svg('<path d="M4 7h16M4 12h16M4 17h16"/>')}Tous les métiers</a></li>'
    villes = sorted(b.PAGES_VILLE, key=lambda v: (-len(b.PAR_VILLE[v]), b.VILLES[v]))[:10]
    lieux = "".join(f'<a href="{u("/ville/" + v + "/")}">{b.esc(b.VILLES[v])}</a>' for v in villes)
    corps = f"""<section class="hero"><div class="w"><div>
<h1>Trouvez le bon pro <span>au Luxembourg.</span></h1>
<div class="cherche"><form role="search" action="{u('/')}" method="get"><input id="q" name="q" type="search" autocomplete="off" aria-label="Rechercher une entreprise, un métier ou une ville" placeholder="Métier, nom ou ville"><button class="btn">Chercher</button></form><div id="res" aria-live="polite" hidden></div></div>
<p class="essais"><span>Par exemple :</span><button type="button">restaurant Mersch</button> <button type="button">coiffeur Differdange</button></p></div>
{telephone('fleuriste mersch', 'Votre fleuriste', 'Fleuriste à Mersch')}</div><div class="ville"></div></section>
<section class="cats"><div class="w"><h2>Que cherchez-vous ?</h2><ul>{cats}</ul>
<div class="lieux"><b>Près de chez vous</b>{lieux}<a href="{u('/communes/')}">Toutes les localités</a></div></div></section>
<section class="pro"><div class="w"><div><h2>Votre entreprise n'y est pas ?</h2>
<p>L'inscription est gratuite. Vous remplissez une page, nous la relisons, et votre fiche est en ligne sous 48 h maximum.</p><a class="btn n" href="{u('/ajouter/')}">Inscrire mon entreprise</a></div>
<div class="img"><svg viewBox="20 90 240 215" aria-hidden="true">{boutique(0, "Vous ?", "#fff6ea", "#21724e", VITRINE_FLEURS)}<path d="M20 292h240v12H20z" fill="#14472f"/></svg></div></div></section>"""
    scripts = (f'<script>window.SITE_SEARCH = "{u("/search.json")}";</script>\n<script src="{u("/search.js")}?v={b.ASSET_V}" defer></script>\n')
    return page(b, f"{b.SITE_NAME} – L'annuaire des professionnels au Luxembourg",
                "Trouvez une entreprise au Luxembourg par métier ou par localité : coordonnées, site web et e-mail.", "/", corps, scripts)


# ---------------------------------------------------------------- inscription
def ajouter(b, options_cat):
    """Mêmes noms de champs qu'avant pour Formspree. ?formule=premium et ?fiche=… sont lus par assets/simple.js."""
    u = b.url
    prix = b.CFG["offres"][0]["prix_simple"]
    refus = "".join(f"<li>{b.esc(x)}</li>" for x in b.ACTIVITES_REFUSEES)
    corps = f"""<div class="page"><div class="w"><h1>Inscrivez votre entreprise.</h1>
<p class="sous" id="sous">C'est gratuit. Une seule page à remplir, et votre fiche est en ligne sous 48 h maximum.</p>
<div class="ins"><div class="carte">
<form id="ins" action="{b.esc(b.FORM_ACTION)}" method="POST" data-premium="Fiche Premium, {prix} € une seule fois. Nous vérifions votre demande, et vous réglez ensuite.">
<input type="hidden" name="formule" value="Gratuite">
<label>Nom de l'entreprise<input name="nom" required autocomplete="organization"></label>
<label>Métier<select name="categorie" required>{options_cat}</select></label>
<label>Adresse au Luxembourg<input name="adresse" required autocomplete="street-address" placeholder="Rue et numéro, code postal, ville"></label>
<div class="deux"><label>Téléphone<input name="telephone" type="tel" autocomplete="tel"></label><label>E-mail<input name="email" type="email" required autocomplete="email"></label></div>
<label>Site web <small>(si vous en avez un)</small><input name="site" inputmode="url" autocomplete="url" placeholder="www."></label>
<label>Que faites-vous, en une phrase ou deux ?<textarea name="description" rows="3" required></textarea></label>
<details id="heures"><summary>Ajouter un GSM ou des horaires</summary><label>GSM<input name="gsm" type="tel"></label><label>Horaires<input name="horaires" placeholder="Lundi au vendredi, 8 h à 18 h"></label></details>
<button class="btn" type="submit">Envoyer ma fiche</button>
<p class="erreur" id="erreur" role="alert" hidden>L'envoi n'est pas passé. Vérifiez votre connexion, puis réessayez : vos réponses sont toujours là.</p>
<p class="petit">Réservé aux entreprises établies au Luxembourg. Nous pouvons refuser ou supprimer une fiche.</p>
<details class="refus"><summary>Activités refusées</summary><ul>{refus}</ul></details>
</form>
<div class="merci" id="merci" hidden><h2 tabindex="-1">C'est noté.</h2><p id="suite">Nous relisons votre fiche et la mettons en ligne sous 48 h maximum. Vous n'avez plus rien à faire.</p>
<div class="plus" id="plus"><h3>Envie de passer devant ?</h3><p>La fiche Premium coûte {prix} €, une seule fois : tête de liste, logo, images et texte plus long.</p><a class="btn n" href="{u('/contact/')}?offre=Fiche%20Premium">Demander le Premium</a></div>
<p class="petit"><a href="{u('/')}">Retour à l'accueil</a></p></div>
</div>
<div class="vue">{telephone('votre métier', 'Votre entreprise', 'Votre métier', '<p id="fph"></p>', 'Votre enseigne')}<p>Votre fiche se dessine pendant que vous écrivez.</p></div></div></div></div>"""
    return page(b, f"Référencer mon entreprise – {b.SITE_NAME}",
                "Inscrivez gratuitement votre entreprise dans l'annuaire des professionnels au Luxembourg.", "/ajouter/", corps)


# ---------------------------------------------------------------- tarifs
def tarifs(b):
    """Gratuit et Premium, puis un encart pour la page sur mesure (demande du user, 30 déc. 2026). Prix lus dans data/config.json."""
    u, cfg = b.url, b.CFG
    prix = cfg["offres"][0]["prix_simple"]
    prix_page = cfg["page_client"]["prix"]
    li = lambda *x: "<ul>" + "".join(f"<li>{i}</li>" for i in x) + "</ul>"
    corps = f"""<div class="page"><div class="w"><h1>Gratuit, {prix}&nbsp;€ ou {prix_page}&nbsp;€.</h1>
<p class="sous">Être dans l'annuaire est gratuit, et le restera. Vous payez seulement pour passer devant, ou pour avoir votre propre page.</p>
<div class="prix" id="fiche"><div class="carte"><h2>Gratuit</h2><p class="eu">0 €</p><p>Pour être trouvé.</p>
{li('Nom, adresse, téléphone, e-mail et horaires', 'Lien vers votre site', 'Carte et itinéraire', 'En ligne sous 48 h maximum')}<a class="btn c" href="{u('/ajouter/')}">Inscrire mon entreprise</a></div>
<div class="carte or"><h2>Premium</h2><p class="eu">{prix} €</p><p>Une seule fois. Pas d'abonnement.</p>
{li('En tête de liste, dans votre métier et votre localité', "Votre logo, une bannière et jusqu'à 4 images", 'Un texte de 100 à 115 mots, rédigé ou relu par nous', 'Aucun concurrent suggéré sous votre fiche')}<a class="btn n" href="{u('/ajouter/')}?formule=premium">Demander le Premium</a></div></div>
<section class="surmesure" id="page-client"><div><h2>Pas de site web ? Une page rien qu'à vous.</h2>
<p>Vos couleurs, vos photos, vos textes, à une adresse à votre nom : <span>annuaireproluxembourg.eu/votre-societe-luxembourg/</span>. Sans le menu ni la recherche de l'annuaire.</p>
<p class="eu">{prix_page} €</p><p>Une seule fois, Premium compris. Déjà Premium ? Vous payez {prix_page - prix}&nbsp;€.</p>
<div class="agir"><a class="btn" href="{u('/contact/')}?offre=Page%20sur%20mesure">Demander ma page</a><a class="btn d" href="{u('/exemple-page-sur-mesure/')}">Voir un exemple</a></div></div>
<a class="apercu" href="{u('/exemple-page-sur-mesure/')}" tabindex="-1" aria-hidden="true"><img src="{u('/exemple-page-sur-mesure/apercu.webp')}" width="1000" height="760" loading="lazy" alt=""></a></section>
<div class="apres"><p id="article">Vous préférez un article sur le blog ? C'est {cfg["article"]["vous"]["prix"]} € si vous l'écrivez, {cfg["article"]["nous"]["prix"]} € si nous l'écrivons. <a class="lien" href="{u('/contact/')}?sujet=article">Proposer un article</a></p>
<p>Aucun paiement en ligne : nous vérifions votre demande, puis nous vous indiquons comment régler (Wero, virement, USDC ou Bitcoin). Prix nets, TVA non applicable.</p>
<div class="faq">
<details><summary>Plusieurs fiches Premium dans le même métier : qui passe devant ?</summary><p>Personne en particulier. Elles se partagent la tête de la liste, dans un ordre tiré au sort à chaque visite.</p></details>
<details><summary>Et si je gère plusieurs entreprises ?</summary><p>{b.esc(cfg["offres"][2]["prix"])}. <a class="lien" href="{u('/contact/')}?offre=Pack%20agences%20et%20ind%C3%A9pendants">Écrivez-nous</a></p></details>
<details><summary>Le Premium améliore-t-il mon classement sur Google ?</summary><p>Nous ne promettons aucun classement. Vous achetez de la visibilité sur l'annuaire. Les 2 liens vers votre site, placés dans votre texte, sont balisés « sponsored », comme Google le demande pour les liens payants.</p></details>
<details><summary>Page sur mesure : que dois-je vous envoyer ?</summary><p>Votre logo, quelques photos et la liste de vos services. Nous écrivons les textes et les réponses aux questions de vos clients, et vous les relisez avant la mise en ligne. La page remplace votre fiche. Nous soignons les titres, les textes et les images pour Google, sans promettre de place.</p></details>
<details><summary>Puis-je avoir mon propre nom de domaine ?</summary><p>Oui, si vous préférez une adresse comme votre-societe.lu. Le nom de domaine se paie en plus, chaque année. <a class="lien" href="{u('/contact/')}?offre=Page%20sur%20mesure">Écrivez-nous</a></p></details>
<details><summary>Quels articles acceptez-vous ?</summary><p>Des sujets sur des entreprises du Luxembourg, de Belgique et de France, en 600 mots minimum. L'article est signalé « Article sponsorisé » et contient 2 liens vers votre site, balisés « sponsored ». Nous refusons notamment : {b.activites_refusees()}.</p></details>
</div></div></div></div>"""
    return page(b, f"Offres et tarifs : fiche gratuite, Premium ou page sur mesure – {b.SITE_NAME}",
                f"Être dans l'annuaire est gratuit. La fiche Premium passe en tête de liste pour {prix} €, une seule fois. Page sur mesure : {prix_page} €.", "/visibilite/", corps)


# ---------------------------------------------------------------- blog
def blog(b):
    """Tous les articles dans une seule liste ; le pays n'est indiqué que s'il n'est pas le Luxembourg."""
    u = b.url
    def carte(i, a):
        infos = [b.THEME_PAR_SLUG[a["theme_slug"]]["nom"]]
        if a["pays_slug"] != "luxembourg":
            infos.append(b.PAYS_PAR_SLUG[a["pays_slug"]]["nom"])
        if a["sponsorise"]:
            infos.append("Article sponsorisé")
        return (f'<li><a href="{u(a["_ch"])}"><img src="{u("/blog-img/" + a["image"])}" alt="" width="1200" height="630"{"" if i < 3 else " loading=lazy"}>'
                f'<span>{b.esc(", ".join(infos))}</span><h2>{re.sub(r" (?=[:;?!»])", "&nbsp;", b.esc(a["titre"]))}</h2></a></li>')
    corps = f"""<div class="page"><div class="w"><h1>Le blog.</h1>
<p class="sous">Conseils et actualités pour les professionnels au Luxembourg : visibilité, référencement local et vie des entreprises.</p>
<ul class="articles">{"".join(carte(i, a) for i, a in enumerate(b.ARTICLES))}</ul>
<div class="apres" id="publier"><p>Vous voulez publier un article ici ? Nous acceptons des sujets du Luxembourg, de Belgique et de France. <a class="lien" href="{u('/visibilite/')}#article">Voir le prix et les conditions</a></p></div></div></div>"""
    return page(b, f"Blog – {b.SITE_NAME}",
                "Articles et conseils pour les professionnels au Luxembourg : visibilité, référencement local, vie des entreprises.", "/blog/", corps)


# ---------------------------------------------------------------- fiche d'entreprise
JOURS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")


def fiche(b, e, par_metier, rel, banniere="", galerie="", noindex=False, extra_head=""):
    """Fiche sobre (validée le 30 déc. 2026) : boutons d'action, présentation, horaires par jour, coordonnées, voisins du même métier."""
    u, esc = b.url, b.esc
    adr = ", ".join(x for x in (e.get("adresse"), f"{e.get('code_postal', '')} {e['ville']}".strip()) if x)
    itin = f"https://www.google.com/maps/dir/?api=1&destination={b.urlquote(adr + ', Luxembourg')}" if e.get("adresse") else ""
    metier_url = u(f"/categorie/{e['groupe']}/{e['metier']}/") if (e["groupe"], e["metier"]) in b.PAGES_METIER else ""
    lien = lambda h, t: f'<a href="{h}">{t}</a>' if h else t
    fil = " › ".join((lien(u("/"), "Accueil"), lien(u(f"/categorie/{e['groupe']}/"), esc(e["groupe_nom"])), lien(metier_url, esc(e["metier_nom"])),
                      lien(u(f"/ville/{e['ville_slug']}/") if e["ville_slug"] in b.PAGES_VILLE else "", esc(e["ville"]))))
    tel = e.get("telephone") or e.get("gsm")
    agir = (b.bouton_contact("t", tel, e["nom"]) if tel else "") + (f'<a class="btn d" href="{itin}" rel="nofollow noopener" target="_blank">Itinéraire</a>' if itin else "")
    site = re.sub(r"^https?://(www\.)?|/$", "", e.get("site") or "")
    if site:
        agir += f'<a class="btn d" href="{esc(e["site"])}" rel="{rel}" target="_blank">Site web</a>'
    infos = [("Adresse", esc(adr))]
    if e.get("commune"):
        infos.append(("Commune", esc(e["commune"])))
    if tel:
        infos.append(("Téléphone fixe" if e.get("telephone") and e.get("gsm") else "Téléphone" if e.get("telephone") else "GSM", b.bouton_contact("t", tel, e["nom"])))
    if e.get("telephone") and e.get("gsm"):
        infos.append(("GSM", b.bouton_contact("g", e["gsm"], e["nom"])))
    if e.get("fax"):
        infos.append(("Fax", esc(e["fax"])))
    if e.get("email"):
        infos.append(("E-mail", b.bouton_contact("m", e["email"], e["nom"])))
    if site:
        infos.append(("Site web", f'<a href="{esc(e["site"])}" rel="{rel}" target="_blank">{esc(site)}</a>'))
    elif e.get("site_texte"):
        infos.append(("Site web", esc(e["site_texte"])))
    dl = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in infos)
    sem = b.horaires.semaine(e.get("horaires"))
    hm = lambda m: f"{m // 60 % 24:02d}:{m % 60:02d}"
    if sem:
        lignes = "".join(f'<tr data-j="{i}"><th scope="row">{j}</th><td>{"<br>".join(f"{hm(d)} à {hm(f)}" for d, f in sem[i]) or "Fermé"}</td></tr>' for i, j in enumerate(JOURS))
        heures = f'<section><h2>Horaires</h2><table class="heures">{lignes}</table></section>'
    else:
        heures = f'<section><h2>Horaires</h2><p>{esc(e["horaires"])}</p></section>' if e.get("horaires") else ""
    carte = b.carte_fiche(e, adr)
    plan = carte[carte.index("<svg"):carte.index("</svg>") + 6] if carte else ""
    if b._distance(e["ville"], "Luxembourg") < 15:  # trop près : le nom de la capitale serait sous le repère
        plan = re.sub(r"<circle[^>]*r=\"4\"[^>]*/><text.*?</text>", "", plan)
    sug = re.sub(r"<h2>.*?</h2>", f"<h2>{esc(e['metier_nom'])} à proximité</h2>", b.suggestions_fiche(e, par_metier)).replace("Voir la fiche →", "Voir la fiche").replace(f"<span>{esc(e['metier_nom'])} · ", "<span>")
    loin = b.lien_page_enseigne(e).replace(" →</a>", "</a>").replace(' class="v2-enseigne"', "") + b.article_fiche(e)
    loin = f'<div class="plus-loin">{loin}</div>' if loin else ""
    utiles = b.LIENS_SANTE if b.liens_sante(e) else [x[:3] for x in b.LIENS_ALIMENTATION] if e.get("liens_utiles") else []
    if utiles:
        utiles = ('<section class="utiles"><h2>Liens utiles</h2><ul>' + "".join(
            f'<li><a href="{h}" rel="nofollow noopener" target="_blank"><b>{esc(n)}</b><span>{esc(t)}</span></a></li>' for n, h, t in utiles) + "</ul></section>")
    comp = f'<p class="corrige">Une information est incorrecte ? <a class="lien" href="{u("/contact/")}">Écrivez-nous</a> pour la corriger ou la supprimer.</p>'
    if not e["premium"] and e["groupe"] != "organismes-publics":
        comp = (f'<section class="avous"><div><h2>C\'est votre entreprise ?</h2><p>Complétez ou corrigez votre fiche, c\'est gratuit. Pour la supprimer, <a class="lien" href="{u("/contact/")}">écrivez-nous</a>.</p></div>'
                + re.search(r'<a class="btn-completer".*?</a>', b.encart_completer(e), re.S)[0].replace("btn-completer", "btn n") + "</section>")
    dedans, dessous = ("", sug) if heures or e.get("page_enseigne") or len(e["description"]) > 250 else (sug, "")  # fiche courte : les voisins remplissent la colonne
    corps = f"""<div class="f"><div class="ftete"><div class="w">
<p class="crumbs">{fil}</p>
{b.logo_html(e, "flogo")}
<h1>{esc(e['nom'])}{' <span class="badge">Premium</span>' if e['premium'] else ''}</h1>
<p class="sous">{esc(e['metier_nom'])} · {esc(e['ville'])}</p>
{b.badge_ouvert(e)}
<div class="agir">{agir}</div></div></div>
<div class="w"><div class="fcols"><div class="ftexte">{banniere}<section><h2>Présentation</h2><p>{b.description_html(e, rel)}</p>{loin}{galerie}</section>{heures}{dedans}</div>
<aside class="carte"><h2>Coordonnées</h2><dl>{dl}</dl>{plan}</aside></div>
{b.encart_comparatif(e)}{b.corps_enseigne(e)}{utiles or ""}{dessous}{comp}</div></div>"""
    jour = ('<script>(function(){var j=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Luxembourg",weekday:"short"}).format(new Date()),'
            't=document.querySelector(\'.heures [data-j="\'+["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].indexOf(j)+\'"]\');if(t)t.className="jour"})()</script>\n') if sem else ""
    scripts = jour + (f'<script src="{u("/contact.js")}?v={b.ASSET_V}" defer></script>\n' if tel or e.get("email") else "")
    return page(b, e.get("titre_seo") or f"{e['nom']} – {e['metier_nom']} à {e['ville']}",
                e.get("desc_seo") or f"{e['nom']} : {e['metier_nom'].lower()} à {e['ville']}. Adresse, téléphone et site web.",
                f"/entreprise/{e['slug']}/", corps, scripts, noindex, b.partage_fiche(e), extra_head)
