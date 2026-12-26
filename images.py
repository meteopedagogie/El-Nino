#!/usr/bin/env python3
"""Images quotidiennes El Niño : courbe (images/courbe.png) et carte (images/carte.png)."""
import csv
import datetime as dt
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager as fm
from matplotlib.collections import PolyCollection
from matplotlib.colors import BoundaryNorm, ListedColormap
from netCDF4 import Dataset

from oisst_zone import fichiers_du_mois, telecharger, URL
import requests

for p in ("Regular", "Bold"):
    fm.fontManager.addfont(f"polices/Inter-{p}.otf")
plt.rcParams["font.family"] = "Inter"
NOIR, GRIS = "#1a1a1a", "#666666"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
SOURCE, SIGNATURE = "Source : NOAA OISST v2.1", "Réalisation : @MeteoPedagogie"


def date_fr(d):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def nombre(x, n=1, signe=False):
    return (f"{x:+.{n}f}" if signe else f"{x:.{n}f}").replace(".", ",").replace("-", "−")


def habillage(fig, titre, sous_titre):
    fig.text(.03, .925, titre, fontsize=25, fontweight="bold", color=NOIR)
    fig.text(.03, .872, sous_titre, fontsize=16, color=GRIS)
    for y, t in ((.062, SOURCE), (.027, SIGNATURE)):
        fig.text(.97, y, t, ha="right", fontsize=15, fontweight="bold", color=NOIR)


def lire():
    with open("donnees/nino34.csv", encoding="utf-8") as f:
        return {dt.date.fromisoformat(r["date"]): (float(r["sst_nino34"]), float(r["anom_zone"]), r["statut"])
                for r in csv.DictReader(f) if r["sst_nino34"] and r["anom_zone"]}


