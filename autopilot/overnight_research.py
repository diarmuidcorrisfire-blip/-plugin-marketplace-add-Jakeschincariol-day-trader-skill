import json,math,subprocess,statistics as S,sys,time
def get(t,rng="2y"):
    u=f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={rng}&interval=1d"
    r=subprocess.run(["curl","-s","-A","Mozilla/5.0",u],capture_output=True,text=True).stdout
    try:
        q=json.loads(r)["chart"]["result"][0]; o=q["indicators"]["quote"][0]
        return [(a,b) for a,b in zip(o["open"],o["close"]) if a and b]
    except Exception: return []
def split(rows):
    on=[];iday=[]
    for i in range(1,len(rows)):
        on.append(rows[i][0]/rows[i-1][1]-1); iday.append(rows[i][1]/rows[i][0]-1)
    return on,iday
def summ(x):
    return dict(n=len(x),avg_bp=round(1e4*S.mean(x),2),win=round(sum(v>0 for v in x)/len(x)*100,1),total_pct=round(100*(math.prod(1+v for v in x)-1),1))
u=json.load(open('autopilot/zerotax_universe.json'))
out={}
for t in ["^GDAXI","^AEX","SPY","QQQ"]:
    on,iday=split(get(t)); out[t]={"overnight":summ(on),"intraday":summ(iday)}
allon=[];alli=[];per={}
for t in u:
    on,iday=split(get(t))
    if len(on)<200: continue
    allon+=on; alli+=iday; per[t]=(S.mean(on),S.mean(iday))
out["Bot A stocks (pooled)"]={"overnight":summ(allon),"intraday":summ(alli),"stocks":len(per),
  "stocks_overnight_better":sum(a>b for a,b in per.values())}
# last 6 months only, pooled
print(json.dumps(out,indent=1))
