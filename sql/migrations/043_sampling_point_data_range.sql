-- ===========================================================================
-- 043 — separate a sampling point's data range from its active period
--
-- sampling_points.from_time/to_time are the sampling point's active period: the
-- "Active From / Active To" fields of the editor, and AQR3 SPL_03/SPL_04
-- LocationBegin/LocationEnd in the export. NULL to_time means still active.
--
-- Until now the same two columns were also the series' data range: the
-- raven_timeserie_update_time trigger moved to_time forward to every newer
-- observation (and from_time back to every older one). So every import closed the
-- sampling point at its latest value, the AQR3 export reported that as its
-- LocationEnd, and an end date typed by hand was overwritten by the next import.
--
-- Now:
--   data_from_time / data_to_time  the first observation's start and the last
--                                  observation's end, kept by the trigger.
--                                  Latest data, Map, Dashboard, Verify,
--                                  statistics, notifications and the processing
--                                  read these.
--   from_time / to_time            the active period, set by the user. The trigger
--                                  only fills from_time when it is empty, as the
--                                  default LocationBegin; it never touches to_time.
--
-- Repair: a to_time equal to the series' last observation was set by the trigger.
-- If that observation is from this year or last year, the series is still
-- reporting (yearly manual series included), so the end is cleared: still active.
-- An older one is kept: the point most likely did stop then, and nobody entered
-- an end date because the trigger always did. Any other to_time was typed by hand
-- and is kept. An end typed by hand that happens to equal a recent last
-- observation is cleared too and has to be entered again. from_time is left as
-- it is.
-- ===========================================================================

begin;

alter table sampling_points add column if not exists data_from_time timestamp;
alter table sampling_points add column if not exists data_to_time   timestamp;

-- Backfill from the observations, two index lookups per series on
-- idx_observations_spid_ft (sampling_point_id, from_time).
update sampling_points sp
   set data_from_time = f.from_time,
       data_to_time   = l.to_time
  from sampling_points s
  cross join lateral (
        select o.from_time from observations o
         where o.sampling_point_id = s.id
         order by o.from_time
         limit 1) f
  cross join lateral (
        select o.to_time from observations o
         where o.sampling_point_id = s.id
         order by o.from_time desc, o.to_time desc
         limit 1) l
 where sp.id = s.id;

-- Undo the end dates the trigger wrote on series that are still reporting.
update sampling_points
   set to_time = null
 where to_time is not null
   and to_time = data_to_time
   and data_to_time >= date_trunc('year', now()) - interval '1 year';

create or replace function raven_timeserie_update_time() returns trigger
    language plpgsql
as
$$
BEGIN
    -- LEAST/GREATEST ignore NULL, so an empty range takes the new row's times.
    UPDATE sampling_points sp
       SET data_from_time = LEAST(sp.data_from_time, NEW.from_time),
           data_to_time   = GREATEST(sp.data_to_time, NEW.to_time),
           from_time      = COALESCE(sp.from_time, NEW.from_time)
     WHERE sp.id = NEW.sampling_point_id
       AND (sp.data_from_time IS NULL OR NEW.from_time < sp.data_from_time
            OR sp.data_to_time IS NULL OR NEW.to_time > sp.data_to_time
            OR sp.from_time IS NULL);
    RETURN NEW;
END;
$$;

insert into schema_version (version, description)
values ('4.502.43', 'sampling_points.data_from_time/data_to_time; the observation trigger no '
                    'longer moves the active period (from_time/to_time)')
on conflict (version) do nothing;

commit;
