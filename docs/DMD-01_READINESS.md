# DMD-01 source readiness and research acceptance checklist

Do not treat a successful HTTP download as proof of a usable feature. Each source contract must record product, actual contract/expiry, statistical population, units, calendar/session mapping, schema version, reported publication time, observed reception time, request and payload hashes, completeness and revision. No source has been live-tested by V0.2. The cases in the UI are synthetic.

| Candidate dataset | Required granularity | First verification |
|---|---|---|
| TAIFEX futures daily report | actual contract, day/night scope if offered, OHLC, volume, OI | calendar, roll and total reconciliation |
| TAIFEX options daily report | actual expiry, strike, put/call, quote/settlement semantics, volume/OI | expiry mapping, no OI double counting |
| TAIFEX institution futures/options | participant class, trading and OI columns, scope | gross/net arithmetic, day vs combined session |
| TAIFEX large traders | published concentration and scope | overlap, denominator, expiry aggregation |
| TAIFEX trade-by-trade | actual contract, timestamp, raw ordinal, volume, trade type | matching eligible volume and OHLC |
| TWSE/TPEx cash and institution | security, date, trading unit | split/corporate action, scope and as-of |
| Historical index membership/weights | index, security, effective date | point-in-time coverage, no survivorship |
| Shioaji history/live | actual contract, trade and receipt timestamps, units | reconnect gap, duplicate and volume contamination tests |

Source release windows are hypotheses until measured. Historical tiers: A observed as-of; B documented conservative release assumption; C unknown. Backtests using B must disclose sensitivity to delaying publication and never claim real observed A; C excluded from causal models. Retain raw version even after correction; newer version must not overwrite frozen reports.

## Pre-register outcomes before looking at performance

Use separate AM/PM targets and product cohorts. Label next tradable open, 30/60-minute and full-session return, excursion, value area touch/rejection/acceptance and expiry settlement. For each event define units, exact reference price, label horizon and censoring; distinguish expiry settlement from last trade. Compare on paired eligible sessions, report missingness and calendar coverage. Use rolling train/validation, one frozen OOS set; block by date and expiry week. Do not optimize weights, horizons or gates on OOS.

| Hypothesis family | Null / alternative | Kill condition |
|---|---|---|
| Price location / Fabio | Conditional next-session event probabilities no better than price/volatility baseline | no stable paired OOS improvement, or gains disappear after quality/time filters |
| Institutional exposure | Gross and net changes add no information beyond past price, volatility and roll | no stable OOS increment; apparent role attribution contradicted by scope |
| Cash-stock futures transmission | Point-in-time weighted return, basis, OI add no information | asynchronous close/weight leakage explains result |
| Options positioning | OI shape and skew add no information beyond price/volatility and expiry | incomplete chain or OOS increment disappears |
| AI interpretations | no improvement over deterministic quantitative features | ungrounded factual claims, unstable OOS, no incremental benefit |

Intent is latent: evaluate explicit observable consequences of hypotheses, not fictional ground-truth actor motives. Directional forecast, market-state description and cost-adjusted strategy utility are separate acceptance contracts. Fabio can improve context without producing an executable signal; trade-level strategy testing requires identical candidate population, fills, costs, opportunity cost and tail risk.

## Gate requirements before running unattended
1. One representative response per endpoint and explicit schema/scope.
2. Exchange calendar, timezone, actual product sessions and as-of enforcement.
3. Local archive, immutable hashes, idempotency and persistent rate-limit state across restarts.
4. Low-volume manual pilot, no background backfill while release behavior is unknown.
5. Missing-data and quality downgrade replay, source permission and private storage checks.
6. Historical coverage report by dataset, not a blanket claim of 2023+ history.

No downloader or credential handling is enabled in V0.2. No production model is approved.
