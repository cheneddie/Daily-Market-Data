"""Local DMD supervisor and read-only dashboard. python -m dmd_local.app"""
import argparse, datetime as dt, json, os, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from zoneinfo import ZoneInfo
from .collector import Archive,Collector,now,TW,iso
from .research import build,CLASSES
from .tick_audit import audit_new
import requests

ROOT=Path(__file__).resolve().parents[1]
def collection_schedule(d):
    return [(name,dt.datetime.combine(d,dt.time(h,m),TW)) for name,h,m in [("AH_FLOW",6,20),("DAY_FLOW",14,0),("POST_1630",16,30),("TICK_RELEASE",17,10),("TICK_RELEASE",18,10)]]
def schedule(d):
    def at(h,m,z=TW):
        return dt.datetime.combine(d,dt.time(h,m),z).astimezone(TW)
    return sorted([("AM",at(8,20)),("ASIA",at(8,40)),("PM",at(14,40)),("LONDON",at(8,0,ZoneInfo("Europe/London"))-dt.timedelta(minutes=10)),("POST_1630",at(16,30)),("NY",at(9,30,ZoneInfo("America/New_York"))-dt.timedelta(minutes=10))],key=lambda x:x[1])
def atomic_json(path,data):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    os.replace(temp,path)
def global_quotes(arc,slot):
    # Candidate requests remain blocked by require_admission at the HTTP boundary.
    key=os.environ.get("TWELVE_DATA_API_KEY")
    if not key:return {"status":"NOT_CONFIGURED","quotes":[],"note":"需自備行情授權；未設定 Twelve Data key"}
    defaults={"ASIA":"TSM,UMC,ASX,N225,KS11","LONDON":"FTSE,DAX,N225,KS11","NY":"TSM,UMC,ASX,SPX,NDX","POST_1630":"FTSE,DAX,N225,KS11"}
    symbols=os.environ.get("DMD_SYMBOLS_"+slot,os.environ.get("DMD_GLOBAL_SYMBOLS",defaults.get(slot,"TSM,UMC,ASX,N225,KS11"))).split(",")
    symbols=[x.strip() for x in symbols if x.strip()][:10]
    if not symbols:return {"status":"NOT_CONFIGURED","quotes":[]}
    c=Collector(arc)
    try:
        j=json.loads(c.request("https://api.twelvedata.com/quote",params={"symbol":",".join(symbols),"apikey":key},limit=1_000_000))
        if not isinstance(j,dict) or j.get("status")=="error":return {"status":"PROVIDER_ERROR","quotes":[]}
        rows=[]
        for s in symbols:
            r=j.get(s,j if len(symbols)==1 else {})
            if not isinstance(r,dict) or r.get("status")=="error":continue
            rows.append({"symbol":s,"provider_datetime":r.get("datetime"),"timestamp":r.get("timestamp"),"received":iso(),"close":r.get("close"),"previous_close":r.get("previous_close"),"percent_change":r.get("percent_change"),"is_market_open":r.get("is_market_open"),"freshness":"UNVERIFIED"})
        return {"status":"UNVERIFIED" if rows else "PROVIDER_ERROR","quotes":rows,"note":"未驗證各商品市場時間、延遲及行情授權；不可進入機率模型"}
    except Exception as e:return {"status":"UNAVAILABLE","quotes":[],"note":type(e).__name__}
def ai_summary(report):
    # Retain the candidate adapter, but no unvalidated generated text enters reports.
    return {"status":"DISABLED","text":"AI source not admitted"}
    # Optional local Ollama only; no credentials or raw trades leave local machine.
    model=os.environ.get("DMD_OLLAMA_MODEL")
    if not model:return {"status":"NOT_CONFIGURED","text":"AI 未設定；機率與交易劇本資格由量化引擎決定。"}
    prompt="以繁體中文摘要這份盤前研究狀態。只引用提供的數字，不推測市場角色真實意圖，不新增或估計任何機率、不給交易指令。說明缺失、六種情境待驗證、WAIT。輸出簡短文字。\n"+json.dumps(report,ensure_ascii=False)[:16000]
    try:
        r=requests.post("http://127.0.0.1:11434/api/generate",json={"model":model,"prompt":prompt,"stream":False},timeout=(2,60));r.raise_for_status()
        return {"status":"UNVERIFIED_AI_DRAFT","text":str(r.json().get("response",""))[:5000]}
    except Exception as e:return {"status":"UNAVAILABLE","text":type(e).__name__}
