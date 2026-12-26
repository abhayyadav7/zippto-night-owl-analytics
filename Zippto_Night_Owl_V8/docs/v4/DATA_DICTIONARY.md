# Adapter contract

These are application fields. The original assessment archive was unavailable. Verify its source fields before mapping.

| Relation | Grain and required fields |
|---|---|
| Raw sources | Each CSV filename stem becomes a normalized table. Values are text, blank fields become null. JSON is normalized and Markdown stays available for review. |
| clean | One delivered order per oid. uid, city, stamp, status, optional test. ist is local wall time. period is Night or Day, launched is Boolean. Optional refund_total is the signed mapped sum. |
| scope | Subset of clean within inclusive dates, cities, periods and optional assigned arms. |
| audit | Sequential operation, before, flagged and after. Refund mapping uses event units. |
| Refund input | rid unique event, oid order reference, numeric signed amount. Verify eligibility before mapping. |
| assigned | Unique uid, arm, optional verified baseline fields. Include all randomly assigned users. |
| facts | One row per clean oid with store, revenue, rider and packaging. Optional signed net_gmv. Use a single currency. |
| schedule | Unique store, local date, period, city, fixed. Supply every operating period, including idle nights. |
| ledger | Calendar and summed expenses, revenue, margin. Missing order aggregates become zero. |
| Coordinates | Analyst-selected reference with unique city, latitude and longitude. Use reviewed city centroids. |

Use ISO timestamps. A single fallback timezone applies to all naive values in a run. Normalize mixed sources separately. Counts and metadata can reveal information in small groups. Use de-identified input, inspect free-text fields and remove private data before release.
