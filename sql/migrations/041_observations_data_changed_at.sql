-- ===========================================================================
-- 041 — observations.data_changed_at: when the reported data last changed
--
-- touched keeps its meaning: the row was last written, by anything. That
-- includes Verify, the accreditation plugin's is_audit flag, backfills and
-- updates that change nothing, none of which change what is reported to EEA.
-- data_changed_at moves only when value, scaled_value or observationvalidity_id
-- actually change (or the row is inserted). It drives the UTD export
-- (GET /api/dataflow/utd) and the AQR3 ResultTime.
--
-- The trigger owns both columns, so no code sets either. On INSERT a supplied
-- data_changed_at is kept: the v3 -> v4 migrator passes the v3 touched, the
-- last time that data changed there.
--
-- Existing rows: a full backfill would rewrite every observation (113M rows,
-- 44 GB on the largest instance), so only the last 7 days are filled -- enough
-- for UTD polling to carry on across the deploy. Older rows stay NULL, and
-- ResultTime falls back to touched for them (core/reporting/aqr3/spec.py).
--
-- Replaces idx_observations_touched (038): nothing filters on touched now.
-- ===========================================================================

begin;

alter table observations add column if not exists data_changed_at timestamp(6);

comment on column observations.touched is
    'When the row was last written, by anything (trigger raven_observations_set_timestamp)';
comment on column observations.data_changed_at is
    'When value, scaled_value or observationvalidity_id last changed, or the row was inserted. '
    'NULL: unchanged since before migration 041. Drives UTD and the AQR3 ResultTime';

-- Backfill under the old trigger would rewrite touched, and under the new one it
-- would be reverted to OLD.data_changed_at, so it runs with the trigger off.
alter table observations disable trigger raven_observations_set_timestamp_trigger;
update observations
   set data_changed_at = touched
 where data_changed_at is null
   and touched > now() - interval '7 days';
alter table observations enable trigger raven_observations_set_timestamp_trigger;

create or replace function raven_observations_set_timestamp() returns trigger
    language plpgsql
as
$$
BEGIN
    NEW.touched := now();
    IF TG_OP = 'INSERT' THEN
        NEW.data_changed_at := COALESCE(NEW.data_changed_at, now());
    ELSIF (NEW.value, NEW.scaled_value, NEW.observationvalidity_id)
          IS DISTINCT FROM (OLD.value, OLD.scaled_value, OLD.observationvalidity_id) THEN
        NEW.data_changed_at := now();
    ELSE
        NEW.data_changed_at := OLD.data_changed_at;
    END IF;
    RETURN NEW;
END;
$$;

-- Partial: older rows are NULL and never match "data_changed_at > x".
create index if not exists idx_observations_data_changed_at
    on observations (data_changed_at)
    where data_changed_at is not null;

drop index if exists idx_observations_touched;

-- A new column has no statistics; without them the planner guesses UTD's
-- "data_changed_at > x" matches a third of the table and scans all of it.
analyze observations (data_changed_at);

insert into schema_version (version, description)
values ('4.502.41', 'observations.data_changed_at for UTD and ResultTime; drops idx_observations_touched')
on conflict (version) do nothing;

commit;
