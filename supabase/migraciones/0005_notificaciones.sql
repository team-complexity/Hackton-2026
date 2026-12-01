-- PAGO FÁCIL — dispositivo del cobro, suscripciones y notificaciones
-- (spec 005, RF-012, RF-018, RF-020, RF-024; spec 003, RF-018, RF-022, RF-062).
-- Idempotente: se puede correr más de una vez.
-- El hash solo se escribe al crear el cobro: esta migración no agrega un update.

do $$
begin
  if not exists (
    select 1
    from information_schema.columns
    where table_schema = 'public'
      and table_name = 'cobros'
      and column_name = 'dispositivo_hash'
  ) then
    alter table public.cobros add column dispositivo_hash char(64);
  end if;

  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.cobros'::regclass
      and conname = 'cobros_dispositivo_hash_hex'
  ) then
    alter table public.cobros
      add constraint cobros_dispositivo_hash_hex
      check (dispositivo_hash is null or dispositivo_hash ~ '^[0-9a-f]{64}$');
  end if;
end
$$;

comment on column cobros.dispositivo_hash is
  'SHA-256 en hex minúsculas del identificador del dispositivo. Vacío si el cobro no lo trajo.';

create table if not exists dispositivos (
  dispositivo_hash char(64) primary key,
  endpoint         text not null,
  p256dh           text not null,
  auth             text not null,
  creado_en        timestamptz not null,
  confirmado_en    timestamptz not null,
  retirado_en      timestamptz
);

create table if not exists notificaciones (
  transaccion_id   text primary key references pagos (transaccion_id),
  cobro_id         text not null references cobros (id),
  dispositivo_hash char(64) not null references dispositivos (dispositivo_hash),
  estado           text not null,
  intentos         integer not null,
  creada_en        timestamptz not null,
  actualizada_en   timestamptz not null,
  clase_error      text,
  constraint notificaciones_estado
    check (estado in ('pendiente', 'mandada', 'fallida', 'vencida')),
  constraint notificaciones_intentos
    check (intentos >= 0),
  constraint notificaciones_clase_error
    check (clase_error is null or clase_error in ('temporal', 'rechazada', 'vencida'))
);

alter table dispositivos enable row level security;
alter table notificaciones enable row level security;

revoke all on dispositivos, notificaciones from anon, authenticated;

-- 0004 dejó la vista con c.*. Una columna nueva de cobros cae en medio de ese
-- c.*, y create or replace no puede insertarla ahí (plan H-8). Se vuelve a crear.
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
