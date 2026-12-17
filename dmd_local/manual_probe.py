"""Explicit, operator-triggered one-shot official open-data CSV evidence probe.
Not normal source admission. No scheduler calls this module.
"""
import argparse,csv,datetime as dt,hashlib,io,json,re,time
from pathlib import Path
from .collector import Archive,Collector,BudgetError,now,iso,decode,clean
from .source_probe import write_once

URL="https://www.taifex.com.tw/data_gov/taifex_open_data.asp?data_name=DailyMarketReportFut"
DATASET="https://data.gov.tw/dataset/11319"
CAP=20_000_000
def reserve_probe(arc):
    with arc.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS manual_probe_attempts(source TEXT,epoch REAL)")
        c.execute("BEGIN IMMEDIATE")
        t=time.time()
        n=c.execute("SELECT count(*) FROM manual_probe_attempts WHERE source=? AND epoch>?",(URL,t-86400)).fetchone()[0]
        if n:raise BudgetError("one manual probe per rolling 24h; no retry")
        c.execute("INSERT INTO manual_probe_attempts VALUES(?,?)",(URL,t))
def describe(raw):
    try:
        reader=csv.reader(io.StringIO(decode(raw),newline=""),strict=True)
        header=[clean(x) for x in next(reader,[])]
        if not header or len(header)!=len(set(header)):raise ValueError("empty/duplicate header")
        def col(*aliases):
            a=[header.index(x) for x in aliases if x in header]
            if len(a)!=1:raise ValueError("ambiguous/missing column")
            return a[0]
        di=col("日期","交易日期");pi=col("契約代號","契約","商品代號")
        ci=col("到期月份(週別)","到期月份（週別）","到期月份")
        si=col("交易時段","交易時段別")
        dates=set();products=set();count=0;bad=0;selected=0
        for r in reader:
            if not r or not any(v.strip() for v in r):continue
            if len(r)!=len(header):bad+=1;continue
            count+=1
            dates.add(r[di].strip());products.add(r[pi].strip())
            if r[pi].strip() in ("TX","MTX"):selected+=1
        return {"status":"FORMAT_INSPECTION_ONLY" if count and not bad else "SCHEMA_REVIEW_REQUIRED","headers":header,"rows":count,"width_errors":bad,"tx_mtx_rows":selected,"date_tokens":sorted(dates)[:100],"product_tokens":sorted(products)[:100]}
    except (ValueError,UnicodeError,csv.Error):return {"status":"SCHEMA_REVIEW_REQUIRED"}
def run(arc,ack=False,http=None):
    if ack is not True:raise PermissionError("explicit operator acknowledgement required")
    reserve_probe(arc)
    stamp=now().strftime("%Y%m%dT%H%M%S%f")
    dest=arc.root/"manual_probe"
    obs={"schema":"manual-probe.v1","source_url":URL,"dataset":DATASET,
        "started_at":iso(),"mode":"OPERATOR_PROBE_ONLY","source_admitted":False,
        "available_for_forecast":False,"published_at":None,"original_market_event_time":None}
    temp=None
    try:
        # Only this exact public dataset; same persisted host budget/403/429 controls as collector.
        c=Collector(arc,session=http)
        temp=c._transport_to_file(URL,"GET",limit=CAP,suffix=".csv",observation=obs)
        raw=temp.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=obs["sha256"]:raise ValueError("received-body hash mismatch")
        write_once(dest/"raw"/(obs["sha256"]+".csv"),raw)
        obs["inspection"]=describe(raw)
        obs["status"]="BODY_ARCHIVED_UNVERIFIED"
    except Exception as e:
        obs["status"]="PROBE_FAILED";obs["error_type"]=type(e).__name__
        # Avoid leaking URLs or proxy/account info from errors.
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
        obs["finished_at"]=iso()
        write_once(dest/"observations"/(stamp+".json"),json.dumps(obs,ensure_ascii=False,allow_nan=False,indent=2).encode())
    return obs
def latest_observation(root):
    dest=Path(root)/"manual_probe"
    paths=sorted((dest/"observations").glob("*.json"),reverse=True)
    if not paths:return None
    try:
        if paths[0].stat().st_size>1_000_000:raise ValueError("metadata too large")
        r=json.loads(paths[0].read_text(encoding="utf-8"))
        if r["source_url"]!=URL or r["schema"]!="manual-probe.v1":raise ValueError("unknown evidence")
        out={k:r.get(k) for k in ("status","started_at","headers_received_at","body_received_at","finished_at","status_code","headers","sha256","bytes","error_type")}
        out.update({"source_url":URL,"source_admitted":False,"available_for_forecast":False})
        if r["status"]=="BODY_ARCHIVED_UNVERIFIED":
            digest=r["sha256"]
            if not re.fullmatch(r"[a-f0-9]{64}",digest):raise ValueError("invalid hash")
            with (dest/"raw"/(digest+".csv")).open("rb") as fp:raw=fp.read(CAP+1)
            if len(raw)>CAP or len(raw)!=r["bytes"] or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("body integrity failure")
            out["inspection"]=describe(raw)
        return out
    except (OSError,ValueError,KeyError,TypeError):
        return {"status":"INTEGRITY_OR_SCHEMA_ERROR","source_admitted":False,"available_for_forecast":False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",required=True)
    p.add_argument("--acknowledge-public-data-terms",action="store_true",help="one explicit request, after operator reviews source terms")
    a=p.parse_args()
    if not a.acknowledge_public_data_terms:p.error("review official source terms and explicitly acknowledge")
    root=Path(a.data).resolve();repo=Path(__file__).resolve().parents[1]
    if root==repo or repo in root.parents:p.error("data outside repository required")
    r=run(Archive(root),True)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    if r["status"]!="BODY_ARCHIVED_UNVERIFIED":raise SystemExit(1)
if __name__=="__main__":main()
