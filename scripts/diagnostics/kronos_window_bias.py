import pickle, pandas as pd, numpy as np, requests, time, sys
H={"ngrok-skip-browser-warning":"1"}; U="https://breeze-estimate-tinfoil.ngrok-free.dev"
def paths(t, d, ctx, amount_mode, h=5, n=30):
    px=pickle.load(open(f'data/cache/ohlcv/{t}_2026-12-04.pkl','rb'))
    w=px[px.index<=d].tail(ctx)
    am = (w.Volume*w[['Open','High','Low','Close']].mean(axis=1)) if amount_mode=='real' else w.Volume*0
    c=[{"timestamp":str(i.date()),"open":float(r.Open),"high":float(r.High),"low":float(r.Low),"close":float(r.Close),"volume":float(r.Volume),"amount":float(a)} for (i,r),a in zip(w.iterrows(),am)]
    r=requests.post(U+"/forecast_paths",headers=H,timeout=300,json={"ticker":t,"candles":c,"pred_len":h,"n_paths":n,"seed":7}); r.raise_for_status(); p=r.json()
    e=np.array([x[-1][3]/p['last_close']-1 for x in p['paths']])*100
    fut=px[px.index>d].Close
    real=(fut.iloc[h-1]/w.Close.iloc[-1]-1)*100
    return e, real
rows=[]
dates=['2024-02-27','2024-03-12','2024-05-21','2024-06-18','2024-08-13','2024-10-15','2024-11-26']
for t in ['NVDA','TSLA','KO']:
    for d in dates:
        for ctx in (64,256):
            for am in ('zero','real'):
                e,real=paths(t,d,ctx,am)
                rows.append(dict(t=t,date=d,ctx=ctx,amount=am,median=np.median(e),p_up=(e>0).mean(),spread=e.std(),realized=real))
df=pd.DataFrame(rows)
pd.set_option('display.width',200)
g=df.groupby(['ctx','amount']).agg(mean_pred=('median','mean'),mean_spread=('spread','mean'),
    sign_acc=('median',lambda s:(np.sign(s)==np.sign(df.loc[s.index,'realized'])).mean()),
    corr=('median',lambda s:np.corrcoef(s,df.loc[s.index,'realized'])[0,1]))
print(g.round(2)); print('mean realized 5d:',df.drop_duplicates(['t','date']).realized.mean().round(2))
print(df[df.t=='NVDA'].pivot_table(index='date',columns=['ctx','amount'],values='median').round(1).assign(realized=df[df.t=='NVDA'].groupby('date').realized.first().round(1)))
df.to_csv(sys.argv[1],index=False)
