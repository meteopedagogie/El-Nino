#!/usr/bin/env python3
"""
Température de surface de la mer JOURNALIÈRE moyennée sur une zone,
à partir des fichiers bruts NOAA OISST v2.1 (0,25°, depuis le 1er septembre 1981).

Installation (une seule fois) :
    pip install requests numpy netCDF4

Exemples :
    python oisst_zone.py --zone nino34 --debut 2026 --fin 2026 --sortie nino34.csv
    python oisst_zone.py --zone mediterranee --debut 2026-06-01 --fin 2026-08-31 --sortie med.csv
    python oisst_zone.py --bbox 43.3 48 -8 -1 --debut 2026 --fin 2026 --sortie gascogne.csv
    python oisst_zone.py --liste

--bbox : lat_min lat_max lon_min lon_max (Sud et Ouest en négatif).

Relancer la même commande complète le fichier : seuls les jours manquants et les
jours encore provisoires sont téléchargés. On peut donc interrompre (Ctrl+C) et reprendre.

Chaque jour pèse environ 1,5 Mo ; rien n'est conservé sur le disque sauf le CSV.

Si le CSV couvre toute la période 1991-2020, les anomalies sont ajoutées :
    anom_zone        zone moins sa moyenne 1991-2020 du même jour (lissée sur 5 jours)
    anom_tropiques   idem pour les tropiques (20°S-20°N)
    anom_relative    anom_zone - anom_tropiques, SANS le coefficient d'ajustement
                     de la NOAA : ce n'est donc pas le RONI.
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests
from netCDF4 import Dataset

URL = os.environ.get(
    "OISST_URL",
    "https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr",
)
PREMIER_JOUR = dt.date(1981, 9, 1)

# Une zone = une ou plusieurs boîtes sans recouvrement (lat_min, lat_max, lon_min, lon_max)
ZONES = {
    "nino34": [(-5, 5, -170, -120)],
    "nino12": [(-10, 0, -90, -80)],
    "nino3": [(-5, 5, -150, -90)],
    "nino4": [(-5, 5, 160, -150)],
    "tropiques": [(-20, 20, -180, 180)],
    "monde": [(-60, 60, -180, 180)],
    # Découpée pour exclure l'Atlantique et la mer Noire
    "mediterranee": [(35, 42, -5.5, 0), (30, 46, 0, 20), (30, 41, 20, 36.5)],
    "gascogne": [(43.3, 48, -8, -1)],
}


def masque(boites, lat, lon):
    """Mailles dont le centre est dans l'une des boîtes (gère le passage à 180°)."""
    m = np.zeros((lat.size, lon.size), bool)
    for la1, la2, lo1, lo2 in boites:
        en_lat = (lat > la1) & (lat < la2)
        if lo2 - lo1 >= 360:
            en_lon = np.ones(lon.size, bool)
        else:
            en_lon = ((lon - lo1) % 360) < ((lo2 - lo1) % 360)
        m |= en_lat[:, None] & en_lon[None, :]
    return m


def masque_tropiques(lat, lon):
    """Tropiques (20°S-20°N), une maille par degré : même échantillon que l'historique depuis 1982."""
    pas = (np.abs(lat % 1 - .125) < .01)[:, None] & (np.abs(lon % 1 - .125) < .01)[None, :]
    return masque(ZONES["tropiques"], lat, lon) & pas


def moyenne(sst, m, poids):
    """Moyenne pondérée par le cosinus de la latitude, terres exclues."""
    ok = m & ~np.ma.getmaskarray(sst)
    if not ok.any():
        return None
    return float((sst.data[ok] * poids[ok]).sum() / poids[ok].sum())


def telecharger(session, url, essais=4):
    """Contenu de l'URL, None si elle n'existe pas (404)."""
    for i in range(essais):
        try:
            r = session.get(url, timeout=60)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if i == essais - 1:
                raise
            time.sleep(2 ** (i + 1))


def fichiers_du_mois(session, an, mois):
    """{date: (nom, statut)} ; le fichier définitif l'emporte sur le provisoire."""
    page = telecharger(session, f"{URL}/{an}{mois:02d}/")
    res = {}
    if page is None:
        return res
    motif = r'href="(oisst-avhrr-v02r01\.(\d{8})(_preliminary)?\.nc)"'
    for nom, j, prov in re.findall(motif, page.decode("utf-8", "replace")):
        d = dt.datetime.strptime(j, "%Y%m%d").date()
        if not prov or d not in res:
            res[d] = (nom, "provisoire" if prov else "definitif")
    return res


