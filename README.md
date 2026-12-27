# El Niño 2026-27 – suivi quotidien

Images et données mises à jour automatiquement chaque jour.

![Carte du Pacifique](images/carte.png)

![Courbe Niño 3.4](images/courbe.png)

## El Niño côtier (zone Niño 1+2, devant le Pérou et l'Équateur)

Chaque jour :

![Courbe Niño 1+2](images/courbe_nino12.png)

Température de la mer et anomalie, en français puis en espagnol :

![Température et anomalie](images/episode_nino12_fr.png)

![Temperatura y anomalía](images/episode_nino12_es.png)

Chaque mois, l'indice officiel du Pérou (ICEN) :

![Indice ICEN](images/icen.png)

## Données

- `donnees/nino34.csv` : pour Python
- `donnees/nino34_excel.csv` : pour Excel en français
- `donnees/nino12.csv` et `donnees/nino12_excel.csv` : zone Niño 1+2, chaque jour depuis 1982
- `donnees/icen.csv` : indice ICEN, chaque mois depuis 1950
- `oisst_zone.py` : récupère les données
- `images.py` : dessine la courbe et la carte

`anom_zone` est l'écart à la moyenne 1991-2020 du même jour. Les deux dernières semaines environ sont provisoires.
`anom_relative` n'est pas le RONI de la NOAA (pas de coefficient d'ajustement).

Source : NOAA OISST v2.1 (historique de Niño 3.4 jusqu'au 25/12/2026 via Earth Indicators). ICEN : [IGP / ENFEN](http://met.igp.gob.pe/datos/ICEN.txt), données NOAA ERSSTv5.

L'ICEN est une moyenne sur trois mois, avec une normale qui change selon la période : ne pas le comparer directement aux anomalies quotidiennes.

Moyenne 1991-2020 de la carte : NOAA PSL. Traits de côte : Natural Earth. Police : Inter (licence OFL).
