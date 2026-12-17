import hashlib,tempfile,tracemalloc,unittest,zipfile,time
from pathlib import Path
from unittest.mock import Mock,MagicMock,patch
from dmd_local.streaming import spool
from dmd_local.collector import Archive,Collector

class Streaming(unittest.TestCase):
    def test_stream_memory_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            # Deterministic 32 MiB workload, allocated a chunk at a time.
            tracemalloc.start()
            try:
                p,n,h=spool((b"x"*1048576 for _ in range(32)),d,32*1048576)
                _,peak=tracemalloc.get_traced_memory()
            finally:tracemalloc.stop()
            self.assertEqual(n,p.stat().st_size)
            sha=hashlib.sha256()
            for _ in range(32):sha.update(b"x"*1048576)
            self.assertEqual(h,sha.hexdigest())
            self.assertLess(peak,4*1048576)
            tracemalloc.start()
            try:
                old=b"".join([b"x"*1048576 for _ in range(32)])
                _,old_peak=tracemalloc.get_traced_memory()
            finally:tracemalloc.stop()
            self.assertEqual(hashlib.sha256(old).hexdigest(),h)
            self.assertGreater(old_peak,peak)
            print(f"STREAM 32MiB python allocation peak={peak} bytes; buffered baseline peak={old_peak} bytes")
    def test_cap_failure_and_disconnect_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            count=[]
            with self.assertRaises(ValueError):spool([b"123",b"456"],d,5,on_bytes=count.append)
            self.assertEqual(count,[3,6]);self.assertEqual(list(Path(d).iterdir()),[])
            def broken():
                yield b"123"
                raise ConnectionError("fixture")
            with self.assertRaises(ConnectionError):spool(broken(),d,100)
            self.assertEqual(list(Path(d).iterdir()),[])
            with self.assertRaises(TimeoutError):spool([b"1"],d,100,deadline=time.monotonic()-1)
            self.assertEqual(list(Path(d).iterdir()),[])
    def test_zip_file_transport_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);c=Collector(a);p=Path(d)/"fixture.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("tick.csv","交易日期,成交時間,成交價格\n20261216,090000,100\n")
            c.collect("fut_tick","fixture",lambda:p,"zip")
            self.assertFalse(p.exists());self.assertIsNotNone(a.existing("fut_tick","fixture"))
            bad=Path(d)/"bad.zip";bad.write_bytes(b"bad")
            c.collect("fut_tick","bad",lambda:bad,"zip")
            self.assertFalse(bad.exists());self.assertIsNone(a.existing("fut_tick","bad"))
    def test_http_admission_blocks_file_path(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);http=Mock()
            c=Collector(a,session=http)
            with self.assertRaises(PermissionError):c.request_to_file("https://www.taifex.com.tw/fixture.zip")
            http.request.assert_not_called()
    def test_mock_http_counts_partial_download(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);http=MagicMock();r=Mock();r.status_code=200;r.iter_content.return_value=iter([b"123",b"456"])
            http.request.return_value.__enter__.return_value=r
            c=Collector(a,session=http)
            with patch("dmd_local.collector.require_admission"),patch("shutil.disk_usage",return_value=Mock(free=100_000_000_000,total=200_000_000_000)):
                with self.assertRaises(ValueError):c.request_to_file("https://www.taifex.com.tw/fixture.zip",limit=5)
            with a.conn() as conn:self.assertEqual(conn.execute("SELECT bytes FROM requests").fetchone()[0],6)
            self.assertEqual(list(Path(d).glob("*.part")),[])
    def test_429_stops_before_next_request(self):
        from dmd_local.collector import BudgetError
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);http=MagicMock();r=Mock();r.status_code=429;r.headers={"Retry-After":"3600"}
            http.request.return_value.__enter__.return_value=r
            with patch("dmd_local.collector.require_admission"),patch("shutil.disk_usage",return_value=Mock(free=100_000_000_000,total=200_000_000_000)):
                with self.assertRaises(BudgetError):Collector(a,session=http).request_to_file("https://www.taifex.com.tw/fixture.zip")
                with self.assertRaises(BudgetError):Collector(Archive(d),session=http).request_to_file("https://www.taifex.com.tw/fixture.zip")
            self.assertEqual(http.request.call_count,1)
            self.assertGreater(a.status()["blocks"][0]["until"],time.time()+3500)
if __name__=="__main__":unittest.main()
