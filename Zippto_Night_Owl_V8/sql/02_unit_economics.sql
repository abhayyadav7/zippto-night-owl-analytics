create table calendar as
select store_id, city, d::date dt, night_store_cost_per_store_per_night_inr fixed
from stores cross join costs cross join generate_series(date '2026-09-28',(select max(dt) from delivered),interval 1 day) t(d)
where night_enabled;
create table ledger as
with base as (
select d.order_id,d.customer_id,d.store_id,d.city,d.dt,d.hr,d.band,a.experiment_group,
1 n,d.gmv,d.refund,d.gmv-d.refund net_gmv,d.discount,d.delivery_fee fee,d.timely::int timely,
gross_margin_on_goods*(d.gmv-discount)+delivery_fee revenue,
rider_cost_per_order rider, packaging_cost_per_order packaging,
coalesce(c.fixed/count(*) over(partition by d.store_id,d.dt,d.band),0) fixed
from delivered d join assignment a using(customer_id) join hourly h on h.hour=d.hr
cross join costs left join calendar c on d.store_id=c.store_id and d.dt=c.dt and d.band='Night'
union all
select null,null,c.store_id,c.city,c.dt,null,'Night',null,0,0,0,0,0,0,0,0,0,0,c.fixed
from calendar c anti join delivered d on c.dt=d.dt and c.store_id=d.store_id and d.band='Night')
select *,revenue-rider-packaging-fixed cm,date_trunc('week',dt)::date wk from base;
create view post as select * from ledger where dt>=date '2026-09-28';
