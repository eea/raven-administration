-- ===========================================================================
-- 048 — AOT40 is scaled to the possible hours, and yearly coverage counts hours
--
-- 1. AOT40 (observations_aot40v, May-July, and _aot40f, April-September)
--    Directive 2008/50/EC Annex VII A.2:
--      AOT40 estimate = AOT40 measured x total possible number of hours
--                                        / number of measured hourly values
--    where the possible hours are "the number of hours within the time period of
--    AOT40 definition": 92 days x 12 = 1104 and 183 x 12 = 2196. The views scaled by
--    the number of STORED rows, so hours that were never stored were not made up for,
--    and Statistics gave a lower AOT40 than Historical.
--    A point that was never above 80 has an AOT40 of 0, not none: it was left out of
--    the five-year average and shown as unknown.
--    AOT40 is defined on 1-hour values, so series with shorter steps are averaged to
--    hours first, and series with longer steps have none.
--
-- 2. raven_coverage(..., 'year')
--    observations_year and observations_year_hour count valid hours but divided by the
--    number of timesteps, so a complete 10-minute series had 16.7 % coverage. The new
--    coverage appears at the next refresh. Hourly and slower series are unchanged.
--
-- The two views are computed from observations here, while the API starts.
-- ===========================================================================

begin;

CREATE OR REPLACE FUNCTION public.raven_coverage(datetime timestamp without time zone, count integer, timestep integer, coverage_type text DEFAULT 'year'::text) RETURNS numeric
    LANGUAGE plpgsql
    AS $$
declare y integer;
declare is_leap_year boolean;
declare seconds integer;
begin
    seconds := 31536000;
    y := extract(year from datetime);
    is_leap_year := (y % 4 = 0) and (y % 100 <> 0 or y % 400 = 0);

    if is_leap_year then
        seconds := 31622400;
    end if;

    if coverage_type = 'aot40v' then
        seconds := 3974400;
    elsif coverage_type = 'aot40f' then
        seconds :=  7905600;
    elsif coverage_type = 'winterseason' and not is_leap_year then
        seconds := 15724800;
    elsif coverage_type = 'winterseason' and  is_leap_year then
        seconds := 15811200;
    elsif coverage_type = 'summeryear' then
        seconds := 15811200;
    elsif coverage_type = 'winteryear' and not is_leap_year then
        seconds := 15724800;
    elsif coverage_type = 'winteryear' and  is_leap_year then
        seconds := 15811200;
    elsif coverage_type = 'day' then
        seconds := 86400;
    elsif coverage_type = 'hour' then
        seconds := 3600;
    end if;

    -- the yearly views count hours, also for series with shorter steps
    if coverage_type = 'year' and timestep < 3600 then
        timestep := 3600;
    end if;

    if timestep > seconds then
        return 0;
    end if;

    return round((count::numeric*100) / (seconds/timestep),10);
end
$$;

DROP MATERIALIZED VIEW IF EXISTS public.observations_aot40f;
DROP MATERIALIZED VIEW IF EXISTS public.observations_aot40v;

