-- ===========================================================================
-- 039 — a missing value (-9900) is never a valid measurement
--
-- Import filled an empty value with -9900 but kept the validity the file or the
-- logger sent (the logger API sends 1 or 3), and Convert then multiplied the
-- marker by the series' factor because it skipped conversion only for rows that
-- were already invalid. So missing hours were stored as valid values such as
-- -9900 or -18909 (factor 1.91), and the validity-filtered pre-aggregates averaged
-- them in: on raven_dev4 Mobile Station NO2 2025 showed an annual mean of -1443.6.
--
-- The import and Convert code are fixed in the same commit. This repairs the rows
-- already stored: every row imported as -9900 gets value -9900 (and scaled_value
-- -9900 where it had one), and validity -1 unless it is already invalid.
--
-- Verified rows (observationverification_id = 1) are left alone: the
-- raven_observations_check_verification trigger forbids changing them, and that is
-- a reviewer's call. List them with
--   select sampling_point_id, from_time, value, observationvalidity_id
--     from observations
--    where import_value = -9900 and observationverification_id = 1
--      and (value <> -9900 or observationvalidity_id >= 1);
-- and un-verify, fix and re-verify them on Quality control -> Verify.
--
-- Pre-aggregates are not refreshed here (a full recompute would hold the API pod's
-- boot). Run Misc -> Pre-aggregation, or wait for the next cron run.
--
-- Idempotent: a second run matches no rows. No-op on a fresh install.
-- ===========================================================================

begin;

update observations
   set value = -9900,
       scaled_value = case when scaled_value is null then null else -9900 end,
       observationvalidity_id = case when observationvalidity_id >= 1 then -1
                                     else observationvalidity_id end
 where import_value = -9900
   and observationverification_id <> 1
   and (value <> -9900 or observationvalidity_id >= 1
        or (scaled_value is not null and scaled_value <> -9900));

insert into schema_version (version, description)
values ('4.502.39', 'a missing value (-9900) is never valid: imported -9900 rows get value '
                    '-9900 and validity -1, undoing conversion of the marker')
on conflict (version) do nothing;

commit;
