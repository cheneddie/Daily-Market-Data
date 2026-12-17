"""Local-only DMD collection and immutable archive. No order endpoints."""
import csv, datetime as dt, hashlib, io, json, os, re, sqlite3, time, zipfile
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
import requests

TW=ZoneInfo("Asia/Taipei")
BASE="https://www.taifex.com.tw"
INST={"large_fut":"largeTraderFut","large_opt":"largeTraderOpt","inst_opt_day":"callsAndPutsDate","inst_opt_ah":"callsAndPutsDateAh","inst_fut_day":"futContractsDate","inst_fut_ah":"futContractsDateAh"}
PAGES={"fut_tick":"/cht/3/futPrevious30DaysSalesData","opt_tick":"/cht/3/optPrevious30DaysSalesData"}
def now(): return dt.datetime.now(TW)
def iso(): return now().isoformat()
def slash(d): return d.strftime("%Y/%m/%d")
def clean(v): return str(v).strip().lstrip("\ufeff").replace("*","").strip()
def decode(raw):
    for enc in ("utf-8-sig","cp950"):
        try: return raw.decode(enc)
        except UnicodeDecodeError: pass
    raise ValueError("unrecognized CSV encoding")
def csv_rows(raw):
    lines=csv.reader(io.StringIO(decode(raw)))
    for row in lines:
        names=[clean(v) for v in row]
        if any(k in names for k in ("交易日期","日期","Date","成交日期")) and len(names)>=3:
            if len(set(names))!=len(names): raise ValueError("duplicate column labels")
            return names,[dict(zip(names,r)) for r in lines if len(r)==len(names) and r and clean(r[0]) not in ("交易日期","日期","Date","成交日期")]
    raise ValueError("CSV header not recognized")
def extract_dates(text):
    # Listed publication rows contain a date next to a download input; never guess weekends.
    from html.parser import HTMLParser
    class Rows(HTMLParser):
        def __init__(self): super().__init__(); self.rows=[]; self.inrow=False; self.cells=[]; self.cell=None; self.inputs=0
        def handle_starttag(self,t,attrs):
            if t=="tr": self.inrow=True; self.cells=[]; self.inputs=0
            if self.inrow and t=="td": self.cell=""
            if self.inrow and t=="input": self.inputs+=1
        def handle_data(self,s):
            if self.cell is not None: self.cell+=s
        def handle_endtag(self,t):
            if t=="td" and self.cell is not None: self.cells.append(self.cell.strip()); self.cell=None
            if t=="tr" and self.inrow:
                if self.inputs: self.rows.extend(c for c in self.cells if re.fullmatch(r"20\d{2}/\d{1,2}/\d{1,2}",c))
                self.inrow=False
    p=Rows();p.feed(text)
    return sorted({dt.datetime.strptime(s,"%Y/%m/%d").date() for s in p.rows})
def tick_url(kind,d):
    stem=d.strftime("%Y_%m_%d")
    return BASE+"/file/taifex/Dailydownload/"+("DailydownloadCSV/Daily_" if kind=="fut_tick" else "OptionsDailydownloadCSV/OptionsDaily_")+stem+".zip"

def sha_file(path):
    sha=hashlib.sha256()
    with Path(path).open("rb") as fp:
        for chunk in iter(lambda:fp.read(1024*1024),b""):sha.update(chunk)
    return sha.hexdigest()
def archive_path(root,relative):
    root=Path(root).resolve()
    p=(root/relative).resolve()
    if root/"raw" not in p.parents:raise ValueError("archive path escapes raw directory")
    return p

