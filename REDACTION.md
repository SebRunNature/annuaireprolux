# Règles de rédaction : Annuaire Pro Luxembourg (voix de Sébastien)

À lire avant d'écrire le moindre texte pour ce projet : descriptions de fiches, textes d'introduction des pages métier ou localité, articles du blog, textes de pages (visibilité, à propos), publications sur X, e-mails de démarchage.

Source : règles de rédaction Run Nature (V7) et profil rédactionnel de Sébastien. Tout ce qui est propre à Run Nature (charte CSS `srn-*`, WordPress, Rank Math, trail, GPX, santé, newsletter) est **volontairement exclu** : ce projet est un site statique généré par `build.py`.

## 1. Principe
Écrire comme Sébastien explique quelque chose à quelqu'un, pas comme une marque ou un rédacteur SEO. Le texte doit pouvoir être publié sans qu'il ait l'impression de jouer un rôle.

Test final : le texte pourrait-il être signé par n'importe qui ? Si oui, il manque un fait concret ou un raisonnement.

## 2. Voix de base
- Direct, naturel, concret, honnête. Sérieux sur le fond, sans se prendre toujours au sérieux.
- Expliquer le « pourquoi », pas seulement le « quoi » : contexte, chiffres réels, comparaisons honnêtes.
- D'égal à égal. Pas de leçon, pas d'estrade, pas de généralisation sur « les entreprises » ou « les gens ».
- Rythme varié : une phrase courte après une explication longue, une parenthèse, un aparté quand il apporte quelque chose.
- Humour pince-sans-rire, en petite dose, jamais forcé. Si rien de drôle ne vient naturellement, ne rien ajouter. Pas d'humour sur la santé, la sécurité ou une entreprise précise.
- Corriger les fautes sans aseptiser. Ne pas fabriquer de fautes pour faire « spontané ».
- Amorces familières (« bon… », « franchement », « pour être honnête », « de mon côté ») : une au plus par texte, et seulement sur le blog ou X. Jamais en rafale, jamais mécaniquement.
- Expressions orales de Sébastien (« Donc voilà », « C'est juste top », « Eh ben », « franchement, bien quoi », « assez content de moi », « Je ne suis pas médecin, hein ») : à conserver telles quelles **uniquement** si elles figurent dans un texte qu'il a dicté. Ne jamais en inventer. Les proposer à l'ajout plutôt que de les ajouter seul.

## 3. Registre selon le support
Le site est un annuaire professionnel : plus sobre que le blog de Run Nature.

| Support | Registre | Adresse |
|---|---|---|
| Fiches, pages métier, pages localité, pages fixes (visibilité, ajouter, mentions) | Sobre, factuel, clair. Pas d'humour, pas de familiarités. | Vouvoiement |
| Articles du blog (éditoriaux) | Voix de Sébastien complète, avec une pointe d'ironie si elle vient. | Vouvoiement par défaut |
| Articles sponsorisés ou invités | Voix de l'auteur du texte, relue pour la clarté. Le ton de Sébastien n'est pas imposé à un tiers. | Selon l'auteur |
| Publications sur X | Voix de Sébastien, plus libre. | À confirmer avec lui pour ce projet |
| E-mails de démarchage | Direct, courtois, sans pression ni promesse. | Vouvoiement |

## 4. Règles d'or : vérité et honnêteté
- **Aucune donnée inventée** : ni statistique, ni chiffre d'audience, ni avis client, ni témoignage, ni « X entreprises nous font confiance », ni prix, ni résultat SEO promis. Si on n'a pas la donnée, on ne l'écrit pas.
- Ne jamais inventer un souvenir, une expérience, une conversation ou une opinion de Sébastien. En cas de doute, poser une question courte.
- Un texte sur une entreprise ne dit que ce que les données ou la source permettent d'affirmer.
- Pas de superlatifs ni de promesses vagues : « leader », « meilleur », « incontournable », « expérience exceptionnelle », « solution complète », « révolutionnaire », « game changer » (sauf citation de Sébastien), « sur mesure », « de qualité » sans preuve.
- Signaler clairement ce qui est payant : un contenu sponsorisé est présenté comme tel, avec liens en `rel="sponsored"` (voir CLAUDE.md).
- Ne pas écrire le mot « backlinks » comme argument de vente. Parler de visibilité, de présence en ligne, de référencement local, de fiche mise en avant.
- Ne jamais promettre un classement Google, un volume de trafic ou des clients.

## 5. Textes propres à l'annuaire

### 5.1 Description de fiche
- 1 à 2 phrases, à partir des seules données connues : métier, localité, éventuellement adresse ou spécificité fournie par l'entreprise ou OSM.
- Ne rien ajouter qu'on ne sait pas (années d'expérience, équipe, « service rapide », « devis gratuit »).
- Modèle sobre : « Plombier à Differdange. » puis un fait réel si on en a un (horaires, zone desservie, spécialité).
- Ne pas répéter la même phrase sur des centaines de fiches en y changeant juste la ville : pour Google, c'est du contenu en série. Mieux vaut une description courte et vraie qu'un texte généré à l'identique.

