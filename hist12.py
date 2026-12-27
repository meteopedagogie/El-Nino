import datetime as dt,time,requests,numpy as np,csv,os
from concurrent.futures import ThreadPoolExecutor
from netCDF4 import Dataset
import oisst_zone as o
S=requests.Session();D={}
def prendre(a,b):
    for host in("https://coastwatch.pfeg.noaa.gov/erddap","https://upwell.pfeg.noaa.gov/erddap","https://coastwatch.pfeg.noaa.gov/erddap"):
        try:
            r=S.get(f"{host}/griddap/ncdcOisst21Agg_LonPM180.nc?sst[({a}T12:00:00Z):1:({b}T12:00:00Z)][(0.0)][(-19.875):4:(19.125)][(-179.875):4:(179.125)]",timeout=300)
            if r.ok:return r.content
            print(a,r.status_code,r.text[:150].replace("\n"," "),flush=True)
        except requests.RequestException as e:print(a,type(e).__name__,flush=True)
        time.sleep(10)
def lire(contenu):
    if contenu is None:return 0
    with Dataset("x",memory=contenu) as nc:
        lat,lon=np.asarray(nc["latitude"][:]).astype(float),np.asarray(nc["longitude"][:]).astype(float);t=np.asarray(nc["time"][:])
        v=np.ma.masked_invalid(np.ma.squeeze(nc["sst"][:],axis=1).astype("f8"))
    m=o.masque_tropiques(lat,lon);assert m.all(),(lat[:2],lon[:2])
    p=np.repeat(np.cos(np.radians(lat))[:,None],lon.size,axis=1)
    for i,s in enumerate(t):
        x=np.ma.array(np.ma.getdata(v[i]),mask=np.ma.getmaskarray(v[i]))
        D[dt.datetime.fromtimestamp(float(s),dt.timezone.utc).date()]=o.moyenne(x,m,p)
    return len(t)
P=[]
for an in range(1982,2027):
    for a,b in(("01-01","06-30"),("07-01","12-31")):
        P.append((f"{an}-{a}",f"{an}-{b}" if (an,b)!=(2026,"12-31") else "2026-11-30"))
with ThreadPoolExecutor(4) as pool:
    for q,t in [(q,pool.submit(prendre,*q)) for q in P]:print(q[0],lire(t.result()),flush=True)
C=[dt.date(1982,1,1),dt.date(1997,12,15),dt.date(2015,11,20),dt.date(2026,8,8)]
fin=dt.date(2026,12,26);tous=[dt.date(1982,1,1)+dt.timedelta(i) for i in range((fin-dt.date(1982,1,1)).days+1)]
manque=[d for d in tous if d not in D];print("a completer",len(manque),flush=True)
F={}
for y,m in sorted({(d.year,d.month) for d in manque+C}):F.update(o.fichiers_du_mois(S,y,m))
def brut(d):return o.telecharger(S,f"{o.URL}/{d:%Y%m}/{F[d][0]}")
L=manque+C
with ThreadPoolExecutor(8) as pool:
    for i in range(0,len(L),40):
        for d,c in zip(L[i:i+40],pool.map(brut,L[i:i+40])):
            z=o.lire_jour(c,F[d][0],o.ZONES["nino34"])[1]
            if d in D:print("CONTROLE",d,round(z,4),round(D[d],4))
            D[d]=z
with open("donnees/tropiques.csv","w") as f:
    f.write("date,sst\n");[f.write(f"{d},{D[d]:.4f}\n") for d in sorted(D)]
for n in("RONI.ascii.txt","rel_wksst9120.txt","rel_mthsst9120.txt"):
    r=S.get("https://www.cpc.ncep.noaa.gov/data/indices/"+n,timeout=60);print("CPC",n,r.status_code,len(r.content));open("donnees/"+n,"wb").write(r.content)
print("TOTAL",len(D),len(tous))
