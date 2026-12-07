-- #169: tablas del asistente de WhatsApp y vista del historial de transacciones

alter table negocios add column if not exists giro text
  check (giro is null or length(trim(giro)) between 1 and 40);

alter table negocios add column if not exists usa_agenda boolean not null default false;

alter table negocios add column if not exists instrucciones_asistente text
  check (instrucciones_asistente is null or length(trim(instrucciones_asistente)) between 1 and 2000);



