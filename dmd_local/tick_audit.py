"""Official tick file audit; retain raw quantity conventions, not a verified Shioaji comparator."""
import csv,io,json,zipfile,collections
from .collector import clean,decode,iso
from .research import number

def inspect_zip(path,kind):
    groups={};bad=0;rows=0;spread=0;quantity_fields=set()
    with zipfile.ZipFile(path) as z:
        for member in z.infolist():
            if member.is_dir():continue
            with z.open(member) as fp:
                header=fp.readline()
            enc="utf-8-sig"
            try:header.decode(enc)
            except UnicodeDecodeError:enc="cp950"
            with z.open(member) as fp:
                reader=csv.DictReader(io.TextIOWrapper(fp,encoding=enc,newline=""))
                names={clean(k):k for k in (reader.fieldnames or [])}
                def get(r,*keys):
                    for k in keys:
                        if k in names:return str(r.get(names[k],"")).strip()
                    return ""
                qname=next((k for k in ("成交數量(B+S)","成交數量（B+S）","成交數量","成交量") if k in names),None)
                required={"商品代號","成交時間","成交價格"}
                if not qname or not required.issubset(names):raise ValueError("unknown tick schema")
                quantity_fields.add(qname)
                for r in reader:
                    rows+=1;p=get(r,"商品代號");m=get(r,"到期月份(週別)","到期月份","到期月份（週別）")
                    if "/" in m:spread+=1;continue
                    # Full archive remains intact; audit liquid index products first.
                    if p not in ("TX","MTX","TMF","TXO"):continue
                    t=get(r,"成交時間").replace(":","").split(".")[0].zfill(6)
                    try:
                        hh,mm,ss=int(t[:2]),int(t[2:4]),int(t[4:6])
                        if not (0<=hh<24 and 0<=mm<60 and 0<=ss<60):raise ValueError()
                    except ValueError:bad+=1;continue
                    session="DAY" if 8<=hh<14 else "NIGHT" if hh>=15 or hh<6 else "UNKNOWN"
                    px=number(get(r,"成交價格"));v=number(get(r,qname))
                    strike=get(r,"履約價格","履約價") if kind=="opt_tick" else ""
                    right=get(r,"買賣權") if kind=="opt_tick" else ""
                    key=(p,m,session,strike,right)
                    a=groups.setdefault(key,{"product":p,"contract":m,"session_clock_proxy":session,"strike":strike,"right":right,"rows":0,"raw_qty":0,"invalid":0,"odd_bs":0,"high":None,"low":None})
                    if px is None or px<=0 or v is None or v<=0 or not v.is_integer():a["invalid"]+=1;bad+=1;continue
                    a["rows"]+=1;a["raw_qty"]+=int(v)
                    if "B+S" in qname and int(v)%2:a["odd_bs"]+=1
                    a["high"]=px if a["high"] is None else max(px,a["high"]);a["low"]=px if a["low"] is None else min(px,a["low"])
    return {"rows_all":rows,"spread_rows":spread,"invalid_selected":bad,"quantity_fields":sorted(quantity_fields),"groups":list(groups.values()),"status":"UNVERIFIED_SCOPE","note":"B+S raw quantity retained; no arbitrary conversion. Session inferred by clock only; no same-scope official daily or Shioaji reconciliation. Odd B+S and invalid rows require review."}
def audit_new(arc,max_files=2):
    dest=arc.root/"tick_audit";dest.mkdir(exist_ok=True)
    with arc.conn() as c:
        files=c.execute("SELECT * FROM files WHERE source IN ('fut_tick','opt_tick') ORDER BY id DESC").fetchall()
    done=0
    for f in files:
        target=dest/(f["sha"]+".json")
        if target.exists():continue
        if done>=max_files:break
        try:r=inspect_zip(arc.root/f["path"],f["source"]);r.update({"source":f["source"],"scope":f["scope"],"sha":f["sha"],"audited":iso()})
        except Exception as e:r={"source":f["source"],"scope":f["scope"],"sha":f["sha"],"status":"ERROR","detail":type(e).__name__,"audited":iso()}
        tmp=target.with_suffix(".tmp");tmp.write_text(json.dumps(r,ensure_ascii=False,allow_nan=False),encoding="utf-8");tmp.replace(target);done+=1
    return done