def courbe(D):
    """Épisodes alignés de janvier (année 1) à juin (année 2)."""
    dernier = max(D)
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.055, .17, .915, .65])
    ax.axhline(0, color="#888", lw=1.2, zorder=2)
    haut = 0
    for an, c, w in ((1982, "#2a78d6", 2), (1997, "#1b9e77", 2), (2015, "#8a5cd1", 2), (2026, "#e34a1c", 4)):
        S = [((d - dt.date(an, 1, 1)).days, *D[d][1:]) for d in sorted(D)
             if dt.date(an, 1, 1) <= d <= dt.date(an + 1, 6, 30)]
        haut = max(haut, max(s[1] for s in S))
        ax.plot([s[0] for s in S], [s[1] for s in S], color=c, lw=w, zorder=5 if an == 2026 else 3,
                label=f"{an}-{(an + 1) % 100:02d}", solid_capstyle="round")
        if an == 2026:
            ax.plot(S[-1][0], S[-1][1], "o", ms=12, color=c, mec="white", mew=2, zorder=6)
            ax.annotate(f"{nombre(S[-1][1], 1, True)} °C", S[-1][:2], xytext=(16, 0), va="center",
                        textcoords="offset points", fontsize=20, fontweight="bold", color=NOIR, zorder=7,
                        bbox=dict(fc="white", ec="none", pad=3))
    debuts = [(dt.date(2026 + m // 12, m % 12 + 1, 1) - dt.date(2026, 1, 1)).days for m in range(19)]
    ax.set_xlim(0, debuts[-1])
    ax.set_xticks([(a + b) / 2 for a, b in zip(debuts, debuts[1:])])
    ax.set_xticklabels([x[:1].upper() for x in (MOIS * 2)[:18]])
    ax.axvline(debuts[12], color="#bbb", lw=1.2, ls=(0, (4, 3)), zorder=1)
    for x, t in ((debuts[12] / 2, "1re année"), ((debuts[12] + debuts[18]) / 2, "Année suivante")):
        ax.text(x, -.105, t, transform=ax.get_xaxis_transform(), ha="center", fontsize=14, color=GRIS)
    top = max(4, int(np.ceil(haut + .2)))
    ax.set_ylim(-2, top)
    ax.set_yticks(range(-2, top + 1))
    ax.set_yticklabels([("0" if v == 0 else f"{v:+d}".replace("-", "−")) + (" °C" if v == top else "")
                        for v in range(-2, top + 1)])
    ax.grid(axis="y", color="#e3e3e3")
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=14, colors="#555", pad=8)
    for s in ax.spines.values():
        s.set_visible(False)
    h, l = ax.get_legend_handles_labels()
    leg = ax.legend(h[::-1], l[::-1], loc="upper left", frameon=False, fontsize=16, handlelength=1.6)
    leg.get_texts()[0].set_fontweight("bold")
    habillage(fig, "El Niño 2026-27 face aux épisodes de 1982, 1997 et 2015",
              f"Anomalie quotidienne de la température de la mer, zone Niño 3.4 (réf. 1991-2020), au {date_fr(dernier)}")
    fig.savefig("images/courbe.png")
    plt.close(fig)


def climatologie(clim, d):
    """Moyenne 1991-2020 du jour, interpolée entre les points tous les 10 jours."""
    j = (dt.date(2001, d.month, min(d.day, 28) if d.month == 2 else d.day) - dt.date(2001, 1, 1)).days
    J, S = clim["jour"].astype(float), clim["sst"]
    J = np.r_[J[-1] - 365, J, J[0] + 365]
    k = np.searchsorted(J, j, side="right") - 1
    a = (j - J[k]) / (J[k + 1] - J[k])
    n = len(S)
    x, y = S[(k - 1) % n].astype(float), S[k % n].astype(float)
    return np.where((x < -9000) | (y < -9000), np.nan, (x * (1 - a) + y * a) / 100)


def carte(D):
    dernier = max(D)
    local = os.environ.get("JOUR_NC")
    if local:
        contenu = open(local, "rb").read()
    else:
        s = requests.Session()
        contenu = telecharger(s, f"{URL}/{dernier:%Y%m}/{fichiers_du_mois(s, dernier.year, dernier.month)[dernier][0]}")
    clim = np.load("carto/clim_pacifique.npz")
    lat, lon = clim["lat"], clim["lon"]
    with Dataset("jour.nc", memory=contenu) as nc:
        la, lo = np.asarray(nc["lat"][:]), np.asarray(nc["lon"][:])
        i, j = np.searchsorted(la, lat[0] - .01), np.searchsorted(lo, lon[0] - .01)
        sst = np.ma.filled(np.ma.squeeze(nc["sst"][:]).astype("f8"), np.nan)[i:i + lat.size, j:j + lon.size]
        assert np.allclose(la[i:i + lat.size], lat) and np.allclose(lo[j:j + lon.size], lon)
    A = sst - climatologie(clim, dernier)
    zone = (abs(lat) < 5)[:, None] & ((lon > 190) & (lon < 240))[None]
    controle = float(np.nanmean(A[zone]))
    print(f"Controle Nino 3.4 : carte {controle:.2f}, serie {D[dernier][1]:.2f}")
    if abs(controle - D[dernier][1]) > .25:
        raise SystemExit("La carte ne correspond pas à la série : image non publiée.")

    bornes = [-5, -4, -3, -2, -1, -.5, .5, 1, 2, 3, 4, 5]
    couleurs = ["#08306b", "#1f5fa8", "#4a90c9", "#8dbfe0", "#b9d7ea", "#dceaf3", "#f4f4f2",
                "#fde3c0", "#fbbd80", "#f28a48", "#dd4a2b", "#a50f15", "#5b0010"]
    cmap = ListedColormap(couleurs[1:-1]).with_extremes(under=couleurs[0], over=couleurs[-1])
    norm = BoundaryNorm(bornes, len(couleurs) - 2)
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.03, .235, .94, .60])
    bord = lambda v: np.r_[v - .125, v[-1] + .125]
    im = ax.pcolormesh(bord(lon), bord(lat), np.ma.masked_invalid(A), cmap=cmap, norm=norm, rasterized=True)
    ax.set_facecolor("#dcdcd6")
    ax.add_collection(PolyCollection([np.array(p) for p in json.load(open("carto/terres.json"))],
                                     facecolor="#dcdcd6", edgecolor="#777", linewidth=.7, zorder=3))
    ax.add_patch(plt.Rectangle((190, -5), 50, 10, fill=False, ec=NOIR, lw=2.5, zorder=5))
    ax.text(191, 6, f"Niño 3.4 : {nombre(D[dernier][1], 1, True)} °C", fontsize=19, fontweight="bold", color=NOIR, zorder=6,
            bbox=dict(fc="white", ec="none", alpha=.85, pad=4), va="bottom")
    for x, y, t in ((134, -25, "Australie"), (285.5, -9, "Pérou"), (257.5, 24, "Mexique")):
        ax.text(x, y, t, fontsize=14, color="#444", ha="center", va="center", zorder=6)
    ax.set_xlim(120, 290)
    ax.set_ylim(-30, 30)
    ax.set_aspect("auto")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color("#999")
    cb = fig.colorbar(im, cax=fig.add_axes([.03, .155, .60, .03]), orientation="horizontal", ticks=bornes, extend="both")
    cb.ax.set_xticklabels([nombre(b, 1 if b % 1 else 0, True) for b in bornes])
    cb.ax.tick_params(length=0, labelsize=14, colors="#444")
    cb.outline.set_visible(False)
    fig.text(.03, .062, "Écart à la moyenne 1991-2020 (°C)", fontsize=15, color=GRIS)
    habillage(fig, f"El Niño : le Pacifique au {date_fr(dernier)}",
              "Anomalie de la température de surface de la mer")
    fig.savefig("images/carte.png")
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs("images", exist_ok=True)
    donnees = lire()
    courbe(donnees)
    carte(donnees)
