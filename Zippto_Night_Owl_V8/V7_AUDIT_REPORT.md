# V7 review against the competition brief

**Release status** Local analysis verified. Public submission incomplete. The estimates below are a reviewer judgment, subject to the organizer's answer key and live walkthrough.

| Area | Working estimate | Evidence and residual risk |
|---|---:|---|
| Data quality | 12/12 | The four references reconcile. Conflicting duplicate fields, unlinked refunds and excessive refund amounts all count zero. See audit.csv and SQL 05. |
| Unit economics | 18/18 | Source-driven rates and independent calendar reconciliation. City, store and hourly exports add back to network contribution. Positive network contribution requires 48 orders per store-night at current mix. |
| Twelve questions | 19/20 | Every query matched the second computation. Reserve one for the unseen key, particularly whether duplicate rows mean all event IDs or only literal copies. Both definitions are reported. |
| Experiment | 19/20 | Assignment-first estimates, fees, balance, user bootstrap, HC3, power, Holm and attenuation checks. The signup-age imbalance and missing allocation logs constrain causal certainty. |
| Dashboard | 10/12 | Local browser and filter tests pass. Two points reserved until the public, signed-out cold start and interactions are verified. |
| CFO memo | 10/10 | One page with a decision, economic threshold, geography, fee sensitivity, operational risk and follow-up pilot. |
| AI judgment | 8/8 | Specific QA key and cohort errors with corrections and automated validation. |
| Bonus | 25/30 | Deduct two for short forecast history and sparse validation, two for bounded assistant topics and untested external providers, and one for self-selection and absent post-incentive follow-up. |

**Estimated 96/100 core plus 25/30 bonus.** The public links are separate submission conditions. This estimate assumes an eligible submission and does not predict official marks.

## Checks run

- Linux Python 3.12, 62 tests passed with two dependency deprecation warnings. All 56 prior checks and six new checks ran. Tests cover source loading, keys, refunds, launch and day boundaries, idle expenses, all SQL answers, all dashboard sections, cohort reconciliation, model chronology, chatbot follow-ups and report structure.
- Executed notebook code cells in order. Read all 14 Excel sheets, rendered the four report pages and checked that page one matches the CFO memo content.
- Headless Chromium at 1440 and 390 pixels showed nine executive metrics with no document-width overflow. Local Streamlit health returned ok. Docker Compose configuration validated for both dashboard and API.
- V7 Docker build used the locally cached V5 Python dependency image through the RUNTIME build argument. The default fresh dependency installation and hosted Streamlit runtime were not tested. The local V7 image built, but Docker ran out of disk while duplicating its layers for startup.
- As a separate container smoke test, I transferred the V7 code, reports, SQL and original archive into an ephemeral directory inside the existing Python dependency container. The V7 dashboard rendered all nine KPIs, including 173,726 orders and 14.85% lift. The Unit Economics page also opened. This verifies execution in Docker but leaves a direct start of the standalone V7 image unconfirmed.
- Development failures included a datetime resolution mismatch, reserved SQL alias and a grouped cohort denominator. After correction all calendar checks, cohort checks and regenerated exports passed.

## Limits to discuss

The current release is tied to the verified v1.1 archive. The eight-week sample contains no idle store-nights, so a rollback test checks the empty-night branch. Conversion and repeat are different denominators. The 85.72% statistic conditions on a night buyer. Measured purchase behavior cannot establish retention after fee waivers end. AOV can change with buyer composition. Fixed allocations are shared across arms. Forecast selection and error measurement use overlapping folds, so out-of-sample error can be higher. One-step coverage has three evaluation weeks per city. The 10% power scenario is hypothetical.

No native Windows test, public GitHub push, live provider call, published report, public dashboard or competition submission has been completed. Follow DEPLOYMENT.md and SUBMISSION_CHECKLIST.md before locking links.
