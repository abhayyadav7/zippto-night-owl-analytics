# Pause expansion and retest pricing

## Night contribution

29,343 night deliveries generated INR -631,513 after store costs. Each contributed INR -21.52, compared with INR 97.17 by day. Nights accounted for 16.9% of orders.

## Store economics

Across 896 enabled store-nights, volume averaged 32.7 orders. Break-even requires 47.2 at the current mix and INR 48.71 per order before store costs. Target at least 48 deliveries per store-night. Higher rider costs raise this threshold.

## Where to intervene

Hyderabad recorded INR -52.14 per night order. Bengaluru came closest to break-even at INR -1.77. Test consolidating shifts where demand is thin. Track coverage and delivery promises before cutting capacity.

## Free delivery

Orders per assignee rose 14.9% but contribution before fixed costs changed by INR -12.48 per assignee. Weekly lift fell from 36.6% to -0.03%. Run a four-week minimum-basket pilot against a paid control. Require positive CM and no decline in on-time service.

## Retention and next decision

85.7% of night buyers returned within the window. Ordering in multiple weeks was more common with free delivery (18.26% vs 16.91%). The final four weeks showed no clear active-user gain (p=0.48). Measure retention after the waiver ends before expanding.

# From orders to contribution

## Population

From 340,249 rows, remove 3,702 repeated event rows, then tests, refunds and cancellations. 316,981 deliveries remain across 3 Aug to 22 Nov 2026. Normalize UTC to IST before applying the midnight launch on 28 Sep and the 00:00 to 03:59 night window.

## Refund treatment

Match negative refunds to original IDs after removing the -R suffix. Night GMV of INR 13,940,154 less INR 378,998 in refunds gives INR 13,561,156 net. Refund rates were 2.72% at night and 1.81% by day.

## Night revenue

Apply the sheet's 22% to gross less INR 318,079 discounts, then add INR 339,725 fees. Revenue is INR 3,336,582. Refunds reduce net GMV only under the supplied rule.

## Cost bridge

Deduct INR 1,701,894 hourly rider costs, INR 205,401 packaging and INR 2,060,800 store costs. Of 896 scheduled store-nights, 0 had no orders. Idle costs stay in the ledger without a customer.

## Night contribution by city

Bengaluru -1.77    /    Mumbai -9.41    /    Gurugram -50.65    /    Hyderabad -52.14 INR per delivery.

## Service

Night on-time delivery was 80.3% versus 66.6% by day. Gross baskets averaged INR 475.08 versus INR 575.30.

# What the experiment supports

## Assignment

21,098 free and 20,902 control customers include zero buyers. The equal-split check gives p=0.339 assuming 50:50 assignment. City balance p=0.492, prior day orders p=0.826. Mean fees on night purchases were INR 0 vs 25.

## Causal limits

Signup age differed by -2.95 days (p=0.009). Verify assignment and spillovers. Adjusting for city, signup age and prior orders gives 0.0968 extra orders (HC3 95% CI 0.0672 to 0.1265). Secondary tests are exploratory.

## Intention to treat

Night orders per user were 0.7467 versus 0.6501. Difference 0.0966, Welch 95% CI [0.0670, 0.1262], p=1.7e-10. Within-arm user bootstrap, 1,000 resamples, gives [0.0673, 0.1260]. Holm p=5e-10 across five outcomes. At 80% power, the estimated detectable change is 0.042.

## Conversion and basket

Conversion was 21.53% versus 21.18% (p=0.377). AOV difference INR 0.99 uses user-level ratio linearization. Buyer composition may change.

## Costs and timing

Allocated margin changed by INR -19.17 per user. Before shared costs the change was INR -12.48 (95% CI -14.16 to -10.80). The last four versus first four weeks show attenuation (user-level change test p=5.5e-09). Novelty is one possible explanation.

# Retention and demand planning

## Daytime activity

Across equal eight-week windows, night buyers moved from 3.454 to 3.439 day orders per user. Other users moved from 3.399 to 3.437.

## Baseline adjustment

Standardizing to the pooled distribution of prior day counts on shared support gives 3.411 versus 3.441. There is little evidence of a daytime premium. Selection into night buying prevents causal attribution.

## Four weeks from 23 November

Expected total night orders through 20 December are 14,314 if weekly patterns hold. Weekday averages imply flat weekly totals. No holiday or pricing change is modeled.

## Weekly plan and daily validation error

Bengaluru 1205 orders (MAE 13.1)  /  Gurugram 641 orders (MAE 7.4)  /  Hyderabad 611 orders (MAE 8.2)  /  Mumbai 1122 orders (MAE 13.8)

## Validation

Train on at least three weeks, forecast up to four weeks ahead and advance one week. Rank seasonal naive, moving and expanding averages, smoothing and trend regression by daily MAE. Overlapping folds and model selection make errors optimistic.

## Uncertainty

Bounds use the 90th percentile absolute weekly error across available horizons. Just eight weeks of history make these planning ranges exploratory. One-step interval coverage uses only three tests per model. See outputs/backtest.csv.