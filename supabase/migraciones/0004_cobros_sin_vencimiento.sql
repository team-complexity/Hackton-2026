-- PAGO FÁCIL — cobros sin vencimiento (spec 004, RF-008, RF-009).
-- expira_en puede quedar vacío. La vista no marca vencido ese caso.
-- Idempotente: se puede correr más de una vez.

alter table cobros alter column expira_en drop not null;

-- 0001 dejó checks anónimos que mencionan expira_en. Se quitan solo esos.
-- Los tres con nombre fijo se conservan para poder repetir la migración.
do $$
declare
  restriccion record;
begin
  for restriccion in
    select conname
    from pg_constraint
    where conrelid = 'public.cobros'::regclass
      and contype = 'c'
      and conname not in (
        'cobros_expira_mayor_creado',
        'cobros_fin_ventana_mayor_creado',
        'cobros_fin_ventana_mayor_expira'
      )
      and pg_get_constraintdef(oid) like '%expira_en%'
  loop
    execute format(
      'alter table public.cobros drop constraint %I',
      restriccion.conname
    );
  end loop;
end
$$;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.cobros'::regclass
      and conname = 'cobros_expira_mayor_creado'
  ) then
    alter table public.cobros
      add constraint cobros_expira_mayor_creado
      check (expira_en is null or expira_en > creado_en);
  end if;

  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.cobros'::regclass
      and conname = 'cobros_fin_ventana_mayor_creado'
  ) then
    alter table public.cobros
      add constraint cobros_fin_ventana_mayor_creado
      check (fin_ventana > creado_en);
  end if;

  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.cobros'::regclass
      and conname = 'cobros_fin_ventana_mayor_expira'
  ) then
    alter table public.cobros
      add constraint cobros_fin_ventana_mayor_expira
      check (expira_en is null or fin_ventana >= expira_en);
  end if;
end
$$;

-- 0002 agregó qr_imagen después de crear la vista. create or replace no puede
-- meter esa columna en medio de c.*, así que la vista se vuelve a crear.
drop view if exists cobros_con_estado;

create or replace view cobros_con_estado
with (security_invoker = true) as
select
  c.*,
  (c.monto is null)                    as monto_libre,
  p.numero_de_pagos,
  coalesce(p.total_recibido, 0)        as total_recibido,
  p.ultimo_pago                        as pagado_en,
  case
    when p.numero_de_pagos > 0                                      then 'pagado'
    when c.cancelado_en is not null                                 then 'cancelado'
    when c.expira_en is not null and now() >= c.expira_en           then 'vencido'
    else                                                                 'pendiente'
  end                                                                  as estado
from cobros c
cross join lateral (
  select
    count(*)::int        as numero_de_pagos,
    sum(monto_recibido)  as total_recibido,
    max(pagado_en)       as ultimo_pago
  from pagos
  where pagos.cobro_id = c.id
) p;

revoke all on cobros_con_estado from anon, authenticated;
