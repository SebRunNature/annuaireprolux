# Règles du projet : Annuaire Pro Luxembourg

Site : https://annuaireproluxembourg.eu (GitHub Pages, branche main, dossier /docs). Générateur : `python3 build.py` (lit data/*.json, écrit docs/). Ne jamais éditer docs/ à la main.

## Décisions validées
- 12 groupes de catégories (data/categories.json), métiers à l'intérieur. Ne pas en ajouter sans accord.
- Catégories secondaires (4 déc. 2026) : champ facultatif `categories_sup: [["groupe", "metier"], …]` sur une fiche. Une seule page de fiche, mais elle apparaît aussi dans ces listes (compte pour le seuil des pages métier). (Même texte sur les deux listes.)
- Deux fiches pour une même entreprise (4 déc. 2026) : quand une entreprise mérite un texte différent par catégorie, créer deux fiches distinctes, chacune avec sa description propre (angle différent, jamais un copier-coller) et sa propre ancre ; la seconde reçoit un champ `slug` pour éviter le doublon d'adresse. (Essayé puis abandonné pour l'agence le 4 déc. 2026 : elle n'a plus qu'une fiche.)
- Pages métier/localité créées seulement à partir de `seuil_pages` = 3 fiches. Groupes vides en noindex.
- En-tête : fond vert foncé #12372a (comme le pied de page), texte blanc, « Ajoutez votre annonce » en orange clair #f2a65a (contrastes vérifiés : l'orange #e8710a est illisible sur le vert), barre de recherche blanche. Menu aligné à droite : Accueil, Ajouter votre entreprise (picto), Ajoutez votre annonce (picto orange, → /annonce/), Blog à droite. « Votre visibilité » n'est plus dans l'en-tête : /visibilite/ (vue d'ensemble SEO des offres payantes) reste dans le pied de page. Pied de page vert foncé en 4 colonnes de 6 lignes maximum : L'annuaire, les 6 catégories et les 6 localités avec le plus de fiches (calculées au build), Agence R-P Visibility (titre de colonne lié au site https://agence-r-p-visibility.eu/, actif en HTTPS depuis le 1er déc. 2026 ; les pages listées dessous restent affichées sans lien).
- Couleur d'accent #21724e. En-tête figé (sticky). Titre : « L'annuaire des professionnels au Luxembourg ».
- Éditeur : Agence R-P Visibility, contact rpvisibility@proton.me.

## SEO / Google
- Fiche gratuite : lien rel="nofollow". Premium/sponsorisé : toujours rel="sponsored". Ne jamais écrire « backlinks » comme argument marketing.
- Exception `dofollow: true` sur une fiche (règle du 4 déc. 2026) : lien du site et ancre en rel="noopener" seulement (dofollow), même en Premium. Réservé aux sites édités par Agence R-P Visibility, pour lesquels rien n'est payé (pour l'instant : la fiche de l'agence, Agence R-P Visibility à Bereldange, Informatique et web › Agences web, en fiche normale, pas en Premium, pour ne pas s'afficher juste sous moinscher.lu). Jamais pour une fiche de client payante.
- Liens vers l'agence (agence-r-p-visibility.eu) : **toujours en rel="nofollow noopener"** partout ailleurs que sur sa fiche : pied de page (colonne Agence R-P Visibility et « Édité par »), mentions légales, lien d'auteur des articles, bio d'auteur, liens dans le texte des articles (fonction `est_agence()` dans build.py, appliquée automatiquement). Le lien « Site web » de sa fiche est le seul lien dofollow de l'annuaire vers l'agence.
- Indexation : une fiche est indexée si premium, ou `index: true`, ou si au moins `seuil_index` (3) infos parmi téléphone, email, site, horaires, description > 60 car. Sinon noindex + hors sitemap.
- Aucune statistique ni donnée inventée.

## Données
- Import OSM : l'utilisateur exporte un JSON depuis overpass-turbo.eu (overpass-api.de est bloqué), puis `python3 -I tools/import_osm.py <export.json>`. Montrer le lot à l'utilisateur avant publication.
- Fiches sans localité : data/osm_a_completer.json. Attribution OpenStreetMap (ODbL) à conserver dans les mentions légales (lien vers openstreetmap.org/copyright), accessibles depuis le pied de page de toutes les pages. Le pied de page affiche « Édité par Agence R-P Visibility » avec un lien vers https://agence-r-p-visibility.eu/ (`editeur_url` dans data/config.json).
- Bannières premium : assets/bannieres/, 1200×400 px, <200 Ko ; le build échoue si le fichier est absent.

