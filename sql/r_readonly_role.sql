-- ===========================================================================
-- Read-only database role for the R Notebook
--
-- The R service (Dockerfile.rnotebook, r/app.R) connects with its own credentials
-- from its own environment, never with the API's DB_URI:
--
--   PGHOST, PGPORT, PGDATABASE, PGUSER=raven_r_reader, PGPASSWORD
--
-- This role can SELECT the measurement, metadata and reporting tables. It cannot
-- write, and it cannot read user accounts, groups, notification e-mail lists,
-- plugin configuration or upload tokens. The API checks both before it hands
-- `ravendb_conn` to notebook code, and refuses a connection that can read `users`.
--
-- It sees every network: the R session is shared by all notebook users, so it
-- cannot be scoped to one user's networks. That is why R Notebook requires the
-- allnetworks permission.
--
-- Run as a role with CREATEROLE (or a superuser), once per database, and again
-- after migrations add tables (new tables are not readable until then):
--
--   psql -d <database> -v r_password='<secret>' -f sql/r_readonly_role.sql
--
-- Idempotent. A second run resets the password and the grants. Roles are
-- cluster-wide, so databases on one server share the role and its password.
-- ===========================================================================

\set ON_ERROR_STOP on

\if :{?r_password}
\else
  \echo 'Pass the password: psql -v r_password=... -f sql/r_readonly_role.sql'
  \quit
\endif

begin;

select format('create role raven_r_reader login password %L', :'r_password')
 where not exists (select 1 from pg_roles where rolname = 'raven_r_reader')
\gexec

select format('alter role raven_r_reader login password %L', :'r_password')
\gexec

alter role raven_r_reader nosuperuser nocreatedb nocreaterole noinherit noreplication
                          nobypassrls connection limit 5;
-- Belt and braces: the grants below are SELECT only, and every session also starts
-- read-only. A runaway query is stopped after 10 minutes.
alter role raven_r_reader set default_transaction_read_only = on;
alter role raven_r_reader set statement_timeout = '10min';

select format('grant connect on database %I to raven_r_reader', current_database())
\gexec

grant usage on schema public to raven_r_reader;
revoke create on schema public from raven_r_reader;

-- Everything readable (tables, views, materialized views) ...
grant select on all tables in schema public to raven_r_reader;

-- ... except accounts, access control, contact lists, plugin config and tokens.
select format('revoke all on table %I from raven_r_reader', t)
  from unnest(array[
         'users', 'usergroup', 'group', 'groupnetwork',
         'user_favorites', 'user_log_preferences',
         'notifications', 'notifications_runs', 'notifications_samplingpoints',
         'plugin_registry',
         'document_files', 'srs_uploads'
       ]) as t
 where to_regclass(format('public.%I', t)) is not null
\gexec

commit;
