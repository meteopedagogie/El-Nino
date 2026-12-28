#!/usr/bin/env python3
"""Estimation quotidienne du prochain RONI, face aux records du même trimestre (calcul de la page, non officiel).

Les mois déjà publiés par la NOAA sont repris tels quels. Le mois en cours vient de notre série quotidienne, corrigée de 75 %
de son écart moyen avec la NOAA sur les trois mois précédents ; les jours manquants gardent le niveau des cinq derniers jours connus.
La marge (2 écarts types) vient du même calcul refait sur chaque année depuis 1982, avec le même nombre de jours connus.
"""
import calendar
import csv
import datetime as dt
import os

import matplotlib.pyplot as plt
import numpy as np

from images import GRIS, NOIR, TEXTES, nombre
from images_roni import cadre, relatif

T = {
    "fr": dict(titre="RONI {} : l'estimation face aux records", sous="Zone Niño 3.4, estimation au {}, marge de ± {} °C",
               est="{} (estimation)", record="Record tous\ntrimestres : {}", source="Source : NOAA CPC et OISST v2.1, estimation non officielle"),
    "es": dict(titre="RONI {}: la estimación frente a los récords", sous="Región Niño 3.4, estimación al {}, margen de ± {} °C",
               est="{} (estimación)", record="Récord de todos\nlos trimestres: {}", source="Fuente: NOAA CPC y OISST v2.1, estimación no oficial"),
}


def decale(a, m, k):
    n = a * 12 + m - 1 + k
    return n // 12, n % 12 + 1


def mois(V, a, m, fin):
    """Moyenne du mois avec les jours connus jusqu'à « fin » ; les autres gardent le niveau des cinq derniers jours connus."""
    jours = [dt.date(a, m, j) for j in range(1, calendar.monthrange(a, m)[1] + 1)]
    connus = [V[d] for d in jours if d <= fin and d in V]
    niveau = [V[d] for d in (fin - dt.timedelta(k) for k in range(5)) if d in V]
    if len(connus) < len(jours) and not niveau:
        return None
    return (sum(connus) + (len(jours) - len(connus)) * (np.mean(niveau) if niveau else 0)) / len(jours)


def estime(V, M, a, m, fin, n=3, poids=.75):
    """RONI estimé du trimestre centré sur (a, m) : deux mois officiels, puis le dernier calculé avec les données connues au jour « fin »."""
    d = decale(a, m, 1)
    avant = [decale(*d, -k) for k in range(1, n + 1)]
    x, notres = mois(V, *d, fin), [mois(V, *p, fin) for p in avant]
    if x is None or None in notres or any(p not in M for p in avant):
        return None
    ecart = np.mean([M[p] - q for p, q in zip(avant, notres)])
    return float((M[avant[0]] + M[avant[1]] + x + poids * ecart) / 3)


def periode(a, m):
    return f"{a}-{(a + 1) % 100:02d}" if m == 12 else f"{a - 1}-{a % 100:02d}" if m == 1 else str(a)


def calcul():
    V = {d: v[1] for d, v in relatif().items()}
    with open("donnees/roni.csv", encoding="utf-8") as f:
        R = {(int(r["annee"]), int(r["mois_central"])): float(r["roni"]) for r in csv.DictReader(f)}
    with open("donnees/roni_mensuel.csv", encoding="utf-8") as f:
        M = {(int(r["annee"]), int(r["mois"])): float(r["anomalie_relative"]) for r in csv.DictReader(f)}
    fin, (a, m) = max(V), decale(*max(R), 1)
    e, ecarts = estime(V, M, a, m, fin), []
    da, dm = decale(a, m, 1)
    reste = (dt.date(da, dm, calendar.monthrange(da, dm)[1]) - fin).days  # jours encore inconnus du trimestre
    for y in range(1982, a):
        ya, ym = decale(y, m, 1)
        f = dt.date(ya, ym, calendar.monthrange(ya, ym)[1]) - dt.timedelta(max(reste, 0))
        if (y, m) in R and decale(y, m, -2) >= (1982, 1) and (g := estime(V, M, y, m, f)) is not None:
            ecarts.append(g - R[y, m])
    ecarts = np.array(ecarts)
    return R, a, m, fin, e, 2 * float(np.sqrt(np.mean(ecarts ** 2))), ecarts


