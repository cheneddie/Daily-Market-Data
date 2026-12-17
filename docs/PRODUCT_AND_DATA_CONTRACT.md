# Product and data contract — draft V0.1

## 1. What is an edge?

Participant intent is latent. A report must contain an observation (source, date, exact scope, unit, availability), a plausible hypothesis, at least one alternative explanation and a falsification criterion. Institutional classes and top traders can overlap. OI alone cannot distinguish opening from closing by individual accounts or dealer inventory sign. Participant-specific stock futures details are UNKNOWN unless the source provides that resolution. A market state detector is not an entry signal.

Primary outcomes: next-session close return, first 30/60 min return, high/low excursions and level touch/acceptance/rejection (pre-registered horizon and definitions); TXO settlement distribution by actual expiry. Test calibration against unconditional and price/volatility baselines. Compare Fabio baseline and context addition on the same broad candidate universe; separate MR and BO, compare conditional net R, opportunity cost, adverse fill, latency and tail risk. No automated orders. Freeze out-of-sample data and account for multiple tests. Historical availability tiers: observed, documented-assumption, unknown; unknown excluded from causal claims. Point-in-time weights and contract lists, corporate-action adjustments and survivorship checks mandatory.

## 2. Local source plan (not yet integrated)

TAIFEX: official OpenAPI and public download pages, including six POST CSV endpoints in user-provided specification. Discover exact schemas, calendars, publication windows and availability first. Obtain all products in one query when supported. Tick archive rolling 30 trading days; historical official daily/position datasets may have different windows. Backfill 2023 onward by dataset, not by claiming complete tick history. Stock futures daily market reports by actual contract; institutional aggregate scope may not reveal each stock's participant class. TWSE/TPEx official cash prices, institutional trades, lending/short interest, point-in-time index weights or index contribution data. Do not confuse lending balances with net shorts. Shioaji official API/SSE read-only allowlist; use one local data service, do not copy AGPL frontend source, avoid duplicate subscriptions, never activate order access for DMD. Historical API is for backfill, not high-frequency polling.

Official references:
- https://www.taifex.com.tw/cht/3/futPrevious30DaysSalesData
- https://www.taifex.com.tw/cht/3/dlOptPrevious30DaysSalesData
- https://www.taifex.com.tw/cht/3/futContractsDate
- https://www.taifex.com.tw/cht/2/sTF
- https://openapi.taifex.com.tw/
- https://sinotrade.github.io/zh/tutor/market_data/historical/
- https://sinotrade.github.io/zh/tutor/limit/
- https://github.com/Sinotrade/shioaji-pro-app

## 3. Collection safety

Single worker per origin, no parallel backfill flood. Start conservative: publication-page checks every 5 minutes only in bounded expected windows, one request at a time with minimum 5 seconds between requests to same origin, jitter, cache/conditional requests where supported, fetch all products at once if allowed. Initial adjustable cap 60 requests/origin/hour including retries, stricter if published policy requires. 429 obey Retry-After and suspend for at least 30 min; 403 stop and require manual review, no proxies/IP rotation. Network failures exponential backoff 30s to 30 min, max 3 attempts per job. Do not assume these limits are exchange-approved; adjust downward and validate. Backfill outside premarket windows and pause if live workload arrives. Track request counts, errors, bytes and first successful download. Avoid downloading same date/version twice; use official file timestamp/ETag when present, validate content SHA-256. Check status, type, schema, date, ZIP CRC, path traversal, no HTML masquerading as CSV. Never blindly retry 4xx.

## 4. Local scheduling

Windows Task Scheduler starts a single supervisor at boot, restart on failure, run missed jobs only as late supplements. Use exchange calendar and Asia/Taipei. Trading date mapping uses next trading day for applicable night sessions, actual product session and expiry schedule, not calendar day + 1. Snapshot cutoff 08:10/14:25, publish target 08:20/14:40, late reports labelled late. 05:05–08:10 night data refresh; 13:45–14:25 day refresh; 15:00–18:30 official revisions and reconciliation. No schedule activated in prototype. On sleep/offline, preserve gap and do not fabricate first availability. Run backfill separately outside premarket critical path.

## 5. Volume contamination gate

Validate per source x product x real expiry x session x date. Preserve raw row index before filtering, never reorder equal-time rows without verified sequence. Distinguish per-trade volume and cumulative volume, units, trial trades, outright vs spreads and multi-leg rows, regular vs block scope. Compare official eligible volume, OHLC and tick count only when counting conventions align; otherwise mark incomparable. For live capture compare cumulative counters, gaps, reconnect duplicates and sequence. Don't deduplicate legitimate same-second equal price/size trades. Initial flag rules: any unaccounted aligned official volume discrepancy, negative/invalid increments, impossible values, unexpected cumulative resets => volume QUARANTINE pending explanation; if comparator missing => UNVERIFIED, not PASS. Price quality independently assessed; OHLC match alone not enough for path reliability. No volume scaling or winsorizing to fake agreement. Use official tick as a later alternative version, never replace earlier snapshot silently. Volume-dependent features blocked on quarantine; OHLC-only features permitted only after independent price QA. Record rejection reason and data lineage.

## 6. Storage

Outside git: D:\\MarketData (configurable).
- raw/ immutable vendor ZIP/CSV/API event chunks, SHA-256 manifest. Original ZIP stored as received; do not decompress permanently if archive already compressed.
- canonical/ partition by source/product-family/trading-month with contract, session, raw ordinal, event/receive timestamps, exact integer price ticks/volume. Parquet ZSTD initially level 3, dictionary low-cardinality fields, compact small partitions weekly, preserve ordered row identifier. Do not convert precision or discard book levels. Avoid duplicating full raw and canonical indefinitely: measure 30-day footprint, verify round-trip if choosing a lossless archival form; raw vendor bytes retained for evidence where required. Store all revisions via content addressing, no repeated identical payloads.
- features/ small Parquet tables (rebuildable); DuckDB query local parquet directly, SQLite manifest/job state only. Snapshots, report hashes, model/config/git versions and forecasts immutable.
- optional quote book raw stream separate from trade ticks; capture selected liquid universe within licensed quota. Expand only after size/usage benchmark; never silently drop events.
- NVMe hot recent 30–90 days, HDD or NAS cold archives; 3-2-1 backup target, verify checksums/restore, no deletion by default. Storage forecasts = measured bytes/day by category times trading days and revision/backup factor. No unsupported compression claim.
- Disk budget alert at 80%, critical 90% pause new nonessential backfill; never delete raw to keep a job running.

## 7. Release gates

DMD-00 UI prototype -> user inspection; DMD-01 validate representative source payload and scope, actual release times and request budget; DMD-02 collector dry-run + local archive + real small pilot; DMD-03 canonical/cutoff and volume QA; DMD-04 real dashboard; DMD-05 backfill coverage and baseline tests; DMD-06 participant/auction/option feature ablations; DMD-07 AI incremental value and paper calibration. CI uses synthetic fixtures, no public market data. A missing source blocks only its dependent feature. No false PASS. Actual reporting, data downloads, AI model, storage benchmark and historical backtests remain unimplemented in V0.1.
