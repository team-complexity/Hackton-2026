-- PAGO FÁCIL — Consultas de verificación.
-- Para correrlas a mano. El comando de migraciones no las aplica.

-- ---------------------------------------------------------------------
-- C. PRUEBA DEL CRITERIO DE #23: el MISMO webhook llega otra vez.
--    Debe decir "INSERT 0 0" (no inserta nada) y el pago no se duplica.
-- ---------------------------------------------------------------------
insert into pagos (cobro_id, transaccion_id, numero, monto_recibido, pagado_en, fuente)
values ('prueba-pagado', '01PRUEBATRANSACCION0000001', 2, 80.00, now(), 'consulta')
on conflict (transaccion_id) do nothing;

select count(*) as pagos_del_cobro   -- debe dar 1
from pagos where cobro_id = 'prueba-pagado';

-- ---------------------------------------------------------------------
-- D. Historial del negocio con su estado (lo que usará #38)
--    Debe mostrar: pendiente, pagado, vencido y cancelado.
-- ---------------------------------------------------------------------
select id, concepto, monto, estado, numero_de_pagos, total_recibido, creado_en
from cobros_con_estado
where negocio_id = '00000000-0000-0000-0000-000000000001'
order by creado_en desc;

-- ---------------------------------------------------------------------
-- E. Corte del día (hora de la Ciudad de México)
-- ---------------------------------------------------------------------
select
  count(p.id)                     as pagos_de_hoy,
  coalesce(sum(p.monto_recibido), 0) as total_cobrado_hoy
from pagos p
join cobros c on c.id = p.cobro_id
where c.negocio_id = '00000000-0000-0000-0000-000000000001'
  and (p.pagado_en at time zone 'America/Mexico_City')::date
      = (now() at time zone 'America/Mexico_City')::date;

-- ---------------------------------------------------------------------
-- F. Asistente de WhatsApp (#169)
-- ---------------------------------------------------------------------

-- F1. Catálogo de la pizzería. Debe mostrar 3 productos, del más barato al más caro.
select nombre, descripcion, precio, disponible
from catalogo
where negocio_id = '00000000-0000-0000-0000-000000000003'
order by precio;

-- F2. Horarios libres del consultorio, en hora de México.
--     Debe mostrar 3 horarios de mañana: 10:00, 10:30 y 11:00.
select
  h.inicio at time zone 'America/Mexico_City' as inicio_cdmx,
  h.fin    at time zone 'America/Mexico_City' as fin_cdmx
from horarios_disponibles h
where h.negocio_id = '00000000-0000-0000-0000-000000000002'
  and h.inicio > now()
  and not exists (
    select 1
    from solicitudes s
    where s.negocio_id = h.negocio_id
      and s.fecha_hora = h.inicio
      and s.tipo = 'cita'
      and s.estado <> 'cancelada'
  )
order by h.inicio;

-- F3. PRUEBA DEL CRITERIO DE #169: no se puede agendar dos veces el mismo horario.
-- F3a. Laura agenda mañana a las 10:00. Debe decir "INSERT 0 1" (la primera vez).
insert into solicitudes (id, negocio_id, tipo, cliente_nombre, cliente_telefono, detalle, fecha_hora, total)
values ('00000000-0000-0000-0004-000000000001', '00000000-0000-0000-0000-000000000002',
        'cita', 'Laura (prueba)', '0000000001', '[{"servicio": "Consulta general"}]',
        (current_date + 1 + time '10:00') at time zone 'America/Mexico_City', 500.00)
on conflict (id) do nothing;

-- F3b. Pedro intenta la MISMA hora. Debe FALLAR con:
--      duplicate key value violates unique constraint "solicitudes_una_cita_por_horario"
insert into solicitudes (id, negocio_id, tipo, cliente_nombre, cliente_telefono, detalle, fecha_hora, total)
values ('00000000-0000-0000-0004-000000000002', '00000000-0000-0000-0000-000000000002',
        'cita', 'Pedro (prueba)', '0000000002', '[{"servicio": "Consulta general"}]',
        (current_date + 1 + time '10:00') at time zone 'America/Mexico_City', 500.00);

-- Después de F3a, vuelve a correr F2: ahora debe mostrar solo 10:30 y 11:00.

-- F4. Historial de transacciones (vista historial_transacciones).
--     Debe mostrar los 4 cobros de prueba del negocio …0001, del más nuevo al más viejo,
--     con su estado (pendiente, pagado, vencido, cancelado), canal 'qr' y solicitud_id vacío.
select fecha, concepto, monto, estado, canal, uso_cupon, solicitud_id
from historial_transacciones
where negocio_id = '00000000-0000-0000-0000-000000000001'
order by fecha desc;

-- ---------------------------------------------------------------------
-- G. Limpiar los datos de prueba
-- ---------------------------------------------------------------------
-- Primero las solicitudes del asistente (#169): no se borran solas con el negocio.
-- delete from solicitudes where negocio_id in ('00000000-0000-0000-0000-000000000002', '00000000-0000-0000-0000-000000000003');
-- Catálogo y horarios se borran solos con su negocio (on delete cascade).
-- delete from negocios    where id in ('00000000-0000-0000-0000-000000000002', '00000000-0000-0000-0000-000000000003');
-- delete from pagos    where cobro_id like 'prueba-%';
-- delete from cobros   where id like 'prueba-%';
-- delete from cupones  where negocio_id = '00000000-0000-0000-0000-000000000001';
-- delete from negocios where id = '00000000-0000-0000-0000-000000000001';
