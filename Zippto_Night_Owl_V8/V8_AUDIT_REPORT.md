# Night Owl V8 release review

The release covers the seven analysis topics and the three bonus topics from the supplied brief. No official answer key, judge score or public submission confirmation is available.

| Topic | Evidence |
|---|---|
| M1 · Quality | SQL 01 and 05, audit and reconciliation files. Raw, delivered, literal copies and UTC reference deltas are zero. |
| M2 · Economics | Store-night calendar, source costs, city and hourly exports, waterfall, break-even and rider scenarios. |
| M3 · Questions | Evidence presents each of the 12 answers alongside its query. Separate Pandas comparisons run before export. |
| M4 · Experiment | Assignment-based denominators, fee verification, Holm comparisons, user-level confidence intervals, balance, regression sensitivity and weekly decay. |
| M5 · Dashboard | Streamlit operations, filters, reset, Day and Night buttons, downloadable drill-down, accessible 2D alternatives to the optional WebGL views. |
| M6 · CFO | One-page decision memo appears first in the four-page report. |
| M7 · Judgment | reports/AI_Judgment.md describes actual mistakes, corrections and independent verification. |
| Bonus | Baseline-adjusted behavior and cohorts, five forecast methods, city scenarios, constrained aggregate queries with follow-ups. |

## Reproducibility

Linux Python 3.12 passed 67 tests with two upstream deprecation warnings. Five V8 tests cover scenario reconciliation across all geographic levels, consistent 2D and 3D values, store prioritization, navigation and projected weekly margin. Headless Chromium displayed all nine cards at widths of 1440 and 390 pixels with no page-width overflow. Browser checks also covered Night only, both 3D views, the forecast and evidence page. Screenshots in docs/previews use the real post-launch dataset. The landing view starts with both bands selected.

## Interpretation

Only SBEN01 had positive aggregate night contribution among the 16 enabled stores. Store comparisons are descriptive. At the network mix, 47 whole deliveries per night still lose money and 48 clear the fixed cost. The simulator holds unit economics constant except for the stated fee and cost changes. The projected city margins use current stores, historical unit contribution and the forecast's weekly volumes. There are only eight training weeks. No profit, retention or score guarantee follows from these scenarios.

## Release limits

Private source records and secrets are excluded. The 3D options require browser WebGL, so 2D is the default. The assistant supports a finite set of query forms. Native Windows, V8 Docker runtime, optional Gemini/Ollama access and public hosting have not been independently verified for this release. Follow DEPLOYMENT.md for a new repository and anonymous access checks. Do not submit unverified links.
