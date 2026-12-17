import datetime as dt,hashlib,json,tempfile,unittest
from pathlib import Path
from dmd_local.canonical_evidence import build,save
from dmd_local.manual_probe import URL
from dmd_local.collector import TW
HEADER="日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價,合計成交量,未沖銷契約數\n"
def body(price=105):
    return (HEADER+f"2026/12/16,TX,202612,一般,100,110,90,{price},150,500\n"
      "2026/12/16,MTX,202612W4,盤後,100,110,90,105,10,-\n"
      "2026/12/16,TE,202612,一般,100,110,90,105,15,50\n").encode("cp950")
def obs(root,name,minute,raw=None,failed=False):
    dest=Path(root)/"manual_probe";(dest/"observations").mkdir(parents=True,exist_ok=True);(dest/"raw").mkdir(exist_ok=True)
    t=dt.datetime(2026,12,17,8,minute,tzinfo=TW)
    r={"schema":"manual-probe.v1","mode":"OPERATOR_PROBE_ONLY","source_url":URL,
      "status":"PROBE_FAILED" if failed else "BODY_ARCHIVED_UNVERIFIED","status_code":429 if failed else 200,
      "started_at":(t-dt.timedelta(seconds=3)).isoformat(),"headers_received_at":(t-dt.timedelta(seconds=2)).isoformat(),
      "body_received_at":(t-dt.timedelta(seconds=1)).isoformat(),"finished_at":t.isoformat()}
    if raw is not None:
        digest=hashlib.sha256(raw).hexdigest();(dest/"raw"/(digest+".csv")).write_bytes(raw);r.update(sha256=digest,bytes=len(raw))
    p=dest/"observations"/(name+".json");p.write_text(json.dumps(r),encoding="utf-8");return p,r
def report(root,minute):return build(root,"2026-12-16","2026-12-16",dt.datetime(2026,12,17,8,minute,tzinfo=TW))
class Canonical(unittest.TestCase):
    def test_mixed_scope_provenance_and_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            _,a=obs(d,"a",10,body());obs(d,"b",11,body(106))
            r=report(d,10);self.assertEqual(r["status"],"INSPECTION_ONLY")
            self.assertEqual([x["line"] for x in r["rows"]],[2,3])
            self.assertEqual(r["rows"][0]["close"],105);self.assertEqual(r["sha256"],a["sha256"])
            self.assertIsNone(r["rows"][0]["session_volume"]);self.assertIsNone(r["rows"][1]["oi"])
            self.assertFalse(r["forecast_eligible"]);self.assertFalse(r["source_admitted"])
            self.assertTrue(all(not x["forecast_eligible"] for x in r["rows"]))
            self.assertEqual(report(d,11)["rows"][0]["close"],106)
            self.assertEqual(report(d,9)["status"],"NO_OBSERVATION")
            self.assertEqual(save(d,r),save(d,r))
    def test_newest_invalid_does_not_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            obs(d,"a",10,body());obs(d,"b",11,failed=True)
            self.assertEqual(report(d,11)["status"],"LATEST_OBSERVATION_FAILED")
            self.assertEqual(report(d,11)["rows"],[])
            self.assertEqual(report(d,10)["status"],"INSPECTION_ONLY")
    def test_tamper_and_clock(self):
        with tempfile.TemporaryDirectory() as d:
            p,r=obs(d,"a",10,body())
            (Path(d)/"manual_probe/raw"/(r["sha256"]+".csv")).write_bytes(b"changed")
            self.assertEqual(report(d,10)["status"],"INTEGRITY_OR_SCHEMA_ERROR")
            r["finished_at"]="2026-12-17T08:10:00";p.write_text(json.dumps(r))
            self.assertEqual(report(d,10)["status"],"INTEGRITY_OR_SCHEMA_ERROR")
    def test_duplicate_blocked_and_no_model_integration(self):
        with tempfile.TemporaryDirectory() as d:
            raw=body()+body().splitlines(keepends=True)[1]
            obs(d,"a",10,raw)
            r=report(d,10);self.assertEqual(r["status"],"PARTIAL_OR_BLOCKED")
            self.assertEqual(r["products"]["TX"]["errors"][0]["reason"],"DUPLICATE_KEY")
            self.assertFalse((Path(d)/"manifest.sqlite").exists())
    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as d:
            obs(d,"a",10,HEADER.encode()+b'"unterminated')
            self.assertEqual(report(d,10)["status"],"INTEGRITY_OR_SCHEMA_ERROR")
if __name__=="__main__":unittest.main()
