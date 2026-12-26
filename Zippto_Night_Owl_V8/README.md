# Zippto Night Owl V8

**Pause expansion and retest pricing.** From 28 September through 22 November 2026, 29,343 night deliveries generated INR 631,513 of negative contribution. Night orders per assignee rose 14.85% under free delivery, while variable contribution fell INR 12.48 per assignee.

[Read the memo](reports/CFO_Memo.pdf) · [Final report](reports/Final_Report.pdf) · [12 answers and SQL](outputs/answers.xlsx) · [Audit](V8_AUDIT_REPORT.md) · [Deployment](DEPLOYMENT.md)

![Night delivery overview](docs/previews/Night_Owl_Overview.png)

[3D break-even simulator](docs/previews/Decision_lab.png) · [3D store explorer](docs/previews/Store_explorer.png)
## Windows PowerShell

From the extracted project folder with Python 3.12 on PATH, run these commands in order.

~~~powershell
.\Setup.bat
.\.venv\Scripts\python.exe run.py
.\Test.bat
.\Start.bat
~~~

Start.bat can also run directly. The app opens at http://localhost:8501 and defaults to the launch period. It downloads the [official v1.1 ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip), verifies its SHA-256 and caches it under private/. For an existing local copy set the following variable first.

~~~powershell
$env:ZIP_PTO_DATA = "C:\data\zippto_night_owl_v1.1.zip"
~~~

The archive and customer records are excluded from this submission. Without network or a local copy the app supports city, band, week and experiment filters on published aggregates. Store, date and hour detail and the rebuild need the original archive. Use a writable project directory. Environment variables are read from the running process. The example file lists names only.

## Reproduce the analysis

- Run python run.py at the repository root. Use normal Python mode because assertions enforce data checks. Source files are identified by archive member names. DuckDB infers types except for the mixed clock column. The pinned source hash prevents silent schema changes.
- src/v5.py executes SQL 01, 02, 04 and 05 to build the event, cost and assignment tables. SQL 03 contains the 12 answer queries. src/verify.py separately reads CSVs with Pandas and compares every result before publication. Use notebooks/complete_analysis.ipynb with the same Python kernel for a guided run.
- outputs/audit.csv includes sequential removals followed by independent checks with their own bases. The 3,702 repeated IDs include 1,133 exact copies. The UTC count is before cleaning. Refunds link to the original delivery date.
- outputs/band.csv, city.csv, store_id.csv, hr.csv and wk.csv report post-launch economics in INR. Gross less refunds yields net GMV. Revenue follows the cost sheet and uses gross less discounts. Store costs apply to enabled nights, allocated equally across deliveries with separate zero-volume ledger entries.
- The dashboard recalculates all Operations cards within the selected population. Repeat means two or more selected deliveries. Lift uses night deliveries since launch and every assignee in the selected cities, including zero buyers. A store filter changes the numerator only. Fixed experimental, forecast and evidence pages always use their full study windows.
- effects.csv compares free minus control. Relative differences divide by the absolute control mean. Conversion is a fraction. Capped frequency uses the pooled 99th percentile. Bootstraps use 1,000 within-arm user resamples and a fixed seed. See the report for balance, weekly contrasts, uncertainty and forecast methods.
- Ask the data supports 12 precomputed queries plus parameterized city and weekly summaries. Try “Weekly AOV in Mumbai” or “Night margin by city”. Try “Which city has the worst night margin?” or “What was the experiment lift?” Optional Gemini and Ollama classify questions. Only predefined fields and bound values reach DuckDB. Model access is disabled by default.

## Additional tools

The original analyst workspace remains available privately with the command below. The archived V4 guides in docs/v4 describe that workspace. Replace their app.py entry point with workbench.py. Keep the upload workspace and snapshot API private.

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run workbench.py --server.port 8502
~~~

See [deployment](DEPLOYMENT.md) for Linux, Docker, API and public hosting steps and the [submission checklist](SUBMISSION_CHECKLIST.md) for outstanding verification.

## V8 analysis and public mode

Use the sidebar toggle for offline summaries, or set ZIP_PTO_OFFLINE=1. The 405 post-launch combinations include All and each individual city, day/night band, week and arm. Each combination recomputes repeat buyers at that grain. The app never adds distinct buyer counts across weeks. The full mode also supports date ranges, multiple selections, store filters and a cost breakdown.

