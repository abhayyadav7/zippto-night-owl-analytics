-- Delivered orders | Unique non-test deliveries over 16 weeks
select count(*) orders from delivered;
-- City ranking | Post-launch INR after matched refunds, highest first
select city,sum(net_gmv) net_inr from post group by city order by 2 desc;
-- Night share | Percent of post-launch deliveries
select 100.*sum(n) filter(band='Night')/sum(n) pct from post;
-- Average order value | Gross INR per delivery since launch
select band,sum(gmv)/sum(n) aov from post group by band order by band;
-- On time | Percent delivered within each promise since launch
select band,100.*sum(timely)/sum(n) pct from post group by band order by band;
-- Contribution per order | INR including all enabled nights since launch
select band,sum(cm)/sum(n) cm_per_order from post group by band order by band;
-- Lowest night margin | Post-launch INR per night delivery
select city,sum(cm)/sum(n) cm_per_order from post where band='Night' group by city order by 2 limit 1;
-- Night repeat | Percent of post-launch night buyers ordering twice or more
select 100.*avg((orders>=2)::int) pct from users where orders>0;
-- Refund rate | Refunded INR as percent of gross since launch
select band,100.*sum(refund)/sum(gmv) pct from post group by band order by band;
-- Duplicate rows | All statuses, exact plus remaining repeated event IDs
select count(*)-count(distinct order_id) removed from raw;
-- UTC rows | Explicit zero offset on raw timestamps
select count(*) utc_rows from raw where regexp_matches(created_at,'(Z|[+-]00:?00)$');
-- Experiment frequency | Night deliveries per assignee since launch and percent lift versus control
with t as (select avg(orders) filter(experiment_group='free_delivery') free_delivery,avg(orders) filter(experiment_group='control') control from users) select *,100*(free_delivery/control-1) lift_pct from t;
