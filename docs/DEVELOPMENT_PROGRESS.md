# Slice 0 — engineering baseline candidate

## A. Objective and observed baseline

Base main at start: 5e7b2279b1bca57a4902ffe8a2b0cd7a83a75702. PR #1 was merged; main had V0.3. No AGENTS.md existed. Existing workflows excluded main pushes: querying main merge SHA for push runs returned none. No real market data or local Windows access available here; direct git network access failed DNS, so repository read/write and actual CI used GitHub connector. Linux Python 3.12 and Chromium on Ubuntu 24.04 are the verified execution environment.

## B. Red → green evidence

Red reproduction commit 262ee2b7682cf6bc101e79713b269548e726c881, workflow run 49966021406: 11 tests, 3 failures, 1 error, original 7 passed. Failures: runtime cutoff instead of 08:10, default manual report invoked quote provider, unadmitted collector attempted HTTP, full manifest coverage missing. No live requests in these tests.

Green integration commit 40ee0fd5148002bc624fb2523d868d9df1ddc71d:
- Local Python run 49966447563: 17 tests, OK.
- Dashboard run 49966447562: original prototype browser smoke passed; actual loopback server + synthetic archive browser E2E passed. Test switches PM (2 eligible rows) to AM (1 eligible row), latest analysis stays 2; six UNKNOWN probabilities; no browser external requests.
- Follow-up commit 15ca9eb354cc382d6da56eb05dbf4b1f3131e7cc both workflows succeeded (49966608519 / 49966608589).
- Additional adversarial read-projection test at 91a2fe2d86bbb5385c214f1abb4b7b8eb1d3ed95 rejects injected probability, BUY and AI text while preserving original report. Check CI at actual PR HEAD; do not inherit prior green status.

## C. Operational changes

Default CLI and launcher offline; automatic bootstrap and --online refused. Exact source admission registry is empty. Shioaji and AI disabled; no automatic jobs until verified calendar. Schedule preview only. Historical manual replay has fixed AM 08:10/PM 14:25, inclusive cutoff with timezone-aware precision. Report filename schema-versioned, immutable publication using hard-link create-if-absent (local filesystem must support links; Windows NTFS expected, not tested). Legacy reports preserved; output projection strips unverified probabilities/actions/AI. All scope totals from full manifest (not proof of real coverage), preview still capped. See KNOWN_ISSUES and DATA_CONTRACTS.

## D. User task

From candidate branch:
```powershell
powershell -ExecutionPolicy Bypass -File .\start-local.ps1
```
Open http://127.0.0.1:8765. Optional existing archive path -DataDir "D:\MarketData". Dependency install may access package registry on first launch; no market provider access. Replay an existing archive with .venv Python: -m dmd_local.app report --slot AM --date YYYY-MM-DD --data D:\MarketData. Not a backdated live forecast; if archive data were collected later, expect UNKNOWN / no eligible rows. No automated download on this branch. Local server actual HTTP and UI tested on Linux fixtures, not user's PC.

## E. Gate status

| Gate | Slice 0 candidate |
|---|---|
| G0 objective | PASS |
| G1 root cause | PASS for four reproduced defects; other issues classified, not all dynamically reproduced |
| G2 implementation | PASS for cutoff/admission/offline/manifest and UI isolation changes |
| G3 tests | check latest exact PR HEAD; prior integration passes above |
| G4 integration | PASS for synthetic loopback and prototype at prior verified commit; current HEAD CI required |
| G5 real data | BLOCKED — source payload, entitlement and calendar not verified |
| G6 user task | synthetic browser PASS; Windows/user archive NOT_RUN |
| G7 research utility | N/A for engineering containment; no trading result |
| G8 adversarial | cutoff bypass negative control and injected forecast test; broader mutation/resource/restart tests remain NOT_RUN |

Overall PARTIAL: automatic work disabled, no production report or live research qualification. Slice 1 not promoted. Priority: exact HEAD CI, review and merge authorization, one bounded real source validation on user's local PC, official calendar and actual contract/session QA; then TX/MTX vertical slice. No 95-point subjective score.
