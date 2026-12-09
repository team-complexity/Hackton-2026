-- #128 (N-13): promoción del negocio y emisión única de cupón por cobro QR pagado

create table if not exists promociones_cupon (
  negocio_id      uuid primary key references negocios (id) on delete cascade,
  activa          boolean not null default false,
  tipo            text not null check (tipo in ('porcentaje', 'monto')),
  valor           numeric(12, 2) not null check (valor > 0),
  vigencia_dias   int not null default 7 check (vigencia_dias between 1 and 365),
  monto_minimo    numeric(12, 2) not null default 0 check (monto_minimo >= 0),
  mensaje         text check (mensaje is null or length(trim(mensaje)) between 1 and 120),
  actualizada_en  timestamptz not null default now(),

  check (tipo <> 'porcentaje' or valor <= 100)
);

alter table promociones_cupon enable row level security;
revoke all on promociones_cupon from anon, authenticated;

alter table cupones
  add column if not exists cobro_origen_id text references cobros (id);

alter table cupones
  add column if not exists token_publico text;

-- Principio II: como máximo un cupón emitido por cobro pagado.
create unique index if not exists cupones_un_cupon_por_cobro
  on cupones (cobro_origen_id)
  where cobro_origen_id is not null;

create unique index if not exists cupones_token_publico_unico
  on cupones (token_publico)
  where token_publico is not null;
