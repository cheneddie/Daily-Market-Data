"""Offline publication-list evidence and tick archive gap planning.
No fetches, no source admission, no historical availability inference.
"""
import argparse,datetime as dt,hashlib,json,re,time
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from .collector import Archive,BASE,PAGES,TW,now,decode,archive_path,sha_file
from .source_probe import write_once
from .calendar_preview import day_state

VERSION="gap-plan.v1"
MAX_HTML=5_000_000
FAMILIES=("fut_tick","opt_tick")
TITLE={"fut_tick":"前30個交易日期貨每筆成交資料","opt_tick":"前30個交易日選擇權每筆成交資料"}
def parse_listing(raw,source):
    if source not in FAMILIES or not raw or len(raw)>MAX_HTML:raise ValueError("invalid source or listing size")
    html=decode(raw)
    # Match the visible publication table, not navigation dates or unrelated forms.
    class TableRows(HTMLParser):
        def __init__(self):
            super().__init__();self.rows=[];self.row=None;self.cell=None;self.title="";self.in_title=False
        def handle_starttag(self,t,attrs):
            if t=="title":self.in_title=True
            if t=="tr":self.row=[];self.cell=None
            if self.row is not None and t in ("td","th"):self.cell=["",0]
            if self.cell is not None and t in ("input","button","a"):self.cell[1]+=1
        def handle_data(self,s):
            if self.in_title:self.title+=s
            if self.cell is not None:self.cell[0]+=s
        def handle_endtag(self,t):
            if t=="title":self.in_title=False
            if t in ("td","th") and self.cell is not None:
                if self.row is not None:self.row.append(("".join(self.cell[0].split()),self.cell[1]))
                self.cell=None
            if t=="tr" and self.row is not None:self.rows.append(self.row);self.row=None;self.cell=None
    p=TableRows();p.feed(html);p.close()
    if TITLE[source] not in "".join(p.title.split()):raise ValueError("publication page title missing or wrong family")
    # Header requires date and both file-format columns. Fail closed on changed schema.
    header=None;out={}
    for row in p.rows:
        cells=[c[0] for c in row]
        if len(cells)==4 and cells[0]=="時間" and cells[1]=="日期" and ".rpt" in cells[2].lower() and ".csv" in cells[3].lower():
            if header is not None:raise ValueError("ambiguous publication tables")
            header=True;continue
        if not header:continue
        if len(cells)!=4 or not re.fullmatch(r"20\d{2}/\d{1,2}/\d{1,2}",cells[1]):
            if out:break
            continue
        if row[3][1]<1:raise ValueError("CSV download control missing")
        d=dt.datetime.strptime(cells[1],"%Y/%m/%d").date()
        # Time is displayed by the source, not observed historical receipt.
        t=cells[0].replace("PM"," PM ").replace("AM"," AM ").replace("下午"," PM ").replace("上午"," AM ")
        t=" ".join(t.split())
        # Whitespace was removed by HTML parser. Reinsert separator before clock.
        if "AM" not in t and "PM" not in t:
            t=re.sub(r"^(20\d{2}/\d{1,2}/\d{1,2})(\d{2}:)",r"\1 \2",t)
        parsed=None
        for fmt in ("%Y/%m/%d %p %I:%M:%S","%Y/%m/%d %H:%M:%S"):
            try:parsed=dt.datetime.strptime(t,fmt).replace(tzinfo=TW);break
            except ValueError:pass
        if parsed is None or parsed.date()!=d:raise ValueError("unrecognized publication timestamp")
        if str(d) in out:raise ValueError("duplicate listing date")
        out[str(d)]={"date":str(d),"displayed_publication":parsed.isoformat()}
    if not header or not 1<=len(out)<=30:raise ValueError("publication table empty or unexpected row count")
    return sorted(out.values(),key=lambda r:r["date"])