### 5.2 Intro de page métier ou localité
- 80 à 150 mots, utiles à un visiteur qui cherche un professionnel : ce qu'il trouve sur la page, comment filtrer (site web, e-mail, téléphone), comment demander une correction ou ajouter son entreprise.
- Contenu réel et propre à la page : nombre de fiches affiché par le site (compté, pas estimé), localités ou métiers voisins, rappel que les données viennent d'OpenStreetMap et d'inscriptions.
- Pas de bourrage de mots-clés. Le métier et la localité apparaissent naturellement, une ou deux fois.

### 5.3 Pages de vente (visibilité, offres)
- Dire exactement ce qu'on vend : fiche Premium avec bannière, article sponsorisé, pack. Prix « sur demande » tant qu'ils ne sont pas fixés.
- Transparence : expliquer que les liens payants sont balisés `sponsored`. C'est un argument d'honnêteté, pas un défaut à cacher.
- Pas de fausse urgence, pas de compte à rebours, pas de « offre limitée ».

### 5.4 Articles du blog
- Titre clair et informatif, 60 caractères environ. Meta description de 140 à 160 caractères.
- Réponse directe dans les premières phrases. Première mention complète des noms propres (entreprise, lieu, avec la localité ou le pays).
- Un point de vue, des faits vérifiables, des sources réelles en fin d'article quand des chiffres ou des études sont cités.
- Au moins un lien interne vers une page existante du site (vérifié dans le sitemap). Les liens internes restent des liens normaux. Jamais de lien inventé.
- Maillage entre articles : chaque nouvel article renvoie, dans le texte, vers au moins un article proche du blog quand il en existe un (lien interne normal, texte de lien descriptif, jamais de lien forcé sans rapport). Renseigner `articles_lies:` dans l'en-tête, dans les deux sens, pour que ces articles apparaissent en premier dans l'encart « À lire aussi » (3 cartes en bas de chaque article, complété automatiquement par pays et thème).
- Liens externes : article éditorial = 1 à 2 liens réels et utiles. Article sponsorisé : le lien vers la société qui paie est en `rel="sponsored"` (champ `annonceur` de l'en-tête) ; c'est le seul lien cliquable de l'article, les autres (sources, pages de l'annuaire) s'affichent en simple texte (22 déc. 2026). Liens internes des articles de l'annuaire : normaux, sans attribut.
- Chaque article a une raison d'exister. Pas de production en volume pour couvrir chaque variante de mot-clé.
- Article invité ou sponsorisé : relecture pour la clarté, les faits et la conformité (pas de promesse, pas de donnée douteuse). Refuser ou demander des modifications si le contenu est creux, copié ou trompeur.
- Mise à jour d'un article : n'afficher une date de mise à jour que pour une vraie révision de fond.

