#!/usr/bin/env python3
"""Indice relatif (RONI) en trois graphiques, français et espagnol : hebdomadaire officiel, RONI officiel depuis 1950, quotidien calculé ici."""
import csv
import datetime as dt
import json

import matplotlib.pyplot as plt
import numpy as np

from images import GRIS, NOIR, TEXTES, nombre
from signature import signer

T = {
    "fr": dict(h_titre="El Niño 2026-27 : l'indice relatif face à 1982, 1997 et 2015",
               h_sous="Anomalie relative hebdomadaire, zone Niño 3.4, semaine centrée sur le {}",
               annee1="1re année", annee2="Année suivante", source="Source : NOAA CPC",
               r_titre="El Niño et La Niña : l'indice relatif RONI depuis 1950",
               r_sous="Zone Niño 3.4, moyenne sur trois mois, jusqu'à {}",
               q_titre="El Niño 2026-27 : indice classique et indice relatif",
               q_sous="Zone Niño 3.4, valeurs quotidiennes au {}",
               classique="Anomalie classique", relatif="Anomalie relative (sans le réchauffement des tropiques)",
               q_source="Source : NOAA OISST v2.1, indice relatif calculé d'après la méthode NOAA"),
    "es": dict(h_titre="El Niño 2026-27: el índice relativo frente a 1982, 1997 y 2015",
               h_sous="Anomalía relativa semanal, región Niño 3.4, semana centrada en el {}",
               annee1="Primer año", annee2="Año siguiente", source="Fuente: NOAA CPC",
               r_titre="El Niño y La Niña: el índice relativo RONI desde 1950",
               r_sous="Región Niño 3.4, promedio de tres meses, hasta {}",
               q_titre="El Niño 2026-27: índice clásico e índice relativo",
               q_sous="Región Niño 3.4, valores diarios al {}",
               classique="Anomalía clásica", relatif="Anomalía relativa (sin el calentamiento de los trópicos)",
               q_source="Fuente: NOAA OISST v2.1, índice relativo calculado según el método de la NOAA"),
}
EPISODES = ((1982, "#2a78d6", 2.2), (1997, "#1b9e77", 2.2), (2015, "#8a5cd1", 2.2), (2026, "#e34a1c", 4))


def degres(v, unite=True):
    return ("0" if v == 0 else f"{v:+d}".replace("-", "−")) + (" °C" if unite else "")


def cadre(langue, titre, sous, source):
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.055, .17, .915, .65])
    ax.grid(axis="y", color="#e3e3e3")
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=14, colors="#555", pad=8)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.text(.03, .925, titre, fontsize=25, fontweight="bold", color=NOIR)
    fig.text(.03, .872, sous, fontsize=16, color=GRIS)
    fig.text(.97, .062, source, ha="right", fontsize=15, fontweight="bold", color=NOIR)
    signer(fig, .97, .027, TEXTES[langue]["signature"], ha="right", fontsize=15, fontweight="bold", color=NOIR)
    return fig, ax