def import_listing(arc,source,path):
    with Path(path).open("rb") as fp:raw=fp.read(MAX_HTML+1)
    rows=parse_listing(raw,source)
    stamp=now();digest=hashlib.sha256(raw).hexdigest()
    if any(dt.datetime.fromisoformat(r["displayed_publication"])>stamp for r in rows):
        raise ValueError("listing contains future publication time")
    dest=arc.root/"gap_planner"
    write_once(dest/"listings"/"raw"/(digest+".html"),raw)
    data={"source":source,"source_url_claim":BASE+PAGES[source],"sha256":digest,"imported_at":stamp.isoformat(),
          "provenance":"MANUAL_PAGE_UNVERIFIED","rows":rows}
    write_once(dest/"listings"/(stamp.strftime("%Y%m%dT%H%M%S%f")+"_"+source+".json"),json.dumps(data,ensure_ascii=False).encode())
    return data
def latest_listing(arc,source,asof):
    dest=arc.root/"gap_planner"/"listings"
    paths=sorted(dest.glob("*_"+source+".json"),reverse=True)
    if not paths:return None,"NO_LISTING"
    try:
        # Never fall back to an older snapshot if latest evidence is invalid.
        p=paths[0]
        if p.stat().st_size>MAX_HTML:raise ValueError("metadata too large")
        x=json.loads(p.read_text(encoding="utf-8"))
        digest=x["sha256"];observed=dt.datetime.fromisoformat(x["imported_at"])
        if x["source"]!=source or not re.fullmatch(r"[a-f0-9]{64}",digest) or observed.utcoffset() is None or observed>asof:
            raise ValueError("invalid evidence metadata")
        with (dest/"raw"/(digest+".html")).open("rb") as fp:raw=fp.read(MAX_HTML+1)
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("listing hash mismatch")
        x["rows"]=parse_listing(raw,source)
        if any(dt.datetime.fromisoformat(r["displayed_publication"])>observed for r in x["rows"]):raise ValueError("publication after import")
        # Freshness policy is intentionally conservative and never an SLA.
        latest=dt.datetime.fromisoformat(x["rows"][-1]["displayed_publication"])
        state="STALE_LISTING" if (asof-observed)>dt.timedelta(hours=24) or (asof-latest)>dt.timedelta(days=7) else "LISTING_OBSERVED"
        return x,state
    except (OSError,ValueError,KeyError,TypeError):return None,"LISTING_INTEGRITY_ERROR"
def inspect_archive(arc,row,verify_hash,hash_cache):
    try:
        p=archive_path(arc.root,row["path"])
        if not p.is_file():return "ARCHIVE_MISSING"
        if p.stat().st_size!=row["bytes"]:return "ARCHIVE_SIZE_MISMATCH"
        if not re.fullmatch(r"[a-f0-9]{64}",row["sha"]):return "ARCHIVE_METADATA_ERROR"
        if not verify_hash:return "ARCHIVED_HASH_NOT_CHECKED"
        key=(str(p),row["sha"])
        if key not in hash_cache:hash_cache[key]=sha_file(p)==row["sha"]
        return "HASH_OK_QA_PENDING" if hash_cache[key] else "ARCHIVE_HASH_MISMATCH"
    except (ValueError,OSError,TypeError):return "ARCHIVE_METADATA_ERROR"
