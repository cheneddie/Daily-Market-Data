# Known issues — Slice 0 candidate

Base main `5e7b2279b1bca57a4902ffe8a2b0cd7a83a75702`, PR #1 merged; source audit and red CI run 49966021406. Status describes branch changes; not main until approved merge.

| ID | Status | Evidence / remaining limitation |
|---|---|---|
| BUG-001 | FIXED (synthetic regression) | snapshot used iso() at generation. Fixed AM/PM target-derived cutoff, aware timestamp comparison, inclusive boundary, late data negative control. Archive receipt only; actual event/published/available clocks and source QA not established. |
| BUG-002 | BLOCKED | weekday-only calendar confirmed. Automatic worker disabled, schedule preview only. No verified exchange calendar/session mapping. |
| BUG-003 | FIXED (configuration) | both workflows omitted main from push branches; main merge had no push runs. Added main/development/fix/research patterns. Actual main push after merge not tested. |
| BUG-004 | FIXED (containment) | mock reproduced attempted network on unadmitted source. Exact endpoint/method registry empty, CLI online/bootstrap rejected, broker login blocked, AI disabled. No source admission claimed. |
| BUG-005 | FIXED (manifest totals) | 520-scope fixture returned only 500 preview rows. SQL counts full manifest; counts are archive records/scopes, not valid coverage or filesystem integrity. |
| BUG-006 | CONFIRMED | tick audit preserves raw quantity and clock proxy; no same-scope broker/official comparison. Block volume-based claims pending actual inputs. |
| BUG-007 | CONFIRMED | HTTP chunks list and join retain compressed response in RAM. Source gate prevents live activation; streaming-to-disk required before admission of large files. No benchmark claimed. |
| BUG-008 | CONFIRMED | broker recorder lacks verified reconnect/gap reconciliation; disabled login. |
| BUG-009 | FIXED (synthetic E2E scope) | Added real loopback HTTP/Chromium test, archive fixture, frozen AM/PM switch and independent latest values. Real user data and Windows E2E still NOT_RUN. |
| BUG-010 | CONFIRMED | incomplete option subset only; no complete max pain, IV or GEX promotion. |
| BUG-011 | CONFIRMED | RUNNING slots/recovery and long-job lifecycle incomplete. Automatic jobs disabled; new report publication no replacement, local replay tested. |
| BUG-012 | FIXED (CLI/launcher) | start defaults offline, bootstrap rejects even with --offline, online blocked, manual report no provider/AI. Dependency installation may still use package network; no market requests. |
| BUG-013 | FIXED (display containment) | frozen report metrics separated from latest analysis, legacy provenance warning, unvalidated probabilities and AI drafts hidden. Full evidence-linked historical revisions not implemented. |
| BUG-014 | CONFIRMED | archive state separate from validated in display and report remains RESEARCH_ONLY, WAIT. Per-feature quality/causal engine and real source validation incomplete. |

No trading research result, Windows execution, source admission or production readiness claimed. Old V0.3 online instructions superseded. Roll back the candidate branch by selecting main, but main retains known unsafe default online paths: use explicit offline mode only, and avoid old bootstrap/manual report network paths. Do not re-enable them to pass tests.