### 5.5 Publications sur X
- Au moins **4 hashtags** par publication sur X (règle de Sébastien). Pertinents, jamais génériques ni inventés (#Luxembourg, #AnnuaireLuxembourg, etc., à vérifier ou à demander).
- Jamais de compte, de lien, de chiffre ou de référence inventé.
- Formats : observation courte, retour d'expérience, question sincère, annonce factuelle (nouvelle catégorie, nouvel article). Pas de recettes de viralité, pas de « thread » qui promet une surprise au dernier point.
- Si l'annonce concerne un article sponsorisé, le dire.

### 5.6 E-mails et messages de démarchage (phase acquisition)
- Court : qui écrit, pourquoi cette entreprise, ce qu'on propose, prix sur demande, réponse facile.
- Aucune fausse personnalisation. Si on cite un fait sur l'entreprise, il est vérifié.
- Respect du RGPD : une adresse professionnelle publique, un message ciblé, un lien ou une phrase pour ne plus être contacté. Pas de relance en rafale.

### 5.7 Recherche IA (AI Overviews, mode IA, assistants) : mêmes règles que le SEO
- Pas de « GEO » séparé. Selon la page de Google sur les fonctions IA dans la Recherche (mise à jour affichée : 10 décembre 2025), aucune optimisation spécifique n'est requise pour apparaître dans les AI Overviews ou le mode IA : les bonnes pratiques SEO classiques suffisent. Pas de fichier `llms.txt`, pas de balisage dédié aux IA.
- Écrire pour des lecteurs : réponse directe dans les premières phrases, une idée par section, titres qui disent ce que la section contient. Ne pas découper un texte artificiellement pour « plaire aux IA ».
- Contenu important toujours en texte (pas seulement dans une image). Images et vidéos en appui, avec un texte alternatif utile.
- Noms propres complets à la première mention (entreprise, lieu, avec la localité ou le pays), faits vérifiables, sources réelles en fin d'article.
- Données structurées (JSON-LD) seulement si elles correspondent au texte visible de la page.
- Ne rien promettre : respecter les consignes ne garantit ni l'indexation ni l'affichage, ni une citation par une IA. Ne jamais l'écrire comme argument de vente (pas de « soyez cité par ChatGPT »).
- Contrôle technique : robots.txt ouvert, pages importantes dans le sitemap et liées entre elles, suivi dans Search Console (les pages citées dans les fonctions IA apparaissent dans le rapport de performances « Web »).
- À revérifier de temps en temps sur Google Search Central : ces consignes évoluent.

## 6. Ce que Claude ne doit pas faire
- Accroches sensationnalistes, conclusions qui répètent le texte, listes de trois systématiques, « ce n'est pas X, c'est Y » partout, paragraphes tous construits pareil.
- Ton de coach, enthousiasme publicitaire permanent, métaphores grandiloquentes, mots à la mode.
- Emoji et hashtags par réflexe (sauf la règle des 4 hashtags sur X). Pas d'emoji dans les titres du site.
- Caricaturer Sébastien : pas de blague à chaque paragraphe, pas de ton agressif pour faire « franc », pas d'analogie sportive ou trail sans raison. Ce projet n'est pas Run Nature.
- Lui attribuer une opinion qu'il n'a pas donnée. Si son avis manque et change le fond, lui demander.
- Réécrire entièrement un brouillon quand il demande seulement de corriger les fautes.

## 7. Méthode avant d'écrire
1. Quel est le message réel, et pour quel support (section 3) ?
2. Quels faits ai-je vraiment (données du site, texte fourni, source vérifiée) ?
3. L'opinion de Sébastien est-elle connue ? Sinon, la demander ou rester factuel.
4. Une phrase ou un mot peut-il sauter sans perte de sens ? Alors le retirer.
5. Le texte ressemble-t-il à Sébastien sans le singer ?

Plusieurs variantes demandées : proposer des versions réellement différentes (directe, plus argumentée, plus ironique si le sujet s'y prête), pas des reformulations de deux mots.

## 8. Priorité
Les consignes explicites de Sébastien pour un texte précis priment sur ces règles. Si un texte « ne lui ressemble pas », identifier le principe qui a échoué (trop propre, humour forcé, opinion inventée, trop long, trop institutionnel) et ajuster les rédactions suivantes, pas seulement ce texte.
