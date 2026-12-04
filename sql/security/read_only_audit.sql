-- Run each SELECT in the Supabase SQL Editor and return its result grid.
-- Read-only catalog inspection: this file performs no permission or data changes.
-- The public schema is the research API schema. Check dashboard API settings for
-- any additional exposed schemas, then include them in the schema filters below.

-- 1. Effective table privileges for both PostgREST API roles, including grants
-- inherited through PUBLIC and role memberships. Expected: SELECT may be true;
-- all write privileges must be false.
SELECT r.role_name, c.relname AS relation, c.relkind,
       c.relrowsecurity AS rls_enabled, c.relforcerowsecurity AS rls_forced,
       has_table_privilege(r.role_name, c.oid, 'SELECT') AS role_select,
       has_table_privilege(r.role_name, c.oid, 'INSERT') AS role_insert,
       has_table_privilege(r.role_name, c.oid, 'UPDATE') AS role_update,
       has_table_privilege(r.role_name, c.oid, 'DELETE') AS role_delete,
       has_table_privilege(r.role_name, c.oid, 'TRUNCATE') AS role_truncate,
       has_table_privilege(r.role_name, c.oid, 'REFERENCES') AS role_references,
       has_table_privilege(r.role_name, c.oid, 'TRIGGER') AS role_trigger,
       c.reloptions
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN (VALUES ('anon'), ('authenticated')) AS r(role_name)
WHERE n.nspname = 'public' AND c.relkind IN ('r','p','v','m','f')
ORDER BY r.role_name, c.relname;

-- 2. Column grants can independently allow INSERT/UPDATE despite table revokes.
SELECT r.role_name, c.relname AS table_name, a.attname AS column_name,
       has_column_privilege(r.role_name, c.oid, a.attnum, 'INSERT') AS role_insert,
       has_column_privilege(r.role_name, c.oid, a.attnum, 'UPDATE') AS role_update,
       has_column_privilege(r.role_name, c.oid, a.attnum, 'REFERENCES') AS role_references
FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN (VALUES ('anon'), ('authenticated')) AS r(role_name)
WHERE n.nspname = 'public' AND c.relkind IN ('r','p','v','f')
  AND a.attnum > 0 AND NOT a.attisdropped
  AND (has_column_privilege(r.role_name, c.oid, a.attnum, 'INSERT')
    OR has_column_privilege(r.role_name, c.oid, a.attnum, 'UPDATE')
    OR has_column_privilege(r.role_name, c.oid, a.attnum, 'REFERENCES'))
ORDER BY r.role_name, c.relname, a.attnum;

-- 3. Existing RLS policies. SELECT policies should cover anon or PUBLIC.
-- Any ALL/INSERT/UPDATE/DELETE policy needs review alongside effective grants.
SELECT schemaname, tablename, policyname, permissive, roles, cmd, qual, with_check
FROM pg_policies WHERE schemaname = 'public'
ORDER BY tablename, policyname;

-- 4. API-role properties and inherited role memberships.
SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin, rolbypassrls
FROM pg_roles WHERE rolname IN ('anon','authenticated','authenticator')
ORDER BY rolname;
SELECT member_role.rolname AS member_role, granted_role.rolname AS granted_role,
       memberships.admin_option
FROM pg_auth_members memberships
JOIN pg_roles member_role ON member_role.oid = memberships.member
JOIN pg_roles granted_role ON granted_role.oid = memberships.roleid
WHERE member_role.rolname IN ('anon','authenticated','authenticator')
   OR pg_has_role('anon', member_role.oid, 'MEMBER')
   OR pg_has_role('authenticated', member_role.oid, 'MEMBER')
ORDER BY member_role.rolname, granted_role.rolname;

-- 5. Schema and sequence privileges; API roles should not create or write objects.
SELECT r.role_name, nspname AS schema_name,
       has_schema_privilege(r.role_name, oid, 'USAGE') AS role_usage,
       has_schema_privilege(r.role_name, oid, 'CREATE') AS role_create
FROM pg_namespace
CROSS JOIN (VALUES ('anon'), ('authenticated')) AS r(role_name)
WHERE nspname IN ('public')
ORDER BY r.role_name, nspname;
SELECT r.role_name, c.relname AS sequence_name,
       has_sequence_privilege(r.role_name, c.oid, 'USAGE') AS role_usage,
       has_sequence_privilege(r.role_name, c.oid, 'SELECT') AS role_select,
       has_sequence_privilege(r.role_name, c.oid, 'UPDATE') AS role_update
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 CROSS JOIN (VALUES ('anon'), ('authenticated')) AS r(role_name)
WHERE n.nspname = 'public' AND c.relkind = 'S'
ORDER BY r.role_name, c.relname;

-- 6. Function metadata only: this does NOT execute any function.
-- EXECUTE may be inherited through PUBLIC. Review every anon-callable function,
-- especially SECURITY DEFINER functions. Volatility alone does not prove safety.
SELECT n.nspname AS schema_name, p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS arguments,
       pg_get_function_result(p.oid) AS result_type,
       owner_role.rolname AS owner, p.prokind, p.prosecdef AS security_definer,
       p.provolatile AS volatility, language.lanname AS language,
       p.proconfig AS function_settings,
       has_function_privilege('anon', p.oid, 'EXECUTE') AS anon_execute,
       has_function_privilege('authenticated', p.oid, 'EXECUTE') AS authenticated_execute,
       p.proacl AS explicit_acl
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
JOIN pg_roles owner_role ON owner_role.oid = p.proowner
JOIN pg_language language ON language.oid = p.prolang
WHERE n.nspname = 'public' AND p.prokind IN ('f','p')
ORDER BY p.proname, arguments;

-- 7. Default grants affect future objects; they do not describe current access.
SELECT pg_get_userbyid(d.defaclrole) AS owner,
       COALESCE(n.nspname, '(all schemas)') AS schema_name,
       d.defaclobjtype AS object_type, d.defaclacl AS default_acl
FROM pg_default_acl d LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace
WHERE n.nspname = 'public' OR d.defaclnamespace = 0
ORDER BY owner, schema_name, object_type;

-- 8. PostgREST configuration overrides, if present. Dashboard defaults may be
-- configured outside these settings and must also be checked in API settings.
SELECT COALESCE(r.rolname, '(all roles)') AS role_name,
       COALESCE(db.datname, '(all databases)') AS database_name, setting
FROM pg_db_role_setting s
LEFT JOIN pg_roles r ON r.oid = s.setrole
LEFT JOIN pg_database db ON db.oid = s.setdatabase
CROSS JOIN LATERAL unnest(s.setconfig) setting
WHERE setting LIKE 'pgrst.db_schemas=%' OR setting LIKE 'pgrst.db_extra_search_path=%'
ORDER BY role_name, database_name, setting;

-- Function bodies may contain private constants. Do not export all bodies.
-- After reviewing query 6, inspect specific callable function definitions in the
-- editor and redact any secrets before sharing. This audit also needs owner
-- review of views and callable functions before public deployment.
