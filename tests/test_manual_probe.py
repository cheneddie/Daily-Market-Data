import tempfile,unittest
from pathlib import Path
from unittest.mock import MagicMock,Mock,patch
from dmd_local.collector import Archive,Collector,BudgetError
from dmd_local.manual_probe import URL,run,latest_observation
def fake(status=200,body=None,headers=None):
    http=MagicMock();r=Mock();r.status_code=status
    r.headers=headers or {"Content-Type":"text/csv"}
    body=body if body is not None else ("日期,契約代號,到期月份(週別),交易時段\n2026/12/16,TX,202612,一般\n").encode("cp950")
    r.iter_content.return_value=iter([body]);http.request.return_value.__enter__.return_value=r
    return http
class ManualProbe(unittest.TestCase):
    def test_ack_single_attempt_and_no_admission(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);http=fake()
            with self.assertRaises(PermissionError):run(a,False,http)
            http.request.assert_not_called()
            with patch("shutil.disk_usage",return_value=Mock(free=100_000_000_000,total=200_000_000_000)):
                x=run(a,True,http)
                self.assertEqual(x["status"],"BODY_ARCHIVED_UNVERIFIED")
                self.assertEqual(x["inspection"]["tx_mtx_rows"],1)
                self.assertFalse(x["source_admitted"]);self.assertFalse(x["available_for_forecast"])
                self.assertIsNone(x["published_at"]);self.assertTrue(x["body_received_at"])
                self.assertTrue((Path(d)/"manual_probe/raw"/(x["sha256"]+".csv")).exists())
                with self.assertRaises(BudgetError):run(Archive(d),True,http)
                with self.assertRaises(PermissionError):Collector(a,session=http).request(URL)
            self.assertEqual(http.request.call_count,1)
            args,kwargs=http.request.call_args
            self.assertEqual(args,("GET",URL));self.assertFalse(kwargs["allow_redirects"])
            self.assertEqual(a.status()["files"],[])
            self.assertEqual(latest_observation(a.root)["inspection"]["tx_mtx_rows"],1)
            (a.root/"manual_probe/raw"/(x["sha256"]+".csv")).write_bytes(b"tampered")
            self.assertEqual(latest_observation(a.root)["status"],"INTEGRITY_OR_SCHEMA_ERROR")
    def test_429_observed_and_persistently_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);http=fake(429,headers={"Retry-After":"3600"})
            with patch("shutil.disk_usage",return_value=Mock(free=100_000_000_000,total=200_000_000_000)):
                r=run(a,True,http)
            self.assertEqual(r["status"],"PROBE_FAILED")
            self.assertEqual(r["status_code"],429)
            self.assertEqual(a.status()["blocks"][0]["reason"],"429")
            self.assertFalse(list((Path(d)/"manual_probe/raw").glob("*")))
    def test_html_error_body_never_promoted(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("shutil.disk_usage",return_value=Mock(free=100_000_000_000,total=200_000_000_000)):
                r=run(Archive(d),True,fake(body=b"<html>error</html>"))
            self.assertEqual(r["inspection"]["status"],"SCHEMA_REVIEW_REQUIRED")
            self.assertFalse(r["source_admitted"])
if __name__=="__main__":unittest.main()
