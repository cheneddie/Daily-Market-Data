# Offline gap planner and manual public CSV evidence — Slice 0 blocker removal

## Objective and scope
A user can distinguish listed-but-missing tick files from unobserved, stale, out-of-window, corrupt and locally archived files, and perform one bounded real-source evidence request on the local PC. No automated collection, trading or model promotion. Scope is two exchange-wide ordinary tick ZIP families (not per-product completeness); up to 31 calendar days per plan. Not proof of a complete 30-trading-day archive.

Official documentation reviewed 2026-12-17:
- https://www.taifex.com.tw/cht/3/futPrevious30DaysSalesData
- https://www.taifex.com.tw/cht/3/optPrevious30DaysSalesData
- https://www.taifex.com.tw/cht/9/tradersQAIS
- https://data.gov.tw/dataset/11319
- https://openapi.taifex.com.tw/

The retrieved publication table snapshots are historical examples ending 2026-08-10, not current listings. The two families each list time, trade date, RPT and CSV controls; ordinary tick files exclude block trades. Futures times use AM/PM in the inspected rendering, options 24h. CSV resource link on government dataset 11319 is exactly https://www.taifex.com.tw/data_gov/taifex_open_data.asp?data_name=DailyMarketReportFut . Dataset is open data under government license v1, metadata update frequency monthly, not an intraday release SLA. Web retrieval could not obtain the CSV body or candidate OpenAPI v1 response. No actual raw response or semantic validation claimed here.

## Local task 1: gap plan (offline)
Save each official publication page as HTML using browser Save As. Do not use an old cached page as proof of current publication. Import each saved file once:
```powershell
.\.venv\Scripts\python.exe -m dmd_local.gap_planner --data "D:\MarketData" import-list --source fut_tick --html "D:\Downloads\futures.html"
.\.venv\Scripts\python.exe -m dmd_local.gap_planner --data "D:\MarketData" import-list --source opt_tick --html "D:\Downloads\options.html"
.\.venv\Scripts\python.exe -m dmd_local.gap_planner --data "D:\MarketData" plan --verify-hash
```
The last command defaults to 30 calendar days ending yesterday. Optional --start and --end specify explicit dates. Each plan shows archive versions, listed time, source block and provisional calendar. Click 讀取缺口計畫 in dashboard. Hash checks are explicit CLI work, not periodic UI polling. Plan is an immutable snapshot, not live status; run plan again after archive changes. Raw HTML and observation metadata isolated under gap_planner. Manual local import time is not historical availability. Source identity checked by page title and schema; user-supplied page authenticity is unverified; malformed/changed real HTML might be rejected. A cached listing with import age over 24 hours or newest displayed publication over seven days is STALE_LISTING. Not-listed never means definitively not published. No URLs generated or requests permitted by the plan.

## Local task 2: bounded public CSV probe (optional, explicit network)
First review dataset and provider terms. Only then run:
```powershell
.\.venv\Scripts\python.exe -m dmd_local.manual_probe --data "D:\MarketData" --acknowledge-public-data-terms
```
Exactly one fixed GET on the government-listed TAIFEX CSV resource, no redirects or automatic retries; one attempt per rolling 24h persisted in SQLite. Uses host budget, disk watermark, 20MB cap, streaming, existing 403/429 blocks. Does not change ADMITTED_ENDPOINTS; all regular downloads, Shioaji, scheduled reports and AI remain blocked. Probe is separate explicit operator action, not a bypass for unattended collection. Even failed attempts consume daily probe allowance. Do not clear rate blocks or retry with a different IP. Raw decoded HTTP entity body and selected response headers, header/body receipt, SHA and size stored under manual_probe; publication time remains null; content encoding means hash is of decoded body not necessarily wire bytes. FORMAT_INSPECTION_ONLY checks header/row widths and reports TX/MTX rows/date tokens; no OHLC/volume/calendar QA, no release-time claims. No model ingestion. Dashboard 讀取單次來源證據 only reads/recomputes local metadata and hash. If HTTP fails or schema changes, stop and review.

## Archive integrity
Two regression reproductions: a corrupted existing content-addressed destination was silently reused for a new scope; a truncated file was still treated as existing. Register now hashes an existing destination before reuse, fails rather than overwriting corrupt evidence, verifies safe path and uses link create-if-absent. Existing fast check verifies file size/path, NOT hash; explicit planner hash check required. Prior-version fallback in legacy readers, cross-scope revision consistency, full research integrity gating, hard-kill orphan cleanup and filesystem durability beyond local hard-link support remain open.

## Evidence and gate status
Prior exact HEAD c07e37b3144433bf0019296bfa2fae4ff868e6ad: both CI passed. Red run 49973671026 reproduced archive defects. Gap planner and manual probe fixture tests use local synthetic data/mock transport; no CI contact with live market endpoints. Current exact HEAD CI is recorded in PR #2; do not inherit older test claims. Real source/actual Windows/calendar completeness still BLOCKED; no automated backfill, no six-class probability or trading advantage. Overall PARTIAL, no new Slice promotion. Next: actual one-shot response + source semantic validation, measured release and calendar evidence, canonical TX/MTX report, narrowly admit verified source, then incremental backfill. DMD-00..14/Slice 0..11 unchanged.
