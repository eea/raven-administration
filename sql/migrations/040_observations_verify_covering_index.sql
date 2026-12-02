-- ===========================================================================
-- 040 — covering (sampling_point_id, from_time) index for Quality control -> Verify
--
-- /api/qualitycontrol/verify/datasets counts a station's observations for one
-- year per sampling point, month and observationverification_id. With
-- observationverification_id in the index, that count can run as an index-only
-- scan, so Postgres does not have to read each row from the table.
--
-- idx_observations_spid_ft is rebuilt with INCLUDE (observationverification_id)
-- and keeps its name, since code comments refer to it. idx_observations_spid
-- (sampling_point_id) is dropped: idx_observations_spid_ft and the
-- un_obs_spoid_fromto unique index both start with sampling_point_id, so it adds
-- only write cost on every import.
--
-- Plain CREATE INDEX (migrations run in a transaction): it blocks writes to
-- observations while it builds, once, during deploy. On a large table, apply it
-- outside import peaks.
-- ===========================================================================

begin;

create index if not exists idx_observations_spid_ft_ver
    on observations (sampling_point_id, from_time) include (observationverification_id);

drop index if exists idx_observations_spid_ft;
drop index if exists idx_observations_spid;

alter index idx_observations_spid_ft_ver rename to idx_observations_spid_ft;

insert into schema_version (version, description)
values ('4.502.40', 'idx_observations_spid_ft covers observationverification_id; '
                    'redundant idx_observations_spid dropped')
on conflict (version) do nothing;

commit;
