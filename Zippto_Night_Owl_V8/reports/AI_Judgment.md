# AI judgment and verification

I used AI to inspect the V4 application, write the DuckDB transformations and test the resulting claims against the original archive. The SQL uses row numbering to resolve repeat IDs, a calendar anti-join to retain idle costs, and an assignment-first left join to retain zero-order customers. The offline assistant maps questions to reviewed SQL. Optional models can classify the topic, but cannot supply results or executable text.

## A mistake caught during development

I initially asserted that every raw customer ID existed in the customer and assignment dimensions. The assertion failed during the first audit. Grouping the unmatched rows by status showed 886 delivered and 31 cancelled records with the QA ID. I changed the check to record the exceptions on raw rows and enforce referential integrity on every non-test row. The 917 raw exceptions and 900 unique tests have different denominators. See outputs/audit.csv.

The first dashboard integration test also found that the Evidence page expected this document to exist. The app now checks availability before serving downloads.

## Independent checks

- Questions 1, 10 and 11 use Pandas ID deduplication, raw suffix counts and opposite record retention order. The separate reference table compares four computed counts with preliminary expectations.
- Questions 2 through 7 and 9 use store geography, a second refund lookup, manual UTC adjustment on the observed Z format, and city costs calculated from elapsed dates and enabled stores. This avoids reusing the SQL allocation. Monetary values are compared before display rounding.
- Questions 8 and 12 use customer frequency counts aligned to the assignment index with zeros. The tests sum weekly contrasts and compare the Welch result with SciPy. These checks do not establish randomization.
- The original data have no empty enabled nights. A rollback-only test removes launch-night deliveries to exercise the missing-volume path. No edited records feed the reports.

## Judgment calls

The duplicate answer counts repeated IDs across all statuses, including refunds. Exact duplicates are a subset. Costs follow the sheet even though refund treatment could differ in accounting practice. Shared costs, signup imbalance, self-selection into night buying, multiple comparisons and eight weeks of follow-up limit extrapolation. No sales or retention value beyond the observed window is included in the recommendation.

## V6 follow-up

I used AI to add a check for the signup-age imbalance and to distinguish purchases across multiple weeks from later activity. The adjusted order effect is 0.0968 per assignee versus 0.0966 unadjusted. Neither comparison observes behavior after the discount ends. The new lookup path executes parameterized queries against published aggregates with external access disabled. It never accepts SQL from the user or model. Tests compare summary totals at each grain, check the weekly contrast and exercise unsupported prompts.

## V7 validation

The first forecast continuity assertion failed because DuckDB supplied a datetime index at a different resolution from the Pandas reference. I normalized the timestamp resolution and checked the entire sequence against 56 consecutive dates beginning on launch day. I also corrected a grouping error in the new cohort query. The tests now check that all 36 observable cohort-week cells exist, every cohort begins at 100% and the entry counts reconcile with distinct night buyers.

AI suggested comparing statistical power across outcomes. The delivered calculation uses a stated 10% scenario and reports the effect detectable with 80% power. Using the estimated treatment effect itself as the planning assumption would add little information to the p-value.
