"""Synthetic end-to-end fixture only; never run against the user's archive."""
import sys,datetime as dt
from pathlib import Path
from unittest.mock import patch
from dmd_local.collector import Archive,Collector,TW
from dmd_local.app import snapshot,atomic_json
from dmd_local.research import build
a=Archive(Path(sys.argv[1]));(a.root/"synthetic_fixture.marker").touch();c=Collector(a)
for i,m in [(9,"202612"),(11,"202701")]:
    raw=f"日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價\n2026/12/16,TX,{m},一般,37000,37100,36900,37050\n".encode("cp950")
    c.collect("fut_daily",m,lambda:raw)
    with a.conn() as db:db.execute("UPDATE files SET received=? WHERE scope=?",(f"2026-12-17T08:{i:02d}:00+08:00",m))
with patch("dmd_local.app.now",return_value=dt.datetime(2026,12,17,15,0,tzinfo=TW)):
    snapshot(a,"AM",dt.datetime(2026,12,17,8,20,tzinfo=TW))
    snapshot(a,"PM",dt.datetime(2026,12,17,14,40,tzinfo=TW))
atomic_json(a.root/"analysis.json",build(a,"2026-12-17T15:00:00+08:00"))

from dmd_local.source_probe import ingest
p=a.root/"fixture_source.csv"
p.write_bytes(("日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價,合計成交量,未沖銷契約數\n"
    "2026/08/10,MTX,202608W2,盤後,100,110,90,105,10,-\n").encode("cp950"))
ingest(a.root,p,"MTX","2026-08-10","2026-08-10")
p.unlink()

from dmd_local.gap_planner import import_listing,plan,save_plan
page=a.root/"fixture_listing.html"
page.write_text("<html><title>前30個交易日期貨每筆成交資料</title><table><tr><th>時間</th><th>日期</th><th>下載(*.rpt)</th><th>下載(*.csv)</th></tr><tr><td>2026/12/16 PM 04:39:02</td><td>2026/12/16</td><td><input></td><td><input></td></tr></table></html>",encoding="utf-8")
at=dt.datetime(2026,12,17,15,0,tzinfo=TW)
with patch("dmd_local.gap_planner.now",return_value=at):
    import_listing(a,"fut_tick",page)
    save_plan(a,plan(a,"2026-12-16","2026-12-17",True,at))
page.unlink()

from dmd_local.manual_probe import run as probe_run
from tests.test_manual_probe import fake
from unittest.mock import Mock
with patch("shutil.disk_usage",return_value=Mock(free=100_000_000_000,total=200_000_000_000)):
    probe_run(a,True,fake())
from tests.test_canonical_evidence import obs,body
obs(a.root,"canonical-fixture-a",10,body())
obs(a.root,"canonical-fixture-b",11,body(106))
