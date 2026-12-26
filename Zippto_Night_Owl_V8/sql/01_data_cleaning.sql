create table exact_rows as select distinct * from raw;
create table events as
select * exclude(city,created_at,source_system),
 case lower(trim(city)) when 'bangalore' then 'Bengaluru' when 'blr' then 'Bengaluru'
 when 'bombay' then 'Mumbai' when 'gurgaon' then 'Gurugram' when 'hyd' then 'Hyderabad'
 else upper(left(trim(city),1))||lower(substr(trim(city),2)) end city,
 case when regexp_matches(created_at,'(Z|[+-][0-9]{2}:?[0-9]{2})$')
 then created_at::timestamptz at time zone 'Asia/Kolkata'
 when source_system='legacy_pos' then created_at::timestamp + interval '330 minutes'
 when source_system='app' then created_at::timestamp else error('Unknown clock') end ist
from exact_rows
qualify row_number() over(partition by order_id order by source_system,created_at)=1;
create table refunds as select regexp_replace(order_id,'-R$','') original_id, order_id refund_id, -gmv refund
 from events where status='REFUNDED' and not is_test;
create table delivered as
select e.*,coalesce(r.refund,0) refund, ist::date dt,hour(ist) hr,
 case when hour(ist)<4 then 'Night' else 'Day' end band,
 delivered_minutes<=promised_minutes timely
from events e left join refunds r on e.order_id=r.original_id
where status='DELIVERED' and not is_test;
