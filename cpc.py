#!/usr/bin/env python3
"""Indices relatifs officiels de la NOAA (CPC) : RONI (3 mois) -> donnees/roni.csv, mensuel -> donnees/roni_mensuel.csv, hebdomadaire -> donnees/relatif_hebdo.csv"""
import csv
import datetime as dt
import re

import requests

URL = "https://www.cpc.ncep.noaa.gov/data/indices/"
SAISONS = "DJF JFM FMA MAM AMJ MJJ JJA JAS ASO SON OND NDJ".split()


def roni(texte):
    L = [(int(a), SAISONS.index(s) + 1, float(v)) for s, a, v in re.findall(r"^\s*([A-Z]{3})\s+(\d{4})\s+(-?\d+\.\d+)\s*$", texte, re.M)]
    if len(L) < 921 or any((a, m) != (1950 + i // 12, i % 12 + 1) for i, (a, m, _) in enumerate(L)) or max(abs(v) for *_, v in L) > 6:
        raise SystemExit("Fichier RONI incomplet ou anormal : l'ancienne version est conservée")
    return L


def mensuel(texte):
    L = [(int(a), int(m), float(v)) for a, m, v in re.findall(r"^\s*(\d{4})\s+(\d+)\s+(-?\d+\.\d+)\s*$", texte, re.M)]
    if len(L) < 924 or any((a, m) != (1949 + (i + 11) // 12, (i + 11) % 12 + 1) for i, (a, m, _) in enumerate(L)) or max(abs(v) for *_, v in L) > 6:
        raise SystemExit("Fichier mensuel incomplet ou anormal : l'ancienne version est conservée")
    return L


def hebdo(texte):
    L = []
    for d, reste in re.findall(r"^\s*(\d{2}[A-Z]{3}\d{4})\s+(.+?)\s*$", texte, re.M):
        # les nombres négatifs peuvent être collés aux précédents
        v = [float(x) for x in re.findall(r"-?\d+\.\d", reste)]
        if len(v) != 4:
            raise SystemExit(f"Ligne hebdomadaire non comprise : {d} {reste}")
        L.append((dt.datetime.strptime(d.title(), "%d%b%Y").date(), *v))
    if len(L) < 2363 or any((b[0] - a[0]).days != 7 for a, b in zip(L, L[1:])) or max(abs(x) for l in L for x in l[1:]) > 10:
        raise SystemExit("Fichier hebdomadaire incomplet ou anormal : l'ancienne version est conservée")
    return L


def ecrire(chemin, entete, lignes):
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([entete, *lignes])


if __name__ == "__main__":
    T = []
    for nom in ("RONI.ascii.txt", "rel_wksst9120.txt", "Rnino34.ascii.txt"):
        r = requests.get(URL + nom, timeout=60)
        r.raise_for_status()
        T.append(r.text)
    R, H, M = roni(T[0]), hebdo(T[1]), mensuel(T[2])
    ecrire("donnees/roni.csv", ("annee", "mois_central", "roni"), R)
    ecrire("donnees/roni_mensuel.csv", ("annee", "mois", "anomalie_relative"), M)
    ecrire("donnees/relatif_hebdo.csv", ("semaine", "nino12", "nino3", "nino34", "nino4"), H)
    print(f"RONI : {SAISONS[R[-1][1] - 1]} {R[-1][0]} = {R[-1][2]:+.2f} ; semaine du {H[-1][0]} : Niño 3.4 {H[-1][3]:+.1f}")
