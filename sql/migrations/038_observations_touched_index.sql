-- ===========================================================================
-- 038 — index observations.touched for the up-to-date (UTD) export
--
-- GET /api/dataflow/utd selects observations with touched > last_request. EEA
-- polls it about hourly, and without an index every poll scans the whole table.
-- Plain CREATE INDEX (migrations run in a transaction): it blocks writes to
-- observations while it builds, once, during deploy.
-- ===========================================================================

begin;

create index if not exists idx_observations_touched on observations (touched);

insert into schema_version (version, description)
values ('4.502.38', 'observations.touched index for the UTD export')
on conflict (version) do nothing;

commit;