def plan(arc,start,end,verify_hash=False,asof=None):
    start,end=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    asof=asof or now()
    if asof.utcoffset() is None:raise ValueError("aware as-of required")
    asof=asof.astimezone(TW)
    if end<start or (end-start).days>=31 or end>asof.date():raise ValueError("scope must be <=31 calendar days, no future dates")
    with arc.conn() as c:
        stored=c.execute("SELECT * FROM files WHERE source IN ('fut_tick','opt_tick') AND scope>=? AND scope<=? AND status='ARCHIVED' ORDER BY id DESC",(str(start),str(end))).fetchall()
        block=c.execute("SELECT * FROM blocks WHERE host='www.taifex.com.tw'").fetchone()
    # Only exact dates count. Newest valid receipt orders versions; invalid receipt is a metadata error.
    by={}
    for r in stored:by.setdefault((r["source"],r["scope"]),[]).append(r)
    blocked=bool(block and block["until"]>asof.timestamp())
    listings={};result=[];hash_cache={}
    for source in FAMILIES:
        x,state=latest_listing(arc,source,asof)
        observed={r["date"]:r for r in x["rows"]} if x else {}
        listings[source]={"status":state,"imported_at":x["imported_at"] if x else None,"sha256":x["sha256"] if x else None,"listed_count":len(observed)}
        for i in range((end-start).days+1):
            d=start+dt.timedelta(days=i);k=str(d);versions=by.get((source,k),[])
            chosen=None
            if versions:
                try:
                    def key(r):
                        t=dt.datetime.fromisoformat(r["received"])
                        if t.utcoffset() is None or t>asof:raise ValueError("bad receipt")
                        return t,r["id"]
                    chosen=max(versions,key=key)
                    status=inspect_archive(arc,chosen,verify_hash,hash_cache)
                except (ValueError,TypeError):status="ARCHIVE_METADATA_ERROR"
            elif state!="LISTING_OBSERVED":status=state
            elif k in observed:status="LISTED_MISSING_LOCAL"
            elif k<min(observed):status="OUTSIDE_LISTING_WINDOW"
            else:status="NOT_LISTED"
            # Calendar is auxiliary; never infer publishability from planned market opening.
            row={"source":source,"date":k,"status":status,"calendar_preview":day_state(d),
                "displayed_publication":observed.get(k,{}).get("displayed_publication"),
                "versions":len(versions),"sha256":chosen["sha"] if chosen else None,
                "next_action":"MANUAL_REVIEW" if status.startswith("ARCHIVE_") else
                   "CANDIDATE_ONLY" if status=="LISTED_MISSING_LOCAL" else "NO_REQUEST",
                "request_allowed":False}
            if blocked:row["source_blocked"]=True
            result.append(row)
    result.sort(key=lambda r:(r["date"],r["source"]),reverse=True)
    return {"version":VERSION,"generated_at":asof.isoformat(),"start":str(start),"end":str(end),
        "verify_hash":verify_hash,"source_admitted":False,"source_blocked":blocked,
        "listings":listings,"counts":dict(Counter(r["status"] for r in result)),"rows":result,
        "note":"Manual evidence only; no requests scheduled, no semantic QA, no point-in-time research claim."}
def save_plan(arc,x):
    p=arc.root/"gap_planner"/"plans"/(now().strftime("%Y%m%dT%H%M%S%f")+".json")
    write_once(p,json.dumps(x,ensure_ascii=False,allow_nan=False,indent=2).encode());return p
def read_plan(root):
    paths=sorted((Path(root)/"gap_planner"/"plans").glob("*.json"),reverse=True)
    if not paths:return None
    try:
        if paths[0].stat().st_size>1_000_000:return None
        x=json.loads(paths[0].read_text(encoding="utf-8"))
        if x["version"]!=VERSION or not isinstance(x["rows"],list) or len(x["rows"])>62:return None
        # Never allow stored plan to admit a request.
        x["source_admitted"]=False
        for row in x["rows"]:row["request_allowed"]=False
        return x
    except (OSError,ValueError,TypeError,KeyError):return None
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",required=True)
    sub=p.add_subparsers(dest="command",required=True)
    i=sub.add_parser("import-list");i.add_argument("--source",choices=FAMILIES,required=True);i.add_argument("--html",required=True)
    s=sub.add_parser("plan");s.add_argument("--start");s.add_argument("--end");s.add_argument("--verify-hash",action="store_true")
    a=p.parse_args();root=Path(a.data).resolve();repo=Path(__file__).resolve().parents[1]
    if root==repo or repo in root.parents:p.error("data outside repository required")
    arc=Archive(root)
    if a.command=="import-list":
        x=import_listing(arc,a.source,a.html);print(json.dumps({**x,"rows_count":len(x["rows"])},ensure_ascii=False,indent=2))
    else:
        end=dt.date.fromisoformat(a.end) if a.end else now().date()-dt.timedelta(days=1)
        start=dt.date.fromisoformat(a.start) if a.start else end-dt.timedelta(days=29)
        x=plan(arc,str(start),str(end),a.verify_hash);p=save_plan(arc,x)
        print(json.dumps({"plan":str(p),"counts":x["counts"],"source_admitted":False},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