def lire_jour(contenu, nom, boites):
    # À appeler depuis un seul fil : la bibliothèque netCDF ne supporte pas le parallélisme
    if contenu is None:
        raise RuntimeError("fichier introuvable")
    with Dataset(nom, memory=contenu) as nc:
        lat, lon = np.asarray(nc["lat"][:]), np.asarray(nc["lon"][:])
        sst = np.ma.masked_invalid(np.ma.squeeze(nc["sst"][:]).astype("f8"))
    poids = np.repeat(np.cos(np.radians(lat))[:, None], lon.size, axis=1)
    return (moyenne(sst, masque(boites, lat, lon), poids),
            moyenne(sst, masque_tropiques(lat, lon), poids))


def climatologie(donnees, col):
    """Moyenne 1991-2020 par jour calendaire, lissée sur 5 jours. None si incomplète."""
    jours = [d for d in donnees if 1991 <= d.year <= 2020 and donnees[d][col] is not None]
    if len(jours) < 10900:  # 10 958 jours au total
        return None
    par_jour = {}
    for d in jours:
        par_jour.setdefault((d.month, d.day), []).append(donnees[d][col])
    cles = sorted(par_jour)
    v = np.array([np.mean(par_jour[c]) for c in cles])
    lisse = sum(np.roll(v, k) for k in range(-2, 3)) / 5
    return dict(zip(cles, lisse))


