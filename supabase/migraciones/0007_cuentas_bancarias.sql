-- Cuentas de recepción de pey. No almacenar la CLABE completa (spec 010).

create table if not exists cuentas_bancarias (
  pey_id      text primary key check (length(pey_id) between 1 and 64),
  negocio_id  uuid not null references negocios (id) on delete cascade,
  alias       text not null check (length(trim(alias)) between 1 and 80),
  banco       text not null check (length(trim(banco)) between 1 and 80),
  ultimos4    char(4) not null check (ultimos4 ~ '^[0-9]{4}$'),
  estado      text not null check (estado in ('PENDING', 'PROCESSING', 'ACTIVE', 'ERROR')),
  creado_en   timestamptz not null default now()
);

create index if not exists cuentas_bancarias_por_negocio
  on cuentas_bancarias (negocio_id, alias, pey_id);

alter table cuentas_bancarias enable row level security;
revoke all on cuentas_bancarias from anon, authenticated;