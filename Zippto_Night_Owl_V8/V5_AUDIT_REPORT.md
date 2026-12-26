# V5 competition audit

Estimated implementation coverage is 96/100 mandatory and about 24/30 bonus. This is a self-assessment against the supplied brief. The organizer has not graded the submission.

| Area | Estimate | Evidence |
|---|---:|---|
| M1 cleaning | 12/12 | SQL 01, audit.csv and reconciliation.csv. All four reference deltas are zero. |
| M2 economics | 18/18 | SQL 02, band, city, store_id, wk, hr and calendar tables. Scheduled costs reconcile with the ledger. A rollback test exercises idle costs. |
| M3 questions | 20/20 | SQL 03, answers.csv and answers.xlsx. All 12 queries matched separate Pandas calculations before rounding. |
| M4 experiment | 19/20 | SQL 04, study.py, checks, effects and weekly_effects. All 42,000 assignments included. Equal allocation assumed. Signup imbalance warrants review. |
| M5 dashboard | 10/12 | Nine cards, six filters, downloads, comparisons, waterfall, heatmap and weekly intervals. Public performance unverified. |
| M6 decision | 10/10 | Generated memo and report with realized contribution, break-even, retention, timing and next steps. |
| M7 judgment | 7/8 | AI_Judgment.md identifies a failed assumption, correction, cross-checks and limitations. No external review. |

Bonus work covers a baseline-standardized day-order comparison, four city forecasts over four weeks and a constrained natural-language assistant. Only eight weeks are available for training and validation. The assistant selects reviewed SQL templates and displays saved results. It cannot answer arbitrary new queries. Live Gemini and Ollama connections were not exercised.

## Reconciliation

340,249 raw rows include 102,224 UTC stamps. Removing 1,133 exact copies and 2,569 other repeated IDs leaves 336,547 events. Excluding 900 tests, 10,005 distinct refunds and 8,661 cancellations yields 316,981 deliveries. All separate refunds matched. The 917 raw QA key failures overlap with duplicates and do not represent an additional removal.

The post-launch ledger contains 173,726 deliveries and 896 store-nights with zero idle nights observed. Night contribution is INR -631,513.43. The experiment raises order frequency but reduces variable contribution.

## Verification record

- Python 3.12 on Linux, 52 passed, 0 failed, two dependency deprecation warnings in the final pytest run on a clean extraction. The original 40 regression tests passed. The first integrated run had 51 passes and one missing-document failure, corrected before rechecking.
- New tests cover loading and keys, duplicate IDs, refund matching, offsets, launch and 04:00 boundaries, an emptied night inside a rolled-back transaction, SQL verification, assignment denominators, Welch and bootstrap checks, forecast horizon, assistant rejection, Streamlit navigation and filters, PDF pages and XLSX integrity.
- The notebook code cells ran in order in a Python process. PDF pages were rendered for review. The six workbook sheets and 12 answer rows were checked. The automatic loader downloaded and checksum-verified the archive.
- Docker Compose configuration validated. The default container build encountered a package certificate error. The local wheel build worked. Smoke testing exposed permission errors in the cache and DuckDB spill directories. The final image provisions both directories for the non-root account and built successfully. Docker ran out of disk space creating the final container, so runtime verification remains open.

## Changes from V4

V4 offered a general analyst workspace with manual mapping, calendars and metric configuration. V5 keeps it in workbench.py with the original src modules and protected FastAPI routes. The default entry point now uses an automatic dataset-specific pipeline. A separate verification path, study, published aggregates, reports, notebook and tests replace manual competition assembly. The API can read a generated snapshot. Historical documentation is in docs/v4.

## Outstanding verification

No public deployment, GitHub push, live provider call, Windows execution or competition submission was performed. See SUBMISSION_CHECKLIST.md. Cold starts depend on the source host and available memory. Cached aggregate evidence remains readable if the ZIP cannot be fetched. Confirm hosting permissions before publication. Review the pipeline before changing source versions.
