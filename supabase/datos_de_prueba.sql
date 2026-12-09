-- PAGO FÁCIL — Datos de prueba ficticios.
-- Solo se cargan con --datos-de-prueba en una base marcada local.

-- ---------------------------------------------------------------------
-- A. Un negocio, un cupón y cuatro cobros (uno por estado)
-- ---------------------------------------------------------------------
insert into negocios (id, nombre, correo, contrasena_hash)
values ('00000000-0000-0000-0000-000000000001', 'Tacos Demo', 'demo@pagofacil.test',
        'hash-de-ejemplo-no-es-real')
on conflict do nothing;

insert into cupones (negocio_id, codigo, tipo, valor, usos_maximos)
values ('00000000-0000-0000-0000-000000000001', 'BIENVENIDA10', 'porcentaje', 10, 50)
on conflict do nothing;

insert into cobros (id, negocio_id, monto, concepto, num_ref, codi_qr_id, creado_en, expira_en, fin_ventana, cancelado_en)
values
  -- pendiente: vence en 10 minutos
  ('prueba-pendiente', '00000000-0000-0000-0000-000000000001', 150.00, 'Tacos',  '1234567', 'qr-prueba-1',
   now(), now() + interval '10 min', now() + interval '20 min', null),
  -- pagado: tendrá un pago
  ('prueba-pagado',    '00000000-0000-0000-0000-000000000001',  80.00, 'Refresco', '2345678', 'qr-prueba-2',
   now() - interval '1 hour', now() - interval '50 min', now() - interval '40 min', null),
  -- vencido: ya pasó su hora y nadie pagó
  ('prueba-vencido',   '00000000-0000-0000-0000-000000000001', 200.00, 'Gringas', '3456789', 'qr-prueba-3',
   now() - interval '2 hour', now() - interval '110 min', now() - interval '100 min', null),
  -- cancelado
  ('prueba-cancelado', '00000000-0000-0000-0000-000000000001',  50.00, 'Agua', '4567890', 'qr-prueba-4',
   now() - interval '5 min', now() + interval '5 min', now() + interval '15 min', now() - interval '1 min')
on conflict do nothing;

-- ---------------------------------------------------------------------
-- B. Registrar un pago (así lo debe hacer el backend con el webhook)
-- ---------------------------------------------------------------------
insert into pagos (cobro_id, transaccion_id, numero, monto_recibido, pagado_en, fuente)
values ('prueba-pagado', '01PRUEBATRANSACCION0000001', 1, 80.00, now() - interval '55 min', 'aviso')
on conflict do nothing;


-- ---------------------------------------------------------------------
-- C. Asistente de WhatsApp (#169): un consultorio y una pizzería
-- ---------------------------------------------------------------------
insert into negocios (id, nombre, correo, contrasena_hash, giro, usa_agenda, instrucciones_asistente)
values
  ('00000000-0000-0000-0000-000000000002', 'Consultorio Demo', 'consultorio@pagofacil.test',
   'hash-de-ejemplo-no-es-real', 'consultorio', true,
   'Atiende con amabilidad. Horario: lunes a viernes de 9 a 18 h. Solo agenda citas; no da consejos médicos.'),
  ('00000000-0000-0000-0000-000000000003', 'Pizzería Demo', 'pizzeria@pagofacil.test',
   'hash-de-ejemplo-no-es-real', 'pizzeria', false,
   'Tono alegre. Abrimos de 13 a 23 h. Entregamos a domicilio en la colonia Centro.')
on conflict do nothing;

insert into catalogo (id, negocio_id, nombre, descripcion, precio)
values
  ('00000000-0000-0000-0002-000000000001', '00000000-0000-0000-0000-000000000002', 'Consulta general',        '30 minutos',          500.00),
  ('00000000-0000-0000-0002-000000000002', '00000000-0000-0000-0000-000000000002', 'Consulta de seguimiento', '20 minutos',          350.00),
  ('00000000-0000-0000-0002-000000000003', '00000000-0000-0000-0000-000000000003', 'Pizza hawaiana',          'Grande, 8 rebanadas', 189.00),
  ('00000000-0000-0000-0002-000000000004', '00000000-0000-0000-0000-000000000003', 'Pizza pepperoni',         'Grande, 8 rebanadas', 179.00),
  ('00000000-0000-0000-0002-000000000005', '00000000-0000-0000-0000-000000000003', 'Refresco 600 ml',         null,                   25.00)
on conflict do nothing;

insert into horarios_disponibles (id, negocio_id, inicio, fin)
values
  ('00000000-0000-0000-0003-000000000001', '00000000-0000-0000-0000-000000000002',
   (current_date + 1 + time '10:00') at time zone 'America/Mexico_City',
   (current_date + 1 + time '10:30') at time zone 'America/Mexico_City'),
  ('00000000-0000-0000-0003-000000000002', '00000000-0000-0000-0000-000000000002',
   (current_date + 1 + time '10:30') at time zone 'America/Mexico_City',
   (current_date + 1 + time '11:00') at time zone 'America/Mexico_City'),
  ('00000000-0000-0000-0003-000000000003', '00000000-0000-0000-0000-000000000002',
   (current_date + 1 + time '11:00') at time zone 'America/Mexico_City',
   (current_date + 1 + time '11:30') at time zone 'America/Mexico_City')
on conflict do nothing;
