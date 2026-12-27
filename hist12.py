import datetime as dt,time,requests,numpy as np,sys
from netCDF4 import Dataset
import oisst_zone as o
S=requests.Session();D={}
def prendre(ds,a,b):
    for host in("https://coastwatch.pfeg.noaa.gov/erddap","https://coastwatch.pfeg.noaa.gov/erddap","https://upwell.pfeg.noaa.gov/erddap"):
        try:
            r=S.get(f"{host}/griddap/{ds}.nc?sst[({a}T12:00:00Z):1:({b}T12:00:00Z)][(0.0)][(-9.875):1:(-0.125)][(-89.875):1:(-80.125)]",timeout=240)
            if r.ok:break
            print(ds,a,r.status_code,r.text[:200].replace("\n"," "),flush=True)
        except requests.RequestException as e:print(ds,a,type(e).__name__,flush=True)
        time.sleep(15)
    else:return None
    return r.content
def lire(a,contenu):
    if contenu is None:return 0
    with Dataset("x",memory=contenu) as nc:
        lat,lon=np.asarray(nc["latitude"][:]),np.asarray(nc["longitude"][:]);t=np.asarray(nc["time"][:])
        v=np.ma.masked_invalid(np.ma.squeeze(nc["sst"][:],axis=1).astype("f8"))
    p=np.repeat(np.cos(np.radians(lat))[:,None],lon.size,axis=1);m=o.masque(o.ZONES["nino12"],lat,lon)
    if a.endswith("1982-01-01"):print("grille",lat.size,lon.size,m.sum(),"mer",(~np.ma.getmaskarray(v[0])).sum())
    for i,s in enumerate(t):
        x=v[i];x=np.ma.array(np.ma.getdata(x),mask=np.ma.getmaskarray(x))
        D[dt.datetime.fromtimestamp(float(s),dt.timezone.utc).date()]=("definitif",o.moyenne(x,m,p),None)
    return len(t)
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(3) as pool:
    T={an:pool.submit(prendre,"ncdcOisst21Agg_LonPM180",f"{an}-01-01",f"{an}-12-31" if an<2026 else "2026-11-30") for an in range(1982,2027)}
    for an,t in T.items():print(an,lire(f"{an}-01-01",t.result()),flush=True)
import os;os.makedirs("donnees",exist_ok=True)
o.enregistrer("donnees/nino12.csv","nino12",D)
# controle : fichiers bruts NCEI
for d in(dt.date(1982,1,1),dt.date(1983,6,5),dt.date(1997,12,15),dt.date(2008,2,29),dt.date(2017,3,10),dt.date(2023,7,20),dt.date(2026,8,8)):
    n,st=o.fichiers_du_mois(S,d.year,d.month)[d]
    z,_=o.lire_jour(o.telecharger(S,f"{o.URL}/{d:%Y%m}/{n}"),n,o.ZONES["nino12"])
    print("CONTROLE",d,round(z,4),D.get(d) and round(D[d][1],4))
r=S.get("http://met.igp.gob.pe/datos/ICEN.txt",timeout=60);print("ICEN",r.status_code,len(r.content),r.headers.get("last-modified"))
if r.ok:open("donnees/ICEN.txt","wb").write(r.content)
