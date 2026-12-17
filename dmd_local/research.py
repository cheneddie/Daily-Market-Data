"""Conservative descriptive QA and expanding-window daily research baseline.
No historical as-of records are manufactured. Results are exploratory tier B/C."""
import datetime as dt, json, math, statistics as st, re
from collections import defaultdict,Counter
from .collector import csv_rows,clean

def number(x):
    try:
        v=float(str(x).replace(",","").replace("%","").strip())
        return v if math.isfinite(v) else None
    except (TypeError,ValueError):return None
def day(x):
    try:
        x=str(x).strip().replace("-","/")
        if "/" not in x and len(x)==8:x=x[:4]+"/"+x[4:6]+"/"+x[6:]
        y,m,d=map(int,x.split("/"))
        return dt.date(y+1911 if y<1911 else y,m,d).isoformat()
    except (ValueError,TypeError):return None
def pick(r,*names):
    for k in names:
        if k in r:return r[k]
    return None
def eligible_received(received,cutoff):
    try:
        a=dt.datetime.fromisoformat(received); b=dt.datetime.fromisoformat(cutoff)
        return a.utcoffset() is not None and b.utcoffset() is not None and a<=b
    except (ValueError,TypeError):return False

def archive_rows(arc,source,cutoff):
    with arc.conn() as conn:
        rows=conn.execute("SELECT * FROM files WHERE source=? AND status='ARCHIVED' ORDER BY id",(source,)).fetchall()
    return sorted((r for r in rows if eligible_received(r["received"],cutoff)),key=lambda r:(dt.datetime.fromisoformat(r["received"]),r["id"]))

def records(arc,source,cutoff):
    # Prefer latest RECEIVED archive version as-of report cutoff; dedup by exact key downstream.
    rows=archive_rows(arc,source,cutoff)
    for x in rows:
        try:
            yield dict(x),csv_rows((arc.root/x["path"]).read_bytes())[1]
        except (OSError,ValueError):continue
def futures(arc,cutoff):
    out={}
    for f,rows in records(arc,"fut_daily",cutoff):
        for r in rows:
            d=day(pick(r,"交易日期","日期"));p=clean(pick(r,"契約","契約代號","商品代號") or "");m=clean(pick(r,"到期月份(週別)","到期月份","到期月份（週別）") or "")
            session=clean(pick(r,"交易時段","交易時段別") or "")
            # Strict: no inferred session, spread or synthetic continuous contract.
            s="DAY" if session in ("一般","一般交易時段","日盤","Regular","一般交易") else "NIGHT" if session in ("盤後","盤後交易時段","夜盤","After Hours","盤後交易") else None
            if not d or not p or not s or not re.fullmatch(r'20\d{2}(0[1-9]|1[0-2])(?:W[1-5])?',m):continue
            vals=[number(pick(r,"開盤價")),number(pick(r,"最高價")),number(pick(r,"最低價")),number(pick(r,"收盤價","最後成交價"))]
            if any(v is None or v<=0 for v in vals):continue
            o,h,l,z=vals
            if h<max(o,z) or l>min(o,z) or l>h:continue
            out[d,p,s,m]={"date":d,"product":p,"session":s,"contract":m,"o":o,"h":h,"l":l,"c":z,"range":(h-l)/o,"ret":z/o-1,"volume":number(pick(r,"一般交易時段成交量")) if s=="DAY" else number(pick(r,"盤後交易時段成交量","成交量","成交口數")),"combined_volume":number(pick(r,"合計成交量")) if s=="DAY" else None,"oi":number(pick(r,"未沖銷契約數","未沖銷契約數量","未沖銷契約量")) if s=="DAY" else None,"evidence":f["sha"]}
    return out
CLASSES=["小波動上漲","小波動下跌","小波動盤整","大波動上漲","大波動下跌","大波動盤整"]
def classify(row,scale):
    # Fixed research hypothesis. Prior median range only; use open-close return / prior range.
    direction="盤整" if abs(row["ret"])<=.2*scale else "上漲" if row["ret"]>0 else "下跌"
    return ("大波動" if row["range"]>=scale else "小波動")+direction
