"""Source semantics regression, synthetic rows only."""
import tempfile,unittest
from dmd_local.collector import Archive,Collector,iso
from dmd_local.research import futures,research

class SourceSemantics(unittest.TestCase):
    def test_weekly_and_combined_volume_scope(self):
        with tempfile.TemporaryDirectory() as root:
            a=Archive(root);c=Collector(a)
            raw=("日期,契約代號,到期月份(週別),交易時段,開盤價,最高價,最低價,最後成交價,合計成交量,未沖銷契約數\n"
                 "2026/08/10,TX,202608,一般,100,110,90,105,150,500\n"
                 "2026/08/10,MTX,202608W2,盤後,100,110,90,105,10,-\n").encode("cp950")
            c.collect("fut_daily","fixture",lambda:raw)
            b=futures(a,iso())
            self.assertIn(("2026-08-10","MTX","NIGHT","202608W2"),b)
            r=b["2026-08-10","TX","DAY","202608"]
            self.assertIsNone(r["volume"])
            self.assertEqual(r["combined_volume"],150)
    def test_monthly_baseline_does_not_mix_weekly(self):
        bars={}
        for d in ["2026-08-10","2026-08-11"]:
            for m in ["202608","202608W2"]:
                bars[d,"MTX","DAY",m]={"range":.01,"ret":.001}
        results=research(bars)
        self.assertEqual(len(results),1)
        self.assertEqual(results[0]["contract_cohort"],"MONTHLY_ONLY")
if __name__=="__main__":unittest.main()
