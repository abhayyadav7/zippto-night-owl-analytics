-- Event IDs may have different clocks and aliases, but the business fields must agree.
create view conflicting_events as
select order_id from raw group by order_id
having count(distinct (status,gmv,customer_id,store_id,discount,delivery_fee,is_test,rider_id,promised_minutes,delivered_minutes,promo_code))>1;

-- Observed delivery fees validate exposure among purchasers only.
create view fee_check as
select experiment_group, count(*) orders,countif(fee=0) waived,
min(fee) minimum_fee,max(fee) maximum_fee,avg(fee) average_fee
from post where band='Night' and n=1 group by experiment_group order by 1;
