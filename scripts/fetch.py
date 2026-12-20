import json,urllib.request,sys,time,pandas as pd
OUT=sys.argv[1]; T=sys.argv[2:]; import os; os.makedirs(OUT,exist_ok=True)
for t in T:
    u=f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=0&period2=9999999999&interval=1d&events=div,split"
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    j=json.load(urllib.request.urlopen(r))["chart"]["result"][0]
    ts=pd.to_datetime(j["timestamp"],unit="s").normalize()
    q=j["indicators"]["quote"][0]; adj=j["indicators"].get("adjclose",[{}])[0].get("adjclose",q["close"])
    df=pd.DataFrame({"open":q["open"],"close":q["close"],"adj":adj},index=ts).dropna()
    df=df[~df.index.duplicated(keep='last')]
    df.to_csv(f"{OUT}/{t.replace('^','_')}.csv"); print(t,df.index[0].date(),df.index[-1].date(),len(df)); time.sleep(0.3)
