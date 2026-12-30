-- Se corre una vez en Supabase, en el editor de SQL. Crea el usuario y el espacio de este proyecto, con una clave al azar,
-- y entrega la dirección que se pega en Railway como DATABASE_URL. Así ningún servidor lleva la contraseña maestra.
-- Antes se cambian dos valores: el código del proyecto de Supabase y el servidor de «Session pooler», que están en «Connect».
create temp table direccion (para_railway text);
do $$
declare
  proyecto text := 'CODIGO_DEL_PROYECTO';
  servidor text := 'aws-0-REGION.pooler.supabase.com';
  clave text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
begin
  execute format('create role monitor login password %L', clave);
  grant monitor to postgres;
  create schema monitor authorization monitor;
  alter role monitor set search_path = monitor, extensions;
  insert into direccion values (format('postgresql://monitor.%s:%s@%s:5432/postgres', proyecto, clave, servidor));
end $$;
select para_railway from direccion;
