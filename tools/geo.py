#!/usr/bin/env python3
"""Recalcule data/geo.json (position de chaque localité) à partir du CSV GeoNames des codes postaux du Luxembourg.
Source : https://github.com/zauberware/postal-codes-json-xml-csv (data/LU.zip). Usage : python3 -I tools/geo.py zipcodes.lu.csv
Les positions déjà présentes sont conservées (corrections manuelles comprises)."""
import csv, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def n(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode())


cp, pl = {}, {}
with open(sys.argv[1], encoding="utf-8") as f:
    for r in csv.DictReader(f):
        pt = (float(r["latitude"]), float(r["longitude"]))
        cp.setdefault(r["zipcode"][-4:], []).append(pt)
        pl.setdefault(n(r["place"]), []).append(pt)
med = lambda l: [round(sorted(p[i] for p in l)[len(l) // 2], 4) for i in (0, 1)]
fiches = json.load(open(os.path.join(ROOT, "data", "entreprises.json"), encoding="utf-8"))
chemin = os.path.join(ROOT, "data", "geo.json")
geo = json.load(open(chemin, encoding="utf-8"))
for v in sorted({e["ville"] for e in fiches} - set(geo)):
    pts = pl.get(n(v)) or [p for e in fiches if e["ville"] == v for p in cp.get(re.sub(r"\D", "", e.get("code_postal", ""))[-4:], [])]
    if pts:
        geo[v] = med(pts)
    else:
        print("Position inconnue :", v)
json.dump(dict(sorted(geo.items())), open(chemin, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
