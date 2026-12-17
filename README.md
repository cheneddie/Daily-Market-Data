# Daily Market Data | Premarket Intelligence Slice 0 trusted-baseline candidate

**Status: offline-only engineering baseline. All external collection, broker login, AI generation and automatic scheduling blocked until source/calendar admission. No trading edge validated.**

## Windows local pilot

Run `powershell -ExecutionPolicy Bypass -File .\\start-local.ps1` (offline by default; -Offline is equivalent). Open http://127.0.0.1:8765. No live-source admission exists; bootstrap and --online fail closed. See [Slice 0 evidence](docs/DEVELOPMENT_PROGRESS.md) and [known issues](docs/KNOWN_ISSUES.md). Existing local archives are preserved and unverified. For a historical archive replay: `.\\.venv\\Scripts\\python.exe -m dmd_local.app report --slot AM --date 2026-12-17 --data D:\\MarketData` (uses 08:10 cutoff; not a historical live forecast). PM uses 14:25.

## Manual TX/MTX source evidence (offline)

See [source evidence pilot](docs/SOURCE_EVIDENCE_PILOT.md). Inspect a manually downloaded CSV with `python -m dmd_local.source_probe --data D:\\MarketData --csv D:\\Downloads\\TX.csv --product TX --start YYYY-MM-DD --end YYYY-MM-DD`. Use actual selected dates. In the local dashboard click 刷新來源證據. These files are isolated from the research archive and never admit a live source.

## Gap planner and optional one-shot source evidence

See [Gap planner and manual probe](docs/GAP_PLANNER_AND_MANUAL_PROBE.md). Default remains offline. Run `python -m dmd_local.gap_planner --data D:\\MarketData plan --verify-hash` to inspect archive gaps without network. For an explicitly operator-approved single public CSV GET after reviewing provider terms, use `python -m dmd_local.manual_probe --data D:\\MarketData --acknowledge-public-data-terms` (one attempt per 24h; no automatic requests or admission). Dashboard buttons read existing evidence only.

## Canonical TX/MTX evidence (offline)

After the optional one-shot probe, run `.\.venv\Scripts\python.exe -m dmd_local.canonical_evidence --data D:\MarketData --start 2026-12-16 --end 2026-12-16` with actual dates. Optional `--cutoff` takes a timezone-aware ISO timestamp. Dashboard 檢查標準化證據 can inspect a date range and cutoff without writing or contacting a provider. This is not source admission or a forecast. See [canonical contract](docs/CANONICAL_TX_MTX.md).

## Open the dashboard

Windows PowerShell:

```powershell
git clone --branch main https://github.com/cheneddie/Daily-Market-Data.git
cd Daily-Market-Data
Start-Process .\dashboard\index.html
```

No web server, packages, credentials, or network calls are needed to open the demo. The JSON export is synthetic. AM/PM, three distinct price-location cases, market symbol, expiry, metric mode, evidence dialogs, stock sorting and four source-quality scenarios are interactive. The option panel always represents TXO, not a stock option chain; actor examples are computed from synthetic gross long/short OI changes and cash flow, scoped to an illustrative TX aggregate, never a stock futures participant breakdown. No actual schedule is installed.

## V0.2 acceptance and known limitations

- Separate data cutoff (08:10 / 14:25) from report target (08:20 / 14:40).
- Three distinct prior-value-area cases, dynamic gross long/short/net position example, evidence-clock and cross-market conflicts.
- Synthetic volume contamination blocks the entire volume-dependent profile; unavailable OI suppresses position and TXO OI displays; unavailable cash flow suppresses dependent comparisons. These switches simulate a policy, not an implemented production validator. TXO panel conservatively blocks volume as well when OI is missing in this prototype; real feature gates must be granular.
- The exported snapshot carries explicit quality flags and null for gated profile/OI inputs. No predicted probabilities. All case values synthetic.
- Initial browser CI failed at Playwright OS setup (ubuntu-latest resolved to 26.04); pinned Ubuntu 24.04 to address this. Full browser test must pass before UI approval.

## Product contract

- Local-first Windows deployment. Public GitHub stores only source, tests and synthetic fixtures. Never commit market data, keys, reports or private files.
- Scope: TX/MTX/TMF, TXO, point-in-time index heavyweights and listed stock futures. Separate index futures and each actual stock futures contract. No implied participant-level positions.
- The goal is to understand the current market state and test participant hypotheses; NOT to invent a market narrative or a trading signal. Distinguish observed fact, alternative hypotheses, falsification and unknown.
- Fabio integration is research-only: test original MR/BO vs original + premarket context on identical opportunities, timestamps and cost assumptions. No assertion of advantage.
- Two immutable premarket snapshots (target 08:20/14:40 Taiwan time); supplements after cutoff are independent. Reports can be partial. No live order endpoints.
- Historical research targets 2023 onward subject to actual availability and causal timing tiers. Free exchange tick archive is rolling 30 trading days, not a complete history. Publication-time assumptions cannot masquerade as observed timestamps.
- Use Shioaji SSE/subscriptions for current sessions and official archives for reconciliation. Historic ticks can be contaminated; price and volume quality gates are separate.
- All data collection is disabled until source contracts and local credentials are verified. GitHub Actions only CI with synthetic fixtures, not scraping or real-data jobs.

## Files
- dashboard/index.html: offline interactive design prototype
- docs/PRODUCT_AND_DATA_CONTRACT.md: design decisions and acceptance gates
- .gitignore: excludes local artifacts (also keep actual data outside this repo)