def axe_episode(ax, langue):
    """De janvier (année 1) à juin (année 2)."""
    d = [(dt.date(2026 + m // 12, m % 12 + 1, 1) - dt.date(2026, 1, 1)).days for m in range(19)]
    ax.set_xlim(0, d[-1])
    ax.set_xticks([(a + b) / 2 for a, b in zip(d, d[1:])], [x[:1].upper() for x in (TEXTES[langue]["mois"] * 2)[:18]])
    ax.axvline(d[12], color="#bbb", lw=1.2, ls=(0, (4, 3)), zorder=1)
    ax.axhline(0, color="#888", lw=1.2, zorder=2)
    return d


def fin_de_courbe(ax, x, y, c, texte):
    ax.plot(x, y, "o", ms=12, color=c, mec="white", mew=2, zorder=6)
    ax.annotate(texte, (x, y), xytext=(16, 0), textcoords="offset points", va="center", fontsize=20, fontweight="bold", color=c,
                zorder=7, bbox=dict(fc="white", ec="none", alpha=.85, pad=2))


def hebdo(langue):
    with open("donnees/relatif_hebdo.csv", encoding="utf-8") as f:
        H = [(dt.date.fromisoformat(r["semaine"]), float(r["nino34"])) for r in csv.DictReader(f)]
    t = T[langue]
    fig, ax = cadre(langue, t["h_titre"], t["h_sous"].format(TEXTES[langue]["date"](H[-1][0])), t["source"])
    d, tout = axe_episode(ax, langue), []
    for an, c, w in EPISODES:
        S = [((j - dt.date(an, 1, 1)).days, v) for j, v in H if dt.date(an, 1, 1) <= j <= dt.date(an + 1, 6, 30)]
        tout += [v for _, v in S]
        ax.plot(*zip(*S), color=c, lw=w, zorder=5 if an == 2026 else 3, label=f"{an}-{(an + 1) % 100:02d}" + (f" : {nombre(S[-1][1], 1, True)} °C" if an == 2026 else ""), solid_capstyle="round")
        if an == 2026:
            ax.plot(*S[-1], "o", ms=12, color=c, mec="white", mew=2, zorder=6)
    for x, a in ((d[12] / 2, t["annee1"]), ((d[12] + d[18]) / 2, t["annee2"])):
        ax.text(x, -.105, a, transform=ax.get_xaxis_transform(), ha="center", fontsize=14, color=GRIS)
    bas, haut = min(-2, int(np.floor(min(tout)))), max(3, int(np.ceil(max(tout) + .1)))
    ax.set_ylim(bas, haut)
    ax.set_yticks(range(bas, haut + 1), [degres(v) for v in range(bas, haut + 1)])
    h, l = ax.get_legend_handles_labels()
    leg = ax.legend(h[::-1], l[::-1], loc="upper left", frameon=False, fontsize=16, handlelength=1.6)
    leg.get_texts()[0].set(fontweight="bold", color="#e34a1c", fontsize=20)
    fig.savefig(f"images/roni_hebdo_{langue}.png")
    plt.close(fig)


def historique(langue):
    with open("donnees/roni.csv", encoding="utf-8") as f:
        S = [(int(r["annee"]) + (int(r["mois_central"]) - .5) / 12, float(r["roni"]), int(r["annee"]), int(r["mois_central"])) for r in csv.DictReader(f)]
    t, mois, der = T[langue], TEXTES[langue]["mois"], S[-1]
    x, y = np.array([s[0] for s in S]), np.array([s[1] for s in S])
    # le dernier mois compris dans la moyenne est celui qui suit le mois central
    fin = f"{mois[der[3] % 12]} {'de ' if langue == 'es' else ''}{der[2] + der[3] // 12}"
    fig, ax = cadre(langue, t["r_titre"], t["r_sous"].format(fin), t["source"])
    ax.fill_between(x, y, 0, where=y >= 0, interpolate=True, color="#e34a1c", lw=0)
    ax.fill_between(x, y, 0, where=y <= 0, interpolate=True, color="#4a90c9", lw=0)
    ax.axhline(0, color="#888", lw=1.2)
    # le pic de chacun des grands épisodes, puis la dernière valeur
    for a in (1957, 1965, 1972, 1982, 1991, 1997, 2015, 2023):
        p = max((s for s in S if a <= s[0] < a + 1.5), key=lambda s: s[1])
        ax.annotate(f"{a}-{(a + 1) % 100:02d}\n{nombre(p[1], 2, True)}", p[:2], xytext=(0, 8), textcoords="offset points", ha="center", va="bottom",
                    fontsize=14, color=NOIR, linespacing=1.25)
    ax.annotate(f"{der[2]}\n{nombre(der[1], 2, True)}", der[:2], xytext=(0, 8), textcoords="offset points", ha="center", va="bottom", fontsize=17,
                fontweight="bold", color=NOIR, linespacing=1.25)
    bas, haut = int(np.floor(y.min())), int(np.ceil(y.max() + .5))
    ax.set_xlim(1950, der[0] + 2)
    ax.set_ylim(bas, haut)
    ax.set_xticks(range(1950, der[2] + 1, 10))
    ax.set_yticks(range(bas, haut + 1), [degres(v) for v in range(bas, haut + 1)])
    fig.savefig(f"images/roni_{langue}.png")
    plt.close(fig)


def relatif():
    """{date: (classique, relatif)} : anomalie de la zone moins celle des tropiques, fois le coefficient du mois (interpolé de jour en jour)."""
    F = json.load(open("carto/facteurs_relatif.json"))
    R = {}
    with open("donnees/nino34.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["anom_relative"]:
                d = dt.date.fromisoformat(r["date"])
                x = d.month - 1 + (d.day - .5) / 30.4 - .5
                i = int(np.floor(x))
                R[d] = (float(r["anom_zone"]), float(r["anom_relative"]) * (F[i % 12] * (1 - x + i) + F[(i + 1) % 12] * (x - i)))
    with open("donnees/nino34_relatif.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("date", "anomalie_classique", "anomalie_relative_calculee")] + [(d, f"{a:.2f}", f"{b:.2f}") for d, (a, b) in sorted(R.items())])
    return R


def quotidien(R, langue):
    t, debut = T[langue], dt.date(2026, 1, 1)
    J = [d for d in sorted(R) if debut <= d <= dt.date(2027, 6, 30)]
    x, a, b = [(d - debut).days for d in J], np.array([R[d][0] for d in J]), np.array([R[d][1] for d in J])
    fig, ax = cadre(langue, t["q_titre"], t["q_sous"].format(TEXTES[langue]["date"](J[-1])), t["q_source"])
    d = axe_episode(ax, langue)
    ax.fill_between(x, a, b, color="#8b97a3", alpha=.18, lw=0)
    for y, c, n in ((a, "#e34a1c", t["classique"]), (b, "#1f5fa8", t["relatif"])):
        ax.plot(x, y, color=c, lw=4, zorder=5, label=n, solid_capstyle="round")
        fin_de_courbe(ax, x[-1], y[-1], c, f"{nombre(y[-1], 2, True)} °C")
    for q, an in ((d[12] / 2, "2026"), ((d[12] + d[18]) / 2, "2027")):
        ax.text(q, -.105, an, transform=ax.get_xaxis_transform(), ha="center", fontsize=15, fontweight="bold", color=GRIS)
    bas, haut = int(np.floor(min(a.min(), b.min()))), int(np.ceil(max(a.max(), b.max()) + .1))
    ax.set_ylim(bas, haut)
    ax.set_yticks(range(bas, haut + 1), [degres(v) for v in range(bas, haut + 1)])
    leg = ax.legend(loc="upper left", frameon=False, fontsize=16, handlelength=1.6)
    for q in leg.get_texts():
        q.set_fontweight("bold")
    fig.savefig(f"images/roni_quotidien_{langue}.png")
    plt.close(fig)


if __name__ == "__main__":
    R = relatif()
    for langue in T:
        hebdo(langue)
        historique(langue)
        quotidien(R, langue)
    d = max(R)
    print(f"Indice relatif quotidien {d} : {R[d][1]:+.2f} (classique {R[d][0]:+.2f})")
