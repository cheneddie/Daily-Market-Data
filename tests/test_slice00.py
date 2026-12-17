"""Slice 0 regression reproductions; no external network."""
import datetime as dt, json, tempfile, unittest
from unittest.mock import patch,Mock
from pathlib import Path
from dmd_local.collector import Archive,Collector,TW
from dmd_local.app import snapshot,main

class SliceZero(unittest.TestCase):
    def test_cutoff_boundary_and_late_generation(self):
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);c=Collector(a)
            d=dt.date(2026,12,17)
            at=lambda h,m:dt.datetime.combine(d,dt.time(h,m),TW)
            for minute,contract in [(9,"202612"),(10,"202701"),(11,"202702")]:
                raw=f"日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價\n2026/12/16,TX,{contract},一般,37000,37100,36900,37050\n".encode("cp950")
                c.collect("fut_daily",contract,lambda:raw)
                with a.conn() as db:db.execute("UPDATE files SET received=? WHERE scope=?",(at(8,minute).isoformat(),contract))
            with patch("dmd_local.app.now",return_value=at(8,30)):
                r=snapshot(a,"AM",at(8,20),False)
            self.assertEqual(r["cutoff"],at(8,10).isoformat())
            self.assertEqual(r["analysis"]["futures_rows"],2)
            self.assertTrue(r["late"])
    def test_default_manual_report_no_provider_or_ai(self):
        with tempfile.TemporaryDirectory() as root,patch("sys.argv",["dmd","report","--data",root]),patch("dmd_local.app.global_quotes",return_value={"quotes":[]}) as q,patch("dmd_local.app.ai_summary",return_value={"text":"fake"}) as ai,patch("builtins.print"):
            main()
            q.assert_not_called();ai.assert_not_called()
    def test_unadmitted_source_no_http(self):
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);http=Mock();http.request.side_effect=AssertionError("network attempted")
            c=Collector(a,session=http)
            with self.assertRaises(PermissionError):c.request("https://www.taifex.com.tw/cht/3/futPrevious30DaysSalesData")
            http.request.assert_not_called()
    def test_full_manifest_counts_not_preview(self):
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root)
            with a.conn() as db:
                db.executemany("INSERT INTO files(source,scope,sha,path,bytes,received,rows,status) VALUES(?,?,?,?,?,?,?,?)",[("fut_tick",str(i),str(i),"fixture",1,"2026-12-16T00:00:00+08:00",None,"ARCHIVED") for i in range(520)])
            x=a.status()
            self.assertEqual(len(x["files"]),500)
            self.assertEqual(x["coverage"]["fut_tick"]["scopes"],520)
if __name__=="__main__":unittest.main()
