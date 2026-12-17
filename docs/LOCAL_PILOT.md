# SUPERSEDED OPERATIONAL INSTRUCTIONS — historical V0.3 design only

Slice 0 closes all external source admission. Do not execute old online, bootstrap, broker or AI commands below; they are preserved as design history, not current operating instructions. Use README and DEVELOPMENT_PROGRESS for current safe commands. No automatic scheduled report or collection is enabled.

# Local pilot V0.3 — Windows startup and acceptance

This is a runnable pilot, not the completed quantitative system. The GitHub repository contains code/fixtures only. All actual market downloads happen on your PC. Source payloads and API account entitlement have NOT been tested against live services in this development environment. No real P&L, validated probabilities, or completed historical coverage is claimed.

## First run

Install Python 3.12 (Windows PATH enabled) and Git. From PowerShell:

```powershell
git clone --branch premarket-v1 https://github.com/cheneddie/Daily-Market-Data.git
cd Daily-Market-Data
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_local.py -v
.\.venv\Scripts\python.exe -m dmd_local.app start --offline
```

Open http://127.0.0.1:8765 . Ctrl+C to stop. Offline mode does not contact TAIFEX, TWSE, Twelve Data or Shioaji. For the actual first 30 calendar days bootstrap (resume within caps):

```powershell
.\.venv\Scripts\python.exe -m dmd_local.app start --data D:\MarketData --days 30
```

Use a local existing writable disk path; omit --data to use %USERPROFILE%\DMD-MarketData. Keep the window open; no Windows boot task installed. No need to run a second bootstrap while server is running. First run creates a fixed initial window ending yesterday; not 30 trading days. The exchange's free tick listing offers up to 30 trading days; actual coverage is derived from listing, not guessed weekends. Subsequent source refresh is incremental. Backfill resumes no more frequently than six hours while the process stays running; budgets can require multiple days. Raw ZIP/CSV/JSON versions are hash-addressed, deduplicated, never committed. No credentials required for public data. Manifest.sqlite records source, scope, received timestamp, SHA-256 and errors. ARCHIVED means basic format validation, not semantic QA.

Manual report/analyze (same --data path; use --offline on report to disable external quote call):
```powershell
.\.venv\Scripts\python.exe -m dmd_local.app analyze --data D:\MarketData
.\.venv\Scripts\python.exe -m dmd_local.app report --data D:\MarketData --offline
.\.venv\Scripts\python.exe -m dmd_local.app schedule
```

## Data budgets and sources

TAIFEX six POST endpoints from supplied tech spec; daily market POST adapters and tick URL templates are candidates pending live representative payload validation. Only dates parsed from official published tick listings are requested. TWSE FMTQIK and stock monthly history adapters. Request cap 24 per rolling hour per host, 10 seconds between requests, 2GB/24h soft budget (last request can overshoot, individual response cap 300MB); stop on 403, 429 Retry-After >=30min, failure cooldown 30min; no IP rotation or concurrent TAIFEX downloads. Initial large ZIP content can use substantial RAM, current app retains compressed bytes in memory before verification; production streaming-to-disk and space benchmarking pending. 403 requires manual review and clearing block only after permitted. No actual historical 2023 backfill in this pilot. Do not assume blanks/unknown schemas are zero.

## Report schedule (Taipei time)

08:20 AM base, 08:40 ASIA supplement (ADR previous US session vs JP/KR current session, not same-day comparison); 14:40 PM base, 16:30 POST_1630; London regular cash open 08:00 London minus 10min = 14:50 BST / 15:50 GMT; New York regular cash open 09:30 Eastern minus 10min = 21:20 EDT / 22:20 EST. IANA zoneinfo, independent daylight saving dates. These are scheduled cash-open proxies, not empirically established liquidity peaks. Collection slots 06:20 AH flow, 14:00 DAY flow, 16:30 official refresh, 17:10/18:10 tick publication attempt. The schedule currently uses weekdays only, exchange holidays, futures night-session calendar, expiry-specific exceptions and measured release times still need validation. Reports can be partial/late; source collection may miss a slot while a long bootstrap is running. Report thread is independent, never overwrites frozen report. No backdated report creation on restart; inspect missed slots and reports. 16:30 may not yet have official ticks; later reports cannot alter 16:30 snapshot.

## Optional international quotes and AI

For authorized Twelve Data account, set environment variable TWELVE_DATA_API_KEY before start; DMD_GLOBAL_SYMBOLS defaults to TSM,UMC,ASX,N225,KS11 (check coverage, credits and exchange entitlement). One batch per selected report; no quote polling. Each symbol may consume credits; API availability/freshness not yet verified. International price timestamps, market timezone, delayed entitlement and previous close semantics MUST be checked before model use. Missing credentials or provider response => UNKNOWN. Set DMD_OLLAMA_MODEL to a locally installed Ollama model, with service listening on 127.0.0.1:11434. AI is draft text only; deterministic research output owns all probabilities, still null. No cloud AI or trade orders. AI drafts may be inaccurate, never treated as facts.

## Optional Shioaji streaming pilot

Use current broker-authorized SDK, separate process, do not share connection without checking existing terminal usage. No historical tick downloads through Shioaji in this pilot. Install SDK only if you need it:
```powershell
.\.venv\Scripts\python.exe -m pip install "shioaji>=1.7,<2"
```
Set SJ_API_KEY and SJ_SEC_KEY locally (do not commit or paste to chat). Use actual exchange contract codes from your local contract master, not continuous R1/R2. Example invocation (replace ACTUAL_CODE with actual broker code):
```powershell
.\.venv\Scripts\python.exe -m dmd_local.shioaji_recorder --data D:\MarketData --codes ACTUAL_CODE
```
Default simulation, opt-in --production-quotes only after broker entitlement confirmed. Uses subscriptions, no snapshots/ticks polling, no CA/order endpoint, max 10 explicit contracts. Raw compressed JSONL, callback drops flag; no automatic reconnect, gap detection, full quote surface or volume alignment yet. Do not use recorded data for trading until QA.

## Research maturity

Local UI shows archive/source status, daily OHLC parsing, TX vs index close-to-close same-day correlation, selected cash-stock vs index descriptive correlation, observed TXO OI subset concentration/payout minimum, exploratory six-class expanding-window daily baseline. Labels: range >= prior 10 eligible sessions median = large volatility, otherwise small; absolute open-close return <= 0.2 * prior median range = rangebound, else up/down. Parameters are initial hypotheses, not calibrated. Baseline requires 10 history, 20 labels before exploratory walk-forward Brier. Historical received timing not reconstructable by download; no live forecast promotion. For near-month sample may be insufficient. Full Tick QA, institutional/stock futures mapping, actual prior as-of, Fabio, GEX/Flip, IV/RV, order flow, strategy fills/costs, 2023+ coverage, six-class calibrated OOS and actual report scripts remain gated. No AI-generated probabilities. Follow docs/DECISION_UTILITY_AND_CHART_RESEARCH.md.
