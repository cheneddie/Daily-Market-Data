"""Manual TX/MTX source inspection; no network, no source admission.

A user-supplied CSV is not an authenticated HTTP response. Its import timestamp
is an observation of local bytes, NOT the original publication/reception time.
This evidence is isolated from the legacy trading research archive.
"""
import argparse,csv,datetime as dt,hashlib,io,json,os,re,tempfile
from pathlib import Path
from .collector import TW,now,clean

SCHEMA="tx-mtx-csv-probe.v1"
SOURCE="https://www.taifex.com.tw/cht/3/futDailyMarketView"
MAX_BYTES=20_000_000
ALIASES={"date":("日期","交易日期"),"product":("契約代號","契約","商品代號"),
 "contract":("到期月份(週別)","到期月份（週別）","到期月份"),
 "session":("交易時段","交易時段別"),"open":("開盤價",),"high":("最高價",),
 "low":("最低價",),"close":("最後成交價","收盤價"),
 "combined_volume":("合計成交量",),"day_volume":("一般交易時段成交量",),
 "night_volume":("盤後交易時段成交量",),"generic_volume":("成交量","成交口數"),
 "oi":("未沖銷契約數","未沖銷契約量","未沖銷契約數量")}
REQUIRED=("date","product","contract","session","open","high","low","close")
MISSING={"","-","--"}
def parse_date(s):
    if not re.fullmatch(r"20\d{2}[-/]\d{1,2}[-/]\d{1,2}|20\d{6}",s):return None
    try:
        if s.isdigit():return dt.datetime.strptime(s,"%Y%m%d").date().isoformat()
        return dt.date(*map(int,re.split("[-/]",s))).isoformat()
    except ValueError:return None
def uint(s):
    if s in MISSING:return None
    if not re.fullmatch(r"\d+|\d{1,3}(,\d{3})+",s):raise ValueError("not an unsigned integer")
    return int(s.replace(",",""))
def inspect(raw,product,start,end,*,mixed_scope=False):
    if product not in ("TX","MTX"):raise ValueError("only TX or MTX")
    start,end=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    if not start<=end or (end-start).days>=31:raise ValueError("scope must be <=31 calendar days")
    if not raw or len(raw)>MAX_BYTES:raise ValueError("file empty or too large")
    try:text=raw.decode("utf-8-sig");encoding="utf-8-sig"
    except UnicodeDecodeError:text=raw.decode("cp950");encoding="cp950"
    reader=csv.reader(io.StringIO(text,newline=""),strict=True)
    header=next(reader,[])
    names=[clean(x) for x in header]
    if len(names)!=len(set(names)):raise ValueError("duplicate header")
    fields={}
    for k,aliases in ALIASES.items():
        matches=[i for i,h in enumerate(names) if h in aliases]
        if len(matches)>1:raise ValueError("ambiguous header: "+k)
        if matches:fields[k]=matches[0]
    if any(k not in fields for k in REQUIRED):raise ValueError("required header missing")
    rows=[];keys={};excluded=[];errors=[]
    for record in reader:
        line=reader.line_num
        if not record or not any(v.strip() for v in record):continue
        if len(record)!=len(names):
            errors.append({"line":line,"reason":"ROW_WIDTH"});continue
        def val(k):return record[fields[k]].strip() if k in fields else ""
        p=val("product");d=parse_date(val("date"));m=val("contract")
        s={"一般":"DAY","一般交易時段":"DAY","一般交易":"DAY","日盤":"DAY","盤後":"NIGHT","盤後交易時段":"NIGHT","盤後交易":"NIGHT","夜盤":"NIGHT"}.get(val("session"))
        if mixed_scope and (p!=product or (d and not start.isoformat()<=d<=end.isoformat())):
            excluded.append({"line":line,"reason":"OUTSIDE_REQUESTED_SCOPE"});continue
        if p!=product or not d or not start.isoformat()<=d<=end.isoformat() or not s:
            errors.append({"line":line,"reason":"PRODUCT_DATE_SESSION_SCOPE"});continue
        if re.fullmatch(r"20\d{2}(0[1-9]|1[0-2])/20\d{2}(0[1-9]|1[0-2])",m):
            excluded.append({"line":line,"reason":"CALENDAR_SPREAD"});continue
        if not re.fullmatch(r"20\d{2}(0[1-9]|1[0-2])(?:W[1245])?",m) or (p=="TX" and "W" in m):
            errors.append({"line":line,"reason":"CONTRACT_FORMAT"});continue
        key=(d,p,m,s)
        if key in keys:
            errors.append({"line":line,"reason":"DUPLICATE_KEY","first_line":keys[key]});continue
        keys[key]=line
        r={"line":line,"trading_date":d,"product":p,"contract":m,"session":s,
           "calendar_status":"UNVERIFIED","price_status":"FORMAT_OK","volume_status":"UNVERIFIED_SCOPE","oi_status":"UNVERIFIED_SCOPE","reasons":[]}
        for k in ("open","high","low","close","combined_volume","day_volume","night_volume","generic_volume","oi"):
            try:r[k]=uint(val(k))
            except ValueError:r[k]=None;r["reasons"].append("INVALID_"+k.upper())
        prices=[r[k] for k in ("open","high","low","close")]
        if any(x is None or x<=0 for x in prices) or not (r["low"]<=min(r["open"],r["close"])<=max(r["open"],r["close"])<=r["high"]):
            r["price_status"]="BLOCKED";r["reasons"].append("OHLC_MISSING_OR_INVALID")
        # Explicit day/night quantities only, generic/combined retained for inspection.
        r["session_volume"]=r["day_volume"] if s=="DAY" else r["night_volume"]
        if r["session_volume"] is None:r["reasons"].append("SESSION_VOLUME_NOT_EXPLICIT")
        if s=="DAY" and all(r[k] is not None for k in ("day_volume","night_volume","combined_volume")) and r["day_volume"]+r["night_volume"]!=r["combined_volume"]:
            r["volume_status"]="BLOCKED";r["reasons"].append("COMBINED_VOLUME_MISMATCH")
        if any(x.startswith("INVALID_") and "VOLUME" in x for x in r["reasons"]):r["volume_status"]="BLOCKED"
        if s=="NIGHT":
            if r["oi"] is not None:r["reasons"].append("NIGHT_OI_UNEXPECTED")
            r["oi"]=None;r["oi_status"]="NOT_PUBLISHED_FOR_SESSION"
        if "INVALID_OI" in r["reasons"]:r["oi_status"]="BLOCKED"
        rows.append(r)
    return {"schema":SCHEMA,"source_url_claim":SOURCE,"data_class":"USER_SUPPLIED_UNVERIFIED",
      "source_admission":False,"availability_basis":"LOCAL_IMPORT_ONLY","published_at":None,
      "original_received_at":None,"available_for_historical_forecast":False,"encoding":encoding,
      "sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"scope":{"product":product,"start":str(start),"end":str(end)},
      "headers":names,"rows":rows,"errors":errors,"excluded":excluded,"rows_count":len(rows),
      "status":"BLOCKED" if errors or not rows else "INSPECTION_ONLY",
      "note":"No official payload authentication, calendar, coverage, release-time or volume reconciliation. No prediction."}

