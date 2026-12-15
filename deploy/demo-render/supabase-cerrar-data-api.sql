-- Demostración temporal en Supabase: el sistema solo se usa a través de Django.
--
-- Supabase publica el esquema public por su Data API (PostgREST) y, por defecto, concede
-- privilegios sobre las tablas nuevas a sus roles anon y authenticated. Sin este paso, quien
-- conozca la URL y la clave pública del proyecto podría leer tablas del sistema (por ejemplo,
-- usuarios y hashes de claves). Además de ejecutar este script, desactive la Data API en
-- Project Settings → Data API (o al crear el proyecto).
--
-- Se ejecuta en el SQL Editor de Supabase DESPUÉS de las migraciones (guía, paso 5) y de nuevo
-- después de cada migración posterior. No toca los privilegios del rol de la aplicación.

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM anon, authenticated;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON SEQUENCES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON FUNCTIONS FROM anon, authenticated;

-- Comprobación: debe devolver 0 filas.
SELECT grantee, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public' AND grantee IN ('anon', 'authenticated');
