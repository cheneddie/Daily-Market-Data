"""Versioned TX/MTX calendar preview; no automatic trading or data admission.

Published annual plan plus identified emergency overrides. It is not a
complete real-time closure feed nor evidence of actual trading. Other years
and product-specific expiry sessions are deliberately UNKNOWN.
"""
import datetime as dt
from .collector import TW
VERSION="taifex-2026-preview.1"
PLAN_URL="https://www.taifex.com.tw/file/taifex/CHINESE/4/2026Calendar.pdf"
OVERRIDE_URL="https://www.taifex.com.tw/cht/11/announcement"
RULE_URL="https://www.taifex.com.tw/cht/4/aHIntroduction"
CLOSED={dt.date.fromisoformat(x) for x in (
 "2026-01-01","2026-02-12","2026-02-13","2026-02-16","2026-02-17","2026-02-18",
 "2026-02-19","2026-02-20","2026-02-27","2026-04-03","2026-04-06","2026-05-01",
 "2026-06-19","2026-09-25","2026-09-28","2026-10-09","2026-10-26","2026-12-25")}
EMERGENCY={dt.date(2026,7,10):"announcement 2026-07-09",dt.date(2026,10,23):"announcement 2026-10-22"}
def day_state(d):
    if d.year!=2026:return "UNKNOWN"
    if d in EMERGENCY:return "ANNOUNCED_CLOSED"
    if d.weekday()>=5 or d in CLOSED:return "PLANNED_CLOSED"
    return "PLANNED_OPEN"
def next_open(d):
    for i in range(1,32):
        x=d+dt.timedelta(days=i);s=day_state(x)
        if s=="UNKNOWN":return None
        if s=="PLANNED_OPEN":return x
    return None
def preview(d):
    state=day_state(d);n=next_open(d) if state=="PLANNED_OPEN" else None
    return {"version":VERSION,"calendar_date":str(d),"day_state":state,
      "night_trading_date":str(n) if n else None,
      "night_state":"PLANNED_OPEN" if n else ("UNKNOWN" if state in ("UNKNOWN","PLANNED_OPEN") else state),
      "source":PLAN_URL,"overrides_source":OVERRIDE_URL,"rule_source":RULE_URL,
      "automation_admitted":False,"scope":"TX/MTX product-level plan only",
      "note":"Not complete emergency-feed history; no contract-expiry or international calendar admission."}
def locate(t):
    if t.utcoffset() is None:raise ValueError("timezone-aware datetime required")
    t=t.astimezone(TW);d=t.date();clock=t.time()
    # Inclusive exchange boundary for preview; actual last-trade exceptions unknown.
    if dt.time(8,45)<=clock<=dt.time(13,45):
        s=day_state(d)
        return {"session":"DAY","trading_date":str(d) if s=="PLANNED_OPEN" else None,"status":s}
    if clock>=dt.time(15) or clock<=dt.time(5):
        start=d if clock>=dt.time(15) else d-dt.timedelta(days=1)
        p=preview(start)
        return {"session":"NIGHT","trading_date":p["night_trading_date"],"status":p["night_state"],"start_date":str(start)}
    return {"session":None,"trading_date":None,"status":"OUTSIDE_STANDARD_SESSION"}
