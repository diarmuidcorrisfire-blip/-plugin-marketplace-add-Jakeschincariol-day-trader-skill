import json,subprocess,statistics as S,math
def get(t):
    r=subprocess.run(["curl","-s","-m","20","-A","Mozilla/5.0",f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=2y&interval=1d"],capture_output=True,text=True).stdout
    try:
        q=json.loads(r)["chart"]["result"][0];o=q["indicators"]["quote"][0]
        return {ts:(a,b) for ts,a,b in zip(q["timestamp"],o["open"],o["close"]) if a and b}
    except Exception: return {}
def run(univ,cost,label):
    data={t:get(t) for t in univ}
    data={t:d for t,d in data.items() if len(d)>300}
    days=sorted(set().union(*[set(d) for d in data.values()]))
    on={t:{} for t in data}
    for t,d in data.items():
        ks=sorted(d)
        for i in range(1,len(ks)): on[t][ks[i]]=d[ks[i]][0]/d[ks[i-1]][1]-1
    res=[];eq=[]
    for i,day in enumerate(days):
        if i<61: continue
        prev=days[i-60:i]
        best=None;bv=-1
        for t in data:
            h=[on[t][x] for x in prev if x in on[t]]
            if len(h)<50: continue
            m=S.mean(h)
            if m>bv: bv=m;best=t
        if best and bv>cost and day in on[best]:
            res.append(on[best][day]-cost)
    eqw=[S.mean([on[t][d] for t in data if d in on[t]]) for d in days[61:]]
    print(label,"nights traded",len(res),"avg net bp",round(1e4*S.mean(res),2),"wins%",round(100*sum(x>0 for x in res)/len(res),1),
          "EUR total on 1000",round(1000*sum(res),1),"worst night %",round(100*min(res),1),"| all-stocks avg overnight bp",round(1e4*S.mean(eqw),2))
eu=list(json.load(open('autopilot/zerotax_universe.json')))
us=[t for t in json.load(open('autopilot/us_universe.json')) if t!='NVDA']
run(eu,0.0010,"EU pick-best (0.10% cost)")
run(us,0.0035,"US pick-best (0.35% cost incl FX)")
run(us,0.0,"US pick-best (no cost)")
