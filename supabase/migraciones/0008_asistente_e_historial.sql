-- #169: tablas del asistente de WhatsApp y vista del historial de transacciones

alter table negocios add column if not exists giro text
  check (giro is null or length(trim(giro)) between 1 and 40);

alter table negocios add column if not exists usa_agenda boolean not null default false;

alter table negocios add column if not exists instrucciones_asistente text
  check (instrucciones_asistente is null or length(trim(instrucciones_asistente)) between 1 and 2000);

  create table if not exists catalogo (
  id           uuid primary key default gen_random_uuid(),
  negocio_id   uuid not null references negocios (id) on delete cascade,
  nombre       text not null check (length(trim(nombre)) between 1 and 80),
  descripcion  text check (descripcion is null or length(descripcion) <= 200),
  precio       numeric(12,2) not null check (precio >= 0),
  disponible   boolean not null default true,
  creado_en    timestamptz not null default now()
);

alter table catalogo enable row level security;
revoke all on catalogo from anon, authenticated;

create table if not exists horarios_disponibles (
  id          uuid primary key default gen_random_uuid(),
  negocio_id  uuid not null references negocios (id) on delete cascade,
  inicio      timestamptz not null,
  fin         timestamptz not null,
  check (fin > inicio),
  unique (negocio_id, inicio)
);

alter table horarios_disponibles enable row level security;
revoke all on horarios_disponibles from anon, authenticated;




