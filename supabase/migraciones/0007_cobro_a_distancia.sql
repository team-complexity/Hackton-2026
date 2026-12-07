-- Cobro a distancia por push CoDi y enlace de respaldo (spec 007, RF-005, RF-060, RF-061).

-- El canal por defecto conserva los QR existentes. Un push de respuesta dudosa se
-- guarda cancelado y sin id de pey para poder reconocer un pago posterior (DP-2).
alter table cobros
  add column canal text not null default 'qr',
  add column celular char(10),
  add column pn_transaccion_id text,
  add column enlace_id text,
  add column enlace_url text,
  add column avisar_whatsapp boolean not null default false,
  add column whatsapp_aviso text,
  add column whatsapp_confirmacion text,
  add column whatsapp_aviso_id text,
  add column whatsapp_confirmacion_id text,
  add constraint cobros_canal_valido check (canal in ('qr', 'celular')),
  add constraint cobros_celular_valido check (celular is null or celular ~ '^[0-9]{10}$'),
  add constraint cobros_celular_con_monto_y_vencimiento
    check (canal = 'qr' or (celular is not null and monto is not null and expira_en is not null)),
  add constraint cobros_qr_sin_datos_de_push_o_enlace
    check (canal = 'celular' or (celular is null and pn_transaccion_id is null and enlace_id is null)),
  add constraint cobros_whatsapp_aviso_valido
    check (whatsapp_aviso is null or whatsapp_aviso in ('pendiente', 'enviado', 'no_llego')),
  add constraint cobros_whatsapp_confirmacion_valida
    check (whatsapp_confirmacion is null or whatsapp_confirmacion in ('enviado', 'no_llego')),
  add constraint cobros_pn_transaccion_unica unique (pn_transaccion_id),
  add constraint cobros_enlace_unico unique (enlace_id);

create index cobros_celular_por_fecha on cobros (celular, creado_en desc)
  where canal = 'celular';
create unique index cobros_por_whatsapp_aviso on cobros (whatsapp_aviso_id)
  where whatsapp_aviso_id is not null;
create unique index cobros_por_whatsapp_confirmacion on cobros (whatsapp_confirmacion_id)
  where whatsapp_confirmacion_id is not null;

-- Los pagos anteriores se leen como CoDi sin reescribirlos (spec 007, RF-060).
alter table pagos add column metodo text
  constraint pagos_metodo_valido check (metodo is null or metodo in ('CODI', 'CARD'));

-- Solo se guarda la hora de contacto que decide si sigue abierta la ventana de 24 horas.
create table contactos_whatsapp (
  celular char(10) primary key check (celular ~ '^[0-9]{10}$'),
  ultimo_mensaje_en timestamptz not null
);

-- Se recrea para que c.* incluya las columnas nuevas (H-5).
drop view cobros_con_estado;

create view cobros_con_estado
with (security_invoker = true) as
select
  c.*,
  (c.monto is null) as monto_libre,
  p.numero_de_pagos,
  coalesce(p.total_recibido, 0) as total_recibido,
  p.ultimo_pago as pagado_en,
  case
    when p.numero_de_pagos > 0 then 'pagado'
    when c.cancelado_en is not null then 'cancelado'
    when c.expira_en is not null and now() >= c.expira_en then 'vencido'
    else 'pendiente'
  end as estado,
  (c.canal = 'celular' and p.numero_de_pagos >= 2) as pagado_dos_veces
from cobros c
cross join lateral (
  select
    count(*)::int as numero_de_pagos,
    sum(monto_recibido) as total_recibido,
    max(pagado_en) as ultimo_pago
  from pagos
  where pagos.cobro_id = c.id
) p;

-- El celular completo se queda en la base y solo lo usa el backend (DP-11, QA-6, RF-082).
alter table contactos_whatsapp enable row level security;
revoke all on contactos_whatsapp, cobros_con_estado from anon, authenticated;