The experiment page distinguishes ordering across multiple weeks from activity in weeks 5–8. outputs/adjusted.csv uses ordinary least squares with HC3 standard errors, city indicators, pre-launch day frequency and signup age. Binary outcomes use linear probability models. Treat these as sensitivity checks. See outputs/novelty.csv for the difference in weekly changes across arms, and outputs/city_hour.csv for the complete cost build by city and placement hour.

[Walkthrough and submission text](SUBMISSION.md)

## Competition checks in V8

- Operations is the executive overview. Use the six filters, then compare by store, hour, date or experimental arm. Unit economics shows the full revenue bridge and a rider-cost sensitivity slider. City & store provides an hourly margin heatmap and store break-even estimates.
- The original v1.1 archive is required for a rebuild. On Windows, Start-Offline.bat uses the packaged summaries after dependency installation. The four core filters work in this mode. On Streamlit Cloud set ZIP_PTO_OFFLINE="1" in secrets to use only the published aggregates.
- SQL 05 checks the agreement of repeated business fields and records the fees paid by night buyers. The audit rejects conflicting duplicate amounts, positions and flags. Every active or idle store-night must reconcile to the calendar.
- Positive contribution requires the next whole order above fixed cost divided by variable contribution per delivery. Scenario rows change rider cost by 10% in each direction at fixed observed volume and mix. They describe sensitivity and do not predict demand responses.
- Cohort membership uses the first observed night purchase. Blank future weeks are censored. Baseline standardization compares buyers and non-buyers only on common support. Neither method demonstrates durable retention after the offer expires.
- The experiment uses assignment as the denominator. The five core outcomes, two baseline means, eight weekly effects, three habit outcomes and seven adjusted contrasts each have separate Holm families. The order cap is exploratory. The novelty contrast is a single user-level test. Ordinary intervals are marginal. Standardized differences divide by pooled SD. AOV uses a linearized ratio with a user-level ratio bootstrap.
- Power is a sensitivity calculation using the measured standard error, a two-sided normal approximation and a 5% marginal threshold. MDE80 equals (1.96 + 0.842) times that SE. Scenario power uses 10% of the absolute control mean. Neither quantity establishes that assignment was random.
- Forecasts compare the last week, expanding weekday means, a three-week moving average, weekday exponential smoothing (weight 0.4) and weekday intercepts with a common linear trend. Each origin uses three or more past weeks. The selection metric is daily MAE across 14 overlapping origin-target pairs per model. RMSE and WAPE are also exported. Final planning bounds pool absolute weekly errors across horizons. One-week coverage uses only past one-step errors, starting after two completed validations. Three trials are too few to claim calibrated intervals.
- Ask the data supports explicit follow-ups. Try “Weekly night AOV in Hyderabad”, then “And Mumbai?”. An optional provider can confirm a recognized standard topic. The SQL templates for city and weekly views run locally. Avoid sensitive prompts. Clear question history to start over.

See [interview preparation](Interview_Preparation.md), [submission copy](SUBMISSION.md) and [release audit](V8_AUDIT_REPORT.md).

## V8 interactive walkthrough

1. Start with Operations. The launch review always uses the full study. Choose Night only, Day only or All hours below it. The nine cards and comparison charts follow the current selection. Reset filters restores launch dates. In offline mode use the four sidebar selectors.
2. Decision lab allows a city or store selection. Change the average delivery fee, rider cost and orders per night. The dark marker on the 2D contour or 3D surface uses the same equation. A fee change affects contribution one-for-one at unchanged volume. The sliders are hypothetical, not predictions of customer response. The pilot table compares all 16 enabled stores independently of these sliders.
3. Store explorer uses observed store-hour data, with the same margin in the 2D matrix and 3D bubbles. In 3D, height measures rupees per delivery and size encodes demand. Drag to rotate. For mobile or without WebGL choose the default 2D view. City & store retains the compact drill-down and scenario tables.
4. Experiment compares the weekly treatment difference with pointwise 95% confidence bands. Choose an outcome for its interval and corrected p-value. In Demand & retention, the selected city's four forecast weeks are shown next to eight observed weeks, with the city break-even line and a downloadable margin projection.
5. Ask the data includes starter questions. Evidence lets a reviewer inspect any of the 12 answers, its SQL, validation and source tables. The three primary download buttons include the one-page memo, full report and workbook.

The 3D screens only need the packaged aggregate CSVs. No API key, map service, GPU server or additional dependency is required. On narrow screens use the top left arrow to open the sidebar.
