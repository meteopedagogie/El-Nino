# El Niño 2026-27 – suivi quotidien

Images et données mises à jour automatiquement chaque jour.

![Carte du Pacifique](images/carte.png)

![Courbe Niño 3.4](images/courbe.png)

## Données

- `donnees/nino34.csv` : pour Python
- `donnees/nino34_excel.csv` : pour Excel en français
- `oisst_zone.py` : récupère les données
- `images.py` : dessine la courbe et la carte

`anom_zone` est l'écart à la moyenne 1991-2020 du même jour. Les deux dernières semaines environ sont provisoires.
`anom_relative` n'est pas le RONI de la NOAA (pas de coefficient d'ajustement).

Source : NOAA OISST v2.1 (historique jusqu'au 25/12/2026 via Earth Indicators).

Moyenne 1991-2020 de la carte : NOAA PSL. Traits de côte : Natural Earth. Police : Inter (licence OFL).
