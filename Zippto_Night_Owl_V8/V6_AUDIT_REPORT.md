# V6 release checks

All seven mandatory areas and three bonus topics have implementations. Only the competition judges can award marks. Public submission remains pending.

| Area | Review evidence |
|---|---|
| M1 | outputs/audit.csv and reconciliation.csv show sequential removals and independent checks. Four reference deltas are zero. |
| M2 | city_hour.csv, city.csv and calendar.csv cover each cost component. The idle-night test removes orders in a rolled-back transaction. |
| M3 | 12 queries and definitions in answers.xlsx and answers.csv. Every SQL result matched a separate Pandas calculation. |
| M4 | effects, checks, weekly_effects, novelty, adjusted and habit CSVs include zero buyers, Welch intervals, user bootstrap, balance and sensitivity checks. |
| M5 | Full Streamlit operations page plus offline mode with 405 combinations. Repeat counts are recalculated per combination. |
| M6 | One-page memo appears first in the four-page final PDF. |
| M7 | AI_Judgment.md records the QA key mistake and how it was found. |
| Bonus | Standardized daytime comparison, city forecasts with chronological validation and offline aggregate questions with SQL evidence. |

Linux Python 3.12 recorded 56 passing tests, no failures and two dependency warnings. The 52 earlier tests were retained. New tests check aggregate reconciliation, safe lookup, offline filtering and statistical consistency. The automatic V5 source loader and checksum remain in use.

No public repository, live dashboard or public PDF URL has been created in this release. Windows, external model calls and Docker runtime are unverified. The prior V5 Docker verification ran out of disk space. The retained deployment instructions include a local wheel build option. Forecast intervals are exploratory with eight weeks of history. The assistant supports a bounded set of questions. No official answer key was available.