def dessine(langue, R, a, m, fin, e, marge):
    t, X = T[langue], TEXTES[langue]
    nom = "-".join(X["mois"][decale(a, m, k)[1] - 1] for k in (-1, 0, 1))
    nom = ("d'" if langue == "fr" and nom[0] in "ao" else "de ") + nom
    passe = sorted(((v, periode(*k), False) for k, v in R.items() if k[1] == m), reverse=True)[:5]
    L = sorted(passe + [(e, t["est"].format(periode(a, m)), True)])
    fig, ax = cadre(langue, t["titre"].format(nom), t["sous"].format(X["date"](fin), nombre(marge, 2)), t["source"])
    ax.set_position([.2, .17, .74, .63])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#e3e3e3")
    for i, (v, n, est) in enumerate(L):
        c = "#e34a1c" if est else "#7d8894"
        if est:
            ax.plot([v - marge, v + marge], [i, i], color=c, lw=16, alpha=.25, solid_capstyle="butt")
        ax.plot(v, i, "o", ms=20 if est else 15, color=c, mec="white", mew=2, zorder=5)
        ax.annotate(nombre(v, 2, True), (v, i), xytext=(0, 17), textcoords="offset points", ha="center", fontsize=20 if est else 16,
                    fontweight="bold", color=c if est else NOIR, bbox=dict(fc="white", ec="none", pad=1.5), zorder=4)
    r = max(R.values())
    ax.axvline(r, color=NOIR, lw=1.5, ls=(0, (4, 3)), zorder=1)
    ax.annotate(t["record"].format(nombre(r, 2, True)), (r, -.62), xytext=(10, 6), textcoords="offset points", fontsize=14, color=NOIR, linespacing=1.3)
    bas = np.floor((min(L[0][0], e - marge) - .05) * 10) / 10
    haut = np.ceil((max(r + .2, e + marge + .05)) * 10) / 10
    pas = .1 if haut - bas < 1.3 else .5
    g = np.arange(round(bas / pas), round(haut / pas) + 1) * pas
    ax.set_xlim(bas, haut)
    ax.set_xticks(g, [nombre(q, 1, True) + " °C" for q in g])
    ax.set_xlim(bas, haut)
    ax.set_ylim(-.65, len(L) - .3)
    ax.set_yticks(range(len(L)), [n for _, n, _ in L])
    for q, (_, _, est) in zip(ax.get_yticklabels(), L):
        q.set(fontsize=16, color="#e34a1c" if est else NOIR, fontweight="bold" if est else "normal")
    fig.savefig(f"images/roni_estimation_{langue}.png")
    plt.close(fig)


def journal(a, m, fin, e, marge):
    """Garde l'estimation de chaque jour, pour la comparer plus tard au chiffre officiel."""
    f, tete = "donnees/estimation_roni.csv", ["date", "annee", "mois_central", "estimation", "marge"]
    L = {}
    if os.path.exists(f):
        with open(f, encoding="utf-8") as h:
            L = {r["date"]: [r[c] for c in tete] for r in csv.DictReader(h)}
    L[str(fin)] = [str(fin), a, m, f"{e:.2f}", f"{marge:.2f}"]
    with open(f, "w", newline="", encoding="utf-8") as h:
        csv.writer(h).writerows([tete] + [L[d] for d in sorted(L)])


if __name__ == "__main__":
    R, a, m, fin, e, marge, ecarts = calcul()
    journal(a, m, fin, e, marge)
    for langue in T:
        dessine(langue, R, a, m, fin, e, marge)
    print(f"Estimation RONI {a}-{m:02d} au {fin} : {e:+.2f} ± {marge:.2f} ({len(ecarts)} années testées, pire écart {np.abs(ecarts).max():.2f})")
