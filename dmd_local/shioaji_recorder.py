"""Read-only Shioaji streaming pilot, explicitly opt-in.
Do not run multiple clients against same account without confirming broker limits.
No orders, no historical polling, no automatic relogin."""
import argparse,datetime as dt,gzip,json,os,queue,threading,time
from pathlib import Path
from .collector import Archive,iso,now

def run(root,codes,simulation=True):
    raise PermissionError("SOURCE_NOT_ADMITTED: Shioaji recorder blocked pending broker and QA validation")
    import shioaji as sj
    root=Path(root).resolve()
    repo=Path(__file__).resolve().parents[1]
    if repo==root or repo in root.parents:raise ValueError("data must be outside repository")
    if not codes or len(codes)>10 or len(codes)!=len(set(codes)):raise ValueError("explicit 1-10 unique actual contracts")
    if any(x.endswith(("R1","R2")) for x in codes):raise ValueError("continuous contracts prohibited; use actual contract codes")
    arc=Archive(root);api=sj.Shioaji(simulation=simulation)
    q=queue.Queue(maxsize=20000);stop=threading.Event();dropped=0
    def cb(exchange,tick):
        nonlocal dropped
        try:
            if hasattr(tick,"model_dump"):raw=tick.model_dump()
            elif hasattr(tick,"dict"):raw=tick.dict()
            elif hasattr(tick,"to_dict"):raw=tick.to_dict()
            else:raw={k:getattr(tick,k) for k in ("code","datetime","date","time","close","volume","total_volume","tick_type","simtrade","bid_side_total_vol","ask_side_total_vol") if hasattr(tick,k)}
            q.put_nowait({"receive":iso(),"event":raw})
        except queue.Full:dropped+=1
        except Exception:dropped+=1
    def writer():
        dest=root/"shioaji";dest.mkdir(exist_ok=True)
        fp=None;hour=None
        try:
            while not stop.is_set() or not q.empty():
                try:row=q.get(timeout=1)
                except queue.Empty:continue
                h=row["receive"][:13].replace(":","-")
                if h!=hour:
                    if fp:fp.close()
                    fp=gzip.open(dest/(h+"_"+str(os.getpid())+".jsonl.gz"),"at",encoding="utf-8",compresslevel=3);hour=h
                fp.write(json.dumps(row,ensure_ascii=False,default=str)+"\n")
                if q.empty():fp.flush()
        except Exception as e:
            arc.log("shioaji","stream","ERROR",type(e).__name__);stop.set()
        finally:
            if fp:fp.close()
    active=[];worker=None
    try:
        api.login(api_key=os.environ["SJ_API_KEY"],secret_key=os.environ["SJ_SEC_KEY"])
        api.set_on_tick_fop_v1_callback(cb)
        worker=threading.Thread(target=writer);worker.start()
        for code in codes:
            contract=api.contracts.get(code)
            if not contract or getattr(contract,"code",None)!=code:raise ValueError("contract lookup mismatch: "+code)
            api.subscribe(contract,quote_type=sj.QuoteType.Tick)
            active.append(contract);time.sleep(1)
        arc.log("shioaji","stream","UNVERIFIED","subscribed explicit contracts; raw archive, no market QA")
        last=0
        while not stop.wait(1):
            if dropped:
                arc.log("shioaji","stream","VOLUME_QUARANTINE","callback loss; session not eligible");break
            if time.monotonic()-last>60:
                arc.log("shioaji","stream","UNVERIFIED",f"queue={q.qsize()}; no gap/volume reconciliation yet");last=time.monotonic()
    except KeyboardInterrupt:pass
    finally:
        for c in active:
            try:api.unsubscribe(c,quote_type=sj.QuoteType.Tick)
            except Exception:pass
        stop.set()
        if worker:worker.join(timeout=30)
        try:api.logout()
        except Exception:pass
        arc.log("shioaji","stream","STOPPED",f"dropped={dropped}; verify gaps and volumes independently")
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",default=os.environ.get("DMD_DATA_DIR",str(Path.home()/"DMD-MarketData")));p.add_argument("--codes",required=True);p.add_argument("--production-quotes",action="store_true",help="opt into broker production quote login; no trading implemented");a=p.parse_args()
    run(a.data,[x.strip() for x in a.codes.split(",") if x.strip()],not a.production_quotes)
if __name__=="__main__":main()
