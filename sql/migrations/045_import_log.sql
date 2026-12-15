-- ===========================================================================
-- 045 — import_log: one row per import, manual or API
--
-- Until now an import left no trace except the observations themselves: a user
-- who uploaded a large E1a CSV and went on with something else had no way to
-- tell whether it finished, failed, or how much it wrote.
--
-- Every import writes a row here when it is accepted, keeps it up to date while
-- it runs (stage, heartbeat_at), and closes it with the outcome. The row is
-- written on its own connection, so a failed import, whose own transaction is
-- rolled back, still leaves its error behind.
--
--   kind        manual  uploaded from the RAVEN web client
--               api     anything else (scripts, ADACS and other logger pushes)
--   endpoint    observations | logger | pnsd | metadata:<table>
--   status      queued | running | success | failed | interrupted
--               interrupted = the API process stopped while the import ran;
--               detected by a heartbeat_at older than five minutes.
--
-- Rows older than 90 days are pruned by the API.
-- ===========================================================================

begin;

create table if not exists import_log
(
    id              bigserial primary key,
    kind            varchar(10)  not null,
    endpoint        varchar(100) not null,
    username        varchar(255),
    file_name       varchar(500),
    file_size       bigint,
    status          varchar(20)  not null default 'queued',
    stage           varchar(100),
    queued_at       timestamptz  not null default now(),
    started_at      timestamptz,
    finished_at     timestamptz,
    heartbeat_at    timestamptz  not null default now(),
    rows_in_file    integer,
    rows_written    integer,
    inserted        integer,
    updated         integer,
    sampling_points text[],
    data_from       timestamp,
    data_to         timestamp,
    error           text
);

create index if not exists idx_import_log_queued_at on import_log (queued_at desc);
create index if not exists idx_import_log_open on import_log (status)
    where status in ('queued', 'running');

insert into schema_version (version, description)
values ('4.502.45', 'import_log: one row per import (manual/API) with status, counts and error')
on conflict (version) do nothing;

commit;