def report_cutoff(slot,target):
    if target.tzinfo is None or target.utcoffset() is None:raise ValueError("timezone-aware target required")
    target=target.astimezone(TW)
    if slot=="AM":return target.replace(hour=8,minute=10,second=0,microsecond=0)
    if slot=="PM":return target.replace(hour=14,minute=25,second=0,microsecond=0)
    return target

def archive_data_class(arc):
    # Legacy archives lack per-payload provenance. Never claim validated real data.
    marker=arc.root/"synthetic_fixture.marker"
    return "SYNTHETIC" if marker.is_file() else "REAL_UNVERIFIED"

def report_view(report):
    """Fail-closed read projection. Original report bytes remain immutable."""
    if not isinstance(report,dict):raise ValueError("invalid report object")
    r=dict(report)
    if not all(isinstance(r.get(k),str) for k in ("slot","scheduled","cutoff")):raise ValueError("invalid report metadata")
    r["scenario_probabilities"]={k:None for k in CLASSES}
    r["decision"]="WAIT"
    r["status"]="RESEARCH_ONLY" if r.get("schema_version")=="slice00.1" else "LEGACY_UNVERIFIED"
    r["ai"]={"status":"DISABLED","text":"AI 未通過資料與數字驗證。"}
    r["global"]={"status":"SOURCE_NOT_ADMITTED","quotes":[]}
    return r

