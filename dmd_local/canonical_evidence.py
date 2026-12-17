"""Canonical evidence projection, not a trading-data admission path."""
import argparse,csv,datetime as dt,hashlib,json,re
from pathlib import Path
from .collector import TW,now
from .manual_probe import URL,CAP
from .source_probe import inspect,write_once
VERSION="canonical-evidence.v1"

def aware(s):
    t=dt.datetime.fromisoformat(s)
    if t.utcoffset() is None:raise ValueError("naive clock")
    return t.astimezone(TW)

def build(root,start,end,cutoff):
    root=Path(root);cutoff=aware(cutoff) if isinstance(cutoff,str) else aware(cutoff.isoformat())
    start,end=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    if end<start or (end-start).days>=31:raise ValueError("scope <=31 calendar days")
    result={"schema":VERSION,"cutoff":cutoff.isoformat(),"start":str(start),"end":str(end),
        "source_admitted":False,"forecast_eligible":False,"published_at":None,
        "availability_basis":"OBSERVATION_COMPLETION_ONLY_UNVERIFIED","status":"NO_OBSERVATION","rows":[],"products":{}}
    dest=root/"manual_probe";eligible=[]
    try:
        for p in (dest/"observations").glob("*.json"):
            if p.stat().st_size>1_000_000:raise ValueError("metadata cap")
            r=json.loads(p.read_text(encoding="utf-8"))
            started,finished=aware(r["started_at"]),aware(r["finished_at"])
            if started>finished:raise ValueError("reversed clocks")
            if finished<=cutoff:eligible.append((finished,p.name,r))
        if not eligible:return result
        _,name,r=max(eligible,key=lambda item:(item[0],item[1]))
        result["observation_id"]=name
        if r.get("schema")!="manual-probe.v1" or r.get("source_url")!=URL or r.get("mode")!="OPERATOR_PROBE_ONLY":
            raise ValueError("wrong observation identity")
        if r.get("status")!="BODY_ARCHIVED_UNVERIFIED" or r.get("status_code")!=200:
            result["status"]="LATEST_OBSERVATION_FAILED";return result
        a,b,c,d=[aware(r[k]) for k in ("started_at","headers_received_at","body_received_at","finished_at")]
        if not a<=b<=c<=d<=cutoff:raise ValueError("invalid observation clocks")
        digest=r["sha256"]
        if not re.fullmatch(r"[a-f0-9]{64}",digest):raise ValueError("bad digest")
        with (dest/"raw"/(digest+".csv")).open("rb") as fp:raw=fp.read(CAP+1)
        if len(raw)>CAP or len(raw)!=r["bytes"] or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("raw integrity")
        result.update({"sha256":digest,"body_received_at":c.isoformat(),"observation_completed_at":d.isoformat()})
        for product in ("TX","MTX"):
            x=inspect(raw,product,str(start),str(end),mixed_scope=True)
            result["products"][product]={"status":x["status"],"rows":len(x["rows"]),"errors":x["errors"],"excluded_count":len(x["excluded"])}
            for row in x["rows"]:
                result["rows"].append({**row,"raw_sha256":digest,"observation_id":name,
                    "forecast_eligible":False,"source_admitted":False})
        result["status"]="INSPECTION_ONLY" if all(x["status"]=="INSPECTION_ONLY" for x in result["products"].values()) else "PARTIAL_OR_BLOCKED"
        return result
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,csv.Error):
        result.update({"status":"INTEGRITY_OR_SCHEMA_ERROR","rows":[],"products":{}})
        return result

def save(root,result):
    # Immutable output; identical snapshot bytes share a name.
    raw=json.dumps(result,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2).encode()
    path=Path(root)/"canonical_evidence"/(hashlib.sha256(raw).hexdigest()+".json")
    write_once(path,raw);return path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",required=True)
    p.add_argument("--start",required=True);p.add_argument("--end",required=True);p.add_argument("--cutoff")
    a=p.parse_args();root=Path(a.data).resolve();repo=Path(__file__).resolve().parents[1]
    if root==repo or repo in root.parents:p.error("data outside repo required")
    cutoff=aware(a.cutoff) if a.cutoff else now()
    if cutoff>now():p.error("future cutoff")
    r=build(root,a.start,a.end,cutoff)
    path=save(root,r)
    print(json.dumps({"status":r["status"],"rows":len(r["rows"]),"snapshot":str(path),"forecast_eligible":False},ensure_ascii=False))
if __name__=="__main__":main()
