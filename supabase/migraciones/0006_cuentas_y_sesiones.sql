-- Cuentas y sesiones para autenticar negocios (flujo de cuentas reales).
-- Idempotente para bases nuevas y para instalaciones anteriores al esquema de negocios.

create table if not exists negocios (
  id              uuid primary key default gen_random_uuid(),
  nombre          text not null check (length(trim(nombre)) between 1 and 80),
  correo          text not null check (correo ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  contrasena_hash text not null,
  plan            text not null default 'gratis' check (plan in ('gratis', 'premium')),
  creado_en       timestamptz not null default now()
);

create unique index if not exists negocios_correo_unico on negocios (lower(correo));

comment on column negocios.contrasena_hash is
  'Hash de contraseña scrypt generado por backend/app/autenticacion.py.';

alter table cobros add column if not exists negocio_id uuid;

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'public.cobros'::regclass and conname = 'cobros_negocio_id_fkey'
  ) then
    alter table public.cobros
      add constraint cobros_negocio_id_fkey
      foreign key (negocio_id) references public.negocios (id) on delete cascade;
  end if;
end
$$;

create index if not exists cobros_por_negocio_y_fecha
  on cobros (negocio_id, creado_en desc);

create table if not exists sesiones_autenticacion (
  token_hash char(64) primary key check (token_hash ~ '^[0-9a-f]{64}$'),
  negocio_id uuid not null references negocios (id) on delete cascade,
  creada_en  timestamptz not null,
  expira_en  timestamptz not null check (expira_en > creada_en)
);

create index if not exists sesiones_autenticacion_por_vencimiento
  on sesiones_autenticacion (expira_en);

alter table negocios enable row level security;
alter table sesiones_autenticacion enable row level security;
revoke all on negocios, sesiones_autenticacion from anon, authenticated;