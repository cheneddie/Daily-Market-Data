import datetime as dt,unittest
from dmd_local.calendar_preview import preview,locate,day_state
from dmd_local.collector import TW
class CalendarPreview(unittest.TestCase):
    def test_friday_and_holiday(self):
        self.assertEqual(preview(dt.date(2026,12,18))["night_trading_date"],"2026-12-21")
        self.assertEqual(preview(dt.date(2026,12,24))["night_trading_date"],"2026-12-28")
        self.assertIsNone(preview(dt.date(2026,12,25))["night_trading_date"])
    def test_lunar_new_year(self):
        self.assertEqual(preview(dt.date(2026,2,11))["night_trading_date"],"2026-02-23")
        self.assertEqual(day_state(dt.date(2026,2,12)),"PLANNED_CLOSED")
    def test_emergency_and_midnight(self):
        self.assertEqual(day_state(dt.date(2026,10,23)),"ANNOUNCED_CLOSED")
        self.assertEqual(day_state(dt.date(2026,7,10)),"ANNOUNCED_CLOSED")
        self.assertEqual(locate(dt.datetime(2026,12,19,4,59,tzinfo=TW))["trading_date"],"2026-12-21")
        self.assertIsNone(locate(dt.datetime(2026,12,20,4,59,tzinfo=TW))["trading_date"])
    def test_no_extrapolation(self):
        self.assertEqual(day_state(dt.date(2027,1,4)),"UNKNOWN")
        self.assertIsNone(preview(dt.date(2026,12,31))["night_trading_date"])
        self.assertFalse(preview(dt.date(2026,12,17))["automation_admitted"])
        with self.assertRaises(ValueError):locate(dt.datetime(2026,12,17,15))
if __name__=="__main__":unittest.main()