def snapshot(arc,slot,target,with_quotes=False):
    # Slice 0: only local archive; provider and AI deliberately disabled pending admission.
    started=now(); cutoff=report_cutoff(slot,target)
    if cutoff>started:raise ValueError("future cutoff prohibited")
    dest=arc.root/"reports";dest.mkdir(exist_ok=True)
    if slot not in ("AM","PM","ASIA","LONDON","NY","POST_1630","MANUAL"):raise ValueError("unknown report slot")
    stamp=target.astimezone(TW).strftime("%Y%m%dT%H%M%S%f" if slot=="MANUAL" else "%Y%m%dT%H%M")
    name=stamp+"_"+slot+"_slice00.json"
    path=dest/name
    if path.exists():return report_view(json.loads(path.read_text(encoding="utf-8")))
    analysis=build(arc,cutoff.isoformat())
    report={"schema_version":"slice00.1","data_class":archive_data_class(arc),"availability_basis":"ARCHIVE_RECEIPT_ONLY","slot":slot,"scheduled":target.isoformat(),"started":started.isoformat(),"cutoff":cutoff.isoformat(),"status":"RESEARCH_ONLY","late":(started-target).total_seconds()>60,"scenario_probabilities":{k:None for k in CLASSES},"decision":"WAIT","analysis":analysis,"global":{"status":"SOURCE_NOT_ADMITTED","quotes":[]},"calendar_status":"UNVERIFIED","reason":"僅限本地封存資料；來源與因果研究資格尚未通過","ai":{"status":"DISABLED","text":"AI 尚未通過資料與數字驗證。"}}
    report["completed"]=now().isoformat()
    report["late"]=report["late"] or (now()-target).total_seconds()>60
    # Apply the same projection on creation and read; the first and later views must agree.
    report=report_view(report)
    # Atomic publish without replacement, including concurrent manual callers.
    import tempfile
    with tempfile.NamedTemporaryFile(dir=dest,suffix=".tmp",delete=False) as fp:
        tmp=Path(fp.name);fp.write(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8"))
    try:
        try:os.link(tmp,path)
        except FileExistsError:return report_view(json.loads(path.read_text(encoding="utf-8")))
    finally:tmp.unlink(missing_ok=True)
    return report
def automatic_schedule_admitted(date):
    # No verified product/session calendar yet; never infer from weekday alone.
    return False

def report_loop(arc,stop):
    while not stop.is_set():
        t=now()
        if automatic_schedule_admitted(t.date()):
            for name,target in schedule(t.date()):
                age=(t-target).total_seconds()
                if not 0<=age<60:continue
                slot=target.isoformat()+"/"+name
                with arc.conn() as c:
                    count=c.execute("INSERT OR IGNORE INTO slots VALUES(?,?,?)",(slot,iso(),"RUNNING")).rowcount
                if not count:continue
                try:snapshot(arc,name,target);status="DONE"
                except Exception as e:arc.log("report",slot,"ERROR",type(e).__name__);status="ERROR"
                with arc.conn() as c:c.execute("UPDATE slots SET status=? WHERE slot=?",(status,slot))
        stop.wait(5)
def download_loop(arc,stop,days):
    if not automatic_schedule_admitted(now().date()):return
    collector=Collector(arc)
    next_bootstrap=0
    while not stop.is_set():
        t=now()
        try:
            # Collection and report threads are separate; a late source never overwrites a report.
            if automatic_schedule_admitted(t.date()):
                for name,target in collection_schedule(t.date()):
                    if not 0<=(t-target).total_seconds()<600:continue
                    slot="COLLECT/"+target.isoformat()+"/"+name
                    with arc.conn() as conn:
                        count=conn.execute("INSERT OR IGNORE INTO slots VALUES(?,?,?)",(slot,iso(),"RUNNING")).rowcount
                    if not count:continue
                    try:collector.daily_refresh(name);status="DONE_ATTEMPT"
                    except Exception as e:arc.log("collection",slot,"ERROR",type(e).__name__);status="ERROR"
                    with arc.conn() as conn:conn.execute("UPDATE slots SET status=? WHERE slot=?",(status,slot))
                    atomic_json(arc.root/"analysis.json",build(arc,iso()))
            if time.monotonic()>=next_bootstrap:
                collector.bootstrap(days)
                audit_new(arc,max_files=2)
                atomic_json(arc.root/"analysis.json",build(arc,iso()))
                # Resume incomplete bounded backfill at most every six hours; not an hourly full scrape.
                next_bootstrap=time.monotonic()+21600
        except Exception as e:
            arc.log("bootstrap","rolling","ERROR",type(e).__name__)
            next_bootstrap=time.monotonic()+21600
        stop.wait(10)
def serve(arc,port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host","") not in (f"127.0.0.1:{port}",f"localhost:{port}"):
                self.send_error(403);return
            if self.path=="/":
                raw=(ROOT/"dashboard"/"local.html").read_bytes();self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            elif self.path=="/api/status":
                out=arc.status()
                out["data_class"]=archive_data_class(arc)
                try:out["bootstrap_window"]=json.loads((arc.root/"bootstrap_window.json").read_text(encoding="utf-8"))
                except (OSError,ValueError):out["bootstrap_window"]=None
                try:out["analysis"]=json.loads((arc.root/"analysis.json").read_text(encoding="utf-8"))
                except (OSError,ValueError):out["analysis"]=None
                reports=[]
                for p in sorted((arc.root/"reports").glob("*.json"),reverse=True)[:10]:
                    try:reports.append(report_view(json.loads(p.read_text(encoding="utf-8"))))
                    except (OSError,ValueError):pass
                out["reports"]=reports
                out["tick_audits"]=[]
                for p in sorted((arc.root/"tick_audit").glob("*.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:30]:
                    try:
                        j=json.loads(p.read_text(encoding="utf-8"));groups=j.pop("groups",[]);j["group_count"]=len(groups);j["odd_bs"]=sum(g["odd_bs"] for g in groups);out["tick_audits"].append(j)
                    except (OSError,ValueError,KeyError):pass
                from .calendar_preview import preview
                out["calendar_preview"]=preview(now().date())
                out["schedule_status"]="DISABLED_CALENDAR_AND_SOURCE_NOT_ADMITTED"
                out["schedule"]=[{"name":n,"time":t.isoformat()} for n,t in sorted(schedule(now().date())+collection_schedule(now().date()),key=lambda x:x[1])]
                raw=json.dumps(out,ensure_ascii=False,allow_nan=False).encode();self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8")
            elif self.path.split("?",1)[0]=="/api/canonical-evidence":
                from urllib.parse import urlsplit,parse_qs
                from .canonical_evidence import build as canonical_build,aware
                try:
                    q=parse_qs(urlsplit(self.path).query,strict_parsing=True,max_num_fields=3)
                    if set(q)-{"start","end","cutoff"} or any(len(v)!=1 for v in q.values()):raise ValueError("invalid query")
                    t=now();end=q.get("end",[str(t.date())])[0]
                    start=q.get("start",[str(dt.date.fromisoformat(end)-dt.timedelta(days=29))])[0]
                    cutoff=aware(q["cutoff"][0]) if "cutoff" in q else t
                    if cutoff>t:raise ValueError("future cutoff")
                    result=canonical_build(arc.root,start,end,cutoff)
                    rows=result.pop("rows");result["row_count"]=len(rows);result["rows_preview"]=rows[:40]
                    for product in result["products"].values():
                        errors=product.pop("errors");product["error_count"]=len(errors);product["errors_preview"]=errors[:10]
                    raw=json.dumps(result,ensure_ascii=False,allow_nan=False).encode();self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8")
                except (ValueError,TypeError,OverflowError):
                    self.send_error(400,"Invalid scope or cutoff");return
            elif self.path=="/api/manual-probe":
                from .manual_probe import latest_observation
                raw=json.dumps(latest_observation(arc.root),ensure_ascii=False,allow_nan=False).encode();self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8")
            elif self.path=="/api/gap-plan":
                from .gap_planner import read_plan
                raw=json.dumps(read_plan(arc.root),ensure_ascii=False,allow_nan=False).encode();self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8")
            elif self.path=="/api/source-inspections":
                from .source_probe import list_inspections
                raw=json.dumps(list_inspections(arc.root),ensure_ascii=False,allow_nan=False).encode();self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8")
            elif self.path=="/prototype":
                raw=(ROOT/"dashboard"/"index.html").read_bytes();self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            else:self.send_error(404);return
            self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(raw)
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    port=server.server_address[1]
    return server
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["start","bootstrap","analyze","report","schedule","audit-ticks"])
    parser.add_argument("--data",default=os.environ.get("DMD_DATA_DIR",str(Path.home()/"DMD-MarketData")))
    parser.add_argument("--days",type=int,default=30)
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--offline",action="store_true",help="compatibility flag; local-only is the default")
    parser.add_argument("--online",action="store_true",help="reserved; admission gate is closed in Slice 0")
    parser.add_argument("--slot",choices=["AM","PM","MANUAL"],default="MANUAL")
    parser.add_argument("--date",type=dt.date.fromisoformat,help="explicit local date for AM/PM archive replay")
    args=parser.parse_args()
    if args.online or args.command=="bootstrap":parser.error("SOURCE_NOT_ADMITTED: automatic collection disabled; use offline mode")
    if not 1<=args.days<=30:parser.error("--days must be 1..30")
    if args.command=="schedule":
        print(json.dumps([(n,t.isoformat()) for n,t in schedule(now().date())],ensure_ascii=False));return
    root=Path(args.data).resolve()
    if root==ROOT or ROOT in root.parents:parser.error("data must stay outside Git repository")
    arc=Archive(root)
    if args.command=="audit-ticks":print("files audited:",audit_new(arc,max_files=60));return
    if args.command=="analyze":atomic_json(arc.root/"analysis.json",build(arc,iso()));return
    if args.command=="report":
        if args.slot=="MANUAL":
            if args.date:parser.error("--date requires AM or PM")
            target=now()
        else:
            if not args.date:parser.error("AM/PM archive replay requires explicit --date")
            target=dict(schedule(args.date))[args.slot]
        print(json.dumps(snapshot(arc,args.slot,target,False),ensure_ascii=False));return
    # Exclusive supervisor lease, OS releases on exit/crash. One collector at a time.
    lock=open(arc.root/"worker.lock","a+b");lock.seek(0);lock.write(b"0");lock.flush();lock.seek(0)
    try:
        if os.name=="nt":
            import msvcrt;msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl;fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:raise SystemExit("DMD worker already running; stop it before another bootstrap")
    server=serve(arc,args.port);stop=threading.Event()
    print("DMD local dashboard: http://127.0.0.1:"+str(args.port),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:stop.set();server.server_close();lock.close()
if __name__=="__main__":main()
