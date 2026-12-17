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
    def test_timestamp_precision_and_offsets(self):
        from dmd_local.research import eligible_received
        cutoff="2026-12-17T08:10:00+08:00"
        self.assertTrue(eligible_received("2026-12-17T00:10:00Z",cutoff))
        self.assertTrue(eligible_received("2026-12-17T08:10:00.000000+08:00",cutoff))
        self.assertFalse(eligible_received("2026-12-17T08:10:00.000001+08:00",cutoff))
        self.assertFalse(eligible_received("2026-12-17T08:09:00",cutoff))
    def test_pm_and_immutable_report(self):
        from dmd_local.app import report_cutoff
        t=dt.datetime(2026,12,17,14,40,tzinfo=TW)
        self.assertEqual(report_cutoff("PM",t).strftime("%H:%M"),"14:25")
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root)
            with patch("dmd_local.app.now",return_value=t):
                first=snapshot(a,"PM",t)
            with patch("dmd_local.app.now",return_value=t+dt.timedelta(hours=1)),patch("dmd_local.app.build",side_effect=AssertionError("frozen report rebuilt")):
                self.assertEqual(snapshot(a,"PM",t),first)
    def test_bootstrap_offline_and_online_fail_closed(self):
        for args in [["bootstrap","--offline"],["start","--online"]]:
            with patch("sys.argv",["dmd"]+args),patch("dmd_local.app.Collector") as c,patch("sys.stderr"):
                with self.assertRaises(SystemExit):main()
                c.assert_not_called()
    def test_broker_gate(self):
        from dmd_local.shioaji_recorder import run
        with self.assertRaises(PermissionError):run("unused",["TX"])
    def test_no_auto_workers_default(self):
        with tempfile.TemporaryDirectory() as root,patch("sys.argv",["dmd","start","--data",root]),patch("dmd_local.app.serve") as serve,patch("dmd_local.app.threading.Thread") as th,patch("builtins.print"):
            main()
            th.assert_not_called()
            serve.return_value.serve_forever.assert_called_once()
    def test_cutoff_negative_control(self):
        # Demonstrate fixture detects a bypass, not just a green nominal path.
        from dmd_local.research import futures
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);c=Collector(a)
            raw="日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價\n2026/12/16,TX,202612,一般,37000,37100,36900,37050\n".encode("cp950")
            c.collect("fut_daily","future",lambda:raw)
            with a.conn() as db:db.execute("UPDATE files SET received='2026-12-17T08:11:00+08:00'")
            cutoff="2026-12-17T08:10:00+08:00"
            self.assertEqual(len(futures(a,cutoff)),0)
            with patch("dmd_local.research.eligible_received",return_value=True):
                self.assertEqual(len(futures(a,cutoff)),1)
    def test_reject_injected_prediction_and_ai(self):
        from dmd_local.app import report_view
        original={"slot":"AM","scheduled":"2026-12-17T08:20:00+08:00","cutoff":"2026-12-17T08:10:00+08:00","scenario_probabilities":{"大波動上漲":0.99},"decision":"BUY","ai":{"text":"假機率99%"}}
        result=report_view(original)
        self.assertEqual(result["decision"],"WAIT")
        self.assertTrue(all(v is None for v in result["scenario_probabilities"].values()))
        self.assertEqual(result["status"],"LEGACY_UNVERIFIED")
        self.assertNotIn("99%",result["ai"]["text"])
        self.assertEqual(original["scenario_probabilities"]["大波動上漲"],0.99)
if __name__=="__main__":unittest.main()
