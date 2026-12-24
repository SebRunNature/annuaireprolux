"""Contrôle unique des sites liés : python3 verif.py urls.json resultats.json"""
import json, re, ssl, sys, html, socket, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
MOTS = re.compile(r"casino|\bpoker\b|\bslots?\b|betting|paris sportifs|gambling|jackpot|roulette|porn|escort|viagra|cialis|\bnon gamstop|domain (?:is )?for sale|domaine (?:est )?à vendre|buy this domain|parked|sedo|hugedomains|dan\.com|site suspendu|account suspended|this domain|slot gacor|togel|crypto", re.I)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36", "Accept": "text/html,*/*", "Accept-Language": "fr,en;q=0.8,de;q=0.6"}
def lire(u, ctx=None):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=15, context=ctx) as r:
        return r.status, r.geturl(), r.read(400000).decode(r.headers.get_content_charset() or "utf-8", "replace")
def un(u):
    o = {"url": u}
    for essai in (1, 2):
        try:
            try: st, fin, t = lire(u)
            except urllib.error.URLError as e:
                if not isinstance(getattr(e, "reason", None), ssl.SSLError): raise
                o["certificat"] = str(e.reason)[:120]
                st, fin, t = lire(u, ssl._create_unverified_context())
            m = re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)
            txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)))).strip()
            mots = {}
            for x in MOTS.findall(html.unescape(t)): mots[x.lower()] = mots.get(x.lower(), 0) + 1
            o.pop("erreur", None)
            o.update(statut=st, final=fin, titre=re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()[:160] if m else "", texte=txt[:200], long=len(txt), mots=mots)
            return o
        except urllib.error.HTTPError as e: o.update(statut=e.code, final=e.geturl()); return o
        except Exception as e:
            r = getattr(e, "reason", e)
            o["erreur"] = ("DNS " if isinstance(r, socket.gaierror) else "") + str(r)[:120]
    return o
if __name__ == "__main__":
    urls = json.load(open(sys.argv[1]))
    with ThreadPoolExecutor(60) as p: res = list(p.map(un, urls))
    json.dump(res, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
    print(len(res), sum("erreur" in r for r in res), "erreurs")
