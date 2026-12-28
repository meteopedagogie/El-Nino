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
from signature import signer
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


def habillage(fig, titre, sous_titre, source=SOURCE):
    fig.text(.03, .925, titre, fontsize=25, fontweight="bold", color=NOIR)
    fig.text(.03, .872, sous_titre, fontsize=16, color=GRIS)
    fig.text(.97, .062, source, ha="right", fontsize=15, fontweight="bold", color=NOIR)
    signer(fig, .97, .027, SIGNATURE, ha="right", fontsize=15, fontweight="bold", color=NOIR)


def lire(zone="nino34"):
    with open(f"donnees/{zone}.csv", encoding="utf-8") as f:
        return {dt.date.fromisoformat(r["date"]): (float(r[f"sst_{zone}"]), float(r["anom_zone"]), r["statut"])
                for r in csv.DictReader(f) if r[f"sst_{zone}"] and r["anom_zone"]}


def courbe(D, nom="Niño 3.4", fichier="courbe", titre="El Niño 2026-27 face aux épisodes de 1982, 1997 et 2015"):
    """Épisodes alignés de janvier (année 1) à juin (année 2)."""
    dernier = max(D)
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.055, .17, .915, .65])
    ax.axhline(0, color="#888", lw=1.2, zorder=2)
    haut, bas = 0, -2
    for an, c, w in ((1982, "#2a78d6", 2), (1997, "#1b9e77", 2), (2015, "#8a5cd1", 2), (2026, "#e34a1c", 4)):
        S = [((d - dt.date(an, 1, 1)).days, *D[d][1:]) for d in sorted(D)
             if dt.date(an, 1, 1) <= d <= dt.date(an + 1, 6, 30)]
        haut, bas = max(haut, max(s[1] for s in S)), min(bas, int(np.floor(min(s[1] for s in S))))
        ax.plot([s[0] for s in S], [s[1] for s in S], color=c, lw=w, zorder=5 if an == 2026 else 3,
                label=f"{an}-{(an + 1) % 100:02d}", solid_capstyle="round")
        if an == 2026:
            ax.plot(S[-1][0], S[-1][1], "o", ms=12, color=c, mec="white", mew=2, zorder=6)
            ax.annotate(f"{nombre(S[-1][1], 2, True)} °C", S[-1][:2], xytext=(16, 0), va="center",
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
    ax.set_ylim(bas, top)
    ax.set_yticks(range(bas, top + 1))
    ax.set_yticklabels([("0" if v == 0 else f"{v:+d}".replace("-", "−")) + (" °C" if v == top else "")
                        for v in range(bas, top + 1)])
    ax.grid(axis="y", color="#e3e3e3")
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=14, colors="#555", pad=8)
    for s in ax.spines.values():
        s.set_visible(False)
    h, l = ax.get_legend_handles_labels()
    leg = ax.legend(h[::-1], l[::-1], loc="upper left", frameon=False, fontsize=16, handlelength=1.6)
    leg.get_texts()[0].set_fontweight("bold")
    habillage(fig, titre,
              f"Anomalie quotidienne de la température de la mer, zone {nom} (réf. 1991-2020), au {date_fr(dernier)}")
    fig.savefig(f"images/{fichier}.png")
    plt.close(fig)


TEXTES = {
    "fr": dict(mois=MOIS, titre="El Niño côtier 2026-27 : température de la mer et anomalie",
               sous="Zone Niño 1+2, devant le Pérou et l'Équateur, valeurs quotidiennes au {}", date=date_fr,
               tsm="Température de la mer", normale="Normale 1991-2020", anomalie="Anomalie (écart à la normale)",
               source=SOURCE, signature=SIGNATURE),
    "es": dict(mois="enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
               titre="El Niño costero 2026-27: temperatura del mar y anomalía",
               sous="Región Niño 1+2, frente a Perú y Ecuador, valores diarios al {}",
               date=lambda d: f"{d.day} de {TEXTES['es']['mois'][d.month - 1]} de {d.year}",
               tsm="Temperatura del mar", normale="Normal 1991-2020", anomalie="Anomalía (diferencia con la normal)",
               source="Fuente: NOAA OISST v2.1", signature="Realización: @MeteoPedagogie"),
}