class Archive:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/"manifest.sqlite"
        with self.conn() as c:
            c.executescript("""PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, source TEXT, scope TEXT, sha TEXT, path TEXT, bytes INTEGER, received TEXT, rows INTEGER, status TEXT, UNIQUE(source,scope,sha));
            CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, source TEXT, scope TEXT, time TEXT, status TEXT, detail TEXT);
            CREATE TABLE IF NOT EXISTS requests(host TEXT, epoch REAL, bytes INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS blocks(host TEXT PRIMARY KEY, until REAL, reason TEXT);
            CREATE TABLE IF NOT EXISTS slots(slot TEXT PRIMARY KEY, started TEXT, status TEXT);
            """)
    def conn(self):
        c=sqlite3.connect(self.db,timeout=20); c.row_factory=sqlite3.Row; return c
    def log(self,s,k,status,detail=""):
        with self.conn() as c:c.execute("INSERT INTO jobs(source,scope,time,status,detail) VALUES(?,?,?,?,?)",(s,k,iso(),status,str(detail)[:500]))
    def existing(self,s,k):
        with self.conn() as c:
            for r in c.execute("SELECT * FROM files WHERE source=? AND scope=? AND status='ARCHIVED' ORDER BY id DESC",(s,k)):
                try:
                    p=archive_path(self.root,r["path"])
                    if p.is_file() and p.stat().st_size==r["bytes"]:return dict(r)
                except (OSError,ValueError):pass
    def register(self,s,k,tmp,rows):
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}",s):raise ValueError("invalid archive source")
        tmp=Path(tmp);digest=sha_file(tmp)
        dest=archive_path(self.root,Path("raw")/s/(digest+tmp.suffix))
        dest.parent.mkdir(parents=True,exist_ok=True);size=tmp.stat().st_size
        # No overwrite even if destination is corrupt. Preserve evidence for repair.
        try:os.link(tmp,dest)
        except FileExistsError:
            if dest.stat().st_size!=size or sha_file(dest)!=digest:
                raise ValueError("content-addressed destination integrity mismatch")
        tmp.unlink()
        with self.conn() as c:c.execute("INSERT OR IGNORE INTO files(source,scope,sha,path,bytes,received,rows,status) VALUES(?,?,?,?,?,?,?,'ARCHIVED')",(s,k,digest,str(dest.relative_to(self.root)),size,iso(),rows))
        self.log(s,k,"ARCHIVED",f"{size} bytes; schema/transport only; market QA pending")
    def status(self):
        with self.conn() as c:return {"coverage":{r["source"]:{"scopes":r["scopes"],"versions":r["versions"]} for r in c.execute("SELECT source,count(DISTINCT scope) AS scopes,count(*) AS versions FROM files WHERE status='ARCHIVED' GROUP BY source")},"files":[dict(r) for r in c.execute("SELECT * FROM files ORDER BY id DESC LIMIT 500")],"jobs":[dict(r) for r in c.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 200")],"slots":[dict(r) for r in c.execute("SELECT * FROM slots ORDER BY started DESC LIMIT 50")],"blocks":[dict(r) for r in c.execute("SELECT * FROM blocks")]}
class BudgetError(Exception): pass
# Exact admitted endpoint/method pairs only. Empty until Slice 1 evidence review.
ADMITTED_ENDPOINTS=frozenset()
def require_admission(method,url):
    if (method.upper(),url) not in ADMITTED_ENDPOINTS:
        raise PermissionError("SOURCE_NOT_ADMITTED: external download disabled pending source evidence")
class Collector:
    def __init__(self,arc,delay=10,session=None):
        self.a=arc; self.delay=max(10,delay);self.http=session or requests.Session()
    def reserve(self,host):
        # Persistent across restarts, one worker, shared TAIFEX budget.
        with self.a.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            t=time.time();b=c.execute("SELECT * FROM blocks WHERE host=?",(host,)).fetchone()
            if b and b["until"]>t:raise BudgetError("source blocked: "+b["reason"])
            n,last=c.execute("SELECT count(*),max(epoch) FROM requests WHERE host=? AND epoch>?",(host,t-3600)).fetchone()
            if n>=24:raise BudgetError("24 requests/hour budget")
            total=c.execute("SELECT coalesce(sum(bytes),0) FROM requests WHERE host=? AND epoch>?",(host,t-86400)).fetchone()[0]
            if total>=2_000_000_000:raise BudgetError("2 GB/24h soft budget")
            if last and t-last<self.delay:time.sleep(self.delay-(t-last))
            c.execute("INSERT INTO requests(host,epoch) VALUES(?,?)",(host,time.time()))
            return c.execute("SELECT last_insert_rowid()").fetchone()[0]
    def request_to_file(self,url,method="GET",params=None,data=None,referer=None,limit=300_000_000,*,suffix=".part"):
        require_admission(method,url)
        return self._transport_to_file(url,method,params,data,referer,limit,suffix=suffix)
    def _transport_to_file(self,url,method="GET",params=None,data=None,referer=None,limit=300_000_000,*,suffix=".part",observation=None):
        """Internal transport; caller must establish admission or bounded manual probe authority."""
        from .streaming import spool,CHUNK
        host=urlparse(url).hostname
        if host not in ("www.taifex.com.tw","www.twse.com.tw","api.twelvedata.com"):raise ValueError("host not allowlisted")
        import shutil
        disk=shutil.disk_usage(self.a.root)
        if disk.free<max(2_000_000_000,disk.total*.10):raise BudgetError("local disk below safety watermark")
        rid=self.reserve(host);n=0
        def count(size):
            nonlocal n
            n=size
        try:
            headers={"User-Agent":"DMD-local-research/0.3 (single-worker; low-rate)"}
            if referer:headers["Referer"]=referer
            with self.http.request(method,url,params=params,data=data,headers=headers,timeout=(5,12) if host=="api.twelvedata.com" else (15,90),stream=True,allow_redirects=False) as r:
                if observation is not None:
                    observation["status_code"]=r.status_code
                    observation["headers_received_at"]=iso()
                    observation["headers"]={k:r.headers.get(k) for k in ("Date","Content-Type","Content-Length","Content-Encoding","Last-Modified","ETag","Retry-After") if r.headers.get(k) is not None}
                if r.status_code in (403,429):
                    until=time.time()+ (86400*365 if r.status_code==403 else 1800)
                    if r.status_code==429:
                        from email.utils import parsedate_to_datetime
                        val=r.headers.get("Retry-After","")
                        try: until=max(until,time.time()+int(val))
                        except ValueError:
                            try:until=max(until,parsedate_to_datetime(val).timestamp())
                            except (TypeError,ValueError):pass
                    with self.a.conn() as c:c.execute("INSERT OR REPLACE INTO blocks VALUES(?,?,?)",(host,until,str(r.status_code)))
                    raise BudgetError("HTTP "+str(r.status_code)+"; stop this source")
                if r.status_code!=200:raise ValueError("HTTP "+str(r.status_code))
                path,size,digest=spool(r.iter_content(CHUNK),self.a.root,limit,on_bytes=count,deadline=time.monotonic()+300,suffix=suffix)
                if observation is not None:observation.update({"body_received_at":iso(),"bytes":size,"sha256":digest})
                return path
        finally:
            if observation is not None:observation["delivered_bytes"]=n
            with self.a.conn() as c:c.execute("UPDATE requests SET bytes=? WHERE rowid=?",(n,rid))
    def request(self,url,method="GET",params=None,data=None,referer=None,limit=20_000_000):
        # Small structured response compatibility; large tick files use request_to_file.
        path=self.request_to_file(url,method,params,data,referer,min(limit,20_000_000))
        try:return path.read_bytes()
        finally:path.unlink(missing_ok=True)
    def collect(self,s,k,fetch,kind="csv",refresh=False):
        if not refresh and self.a.existing(s,k):return
        if refresh:
            last=self.a.existing(s,k)
            if last and (now()-dt.datetime.fromisoformat(last["received"])).total_seconds()<1800:return
        # Failure cooldown prevents restart/retry storms; no automatic immediate retry.
        with self.a.conn() as c:
            prev=c.execute("SELECT time,status FROM jobs WHERE source=? AND scope=? ORDER BY id DESC LIMIT 1",(s,k)).fetchone()
        if prev and prev["status"] in ("ERROR","DEFERRED") and (now()-dt.datetime.fromisoformat(prev["time"])).total_seconds()<1800:return
        temp=None
        try:
            raw=fetch()
            if isinstance(raw,Path):
                temp=raw
                if kind!="zip":raise ValueError("file transport reserved for ZIP")
                if not temp.stat().st_size:raise ValueError("empty response")
            elif not raw:raise ValueError("empty response")
            if kind=="zip":
                with zipfile.ZipFile(temp if temp else io.BytesIO(raw)) as z:
                    members=[i for i in z.infolist() if not i.is_dir()]
                    if not members or sum(i.file_size for i in members)>4_000_000_000:raise ValueError("ZIP expanded size cap")
                    if any(not i.filename.lower().endswith((".csv",".rpt")) for i in members):raise ValueError("unexpected ZIP member")
                    if z.testzip():raise ValueError("ZIP CRC failure")
                    with z.open(members[0]) as fp:
                        header=decode(fp.readline()).strip()
                    if not any(x in header for x in ("成交","交易","Date")):raise ValueError("unrecognized tick header")
                rows=None
            elif kind=="csv":
                header,records=csv_rows(raw);rows=len(records)
                if not rows:raise ValueError("no CSV records")
            else:
                j=json.loads(raw);rows=len(j.get("data",[])) if isinstance(j,dict) else len(j)
                if not rows:raise ValueError("no JSON records")
            if temp is None:
                import tempfile
                with tempfile.NamedTemporaryFile(dir=self.a.root,suffix="."+kind,delete=False) as fp:
                    temp=Path(fp.name);fp.write(raw)
            self.a.register(s,k,temp,rows)
        except BudgetError as e:self.a.log(s,k,"DEFERRED",str(e));raise
        except Exception as e:
            # Do not log request URLs, which can contain provider credentials.
            self.a.log(s,k,"ERROR",type(e).__name__+": "+str(e)[:160] if not isinstance(e,requests.RequestException) else type(e).__name__)
        finally:
            if temp and temp.exists():temp.unlink()
    def ranges(self,start,end,refresh=False,only=None):
        k=f"{start}/{end}"
        def post(path,ref,data):return self.request(BASE+"/cht/3/"+path,"POST",data=data,referer=BASE+"/cht/3/"+ref)
        args={"queryStartDate":slash(start),"queryEndDate":slash(end)}
        for s,stem in INST.items():
            if only and s not in only:continue
            try:self.collect(s,k,lambda stem=stem,s=s:post(stem+"Down",stem+"View",{**args,**({"commodityId":""} if s.startswith("inst_") else {})}),refresh=refresh)
            except BudgetError:return
        for s,path,ref,commodity,sub in [
            ("fut_daily","futDataDown","futDailyMarketView","TX",""),
            ("fut_daily","futDataDown","futDailyMarketView","MTX",""),
            ("fut_daily","futDataDown","futDailyMarketView","TMF",""),
            ("fut_daily","futDataDown","futDailyMarketView","STF","CDF"),
            ("fut_daily","futDataDown","futDailyMarketView","STF","DVF"),
            ("fut_daily","futDataDown","futDailyMarketView","STF","DHF"),
            ("opt_daily","dlOptDataDown","optDailyMarketView","TXO","")]:
            if only and s not in only:continue
            scope=k+"/"+(sub or commodity)
            try:self.collect(s,scope,lambda path=path,ref=ref,commodity=commodity,sub=sub:post(path,ref,{**args,"down_type":"1","commodity_id":commodity,"commodity_id2":sub}),refresh=refresh)
            except BudgetError:return
    def ticks(self,start,end):
        lists={}
        for s,page in PAGES.items():
            try:
                cache=self.a.root/(s+"_publication.json")
                cached=None
                if cache.exists():
                    try:
                        j=json.loads(cache.read_text(encoding="utf-8"))
                        if time.time()-j["time"]<1800:cached=[dt.date.fromisoformat(d) for d in j["dates"]]
                    except (ValueError,KeyError,OSError):pass
                if cached is None:
                    dates=extract_dates(decode(self.request(BASE+page,limit=5_000_000)))
                    if dates:cache.write_text(json.dumps({"time":time.time(),"dates":[str(d) for d in dates]}),encoding="utf-8")
                else:dates=cached
                if not dates or max(dates)<end-dt.timedelta(days=7):
                    self.a.log(s,str(end),"ERROR","publication list missing or stale; no guessed downloads");continue
                lists[s]=[d for d in dates if start<=d<=end]
            except BudgetError as e:self.a.log(s,str(end),"DEFERRED",e);return
            except Exception as e:self.a.log(s,str(end),"ERROR",type(e).__name__)
        # Alternate futures/options for each date so neither family starves.
        for d in sorted(set(x for ds in lists.values() for x in ds),reverse=True):
            for s,dates in lists.items():
                if d not in dates:continue
                try:self.collect(s,str(d),lambda d=d,s=s:self.request_to_file(tick_url(s,d),referer=BASE+PAGES[s],suffix=".zip"),"zip")
                except BudgetError:return
    def index(self,start,end):
        d=start.replace(day=1)
        while d<=end:
            k=d.strftime("%Y-%m")
            try:self.collect("twse_index",k,lambda d=d:self.request("https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK",params={"date":d.strftime("%Y%m%d"),"response":"json"}),kind="json",refresh=d.month==end.month and d.year==end.year)
            except BudgetError:return
            d=(d.replace(day=28)+dt.timedelta(days=4)).replace(day=1)
    def bootstrap(self,days=30):
        plan=self.a.root/"bootstrap_window.json"
        if plan.exists():
            j=json.loads(plan.read_text(encoding="utf-8"));start=dt.date.fromisoformat(j["start"]);end=dt.date.fromisoformat(j["end"])
        else:
            end=now().date()-dt.timedelta(days=1);start=end-dt.timedelta(days=days-1)
            plan.write_text(json.dumps({"start":str(start),"end":str(end)}),encoding="utf-8")
        self.ranges(start,end)
        self.index(start,end)
        self.stocks(start,end)
        self.ticks(start,end)
    def stocks(self,start,end,refresh=False):
        for symbol in ("2330","2454","2317","2308","2382"):
            d=start.replace(day=1)
            while d<=end:
                k=symbol+"/"+d.strftime("%Y-%m")
                try:self.collect("twse_stock",k,lambda d=d,symbol=symbol:self.request("https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY",params={"date":d.strftime("%Y%m%d"),"stockNo":symbol,"response":"json"}),kind="json",refresh=refresh and d.month==end.month and d.year==end.year)
                except BudgetError:return
                d=(d.replace(day=28)+dt.timedelta(days=4)).replace(day=1)
    def daily_refresh(self,slot):
        d=now().date()
        if slot=="AH_FLOW":self.ranges(d,d,refresh=True,only={"inst_fut_ah","inst_opt_ah"})
        elif slot=="DAY_FLOW":self.ranges(d,d,refresh=True,only={"inst_fut_day","inst_opt_day"})
        elif slot=="POST_1630":self.ranges(d,d,refresh=True);self.index(d,d);self.stocks(d,d,refresh=True)
        elif slot=="TICK_RELEASE":self.ticks(d,d)
