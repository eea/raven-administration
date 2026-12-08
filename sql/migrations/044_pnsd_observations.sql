-- ===========================================================================
-- 044 — ultrafine particles: PNSD observations and AQR3 OMP
--
-- The AAQD recast (2024/2881) adds ultrafine particle monitoring at supersites.
-- AQR3 v5.02 reports it in two ways:
--
--   UFP total number concentration (pollutants 6003 UFPs, 6023/6024/6027 UFPs >3/4/7nm,
--   unit particles.cm-3) is an ordinary series. It is stored in `observations` and
--   reported in OMR like any other pollutant. Only the unit was missing from the
--   offline seed, so it is added here for an install that never fetched
--   uom/concentration.
--
--   PNSD, the particle number size distribution (pollutant 6004), has one value per
--   size bin per time step. `observations` is unique on (sampling_point_id, from_time,
--   to_time) and cannot hold that, so it gets its own table. It is reported in OMP
--   ObservationMeasurementResultPNSD, whose key is CountryCode + AssessmentMethodId +
--   Start + LowerRange: every bin of a scan hangs off ONE sampling point.
--
-- OMP_17 Inversion (aq/PNSDinversion) is the inversion method that turns the
-- instrument's raw mobility spectrum into a size distribution. It is a property of
-- the instrument set-up rather than of a value, so it is stored on the sampling
-- point. The vocabulary publishes only `none` so far (2026-09-15).
-- ===========================================================================

begin;

-- -- unit -------------------------------------------------------------------
insert into eea_concentrations (id, label, notation, uri)
values ('particles.cm-3', 'particles.cm-3', 'particles.cm-3',
        'http://dd.eionet.europa.eu/vocabulary/uom/concentration/particles.cm-3')
on conflict (id) do nothing;

-- -- OMP_17 Inversion -------------------------------------------------------
create table if not exists eea_pnsdinversion
(
    id       varchar(100) not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_pnsdinversion is 'AQR3 OMP_17 Inversion: aq/PNSDinversion';

insert into eea_pnsdinversion (id, label, notation, uri)
values ('none', 'none', 'none', 'http://dd.eionet.europa.eu/vocabulary/aq/PNSDinversion/none')
on conflict (id) do nothing;

alter table sampling_points
    add column if not exists pnsd_inversion_id varchar(100)
        references eea_pnsdinversion
            on update cascade on delete set null;

comment on column sampling_points.pnsd_inversion_id is
    'AQR3 OMP_17 Inversion -> eea_pnsdinversion. Only meaningful for a PNSD series (pollutant 6004).';

-- -- PNSD values ------------------------------------------------------------
create table if not exists observations_pnsd
(
    id                         bigserial primary key,
    sampling_point_id          varchar(100)                  not null
        references sampling_points
            on update cascade on delete cascade,
    from_time                  timestamp                     not null,
    to_time                    timestamp                     not null,
    lower_range                integer                       not null,
    upper_range                integer,
    value                      numeric(255, 5)               not null,
    observationvalidity_id     integer default '-1'::integer not null
        references eea_observationvalidity,
    observationverification_id integer default 3             not null
        references eea_observationverification,
    temperature                numeric(10, 3),
    relative_humidity          numeric(10, 3),
    pressure                   numeric(10, 3),
    touched                    timestamp(6)                  not null default now(),
    data_changed_at            timestamp(6),
    constraint un_obs_pnsd_spoid_from_bin
        unique (sampling_point_id, from_time, lower_range),
    constraint ck_obs_pnsd_range
        check (upper_range is null or upper_range > lower_range),
    constraint ck_obs_pnsd_time
        check (to_time > from_time)
);

comment on table observations_pnsd is
    'Particle number size distribution: one row per size bin per time step. AQR3 OMP.';
comment on column observations_pnsd.lower_range is 'AQR3 OMP_04 LowerRange: lower bin edge (nm). Part of the key.';
comment on column observations_pnsd.upper_range is 'AQR3 OMP_13 UpperRange: upper bin edge (nm).';
comment on column observations_pnsd.value is 'AQR3 OMP_07 Value, in the sampling point''s unit (particles.cm-3).';
comment on column observations_pnsd.temperature is 'AQR3 OMP_14 Temperature measured along the PNSD (deg C).';
comment on column observations_pnsd.relative_humidity is 'AQR3 OMP_15 RelativeHumidity measured along the PNSD (%).';
comment on column observations_pnsd.pressure is 'AQR3 OMP_16 Pressure measured along the PNSD (hPa).';
comment on column observations_pnsd.data_changed_at is
    'When value or validity last changed, or the row was inserted. Drives the OMP ResultTime.';

create index if not exists idx_observations_pnsd_spid_ft
    on observations_pnsd (sampling_point_id, from_time);

-- touched / data_changed_at, as raven_observations_set_timestamp does for
-- observations (which also watches scaled_value, a column PNSD does not have).
create or replace function raven_observations_pnsd_set_timestamp() returns trigger
    language plpgsql
as
$$
BEGIN
    NEW.touched := now();
    IF TG_OP = 'INSERT' THEN
        NEW.data_changed_at := COALESCE(NEW.data_changed_at, now());
    ELSIF (NEW.value, NEW.observationvalidity_id)
          IS DISTINCT FROM (OLD.value, OLD.observationvalidity_id) THEN
        NEW.data_changed_at := now();
    ELSE
        NEW.data_changed_at := OLD.data_changed_at;
    END IF;
    RETURN NEW;
END;
$$;

drop trigger if exists raven_observations_pnsd_set_timestamp_trigger on observations_pnsd;
create trigger raven_observations_pnsd_set_timestamp_trigger
    before insert or update
    on observations_pnsd
    for each row
execute procedure raven_observations_pnsd_set_timestamp();

-- The sampling point's data range (migration 043), so Latest data, Map and the
-- sampling point list see a PNSD series like any other.
drop trigger if exists raven_observations_pnsd_update_time_trigger on observations_pnsd;
create trigger raven_observations_pnsd_update_time_trigger
    after insert or update
    on observations_pnsd
    for each row
execute procedure raven_timeserie_update_time();

insert into schema_version (version, description)
values ('4.502.44', 'observations_pnsd (AQR3 OMP), eea_pnsdinversion, '
                    'sampling_points.pnsd_inversion_id, unit particles.cm-3')
on conflict (version) do nothing;

commit;