## Git
- Commit : `git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit`, push : `git -c push.negotiate=true push origin HEAD`.
- Terminer les messages de commit par les lignes Co-Authored-By et Claude-Session.
- Après déploiement, demander à l'utilisateur de faire Ctrl+F5.

## Blog (articles invités / sponsorisés)
- Un article = un fichier `data/articles/<slug>.md` (modèle : `data/articles/_modele.md`, les fichiers commençant par `_` sont ignorés). En-tête `clé: valeur`, puis `---`, puis le texte (mini-Markdown : `##`, `- `, `**gras**`, `[texte](url)`).
- `sponsorise: oui` (défaut) : badge « Article sponsorisé » + tous les liens externes en rel="sponsored noopener". `sponsorise: non` : article éditorial, liens rel="noopener". Option `liens_externes: nofollow` dans l'en-tête : liens externes en rel="nofollow noopener" (articles écrits par l'annuaire ; liens internes toujours normaux).
- **Liens d'un article sponsorisé** : champ d'en-tête `annonceur: domaine.tld` (plusieurs domaines séparés par des virgules). Seuls les liens vers l'annonceur sont en rel="sponsored noopener" ; les autres liens externes (sources, textes officiels) restent cliquables en rel="noopener" (ou "nofollow noopener" si `liens_externes: nofollow`) ; les liens internes sont normaux (aucun rel, donc dofollow). Sans champ `annonceur`, tous les liens externes de l'article sont en sponsored (comportement historique) : toujours renseigner `annonceur` pour un article sponsorisé.
- **Encart « À lire aussi »** (3 cartes en bas de chaque article, automatique) : d'abord les articles listés dans `articles_lies:` (noms de fichiers sans `.md`, séparés par des virgules ; à renseigner dans les deux sens quand le rapport est réel), puis même pays et même thème, même pays, puis les plus récents. Un article ne figure jamais dans son propre encart ; un article sponsorisé porte son badge dans l'encart.
- **Pays et thème** : chaque article a `pays:` (Luxembourg, Belgique ou France ; défaut Luxembourg) et `theme:` (un des 10 de `data/themes.json` ; défaut Divers). Trois blogs distincts : /blog/<pays>/ et /blog/<pays>/<thème>/. Un pays sans article est en noindex et hors sitemap. Ne pas ajouter de thème sans accord (10 max, généralistes).
- **Chaque article a une image** : champs `image:` et `image_alt:` dans l'en-tête, fichier dans `assets/blog/`. Format SVG 1200×630 (original, sans logo ni œuvre protégée, sans photo de personne) **plus** une version PNG du même nom (aperçu sur X, LinkedIn, Facebook). Le texte alternatif décrit l'image. Un article sans image n'est pas publié : à vérifier avant chaque commit d'article.
- **Style unique des images du blog** (règle du 4 déc. 2026, à respecter pour toutes les nouvelles images) : fond plein vert #21724e ; bandeau bas vert foncé #14472f (y=470, hauteur 160) ; au centre, une illustration simple et plate en blanc (#FFFFFF, détails secondaires en #C9D6CF ou #6FA58A, accents en #21724e), sans dégradé ni ombre ; titre court (2 à 4 mots) centré dans le bandeau, en Georgia gras 64 px blanc (x=600, y=555), souligné d'un trait blanc à 70 % d'opacité (x=440, y=585, 320×5, rx=2.5). Modèle : `assets/blog/community-management-ce-que-fait-une-agence.svg`. Pas d'autre fond, pas d'autre police.
- La page /blog/ est en noindex et hors sitemap tant qu'il n'y a aucun article ; elle devient indexable dès le premier article.

## Rédaction (voix de Sébastien)
- Avant d'écrire tout texte (descriptions de fiches, intros de pages, blog, X, e-mails), lire `REDACTION.md` et l'appliquer. Aucune donnée, statistique, avis ou opinion inventés ; hashtags : 4 minimum sur X ; vouvoiement sur le site.

