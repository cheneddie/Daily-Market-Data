# Daily Market Data | Premarket Intelligence V0.3 pilot

**Status: Local runnable collection/research pilot + separate synthetic UI. No live trading or validated edge. Live-source integration not yet verified.**

## Windows local pilot

See [Local pilot startup and safety contract](docs/LOCAL_PILOT.md). Start with `powershell -ExecutionPolicy Bypass -File .\\start-local.ps1 -Offline` for offline self-tests and local monitoring. Omit `-Offline` to enable the bounded first-month collection. The old UI below is synthetic and remains separate. All data and API credentials stay local.

## Open the dashboard

Windows PowerShell:

```powershell
git clone --branch premarket-v1 https://github.com/cheneddie/Daily-Market-Data.git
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
