import datetime as dt,io,json,tempfile,unittest,zipfile
from pathlib import Path
from dmd_local.collector import Archive,Collector,csv_rows,extract_dates,tick_url,BudgetError,iso
from dmd_local.research import classify,research,build,CLASSES
from dmd_local.app import schedule,collection_schedule,snapshot,serve
from dmd_local.tick_audit import inspect_zip

class TestLocal(unittest.TestCase):
    def test_dst(self):
        for d,l,n in [(dt.date(2026,1,15),"15:50","22:20"),(dt.date(2026,7,15),"14:50","21:20"),(dt.date(2026,3,16),"15:50","21:20")]:
            x={k:t.strftime("%H:%M") for k,t in schedule(d)}
            self.assertEqual(x["LONDON"],l);self.assertEqual(x["NY"],n)
            self.assertEqual(x["ASIA"],"08:40");self.assertEqual(x["POST_1630"],"16:30")
    def test_parser(self):
        self.assertEqual(extract_dates("<table><tr><td>2026/12/16 PM 04:50</td><td>2026/12/16</td><td><input></td></tr><tr><td>2026/12/15</td></tr></table>"),[dt.date(2026,12,16)])
        self.assertTrue(tick_url("fut_tick",dt.date(2026,12,16)).endswith("Daily_2026_12_16.zip"))
        self.assertEqual(len(csv_rows("交易日期,契約,成交量\n2026/12/16,TX,500\n".encode("cp950"))[1]),1)
        with self.assertRaises(ValueError):csv_rows(b"<html>blocked</html>")
    def test_archive(self):
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);c=Collector(a);payload="交易日期,契約,成交量\n2026/12/16,TX,500\n".encode("cp950")
            c.collect("x","date",lambda:payload);c.collect("x","date",lambda:self.fail("duplicate download"))
            self.assertEqual(len(a.status()["files"]),1)
            c.collect("bad","date",lambda:b"<html>");self.assertIsNone(a.existing("bad","date"))
            with a.conn() as conn:conn.execute("INSERT INTO blocks VALUES('www.taifex.com.tw',9999999999,'403')")
            with self.assertRaises(BudgetError):c.reserve("www.taifex.com.tw")
    def test_no_fake_probabilities(self):
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);r=build(a,iso());self.assertEqual(r["futures_rows"],0)
            self.assertTrue(all(v is None for v in r["scenario_probabilities"].values()))
    def test_contract_and_class(self):
        self.assertEqual(classify({"ret":.01,"range":.02},.015),"大波動上漲")
        self.assertEqual(classify({"ret":-.001,"range":.009},.015),"小波動盤整")
        rows={}
        for i in range(60):
            d=(dt.date(2026,1,1)+dt.timedelta(days=i)).isoformat()
            rows[d,"TX","DAY","202612"]={"range":.01+(i%3)*.001,"ret":(-1)**i*.004}
        r=research(rows)[0];self.assertGreater(r["walk_forward_n"],0);self.assertIsNone(r["forecast"])
    def test_tick_quantity_not_guessed(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"tick.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("tick.csv","交易日期,商品代號,到期月份(週別),成交時間,成交價格,成交數量(B+S)\n20261216,TX,202612,090000,37000,3\n20261216,TX,202612,090001,37001,2\n".encode("cp950"))
            r=inspect_zip(p,"fut_tick");self.assertEqual(r["groups"][0]["raw_qty"],5);self.assertEqual(r["groups"][0]["odd_bs"],1);self.assertEqual(r["status"],"UNVERIFIED_SCOPE")
    def test_local_server_and_real_schema_fixture(self):
        import threading,urllib.request
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);c=Collector(a)
            raw="日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價,合計成交量,未沖銷契約數\n2026/12/16,TX,202612,一般,37000,37100,36900,37050,1000,2000\n".encode("cp950")
            c.collect("fut_daily","fixture",lambda:raw)
            r=build(a,iso());self.assertEqual(r["futures_rows"],1)
            server=serve(a,0);port=server.server_address[1]
            # Host guard intentionally bound to configured port; use a controlled Host in fixture.
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                req=urllib.request.Request(f"http://127.0.0.1:{port}/api/status",headers={"Host":"127.0.0.1:0"})
                with urllib.request.urlopen(req) as resp:out=json.loads(resp.read())
                self.assertEqual(len(out["files"]),1)
            finally:server.shutdown();server.server_close();worker.join()
if __name__=="__main__":unittest.main()