CREATE MATERIALIZED VIEW public.observations_aot40f AS
 SELECT a.sampling_point_id,
    a."time",
    round(a.excess * 2196 / NULLIF(a.count_valid, 0), 10) AS val,
    a.min,
    a.max,
    a.count_all,
    a.count_valid,
    a.count_verified,
    public.raven_coverage(a."time", a.count_valid, 3600, 'aot40f'::text) AS cov,
    now() AS created
   FROM ( SELECT hourly.sampling_point_id,
            date_trunc('year'::text, hourly.datetime) AS "time",
            sum(GREATEST(hourly.val - 80, 0)) FILTER (WHERE hourly.valid) AS excess,
            min(hourly.val) FILTER (WHERE hourly.valid AND hourly.val > 80) AS min,
            max(hourly.val) FILTER (WHERE hourly.valid AND hourly.val > 80) AS max,
            count(*)::integer AS count_all,
            (count(*) FILTER (WHERE hourly.valid))::integer AS count_valid,
            (count(*) FILTER (WHERE hourly.verified))::integer AS count_verified
           FROM public.sampling_points s
             JOIN public.eea_times t ON t.id::text = s.time_resolution_id::text AND t.timestep <= 3600
             -- LATERAL: one index scan per sampling point. As a plain join, PostgreSQL
             -- expects almost no rows to pass the month and hour filters and compares
             -- every row with every sampling point: hours, with 67 million observations.
             CROSS JOIN LATERAL ( SELECT o.sampling_point_id,
                    date_trunc('hour'::text, o.from_time) AS datetime,
                    round(avg(o.value) FILTER (WHERE o.observationvalidity_id >= 1), 10) AS val,
                    (count(o.value) FILTER (WHERE o.observationvalidity_id >= 1)) >= 0.75 * 3600 / t.timestep AS valid,
                    bool_and(o.observationverification_id = 1) AS verified
                   FROM public.observations o
                  WHERE o.sampling_point_id = s.id
                    AND date_part('month'::text, o.from_time) BETWEEN 4 AND 9
                    AND date_part('hour'::text, o.from_time) BETWEEN 8 AND 19
                  GROUP BY o.sampling_point_id, date_trunc('hour'::text, o.from_time)) hourly
          GROUP BY hourly.sampling_point_id, date_trunc('year'::text, hourly.datetime)) a
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_aot40f_sampling_point_id_time_idx
    ON public.observations_aot40f (sampling_point_id, "time");

CREATE MATERIALIZED VIEW public.observations_aot40v AS
 SELECT a.sampling_point_id,
    a."time",
    round(a.excess * 1104 / NULLIF(a.count_valid, 0), 10) AS val,
    a.min,
    a.max,
    a.count_all,
    a.count_valid,
    a.count_verified,
    public.raven_coverage(a."time", a.count_valid, 3600, 'aot40v'::text) AS cov,
    now() AS created
   FROM ( SELECT hourly.sampling_point_id,
            date_trunc('year'::text, hourly.datetime) AS "time",
            sum(GREATEST(hourly.val - 80, 0)) FILTER (WHERE hourly.valid) AS excess,
            min(hourly.val) FILTER (WHERE hourly.valid AND hourly.val > 80) AS min,
            max(hourly.val) FILTER (WHERE hourly.valid AND hourly.val > 80) AS max,
            count(*)::integer AS count_all,
            (count(*) FILTER (WHERE hourly.valid))::integer AS count_valid,
            (count(*) FILTER (WHERE hourly.verified))::integer AS count_verified
           FROM public.sampling_points s
             JOIN public.eea_times t ON t.id::text = s.time_resolution_id::text AND t.timestep <= 3600
             -- LATERAL: one index scan per sampling point. As a plain join, PostgreSQL
             -- expects almost no rows to pass the month and hour filters and compares
             -- every row with every sampling point: hours, with 67 million observations.
             CROSS JOIN LATERAL ( SELECT o.sampling_point_id,
                    date_trunc('hour'::text, o.from_time) AS datetime,
                    round(avg(o.value) FILTER (WHERE o.observationvalidity_id >= 1), 10) AS val,
                    (count(o.value) FILTER (WHERE o.observationvalidity_id >= 1)) >= 0.75 * 3600 / t.timestep AS valid,
                    bool_and(o.observationverification_id = 1) AS verified
                   FROM public.observations o
                  WHERE o.sampling_point_id = s.id
                    AND date_part('month'::text, o.from_time) BETWEEN 5 AND 7
                    AND date_part('hour'::text, o.from_time) BETWEEN 8 AND 19
                  GROUP BY o.sampling_point_id, date_trunc('hour'::text, o.from_time)) hourly
          GROUP BY hourly.sampling_point_id, date_trunc('year'::text, hourly.datetime)) a
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_aot40v_sampling_point_id_time_idx
    ON public.observations_aot40v (sampling_point_id, "time");

insert into schema_version (version, description)
values ('4.502.48', 'AOT40 scaled to the possible hours, zero instead of none; yearly coverage counts hours')
on conflict (version) do nothing;

commit;
