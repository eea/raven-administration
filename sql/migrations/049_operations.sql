-- ===========================================================================
-- 049 — sign-in limit, a log of pre-aggregation runs, one rule for missing data, AOT40 speed
--
-- signin_failures: /api/auth/signin had no limit on password guessing. Failures are
--   counted here and not in memory, because several API processes serve one site.
--   See api/core/signin_limit.py. The API deletes rows older than a day.
--
-- aggregation_runs: the nightly refresh printed its error to a file inside the
--   container and exited 0, so statistics could stand still for weeks unnoticed.
--   Every refresh, nightly or from the Pre aggregation page, now leaves a row.
--
-- raven_missing_data(): the e-mail job and the Notifications page each had their own
--   query, and both compared observation times (in the country's reporting time zone)
--   with now() in the database's. They also reported a daily series as missing three
--   hours after its last day ended, and series whose active period is over.
--
-- observations_aot40v/f: as first released in 4.502.48.1, refreshing them could take hours
--   on a large database. 048 creates the fast ones now; here they are replaced where
--   the slow ones were created. The values are the same.
-- ===========================================================================

begin;

create table if not exists signin_failures
(
    id        bigserial primary key,
    username  varchar(255) not null,
    address   varchar(100) not null,
    failed_at timestamptz  not null default now()
);

create index if not exists idx_signin_failures_username on signin_failures (username, failed_at);
create index if not exists idx_signin_failures_failed_at on signin_failures (failed_at);

create table if not exists aggregation_runs
(
    id          bigserial primary key,
    source      varchar(10) not null,
    started_at  timestamptz not null default now(),
    finished_at timestamptz,
    error       text
);

create or replace function raven_missing_data(min_hours numeric)
    returns table
            (
                sampling_point_id varchar,
                last_time         timestamp
            )
    language sql
    stable
as
$$
with clock as (
    -- Observation times are in the reporting time zone; without one, the database's.
    select coalesce(
        (select (now() at time zone 'UTC') + replace(tz.timezone_offset, 'Z', '+00:00')::interval
           from settings s
           join eea_timezones tz on tz.id = s.timezone_id
          where tz.timezone_offset is not null
          limit 1),
        now()::timestamp) as local_now
)
select sp.id, sp.data_to_time
  from sampling_points sp
 cross join clock
  left join eea_times t on t.id = sp.time_resolution_id
 where sp.data_to_time is not null
   and (sp.to_time is null or sp.to_time > clock.local_now)
   -- A daily or slower series gets its next value one step later, so it is late only
   -- min_hours after that. 'month' has a placeholder timestep of 1 in eea_times.
   and sp.data_to_time + case
                             when t.id = 'month' then interval '1 month'
                             when t.timestep > 3600 then make_interval(secs => t.timestep)
                             else interval '0'
                         end
       < clock.local_now - min_hours * interval '1 hour'
$$;

comment on function raven_missing_data(numeric) is 'Active sampling points without new data for min_hours, counted from when the next value was due. Used by cron/email_when_missing.py and the Notifications page.';

do
$do$
begin
    if pg_get_viewdef('public.observations_aot40v'::regclass) not ilike '%lateral%' then
        execute $views$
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
        $views$;
    end if;
end
$do$;

insert into schema_version (version, description)
values ('4.502.49', 'signin_failures, aggregation_runs and raven_missing_data()')
on conflict (version) do nothing;

commit;
