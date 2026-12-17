import datetime as dt,tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from dmd_local.collector import Archive,TW
from dmd_local.gap_planner import parse_listing,import_listing,plan,save_plan,read_plan
def html(source="fut_tick",rows=None):
    title="前30個交易日期貨每筆成交資料" if source=="fut_tick" else "前30個交易日選擇權每筆成交資料"
    rows=rows or [("2026/12/16 PM 04:39:02","2026/12/16"),("2026/12/15 16:40:02","2026/12/15")]
    return ("<html><title>"+title+"</title><table><tr><td>2026/01/01</td><td><input></td></tr></table><table><tr><th>時間</th><th>日期</th><th>下載(*.rpt)</th><th>下載(*.csv)</th></tr>"+"".join(f"<tr><td>{t}</td><td>{d}</td><td><input></td><td><input></td></tr>" for t,d in rows)+"</table></html>").encode()
AT=dt.datetime(2026,12,17,10,tzinfo=TW)
class GapPlanner(unittest.TestCase):
    def test_listing_and_bad_schema(self):
        rows=parse_listing(html(),"fut_tick")
        self.assertEqual([r["date"] for r in rows],["2026-12-15","2026-12-16"])
        self.assertEqual(rows[1]["displayed_publication"],"2026-12-16T16:39:02+08:00")
        with self.assertRaises(ValueError):parse_listing(html(),"opt_tick")
        with self.assertRaises(ValueError):parse_listing(html().replace(b"</title>",("</title><a>前30個交易日選擇權每筆成交資料</a>").encode()),"opt_tick")
        with self.assertRaises(ValueError):parse_listing(html().replace(b"*.csv",b"*.other"),"fut_tick")
        with self.assertRaises(ValueError):parse_listing(html(rows=[("2026/12/15 16:40:02","2026/12/16")]),"fut_tick")
    def test_per_source_date_gap_and_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);p=Path(d)/"page.html";p.write_bytes(html())
            with patch("dmd_local.gap_planner.now",return_value=AT):import_listing(a,"fut_tick",p)
            tmp=Path(d)/"first.zip";tmp.write_bytes(b"fixture")
            a.register("fut_tick","2026-12-16",tmp,None)
            with a.conn() as c:c.execute("UPDATE files SET received='2026-12-16T17:00:00+08:00'")
            x=plan(a,"2026-12-14","2026-12-17",True,AT)
            by={(r["source"],r["date"]):r for r in x["rows"]}
            self.assertEqual(by["fut_tick","2026-12-16"]["status"],"HASH_OK_QA_PENDING")
            self.assertEqual(by["fut_tick","2026-12-15"]["status"],"LISTED_MISSING_LOCAL")
            self.assertEqual(by["fut_tick","2026-12-14"]["status"],"OUTSIDE_LISTING_WINDOW")
            self.assertEqual(by["fut_tick","2026-12-17"]["status"],"NOT_LISTED")
            self.assertEqual(by["opt_tick","2026-12-16"]["status"],"NO_LISTING")
            self.assertTrue(all(not r["request_allowed"] for r in x["rows"]))
            orig=a.root/a.existing("fut_tick","2026-12-16")["path"];orig.write_bytes(b"mutated")
            y=plan(a,"2026-12-16","2026-12-16",True,AT)
            self.assertEqual(next(r for r in y["rows"] if r["source"]=="fut_tick")["status"],"ARCHIVE_HASH_MISMATCH")
            p=save_plan(a,y);v=json.loads(p.read_text());v["source_admitted"]=True
            v["rows"][0]["request_allowed"]=True;p.write_text(json.dumps(v))
            r=read_plan(a.root);self.assertFalse(r["source_admitted"]);self.assertFalse(r["rows"][0]["request_allowed"])
    def test_stale_or_tampered_listing_not_downloadable(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);p=Path(d)/"page.html";p.write_bytes(html())
            with patch("dmd_local.gap_planner.now",return_value=AT):x=import_listing(a,"fut_tick",p)
            q=plan(a,"2026-12-15","2026-12-15",False,AT+dt.timedelta(days=2))
            self.assertEqual(q["listings"]["fut_tick"]["status"],"STALE_LISTING")
            (a.root/"gap_planner/listings/raw"/(x["sha256"]+".html")).write_bytes(b"tampered")
            self.assertEqual(plan(a,"2026-12-15","2026-12-15",False,AT)["listings"]["fut_tick"]["status"],"LISTING_INTEGRITY_ERROR")
    def test_scope_and_source_block(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d)
            with a.conn() as c:c.execute("INSERT INTO blocks VALUES('www.taifex.com.tw',?,'429')",(AT.timestamp()+3600,))
            self.assertTrue(plan(a,"2026-12-16","2026-12-17",False,AT)["source_blocked"])
            with self.assertRaises(ValueError):plan(a,"2026-11-01","2026-12-17",False,AT)
            with self.assertRaises(ValueError):plan(a,"2026-12-17","2026-12-18",False,AT)
if __name__=="__main__":unittest.main()
