import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from dmd_local.source_probe import inspect,ingest,list_inspections

HEADER="日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價,合計成交量,一般交易時段成交量,盤後交易時段成交量,未沖銷契約數\n"
def raw(*rows):return (HEADER+"\n".join(rows)+"\n").encode("cp950")
def check(*rows):return inspect(raw(*rows),"MTX","2026-08-10","2026-08-11")
class Probe(unittest.TestCase):
    def test_weekly_and_night_null(self):
        r=check("2026/08/10,MTX,202608W2,盤後,100,110,90,105,10,,10,-")
        x=r["rows"][0]
        self.assertEqual(x["contract"],"202608W2")
        self.assertEqual(x["session_volume"],10)
        self.assertIsNone(x["oi"])
        self.assertFalse(r["available_for_historical_forecast"])
        self.assertFalse(r["source_admission"])
    def test_volume_scope_and_invalid_prices_independent(self):
        r=check("2026/08/10,MTX,202608,一般,100,99,90,105,150,100,10,500")["rows"][0]
        self.assertEqual(r["price_status"],"BLOCKED")
        self.assertEqual(r["volume_status"],"BLOCKED")
        self.assertIn("COMBINED_VOLUME_MISMATCH",r["reasons"])
    def test_unknown_not_zero(self):
        x=check("2026/08/10,MTX,202608,一般,100,110,90,105,150,,,500")["rows"][0]
        self.assertIsNone(x["session_volume"])
        self.assertEqual(x["combined_volume"],150)
    def test_duplicate_and_wrong_scope(self):
        row="2026/08/10,MTX,202608,一般,100,110,90,105,150,100,50,500"
        r=check(row,row,row.replace("MTX","TX"),row.replace("08/10","08/12"))
        self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(len(r["errors"]),3)
    def test_spread_and_bad_contract(self):
        row="2026/08/10,MTX,202608,一般,100,110,90,105,150,100,50,500"
        r=check(row.replace("202608","202608/202609"),row.replace("202608","202613"),row.replace("202608","202608W3"))
        self.assertEqual(len(r["excluded"]),1)
        self.assertEqual(len(r["errors"]),2)
    def test_bad_header_and_width(self):
        with self.assertRaises(ValueError):inspect(b"<html>error</html>","TX","2026-08-10","2026-08-10")
        r=check("2026/08/10,MTX")
        self.assertEqual(r["errors"][0]["reason"],"ROW_WIDTH")
    def test_ingest_isolated_deduplicated_and_no_network(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"source.csv";p.write_bytes(raw("2026/08/10,MTX,202608,一般,100,110,90,105,150,100,50,500"))
            dest=Path(root)/"data"
            with patch("requests.sessions.Session.request",side_effect=AssertionError("network forbidden")):
                a=ingest(dest,p,"MTX","2026-08-10","2026-08-11")
                b=ingest(dest,p,"MTX","2026-08-10","2026-08-11")
            self.assertEqual(a["sha256"],b["sha256"])
            self.assertEqual(len(list((dest/"source_inspection/raw").glob("*.csv"))),1)
            self.assertEqual(len(list((dest/"source_inspection/reports").glob("*.json"))),2)
            self.assertFalse((dest/"manifest.sqlite").exists())
            self.assertIsNone(a["original_received_at"])
    def test_inspection_recomputes_and_detects_raw_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"source.csv";p.write_bytes(raw("2026/08/10,MTX,202608,一般,100,110,90,105,150,100,50,500"))
            dest=Path(root)/"data";r=ingest(dest,p,"MTX","2026-08-10","2026-08-11")
            stored=next((dest/"source_inspection/reports").glob("*.json"))
            fake=json.loads(stored.read_text(encoding="utf-8"));fake["rows"][0]["close"]=99999
            stored.write_text(json.dumps(fake),encoding="utf-8")
            self.assertEqual(list_inspections(dest)[0]["rows_preview"][0]["close"],105)
            (dest/"source_inspection/raw"/(r["sha256"]+".csv")).write_bytes(b"tampered")
            self.assertEqual(list_inspections(dest)[0]["status"],"INTEGRITY_OR_SCHEMA_ERROR")
if __name__=="__main__":unittest.main()
