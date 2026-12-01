-- ===========================================================================
-- 037 — observations_winter_season counts ozone validity 4 as valid
--
-- Port of Raven 3 fix 1b9e8f6. Validity 4 (valid, ozone CCQM.O3.2019) is valid; the
-- other pre-aggregate views already filter on observationvalidity_id >= 1, but the
-- winter season view listed 1, 2, 3 and dropped flag-4 values from val/min/max and
-- count_valid. A materialized view cannot be altered, so it is rebuilt WITH DATA
-- (raven_refresh_aggregates refreshes CONCURRENTLY, which needs a populated view).
-- ===========================================================================

begin;

DROP MATERIALIZED VIEW IF EXISTS public.observations_winter_season;

CREATE MATERIALIZED VIEW public.observations_winter_season AS
 WITH timeseries AS (
         SELECT s.id AS sampling_point_id,
            t_1.timestep
           FROM public.sampling_points s,
            public.eea_times t_1
          WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
        ), timevalues AS (
         SELECT
                CASE date_part('month'::text, o.from_time)
                    WHEN 10 THEN (o.from_time + '1 year'::interval)
                    WHEN 11 THEN (o.from_time + '1 year'::interval)
                    WHEN 12 THEN (o.from_time + '1 year'::interval)
                    ELSE o.from_time
                END AS from_time,
            o.sampling_point_id,
            o.value,
            o.observationvalidity_id,
            o.observationverification_id
           FROM public.observations o
          WHERE (date_part('month'::text, o.from_time) = ANY (ARRAY[(1)::double precision, (2)::double precision, (3)::double precision, (10)::double precision, (11)::double precision, (12)::double precision]))
        )
 SELECT a.sampling_point_id,
    a."time",
    a.val,
    a.min,
    a.max,
    a.count_all,
    a.count_valid,
    a.count_verified,
    public.raven_coverage(a."time", a.count_valid, t.timestep, 'winterseason'::text) AS cov,
    now() AS created
   FROM ( SELECT timevalues.sampling_point_id,
            date_trunc('year'::text, timevalues.from_time) AS "time",
            round(avg(timevalues.value) FILTER (WHERE (timevalues.observationvalidity_id = ANY (ARRAY[1, 2, 3, 4]))), 10) AS val,
            round(min(timevalues.value) FILTER (WHERE (timevalues.observationvalidity_id = ANY (ARRAY[1, 2, 3, 4]))), 10) AS min,
            round(max(timevalues.value) FILTER (WHERE (timevalues.observationvalidity_id = ANY (ARRAY[1, 2, 3, 4]))), 10) AS max,
            (count(timevalues.value))::integer AS count_all,
            (count(timevalues.value) FILTER (WHERE (timevalues.observationvalidity_id = ANY (ARRAY[1, 2, 3, 4]))))::integer AS count_valid,
            (count(*) FILTER (WHERE (timevalues.observationverification_id = 1)))::integer AS count_verified
           FROM timevalues
          GROUP BY timevalues.sampling_point_id, (date_trunc('year'::text, timevalues.from_time))) a,
    timeseries t
  WHERE ((a.sampling_point_id)::text = (t.sampling_point_id)::text)
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_winter_season_sampling_point_id_time_idx
    ON public.observations_winter_season (sampling_point_id, "time");

insert into schema_version (version, description)
values ('4.502.37', 'observations_winter_season: validity 4 (ozone CCQM) counts as valid')
on conflict (version) do nothing;

commit;
