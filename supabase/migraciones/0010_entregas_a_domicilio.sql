-- #130 (N-15, spec 009): tabla de pedidos a domicilio y estado de entrega independiente del pago

create table if not exists pedidos_entrega (
  id                 uuid primary key default gen_random_uuid(),
  negocio_id         uuid not null references negocios (id) on delete cascade,
  cobro_id           text not null references cobros (id),
  token_repartidor   text not null unique,
  concepto           text not null check (length(trim(concepto)) between 1 and 80),
  cliente_nombre     text not null check (length(trim(cliente_nombre)) between 1 and 80),
  direccion_entrega  text not null check (length(trim(direccion_entrega)) between 1 and 300),
  referencia         text check (referencia is null or length(trim(referencia)) between 1 and 200),
  cliente_telefono   char(10) check (cliente_telefono is null or cliente_telefono ~ '^[0-9]{10}$'),
  estado_entrega     text not null default 'pendiente_entrega'
                       check (estado_entrega in ('pendiente_entrega', 'entregado', 'cancelado')),
  solicitud_id       uuid references solicitudes (id),
  creado_en          timestamptz not null,
  entregado_en       timestamptz,
  cancelado_en       timestamptz,

  check ((estado_entrega = 'entregado') = (entregado_en is not null)),
  check ((estado_entrega = 'cancelado') = (cancelado_en is not null))
);

create index if not exists pedidos_entrega_negocio_creado_idx
  on pedidos_entrega (negocio_id, creado_en desc);

create index if not exists pedidos_entrega_cobro_idx
  on pedidos_entrega (cobro_id);

create unique index if not exists pedidos_entrega_una_solicitud_idx
  on pedidos_entrega (solicitud_id)
  where solicitud_id is not null;

alter table pedidos_entrega enable row level security;
revoke all on pedidos_entrega from anon, authenticated;
