# Source evidence pilot — TX / MTX (2026-12-17)

## Objective and source audit

Close the gap between a synthetic pipeline and a locally inspectable real source file. This is Slice 0 blocker-removal, not promotion to Slice 1. No new automated source admission.

Official references checked:
- https://data.gov.tw/dataset/11319 — dataset metadata, listed fields, monthly update declaration and Open Government Data License v1 for that dataset. Does not establish the live endpoint's release SLA or permission for unrelated feeds.
- https://www.taifex.com.tw/cht/3/futDailyMarketView — monthly query window and annual ZIP downloads; night trading date is volume attribution date.
- https://www.taifex.com.tw/cht/3/futDailyMarketReport — official day report distinguishes night/day/combined volumes; includes spread and block trades. The retrieved page showed 2026-08-10, not a verified December live payload.
- https://www.taifex.com.tw/cht/3/futDailyMarketExcel?commodity_id=MTX&marketCode=1 — retrieved example shows weekly MTX and unavailable night OI. Friday night assigned to Monday trading date.
- https://www.taifex.com.tw/cht/4/contractName1 — MTX W1/W2/W4/W5 distinct contracts.
- https://www.taifex.com.tw/cht/4/tradingAndMargingControl — no OI published at night close.
- https://www.taifex.com.tw/cht/11/announcement — emergency closures possible beyond static holidays.
- https://openapi.taifex.com.tw/ — candidate API documented. Actual JSON endpoint was not accessible through the web retrieval tool; no direct response bytes, headers, reception or publication latency verified.

## Reproduced defects

Red CI 49969515643: 20 tests, 1 failure + 1 error. Old parser silently skipped MTX weekly identifiers and exposed combined day volume as session volume. Baseline lacked explicit monthly cohort. Fix preserves weekly identifiers in exploratory archive parser, isolates monthly baseline and does not use combined day quantity as day volume. No proof of real feed completeness.

## Local manual source inspection

Download a single product/date CSV manually from official daily download page. Do not repeat requests, do not use large backfill yet. No broker key or API required. Keep data outside git.

Example, replace file path and scope with actual download selection:

```powershell
.\.venv\Scripts\python.exe -m dmd_local.source_probe --data "D:\MarketData" --csv "D:\Downloads\TX.csv" --product TX --start 2026-12-16 --end 2026-12-16
```

Start dashboard with the same data directory and click "刷新來源證據". Separate source_inspection directory retains deduplicated raw CSV and immutable inspection records. UI checks raw SHA and recomputes preview; no automatic repeated scan. Scope max 31 calendar days, per-file max 20MB. Exact schema alias collision, wrong product/date/session, malformed row width, duplicate actual key and unsupported contract format are recorded or rejected. Calendar spreads separated. Price, volume, OI flags independent. Unknown volume stays null; generic quantity retained separately and never interpreted as explicit session volume in this inspector. Night OI not eligible. Raw CSV import clock is not original receipt or publication clock. All data USER_SUPPLIED_UNVERIFIED; no model integration, source admission or trade probability. Source structure error means BLOCKED; INSPECTION_ONLY is never VALIDATED, even if structural checks pass.

## Acceptance boundary

Synthetic tests verify mechanics, not actual data. G5 remains blocked until a local real file is compared with official report, source authority, release time and calendar established. G6 actual Windows PC not run. Exact HTTP admission registry remains empty, no automatic jobs, no Shioaji or AI enabled. This work does not alter the DMD-00..14 / Slice 0..11 roadmap. Next: real file evidence, independent calendar and release evidence, bounded streaming collector and end-to-end TX/MTX source admission; then backfill, four chart families and historical edge research in prior order.
