import datetime as dt,io,json,tempfile,unittest,zipfile
from pathlib import Path
from dmd_local.collector import Archive,Collector,csv_rows,extract_dates,tick_url,BudgetError,iso
from dmd_local.research import classify,research,build,CLASSES
from dmd_local.app import schedule,collection_schedule,snapshot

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
if __name__=="__main__":unittest.main()