def research(bars):
    groups=defaultdict(lambda:defaultdict(dict))
    for (d,p,s,m),r in bars.items():
        if re.fullmatch(r"20\d{2}(0[1-9]|1[0-2])",m):groups[p,s][d][m]=r
    results=[]
    for (p,s),days in sorted(groups.items()):
        dates=sorted(days);history=[];labels=[];trials=[];prior=None
        for d in dates:
            current=days[d]
            # Contract selection from previous observed date only; skip missing/expiry rather than switch ex post.
            if prior is None:prior=current;continue
            m=min(prior)
            if m not in current:prior=current;continue
            r=current[m];prev=prior[m]
            if len(history)>=10:
                scale=st.median(history[-10:])
                if scale>0:
                    actual=classify(r,scale);feat=1 if prev["ret"]>0 else -1
                    if len(labels)>=20:
                        base=Counter(x[0] for x in labels);cond=Counter(x[0] for x in labels if x[1]==feat)
                        def prob(c):return [(c[k]+1)/(sum(c.values())+6) for k in CLASSES]
                        a,b=prob(base),prob(cond)
                        def loss(q):return sum((v-(k==actual))**2 for k,v in zip(CLASSES,q))
                        trials.append((loss(a),loss(b)))
                    labels.append((actual,feat))
            history.append(r["range"]);prior=current
        results.append({"product":p,"session":s,"contract_cohort":"MONTHLY_ONLY","dates":len(dates),"labeled":len(labels),"walk_forward_n":len(trials),"baseline_brier":round(st.mean(x[0] for x in trials),5) if trials else None,"prior_direction_brier":round(st.mean(x[1] for x in trials),5) if trials else None,"class_counts":dict(Counter(x[0] for x in labels)),"status":"EXPLORATORY_ONLY" if trials else "INSUFFICIENT","forecast":None})
    return results
def option_snapshot(arc,cutoff):
    # Observed subset only; no verified full-chain or simultaneous quotes.
    rows={}
    for f,rr in records(arc,"opt_daily",cutoff):
        for r in rr:
            d=day(pick(r,"交易日期","日期"));p=clean(pick(r,"契約","契約代號","商品代號") or "")
            m=clean(pick(r,"到期月份(週別)","到期月份","到期月份（週別）") or "")
            session=clean(pick(r,"交易時段","交易時段別") or "")
            cp=clean(pick(r,"買賣權","買權/賣權") or "").upper()
            cp="C" if cp in ("C","CALL","買權") else "P" if cp in ("P","PUT","賣權") else None
            k=number(pick(r,"履約價","履約價格"));oi=number(pick(r,"未沖銷契約數","未沖銷契約數量","未沖銷契約量"))
            if d and p=="TXO" and m and cp and k and oi is not None and oi>=0 and session in ("一般","一般交易時段","日盤","Regular","一般交易"):
                rows[d,m,k,cp]=oi
    if not rows:return []
    latest=max(k[0] for k in rows);group=defaultdict(dict)
    for (d,m,k,cp),v in rows.items():
        if d==latest:group[m][k,cp]=v
    out=[]
    for m,a in sorted(group.items()):
        ks=sorted({k for k,_ in a})
        if not ks:continue
        call=sorted([(k,v) for (k,cp),v in a.items() if cp=="C"],key=lambda x:-x[1])[:3]
        put=sorted([(k,v) for (k,cp),v in a.items() if cp=="P"],key=lambda x:-x[1])[:3]
        # Incomplete chain cannot be called full max pain. Return subset argmin only.
        costs=[(sum(v*(max(x-k,0) if cp=="C" else max(k-x,0)) for (k,cp),v in a.items()),x) for x in ks]
        mincost=min(v for v,_ in costs)
        out.append({"date":latest,"expiry_code":m,"strike_count":len(ks),"paired_strikes":sum((k,"C") in a and (k,"P") in a for k in ks),"call_oi_top":call,"put_oi_top":put,"observed_subset_payout_min":[x for v,x in costs if v==mincost],"status":"DESCRIPTIVE_UNVERIFIED_CHAIN"})
    return out
