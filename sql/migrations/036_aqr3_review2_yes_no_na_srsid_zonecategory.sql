-- ===========================================================================
-- 036 — AQR3 review, second round (4sFera, Task #3184, 2026-11-25)
--
-- A. Y/N/X booleans. Five of the guide's booleans are controlled by a vocabulary
--    whose values are Y, N and X, X meaning "Not applicable": SPL Hotspot, SPL
--    Supersite, ARZ FixedMeasurementReduction, CAM IsExceedance and CAM
--    CorrectionFlag. A boolean column cannot say "not applicable", so each becomes
--    varchar(1) holding the code (true -> Y, false -> N, NULL stays NULL). CAM
--    Deletion stays boolean (Y/N). core/reporting/aqr3/yesno.py holds the codes.
--
-- B. ARZ_06 ZoneCategory, from aq/zonecategory (aqzone | nuts). Every zone exported
--    it empty: the v3 migrator wrote NULL and the vocabulary fallback used `zone`,
--    which is not a concept. Raven's zones are air quality zones, so NULL and `zone`
--    become `aqzone`; a NUTS-based zone is set on Management -> Zones.
--
-- C. SRS_02 / CAM_16 SRSId now has a fully mandatory format:
--      SRS_<ZoneId>_<PollutantId>_<ReportingMetric>_<ReportingYear>_<n>   (models)
--      SRS_<AssessmentMethodId>_<ReportingMetric>_<ReportingYear>_<n>     (sampling points)
--    An area that CAM rows link to is renamed from those rows when they all give the
--    same parts; its applications' derived ids (<SRSId>_spo / _exc) follow, and the
--    grid cells and GeoTIFF rows follow those by ON UPDATE CASCADE. Any other area is
--    left as it is, with a notice: the API now refuses to save it until it is renamed
--    (Management -> Spatial Representativeness, Generate).
--
-- Idempotent. On a fresh install schema.sql declares the new types and records this
-- migration as applied.
-- ===========================================================================

begin;

-- A. Y/N/X ------------------------------------------------------------------
do $$
declare
    c record;
begin
    for c in
        select * from (values
            ('sampling_points',              'hotspot',                     'N'),
            ('sampling_point_locations',     'hotspot',                     null),
            ('sampling_point_locations',     'supersite',                   null),
            ('stations',                     'supersite',                   'N'),
            ('assessment_regimes',           'fixed_measurement_reduction', 'N'),
            ('compliance_assessment_method', 'is_exceedance',               null),
            ('compliance_assessment_method', 'correction_flag',             null)
        ) v(tbl, col, dflt)
    loop
        if exists (select 1 from information_schema.columns
                    where table_schema = 'public' and table_name = c.tbl
                      and column_name = c.col and data_type = 'boolean') then
            execute format('alter table %I alter column %I drop default', c.tbl, c.col);
            execute format('alter table %I alter column %I type varchar(1) using '
                           'case when %I then ''Y'' when not %I then ''N'' end',
                           c.tbl, c.col, c.col, c.col);
            if c.dflt is not null then
                execute format('alter table %I alter column %I set default %L',
                               c.tbl, c.col, c.dflt);
            end if;
        end if;
        if not exists (select 1 from pg_constraint
                        where conname = c.tbl || '_' || c.col || '_yna') then
            execute format('alter table %I add constraint %I check (%I in (''Y'', ''N'', ''X''))',
                           c.tbl, c.tbl || '_' || c.col || '_yna', c.col);
        end if;
    end loop;
end
$$;

comment on column sampling_points.hotspot is 'AQR3 SPL_07 Hotspot: Y, N or X (not applicable). Default location value, overridable per period in sampling_point_locations.';
comment on column sampling_point_locations.hotspot is 'AQR3 SPL_07 Hotspot for the period: Y, N or X; NULL = the sampling point''s.';
comment on column sampling_point_locations.supersite is 'AQR3 SPL_08 Supersite for the period: Y, N or X; NULL = the station''s.';
comment on column stations.supersite is 'AQR3 SPL_08 Supersite: Y, N or X (not applicable).';
comment on column assessment_regimes.fixed_measurement_reduction is 'AQR3 ARZ_15 FixedMeasurementReduction: Y, N or X (not applicable).';
comment on column compliance_assessment_method.is_exceedance is 'AQR3 CAM_08 IsExceedance: Y, N or X (monitoring objective, no threshold); NULL = unknown (too little data, or not computed).';
comment on column compliance_assessment_method.correction_flag is 'AQR3 CAM_14 CorrectionFlag: Y, N or X (not applicable, e.g. a model row).';

-- B. ZoneCategory -------------------------------------------------------------
insert into eea_zonecategory (id, label, notation, uri)
values ('aqzone', 'AQ zone', 'aqzone', 'http://dd.eionet.europa.eu/vocabulary/aq/zonecategory/aqzone'),
       ('nuts', 'NUTS region', 'nuts', 'http://dd.eionet.europa.eu/vocabulary/aq/zonecategory/nuts')
on conflict (id) do update set label = excluded.label, notation = excluded.notation;

update zones set zone_category_id = 'aqzone'
 where zone_category_id is null or zone_category_id = 'zone';
delete from eea_zonecategory where id = 'zone'
   and not exists (select 1 from zones where zone_category_id = 'zone');

-- C. SRSId --------------------------------------------------------------------
do $$
declare
    r record;
    stems text[];
    stem text;
    new_id text;
    n int;
    renamed int := 0;
    left_as_is int := 0;
    pattern constant text := '^SRS_.+_[A-Za-z0-9.+-]+_(19|20)[0-9]{2}_[0-9]{1,2}$';
begin
    for r in
        select distinct srs_id from spatial_representativeness
         where srs_id !~ pattern
         order by srs_id
    loop
        select array_agg(distinct
                   'SRS_' ||
                   case when m.id is not null
                        then ar.zone_id || '_' || lpad(ar.pollutant_id::text, 4, '0')
                        else c.assessment_method_id end ||
                   '_' || coalesce(nullif(rm.notation, ''), rm.id) ||
                   '_' || c.reporting_year)
          into stems
          from compliance_assessment_method c
          join assessment_regimes ar on ar.id = c.assessment_regime_id
          left join eea_reportingmetrics rm on rm.id = ar.reporting_metric_id
          left join models m on m.id = c.assessment_method_id
         where c.srs_id = r.srs_id;

        if stems is null or array_length(stems, 1) <> 1 or stems[1] is null then
            raise notice '036: SRSId % left as it is (%); rename it on Management -> Spatial Representativeness',
                r.srs_id, case when stems is null then 'no compliance row links to it'
                               else 'its compliance rows disagree: ' || array_to_string(stems, ', ') end;
            left_as_is := left_as_is + 1;
            continue;
        end if;
        stem := stems[1];

        select min(i) into n from generate_series(1, 99) i
         where not exists (select 1 from spatial_representativeness
                            where srs_id = stem || '_' || i);
        new_id := stem || '_' || n;
        if n is null or length(new_id) > 50 then
            raise notice '036: SRSId % left as it is: % is %', r.srs_id, coalesce(new_id, stem || '_<n>'),
                case when n is null then 'out of indexes' else 'longer than 50 characters' end;
            left_as_is := left_as_is + 1;
            continue;
        end if;

        -- The applications' derived ids follow when they still are the derived form and
        -- fit; srs_inline and srs_external follow by ON UPDATE CASCADE.
        update spatial_representativeness
           set srs_application_id = new_id || substr(srs_application_id, length(r.srs_id) + 1)
         where srs_id = r.srs_id
           and srs_application_id in (r.srs_id || '_spo', r.srs_id || '_exc')
           and length(new_id) + 4 <= 50;
        update spatial_representativeness set srs_id = new_id where srs_id = r.srs_id;
        update compliance_assessment_method set srs_id = new_id where srs_id = r.srs_id;
        raise notice '036: SRSId % renamed to %', r.srs_id, new_id;
        renamed := renamed + 1;
    end loop;
    raise notice '036: % SRSId(s) renamed to the mandatory format, % left as they were',
        renamed, left_as_is;
end
$$;

insert into schema_version (version, description)
values ('4.502.36', 'AQR3 review 2 (4sFera): Y/N/X codes for Hotspot, Supersite, '
                    'FixedMeasurementReduction, IsExceedance and CorrectionFlag; ZoneCategory '
                    'aqzone; SRSIds renamed to the mandatory SRS_..._<metric>_<year>_<n> format')
on conflict (version) do nothing;

commit;