## Fiches Premium (logo et ancre)
- **Coordonnées masquées sur toutes les fiches** (règle définitive, 3 déc. 2026) : téléphone et e-mail ne s'affichent qu'au clic (« Voir le numéro », « Voir l'e-mail »), Premium comprises. Seule l'adresse du site reste visible en clair.
- Les fiches Premium passent en tête de leur liste, sur fond orangé léger (#fff4e8), badge « Premium ».
- Champs : `premium: true`, `logo` facultatif (fichier dans assets/logos/, préparé avec `tools/logo.py`), `ancre` (texte du lien), `banniere` optionnelle.
- Description Premium : **100 à 115 mots**, uniquement des faits fournis. `ancre` = phrase présente dans la description, rendue en lien rel="sponsored" vers le site ; l'URL complète reste affichée dans « Site web ». Ancre courte, descriptive, jamais composée uniquement de mots-clés.

## Réseaux de succursales (une seule fiche par enseigne)
- Les grandes enseignes (Cactus, Lidl, Delhaize, banques, assurances, laboratoires en réseau…) n'ont qu'UNE fiche, rattachée à « Luxembourg », avec uniquement le contact général (e-mail ou téléphone présent dans au moins 2 succursales) et la page d'accueil du site. Pas d'adresse ni d'horaires de succursale. L'annuaire sert d'abord les petites entreprises locales.
- Règle codée dans `tools/enseignes.py` (liste `ENSEIGNES`, `SIEGE_UNIQUE` = banques et assurances, `PORTAILS` = domaines à ignorer), appliquée à chaque import par `tools/import_osm.py`. Pour regrouper une nouvelle enseigne : l'ajouter à `ENSEIGNES`, puis `python3 -I tools/enseignes.py`.
- Ne touche jamais aux fiches Premium ni aux fiches saisies à la main (source autre qu'OpenStreetMap).
- **Exception supermarchés** (décision du 4 déc. 2026) : les enseignes de supermarchés (Lidl, Cactus, Delhaize, Aldi, Colruyt, Leclerc…) ont une fiche **par magasin**, avec toutes les adresses, en plus de leur fiche générale (Luxembourg). Fiches magasin : source « Rédaction », champ `enseigne_magasin: <enseigne>` (ex. `lidl`), adresse, page magasin sur le site de l'enseigne (sinon sa recherche de magasins), e-mail et téléphone si le user les fournit. Ne pas les regrouper. Le user fournit les listes d'adresses enseigne par enseigne. Fait : Lidl (13 magasins). Les autres enseignes (banques, assurances, laboratoires…) gardent une seule fiche.
- **Bouton « Comparateur de promotions »** (4 déc. 2026) : champ `bouton_promo: true`, à mettre sur chaque fiche magasin de supermarché et sur la fiche générale de l'enseigne. Bouton marine #1b2a4a bordé de corail #ff7f6b, aligné à droite sur la ligne du titre de la fiche (sous le titre sur mobile), vers https://moinscher.lu/ en rel="nofollow noopener" (`bouton_promo()` dans build.py, styles `.promo-cta` / `.btn-promo`). Le texte de la fiche ne bouge pas.

## Annonces latérales (colonne « Annonces » des listes)
- La colonne ne contient que des annonces payantes, lues dans `data/annonces.json` : `titre`, `ligne1`, `ligne2` (facultatives), `url`, `fin` (AAAA-MM-JJ). Titre et adresse du site cliquables, en rel="sponsored noopener". Une annonce dont la date de fin est passée disparaît au build suivant ; vide = encart « Cet emplacement est disponible ».
- Formule unique « toutes les pages » ; prix dans `data/config.json` (clé `annonce`) : 30 / 85 / 160 / 300 € pour 1 / 3 / 6 / 12 mois, −20 % en BTC ou USDC. Page dédiée /annonce/ (description, emplacements, tarifs, formulaire de réservation `#reserver`) ; /visibilite/ y renvoie. Réservation par formulaire sur /annonce/, paiement manuel (Wero, BTC, USDC, IBAN sur demande) : ne jamais publier d'IBAN, d'adresse crypto ni de numéro de téléphone privé sur le site.

## Bio d'auteur (articles de Sébastien)
- Tout article écrit par Sébastien (signé Annuaire Pro Luxembourg ou Agence R-P Visibility) se termine par l'encart « À propos de l'auteur » (`bio_auteur()` dans build.py). Version sobre du 4 déc. 2026 : d'abord une phrase adaptée au sujet, à écrire dans le champ d'en-tête `bio:`, puis le texte fixe `BIO_FIXE` (outils du quotidien : GitHub, Cloudflare, HTML, CSS, un peu de Python, les IA Claude, Grok ou ChatGPT, avec une petite touche d'humour, et une invitation à nous contacter pour être plus visible), puis les liens courts à pictogrammes SVG : Agence RP (en nofollow), LinkedIn, X (plus de lien Annuaire Pro LU ni Run Nature). Sans champ `bio:`, pas d'encart (articles de tiers).
- Phrase `bio:` : sobre, à la première personne du pluriel (« nous »), propre à chaque article, aucun fait inventé. Pas de trail, de course à pied ni de passion pour l'informatique. Ne pas y dire que l'auteur édite ou possède le site présenté dans l'article (ex. moinscher.lu).
