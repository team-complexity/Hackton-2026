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

create table if not exists solicitudes (
  id                 uuid primary key default gen_random_uuid(),
  negocio_id         uuid not null references negocios (id),
  tipo               text not null check (tipo in ('cita', 'pedido', 'apartado')),
  cliente_nombre     text not null check (length(trim(cliente_nombre)) between 1 and 80),
  cliente_telefono   char(10) not null check (cliente_telefono ~ '^[0-9]{10}$'),
  detalle            jsonb not null default '[]',
  fecha_hora         timestamptz,
  direccion_entrega  text check (direccion_entrega is null or length(trim(direccion_entrega)) between 1 and 300),
  total              numeric(12,2) not null check (total >= 0),
  estado             text not null default 'pendiente_de_pago'
                       check (estado in ('pendiente_de_pago', 'confirmada', 'cancelada')),
  cobro_id           text references cobros (id),
  creada_en          timestamptz not null default now(),
  check ((tipo = 'cita') = (fecha_hora is not null)),
  check (direccion_entrega is null or tipo = 'pedido')
);

alter table solicitudes enable row level security;
revoke all on solicitudes from anon, authenticated;

create unique index if not exists solicitudes_una_cita_por_horario
  on solicitudes (negocio_id, fecha_hora)
  where tipo = 'cita' and estado <> 'cancelada';

create unique index if not exists solicitudes_un_cobro_por_solicitud
  on solicitudes (cobro_id);

-- Historial de transacciones para la web: un renglón por cobro.
-- Lee el estado de cobros_con_estado (la 0007), así que si algún día esa vista se
-- vuelve a crear con drop, primero hay que borrar esta y luego crearla otra vez.
create or replace view historial_transacciones
with (security_invoker = true) as
select
  c.negocio_id,
  c.id as cobro_id,
  c.creado_en as fecha,
  coalesce(c.monto, c.total_recibido) as monto,
  c.estado,
  c.concepto,
  (c.cupon_id is not null) as uso_cupon,
  case
    when s.id is not null then 'whatsapp'
    when c.canal = 'celular' then 'celular'
    else 'qr'
  end as canal,
  s.id as solicitud_id
from cobros_con_estado c
left join solicitudes s on s.cobro_id = c.id;

revoke all on historial_transacciones from anon, authenticated;
