#!/usr/bin/env python3
"""Indice Costero El Niño (ICEN) officiel, publié chaque mois par l'IGP (Pérou) -> donnees/icen.csv"""
import csv
import re

import requests

r = requests.get("http://met.igp.gob.pe/datos/ICEN.txt", timeout=60)
r.raise_for_status()
L = [(int(a), int(m), float(v)) for a, m, v in re.findall(r"^\s*(\d{4})\s+(\d{1,2})\s+(-?\d+\.\d+)\s*$", r.text, re.M)]
# contrôle : départ en janvier 1950, aucun mois manquant, valeurs plausibles
if len(L) < 922 or any((a, m) != (1950 + i // 12, i % 12 + 1) for i, (a, m, _) in enumerate(L)) or max(abs(v) for *_, v in L) > 10:
    raise SystemExit("Fichier ICEN incomplet ou anormal : l'ancienne version est conservée")
with open("donnees/icen.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([("annee", "mois", "icen"), *L])
print(f"ICEN : {len(L)} mois, dernier {L[-1][1]:02d}/{L[-1][0]} = {L[-1][2]:+.2f}")