def stock_comparison(arc,cutoff,index):
    by=defaultdict(dict)
    files=archive_rows(arc,"twse_stock",cutoff)
    for f in files:
        try:
            j=json.loads((arc.root/f["path"]).read_bytes());symbol=f["scope"].split("/")[0];fields=j["fields"];di=next(i for i,k in enumerate(fields) if "日期" in k);ci=fields.index("收盤價")
            for r in j["data"]:
                d=day(r[di]);v=number(r[ci])
                if d and v and v>0:by[symbol][d]=v
        except (OSError,ValueError,KeyError,StopIteration,IndexError):continue
    out=[]
    for symbol,prices in sorted(by.items()):
        pairs=[]
        for d0,d1 in zip(sorted(index),sorted(index)[1:]):
            if d0 in prices and d1 in prices:pairs.append((prices[d1]/prices[d0]-1,index[d1]/index[d0]-1))
        corr=None
        if len(pairs)>=3:
            try:corr=round(st.correlation([p[0] for p in pairs],[p[1] for p in pairs]),5)
            except st.StatisticsError:pass
        out.append({"stock":symbol,"days":len(prices),"paired_n":len(pairs),"same_day_corr":corr,"status":"DESCRIPTIVE_UNADJUSTED"})
    return out
def build(arc,cutoff):
    b=futures(arc,cutoff)
    index={}
    files=archive_rows(arc,"twse_index",cutoff)
    for f in files:
        try:
            j=json.loads((arc.root/f["path"]).read_bytes());fields=j["fields"];ix=next(i for i,k in enumerate(fields) if "發行量加權股價指數" in k);di=next(i for i,k in enumerate(fields) if "日期" in k)
            for r in j["data"]:
                d=day(r[di]);v=number(r[ix])
                if d and v and v>0:index[d]=v
        except (OSError,ValueError,KeyError,StopIteration,IndexError):continue
    # Same-date cash close-to-close vs same-contract TX day close-to-close; descriptive, not predictive.
    ds=sorted(index);pairs=[];dates=sorted({k[0] for k in b if k[1]=="TX" and k[2]=="DAY"})
    for d0,d1 in zip(ds,ds[1:]):
        if d0 not in dates or d1 not in dates or dates.index(d1)-dates.index(d0)!=1:continue
        prior=sorted(k[3] for k in b if k[:3]==(d0,"TX","DAY") and len(k[3])==6)
        if not prior:continue
        m=prior[0];x=b.get((d0,"TX","DAY",m));y=b.get((d1,"TX","DAY",m))
        if x and y:pairs.append((index[d1]/index[d0]-1,y["c"]/x["c"]-1))
    corr=None
    if len(pairs)>=3:
        try:corr=round(st.correlation([p[0] for p in pairs],[p[1] for p in pairs]),5)
        except st.StatisticsError:pass
    return {"cutoff":cutoff,"status":"EXPLORATORY_ONLY","futures_rows":len(b),"index_days":len(index),"tx_index_same_day_n":len(pairs),"tx_index_same_day_corr":corr,"daily_baselines":research(b),"option_positioning":option_snapshot(arc,cutoff),"stock_comparison":stock_comparison(arc,cutoff,index),"limitations":["資料日期不等於歷史可用時間；尚未驗證發布時間。","每日 OHLC 基準不是盤前可執行策略；沒有成交成本、樣本外封存及置信區間。","Tick、法人、選擇權、GEX、IV、Fabio、權值股與跨市場預測尚未經 canonical QA；不產生機率。"],"scenario_probabilities":{k:None for k in CLASSES}}