def write_once(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as fp:
        tmp=Path(fp.name);fp.write(data);fp.flush();os.fsync(fp.fileno())
    try:
        try:os.link(tmp,path)
        except FileExistsError:
            if path.read_bytes()!=data:raise ValueError("immutable file mismatch")
    finally:tmp.unlink(missing_ok=True)

def ingest(root,path,product,start,end):
    root=Path(root).resolve();repo=Path(__file__).resolve().parents[1]
    if root==repo or repo in root.parents:raise ValueError("data directory must be outside repo")
    with Path(path).open("rb") as fp:raw=fp.read(MAX_BYTES+1)
    r=inspect(raw,product,start,end)
    r["imported_at"]=now().isoformat()
    digest=r["sha256"];scope=product+"_"+start+"_"+end
    dest=root/"source_inspection"
    write_once(dest/"raw"/(digest+".csv"),raw)
    # Every inspection is independent; no mutation of original receipts or archive.
    stamp=now().strftime("%Y%m%dT%H%M%S%f")
    write_once(dest/"reports"/(stamp+"_"+scope+"_"+digest[:12]+".json"),
        json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2).encode("utf-8"))
    return r
def list_inspections(root):
    out=[]
    dest=Path(root)/"source_inspection"
    for path in sorted((dest/"reports").glob("*.json"),reverse=True)[:10]:
        try:
            if path.stat().st_size>100_000_000:continue
            r=json.loads(path.read_text(encoding="utf-8"))
            digest=r["sha256"]
            if not re.fullmatch(r"[a-f0-9]{64}",digest):continue
            raw_path=dest/"raw"/(digest+".csv")
            with raw_path.open("rb") as fp:raw=fp.read(MAX_BYTES+1)
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("raw hash mismatch")
            scope=r["scope"]
            # Recompute from bytes: persisted report contents are not authoritative.
            x=inspect(raw,scope["product"],scope["start"],scope["end"])
            out.append({"scope":scope,"sha256":digest,"imported_at":r.get("imported_at"),"status":x["status"],
              "data_class":x["data_class"],"rows_count":x["rows_count"],"error_count":len(x["errors"]),
              "excluded_count":len(x["excluded"]),"rows_preview":x["rows"][:20],"errors_preview":x["errors"][:10]})
        except (OSError,ValueError,KeyError,TypeError,UnicodeError,csv.Error):
            out.append({"status":"INTEGRITY_OR_SCHEMA_ERROR","data_class":"USER_SUPPLIED_UNVERIFIED","rows_preview":[]})
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",required=True);p.add_argument("--csv",required=True)
    p.add_argument("--product",choices=["TX","MTX"],required=True);p.add_argument("--start",required=True);p.add_argument("--end",required=True)
    a=p.parse_args();r=ingest(a.data,a.csv,a.product,a.start,a.end)
    print(json.dumps({k:v for k,v in r.items() if k not in ("rows","errors","excluded")}|{"errors":len(r["errors"]),"excluded":len(r["excluded"])},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
