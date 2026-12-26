create table users as
select a.customer_id,a.experiment_group,c.city,c.signup_date,
count(l.order_id) filter(dt<assigned_at and band='Day') pre,
count(l.order_id) filter(dt>=assigned_at and band='Day') daytime,
count(l.order_id) filter(dt>=assigned_at and band='Night') orders,
coalesce(sum(gmv) filter(dt>=assigned_at and band='Night'),0) sales,
coalesce(sum(cm) filter(dt>=assigned_at and band='Night'),0) margin,
coalesce(sum(cm+fixed) filter(dt>=assigned_at and band='Night'),0) variable_cm
from assignment a join customers c using(customer_id)
left join ledger l using(customer_id) group by all;
