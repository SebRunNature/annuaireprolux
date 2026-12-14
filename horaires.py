"""Lecture prudente des horaires d'une fiche, pour le badge « Ouvert maintenant » (14 déc. 2026).
Au moindre élément non reconnu (saison, commentaire, « sur rendez-vous »…), on ne renvoie rien."""
import re

JOURS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
_JETON = re.compile(r"\s*(?:(?P<plage>\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})|(?P<jour>Lun|Mar|Mer|Jeu|Ven|Sam|Dim)"
                    r"|(?P<ferie>jours fériés)|(?P<ferme>fermé|closed)|(?P<sep>,|et\b)|(?P<tiret>-))")


def _jetons(regle):
    pos, res = 0, []
    while pos < len(regle):
        m = _JETON.match(regle, pos)
        if not m:
            return None
        res.append((m.lastgroup, m.group(m.lastgroup)))
        pos = m.end()
    return res


def _minutes(plage):
    vals = []
    for h in plage.split("-"):
        hh, mm = (int(x) for x in h.strip().split(":"))
        if hh > 24 or mm > 59 or (hh == 24 and mm):
            return None
        vals.append(hh * 60 + mm)
    return vals if vals[0] != vals[1] and vals[0] < 1440 else None


def semaine(texte):
    """7 listes de [début, fin] en minutes (lundi d'abord), ou None si le texte n'est pas sûr."""
    jours_semaine = [[] for _ in JOURS]
    lu = False
    for regle in (r.strip() for r in (texte or "").split(";")):
        t = _jetons(regle)
        if not t:
            return None
        if t[0][0] == "ferie":      # règle propre aux jours fériés : le badge se tait ces jours-là
            continue
        i, n, de_cette_regle = 0, len(t), set()
        while i < n:
            jours = []
            while i < n and t[i][0] in ("jour", "ferie"):
                if t[i][0] == "jour":
                    d = JOURS.index(t[i][1])
                    if i + 2 < n and t[i + 1][0] == "tiret" and t[i + 2][0] == "jour":
                        f = JOURS.index(t[i + 2][1])
                        jours += [(d + k) % 7 for k in range((f - d) % 7 + 1)]
                        i += 2
                    else:
                        jours.append(d)
                i += 1
                if i + 1 < n and t[i][0] == "sep" and t[i + 1][0] in ("jour", "ferie"):
                    i += 1
            if not jours:
                return None
            plages = []
            if i < n and t[i][0] == "ferme":
                i += 1
            else:
                while i < n and t[i][0] == "plage":
                    p = _minutes(t[i][1])
                    if not p:
                        return None
                    plages.append(p)
                    i += 1
                    if i + 1 < n and t[i][0] == "sep" and t[i + 1][0] == "plage":
                        i += 1
                if not plages:
                    return None
            for j in jours:
                jours_semaine[j] = (jours_semaine[j] if j in de_cette_regle else []) + plages
                de_cette_regle.add(j)
            lu = True
            if i < n:
                if t[i][0] != "sep" or i + 1 >= n:
                    return None
                i += 1
    return jours_semaine if lu and any(jours_semaine) else None