def episode(D, langue):
    """Épisode 2026-27, zone Niño 1+2 : température (avec la normale, prolongée jusqu'à la fin) au-dessus, anomalie au-dessous."""
    T, bleu, rouge = TEXTES[langue], "#1f5fa8", "#e34a1c"
    debut, fin = dt.date(2026, 1, 1), dt.date(2027, 6, 30)
    J = [d for d in sorted(D) if debut <= d <= fin]
    x, tsm, ano = [(d - debut).days for d in J], np.array([D[d][0] for d in J]), np.array([D[d][1] for d in J])
    N = {(d.month, d.day): D[d][0] - D[d][1] for d in D if d.year == 2025}
    tous = range((fin - debut).days + 1)
    norm = np.array([N[(debut + dt.timedelta(i)).month, (debut + dt.timedelta(i)).day] for i in tous])
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    haut, bas = fig.add_axes([.06, .475, .91, .325]), fig.add_axes([.06, .165, .91, .235])
    haut.fill_between(x, norm[x], tsm, color=rouge, alpha=.13, lw=0)
    haut.plot(tous, norm, color="#777", lw=2, ls=(0, (5, 3)))
    haut.plot(x, tsm, color=bleu, lw=4, solid_capstyle="round")
    bas.axhline(0, color="#777", lw=2, ls=(0, (5, 3)))
    bas.fill_between(x, 0, ano, color=rouge, alpha=.13, lw=0)
    bas.plot(x, ano, color=rouge, lw=4, solid_capstyle="round")
    for ax, y, c, t in ((haut, tsm[-1], bleu, f"{nombre(tsm[-1], 2)} °C"), (bas, ano[-1], rouge, f"{nombre(ano[-1], 2, True)} °C")):
        ax.plot(x[-1], y, "o", ms=12, color=c, mec="white", mew=2, zorder=6)
        ax.annotate(t, (x[-1], y), xytext=(16, 0), textcoords="offset points", va="center", fontsize=20, fontweight="bold", color=c)
    k = (dt.date(2027, 4, 14) - debut).days
    haut.annotate(T["normale"], (k, norm[k]), xytext=(6, 8), textcoords="offset points", ha="left", va="bottom", fontsize=15, color="#555")
    bornes = [(dt.date(2026 + m // 12, m % 12 + 1, 1) - debut).days for m in range(19)]
    for ax, t, c in ((haut, T["tsm"], bleu), (bas, T["anomalie"], rouge)):
        ax.text(0, 1.045, t, transform=ax.transAxes, fontsize=17, fontweight="bold", color=c, va="bottom")
        ax.set_xlim(0, bornes[-1])
        ax.set_xticks([])
        ax.axvline(bornes[12], color="#bbb", lw=1.2, ls=(0, (4, 3)), zorder=1)
        ax.grid(axis="y", color="#e3e3e3")
        ax.set_axisbelow(True)
        ax.tick_params(length=0, labelsize=14, colors="#555", pad=8)
        for s in ax.spines.values():
            s.set_visible(False)
    lo, hi = int(np.floor(min(norm.min(), tsm.min()))), int(np.ceil(max(norm.max(), tsm.max())))
    haut.set_ylim(lo, hi + .3)
    haut.set_yticks(range(lo + lo % 2, hi + 1, 2), [f"{v} °C" for v in range(lo + lo % 2, hi + 1, 2)])
    lo, hi = min(-1, int(np.floor(ano.min()))), int(np.ceil(ano.max()))
    bas.set_ylim(lo - .1, hi + .2)
    bas.set_yticks(range(0, hi + 1, 2), [("0" if v == 0 else f"+{v}") + " °C" for v in range(0, hi + 1, 2)])
    bas.set_xticks([(a + b) / 2 for a, b in zip(bornes, bornes[1:])], [m[:1].upper() for m in (T["mois"] * 2)[:18]])
    for a, t in ((bornes[12] / 2, "2026"), ((bornes[12] + bornes[18]) / 2, "2027")):
        bas.text(a, -.31, t, transform=bas.get_xaxis_transform(), ha="center", fontsize=15, fontweight="bold", color=GRIS)
    fig.text(.03, .925, T["titre"], fontsize=25, fontweight="bold", color=NOIR)
    fig.text(.03, .878, T["sous"].format(T["date"](J[-1])), fontsize=16, color=GRIS)
    fig.text(.97, .05, T["source"], ha="right", fontsize=15, fontweight="bold", color=NOIR)
    signer(fig, .97, .018, T["signature"], ha="right", fontsize=15, fontweight="bold", color=NOIR)
    fig.savefig(f"images/episode_nino12_{langue}.png")
    plt.close(fig)


def icen():
    """Indice Costero El Niño, officiel au Pérou : moyenne sur trois mois, depuis 1950."""
    with open("donnees/icen.csv", encoding="utf-8") as f:
        S = [(int(r["annee"]) + (int(r["mois"]) - .5) / 12, float(r["icen"]), int(r["annee"]), int(r["mois"])) for r in csv.DictReader(f)]
    x, y = np.array([s[0] for s in S]), np.array([s[1] for s in S])
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.055, .17, .915, .65])
    ax.fill_between(x, y, 0, where=y >= 0, interpolate=True, color="#e34a1c", lw=0)
    ax.fill_between(x, y, 0, where=y <= 0, interpolate=True, color="#4a90c9", lw=0)
    ax.axhline(0, color="#888", lw=1.2)
    # le mois le plus fort de chacun des grands épisodes, puis le dernier mois connu
    reperes = [max((s for s in S if a <= s[2] <= a + 1), key=lambda s: s[1]) for a in (1972, 1982, 1997, 2015, 2023)]
    for s in [*reperes, S[-1]]:
        fin = s is S[-1]
        ax.annotate(f"{MOIS[s[3] - 1]} {s[2]}\n{nombre(s[1], 2, True)}", s[:2], xytext=(0, 8), textcoords="offset points", ha="right" if fin else "center",
                    va="bottom", fontsize=17 if fin else 14, fontweight="bold" if fin else "normal", color=NOIR, linespacing=1.25)
    haut, bas = int(np.ceil(y.max() + .7)), int(np.floor(y.min()))
    ax.set_xlim(1950, S[-1][0] + 1)
    ax.set_ylim(bas, haut)
    ax.set_xticks(range(1950, S[-1][2] + 1, 10))
    ax.set_yticks(range(bas, haut + 1), [("0" if v == 0 else f"{v:+d}".replace("-", "−")) + (" °C" if v == haut else "") for v in range(bas, haut + 1)])
    ax.grid(axis="y", color="#e3e3e3")
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=14, colors="#555", pad=8)
    for s in ax.spines.values():
        s.set_visible(False)
    habillage(fig, "El Niño côtier : l'indice officiel du Pérou depuis 1950",
              f"ICEN, anomalie de la zone Niño 1+2 en moyenne sur trois mois, jusqu'à {MOIS[S[-1][3] - 1]} {S[-1][2]}", "Source : IGP / ENFEN (données NOAA ERSSTv5)")
    fig.savefig("images/icen.png")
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
    ax.text(191, 6, f"Niño 3.4 : {nombre(D[dernier][1], 2, True)} °C", fontsize=19, fontweight="bold", color=NOIR, zorder=6,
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
    courbe(lire("nino12"), "Niño 1+2", "courbe_nino12", "El Niño côtier 2026-27 face aux épisodes de 1982, 1997 et 2015")
    for langue in TEXTES:
        episode(lire("nino12"), langue)
    icen()
    carte(donnees)