def charger(chemin, nom_zone):
    if not os.path.exists(chemin):
        return {}
    with open(chemin, newline="", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        if f"sst_{nom_zone}" not in (lecteur.fieldnames or []):
            sys.exit(f"« {chemin} » existe déjà et contient une autre zone : changez --sortie.")
        nb = lambda x: float(x) if x else None
        return {dt.date.fromisoformat(l["date"]):
                (l["statut"], nb(l[f"sst_{nom_zone}"]), nb(l["sst_tropiques_ref"]))
                for l in lecteur}


def enregistrer(chemin, nom_zone, donnees, excel=False):
    cz, ct = climatologie(donnees, 1), climatologie(donnees, 2)
    anomalies = cz is not None
    entete = ["date", "statut", f"sst_{nom_zone}", "sst_tropiques_ref"]
    if anomalies:
        entete += ["anom_zone", "anom_tropiques", "anom_relative"]
    lignes = []
    for d in sorted(donnees):
        statut, z, t = donnees[d]
        valeurs = [z, t]
        if anomalies:
            az = None if z is None else z - cz[d.month, d.day]
            at = None if t is None or ct is None else t - ct[d.month, d.day]
            valeurs += [az, at, None if az is None or at is None else az - at]
        lignes.append([d.isoformat(), statut] + ["" if v is None else f"{v:.4f}" for v in valeurs])

    def ecrire(nom, sep, virgule, enc):
        with open(nom + ".tmp", "w", newline="", encoding=enc) as f:
            w = csv.writer(f, delimiter=sep)
            w.writerow(entete)
            for l in lignes:
                w.writerow(l[:2] + [x.replace(".", ",") for x in l[2:]] if virgule else l)
        os.replace(nom + ".tmp", nom)

    ecrire(chemin, ",", False, "utf-8")
    if excel:
        ecrire(os.path.splitext(chemin)[0] + "_excel.csv", ";", True, "utf-8-sig")
    return anomalies


def lire_date(texte, fin=False):
    if re.fullmatch(r"\d{4}", texte):
        return dt.date(int(texte), 12, 31) if fin else dt.date(int(texte), 1, 1)
    try:
        return dt.date.fromisoformat(texte)
    except ValueError:
        sys.exit(f"Date non comprise : {texte} (attendu : 2026 ou 2026-12-01)")


def main():
    p = argparse.ArgumentParser(description="SST journalière moyenne d'une zone (NOAA OISST v2.1)")
    p.add_argument("--zone", choices=sorted(ZONES), help="zone prédéfinie")
    p.add_argument("--bbox", nargs=4, type=float, metavar=("LAT_MIN", "LAT_MAX", "LON_MIN", "LON_MAX"))
    p.add_argument("--debut", default="1981", help="année ou date AAAA-MM-JJ")
    p.add_argument("--fin", default=str(dt.date.today().year), help="année ou date AAAA-MM-JJ")
    p.add_argument("--sortie", help="fichier CSV")
    p.add_argument("--excel", action="store_true", help="écrit aussi une version ; et virgule décimale")
    p.add_argument("--paralleles", type=int, default=4, help="téléchargements simultanés (1 à 8)")
    p.add_argument("--liste", action="store_true", help="affiche les zones prédéfinies")
    a = p.parse_args()

    if a.liste:
        for n, b in sorted(ZONES.items()):
            print(f"{n:14s}", " + ".join(f"lat {w}..{x}, lon {y}..{z}" for w, x, y, z in b))
        return
    if bool(a.zone) == bool(a.bbox):
        p.error("indiquez soit --zone, soit --bbox")
    if a.bbox:
        if not a.bbox[0] < a.bbox[1]:
            p.error("--bbox : LAT_MIN doit être inférieure à LAT_MAX")
        boites, nom_zone = [tuple(a.bbox)], "bbox_" + "_".join(f"{x:g}" for x in a.bbox)
    else:
        boites, nom_zone = ZONES[a.zone], a.zone
    sortie = a.sortie or f"oisst_{nom_zone}.csv"
    debut = max(lire_date(a.debut), PREMIER_JOUR)
    fin = min(lire_date(a.fin, fin=True), dt.date.today())
    if debut > fin:
        sys.exit("La période demandée est vide.")

    donnees = charger(sortie, nom_zone)
    session = requests.Session()
    session.headers["User-Agent"] = "oisst_zone.py"
    n = max(1, min(8, a.paralleles))
    session.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=n))
    echecs, nouveaux, coupure = [], 0, False
    try:
        with ThreadPoolExecutor(n) as pool:
            an, mois = debut.year, debut.month
            while (an, mois) <= (fin.year, fin.month):
                premier = dt.date(an, mois, 1)
                suivant = dt.date(an + mois // 12, mois % 12 + 1, 1)
                voulus = [premier + dt.timedelta(i) for i in range((suivant - premier).days)]
                voulus = [d for d in voulus if debut <= d <= fin
                          and (d not in donnees or donnees[d][0] == "provisoire")]
                if voulus:
                    dispo = fichiers_du_mois(session, an, mois)
                    # Un jour provisoire n'est repris que si le définitif est paru
                    voulus = [d for d in voulus if d in dispo
                              and not (d in donnees and dispo[d][1] == "provisoire")]
                    taches = {d: pool.submit(telecharger, session, f"{URL}/{d:%Y%m}/{dispo[d][0]}") for d in voulus}
                    for d, t in taches.items():
                        try:
                            donnees[d] = (dispo[d][1],) + lire_jour(t.result(), dispo[d][0], boites)
                            nouveaux += 1
                        except Exception as e:
                            echecs.append(d)
                            print(f"  {d} : échec ({e})", file=sys.stderr)
                    if voulus:
                        enregistrer(sortie, nom_zone, donnees)
                        print(f"{an}-{mois:02d} : {len(voulus)} jour(s) traité(s)", flush=True)
                an, mois = suivant.year, suivant.month
    except KeyboardInterrupt:
        print("\nInterrompu : relancez la même commande pour reprendre.")
    except requests.RequestException as e:
        coupure = True
        print(f"\nConnexion à la NOAA impossible : {e}\nRelancez la même commande pour reprendre.", file=sys.stderr)

    if not donnees:
        sys.exit("Aucune donnée récupérée.")
    anomalies = enregistrer(sortie, nom_zone, donnees, a.excel)
    dernier = max(donnees)
    statut, z, _ = donnees[dernier]
    print(f"\n{nouveaux} jour(s) ajouté(s) ou mis à jour, {len(donnees)} au total -> {sortie}")
    print(f"Dernier jour : {dernier} ({statut})" + (f", {z:.2f} °C" if z is not None else ""))
    if all(v[1] is None for v in donnees.values()):
        print("ATTENTION : aucune maille de mer dans cette zone. Vérifiez les coordonnées.")
    if not anomalies:
        print("Anomalies non calculées : il faut la période 1991-2020 complète dans le CSV.")
    if echecs:
        print(f"{len(echecs)} échec(s) : relancez la même commande pour les reprendre.")
    if coupure or echecs:
        sys.exit(1)


if __name__ == "__main__":
    main()
