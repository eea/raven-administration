-- =============================================================================
-- RAVEN v4 Database Schema (Reportnet3)
-- Generated from ravendb4 DDL - 2026-04-22
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Custom types
-- ---------------------------------------------------------------------------

DO $$ BEGIN
    CREATE TYPE raven_label_value AS (label text, value text);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE raven_station_timeseries AS (label text, value text, timeseries raven_label_value[]);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- EEA vocabulary/lookup tables
-- ---------------------------------------------------------------------------

create table if not exists eea_countries
(
    id       varchar(10)  not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_countries is 'EEA country codes - id is ISO notation';

create table if not exists eea_pollutants
(
    id       integer      not null primary key,
    notation varchar(500) not null,
    label    varchar(500) not null,
    uri      varchar(500) not null unique
);

comment on table eea_pollutants is 'EEA pollutant codes - id is numeric from URI';

create index if not exists idx_pollutants_notation
    on eea_pollutants (notation);

create table if not exists eea_areaclassifications
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_stationclassifications
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_assessmenttypes
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_concentrations
(
    id       varchar(100) not null primary key,
    notation varchar(100),
    label    varchar(100) not null,
    uri      varchar(255) not null unique
);

create table if not exists eea_times
(
    id       varchar(100)      not null primary key,
    label    varchar(100)      not null,
    notation varchar(100),
    uri      varchar(255)      not null unique,
    timestep integer default 1 not null
);

create table if not exists eea_timezones
(
    id              varchar(100) not null primary key,
    label           varchar(500) not null,
    notation        varchar(100),
    uri             varchar(500) not null unique,
    timezone_offset varchar(10) generated always as (
        CASE
            WHEN ((notation)::text = 'UTC'::text) THEN 'Z'::text
            WHEN ((notation)::text ~~ 'UTC+%'::text)
                THEN (replace((notation)::text, 'UTC'::text, ''::text) || ':00'::text)
            WHEN ((notation)::text ~~ 'UTC-%'::text)
                THEN (replace((notation)::text, 'UTC'::text, ''::text) || ':00'::text)
            ELSE NULL::text
            END) stored
);

comment on column eea_timezones.timezone_offset is 'ISO 8601 offset format (e.g., +02:00, Z) for datetime calculations';

create table if not exists eea_measurementtypes
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_measurementmethods
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_measurementequipments
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_equivalencedemonstrated
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_analyticaltechnique
(
    id       varchar(100) not null primary key,
    label    varchar(150) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_analyticaltechnique is 'Analytical technique vocabulary for Reportnet3';

create table if not exists eea_measurementregimevalues
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_mediavalues
(
    id       varchar(100) not null primary key,
    label    varchar(500) not null,
    notation varchar(100),
    uri      varchar(500) not null unique
);

create table if not exists eea_administrativelevels
(
    id       varchar(100) not null primary key,
    label    varchar(500) not null,
    notation varchar(100),
    uri      varchar(500) not null unique
);

create table if not exists eea_processtypevalues
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_resultnaturevalues
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_zonetypes
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_zonecategory
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_zonecategory is 'Zone category vocabulary for Reportnet3';

create table if not exists eea_protectiontargets
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_reportingmetrics
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_objecttypes
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_assessmentthresholdexceedances
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_adjustmenttypes
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_adjustmentsourcetype
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_exceedancereason
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

create table if not exists eea_exceedancetype
(
    id       integer      not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255)
);

create table if not exists eea_exceedancedescription
(
    id       integer      not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255)
);

create table if not exists eea_aggregationprocess
(
    id       varchar(100) not null primary key,
    label    text         not null,
    notation varchar(100),
    uri      text         not null unique
);

create table if not exists eea_environmentalobjective
(
    id                         varchar(100) not null primary key,
    label                      text         not null,
    notation                   varchar(100),
    uri                        text         not null unique,
    definition                 text,
    exceedance_metric          text,
    objective_type             varchar(255),
    assessment_threshold       text,
    protection_target          varchar(255),
    reporting_metric           varchar(255),
    aggregation_process        varchar(255),
    exceedance_threshold       numeric(10, 2),
    exceedance_threshold_extra numeric(10, 2),
    related_pollutant          integer
);

comment on table eea_environmentalobjective is 'Environmental objective combinations for assessment regimes (QA rules C10-C19)';

create index if not exists idx_envobj_pollutant
    on eea_environmentalobjective (related_pollutant);

create index if not exists idx_envobj_objective_type
    on eea_environmentalobjective (objective_type);

create table if not exists eea_authorityobject
(
    id       varchar(100) not null primary key,
    label    varchar(150) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_authorityobject is 'Authority object/topic vocabulary (e.g., AQD, NEC)';

create table if not exists eea_authorityinstance
(
    id       varchar(100) not null primary key,
    label    varchar(150) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_authorityinstance is 'Authority instance level vocabulary (aq/authorityinstance: nuts0..nuts3, zone, network, station, samplingpoint, model)';

create table if not exists eea_authoritystatus
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_authoritystatus is 'Authority status vocabulary (active/inactive)';

create table if not exists eea_spocategory
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_spocategory is 'Sampling point category vocabulary (traffic, background, industrial, etc.)';

create table if not exists eea_objectivetypes
(
    id       varchar(100) not null primary key,
    label    varchar(100) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_objectivetypes is 'Assessment objective type vocabulary';

create table if not exists eea_observationvalidity
(
    id       integer      not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_observationvalidity is 'Observation validity flag vocabulary - id is numeric';

create table if not exists eea_observationverification
(
    id       integer      not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_observationverification is 'Observation verification flag vocabulary - id is numeric';

create table if not exists eea_pnsdinversion
(
    id       varchar(100) not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_pnsdinversion is 'AQR3 OMP_17 Inversion: aq/PNSDinversion';

create table if not exists eea_documentobject
(
    id       varchar(50)  not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_documentobject is 'AQR3 DOC_03 DocumentType (vocabulary aq/documenttype, despite the table name): NetworkDocument, DataQualityDocument, ProcessDocument, MethodDocument, ClassificationDocument, ...';

create table if not exists eea_datatable
(
    id       varchar(50)  not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_datatable is 'AQR3 DOC_02 DataTable (aq/datatable): id is the concept, e.g. AssessmentRegimeZone; notation the table code, e.g. ARZ';

create table if not exists eea_resultencoding
(
    id       varchar(100) not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_resultencoding is 'vocabulary/aq/resultencoding (MOE_06, SRS_05)';

create table if not exists eea_modelapplication
(
    id       varchar(100) not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_modelapplication is 'vocabulary/aq/modelapplication (MOE_07)';

create table if not exists eea_spatialresolution
(
    id       varchar(100) not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_spatialresolution is 'vocabulary/aq/spatialresolution (MRI_12, MRE_09, SRI_05, SRE_03). Metres on the EEA INSPIRE grid: 10 / 100 / 1000 / 10000.';

create table if not exists eea_srapplication
(
    id       varchar(100) not null primary key,
    label    varchar(255) not null,
    notation varchar(100),
    uri      varchar(255) not null unique
);

comment on table eea_srapplication is 'vocabulary/aq/SRapplication (SRS_04)';

-- ---------------------------------------------------------------------------
-- Settings
-- ---------------------------------------------------------------------------

create table if not exists settings
(
    country_code_id        varchar(10)
        references eea_countries
            on update cascade,
    timezone_id            varchar(100)
        references eea_timezones
            on update cascade,
    -- Instance-wide Observation Change History config:
    --   { hidden_columns: [...], rules: [ {id, label, action, enabled_by_default,
    --                                      match, conditions: [{field, op, value}]} ] }
    -- Rule ids are stable slugs because user_log_preferences references them.
    observation_log_config jsonb not null default '{}'::jsonb,
    -- Site appearance (migration 042). NULL default_palette = the client's built-in
    -- default; no FK, the palettes are defined in the client.
    default_palette        varchar(32),
    show_palette_switcher  boolean not null default true
);

-- ---------------------------------------------------------------------------
-- Documents
-- ---------------------------------------------------------------------------

create table if not exists documents
(
    id                 varchar(255) not null primary key,
    datatable_id       varchar(50)  not null
        references eea_datatable
            on update cascade,
    documentobject_id  varchar(50)  not null
        references eea_documentobject
            on update cascade,
    documentattachment varchar(100),
    document_original_url varchar(250),
    created_at         timestamp default CURRENT_TIMESTAMP
);

comment on table documents is 'v4.8.0 centralized document references for RN3 reporting';
comment on column documents.documentattachment is 'AQR3 DOC_05 DocumentAttachment. The filename of the PDF; for a file uploaded to Raven (document_files), the name it was uploaded with. varchar(100) per the guide.';
comment on column documents.document_original_url is 'AQR3 DOC_06 DocumentOriginalURL. Where the document is published: a URL the user gives, or the permanent public URL Raven serves an uploaded PDF at (/api/public/documents/<token>.pdf). varchar(250) per the online guide; the API refuses longer values rather than truncating.';

create index if not exists idx_documents_datatable
    on documents (datatable_id);

create index if not exists idx_documents_documentobject
    on documents (documentobject_id);

-- Uploaded PDFs, served by public URL (migration 026)
create table if not exists document_files
(
    token       varchar(32)  not null primary key,
    document_id varchar(255) not null
        references documents (id) on update cascade on delete cascade,
    filename    varchar(255) not null,
    mime_type   varchar(100) not null default 'application/pdf',
    file_size   integer      not null,
    sha256      char(64)     not null,
    content     bytea        not null,
    uploaded_by varchar(255),
    uploaded_at timestamp    not null default current_timestamp
);

comment on table document_files is 'PDFs uploaded for documents. Served without login at /api/public/documents/<token>.pdf, the URL Raven writes to documents.document_original_url (DOC_06). One row per upload; a token is never reused.';
comment on column document_files.token is 'Random hex; the key of the public URL. Unguessable, so the URL is the only way to the file.';
comment on column document_files.filename is 'The name the file was uploaded with, used as the download name.';

create index if not exists idx_document_files_document
    on document_files (document_id);

-- ---------------------------------------------------------------------------
-- Users and groups
-- ---------------------------------------------------------------------------

create table if not exists "group"
(
    id             serial primary key,
    name           varchar(255)          not null unique,
    management     boolean,
    data           boolean,
    exporting      boolean,
    processing     boolean,
    qualitycontrol boolean,
    importing      boolean default false not null,
    users          boolean,
    allnetworks    boolean,
    locked         boolean default false not null,
    plugin_permissions jsonb not null default '{}'
);

create table if not exists users
(
    id        serial primary key,
    username  varchar(255)          not null unique,
    password  varchar(255)          not null,
    name      varchar(255),
    created   timestamp,
    createdby varchar(255),
    locked    boolean default false not null
);

create table if not exists usergroup
(
    userid  integer not null
        references users
            on update cascade on delete cascade,
    groupid integer not null
        references "group"
            on update cascade on delete cascade,
    primary key (userid, groupid)
);

-- Per-user named favorites storing a dashboard plot configuration as JSONB.
-- config = { title, timePreset, plotType, fullWidth, seriesIds: [int...] }
create table if not exists user_favorites
(
    id      serial primary key,
    user_id integer      not null
        references users
            on delete cascade,
    name    varchar(255) not null,
    config  jsonb        not null default '{}',
    created timestamp    default now(),
    updated timestamp,
    unique (user_id, name)
);

-- Per-user deviations from settings.observation_log_config for the Observation
-- Change History. Stores only the departure from the instance default —
-- { disabled_rule_ids: [...], hidden_columns: [...] } — so that an administrator
-- editing the house rules propagates to everyone instead of being shadowed by
-- stale per-user copies.
create table if not exists user_log_preferences
(
    user_id integer primary key
        references users
            on delete cascade,
    config  jsonb     not null default '{}',
    updated timestamp default now()
);

-- ---------------------------------------------------------------------------
-- Authorities
-- ---------------------------------------------------------------------------

create table if not exists authorities
(
    id                   varchar(100) not null,
    person_name           varchar(255),
    email                 varchar(255) not null,
    authority_name        varchar(255) not null,
    authority_url         varchar(255),
    authority_address     varchar(500),
    authority_instance_id varchar(100)
        references eea_authorityinstance
            on update cascade,
    authority_role_id     varchar(100) not null
        references eea_authorityobject
            on update cascade,
    authority_status_id   varchar(100)
        references eea_authoritystatus
            on update cascade,
    -- AQR3 marks AuthorityInstanceId, AuthorityRole and Email all as primary key, so
    -- one instance carries several authorities -- a country reports both a reporting
    -- authority and, separately, its reference laboratory. CountryCode is the fourth
    -- key attribute and is instance-wide (settings.country_code_id), not a column here.
    primary key (id, authority_role_id, email)
);

comment on column authorities.id is
    'AQR3 AUT_02 AuthorityInstanceId. One third of the primary key: several '
    'authorities may share an instance, differing by role and email';
comment on column authorities.authority_role_id is
    'AQR3 AUT_03 AuthorityRole -> eea_authorityobject. Part of the primary key';
comment on column authorities.email is
    'AQR3 AUT_04 Email. Part of the primary key -- it is what separates two '
    'organisations holding the same role for the same instance';
comment on column authorities.authority_instance_id is
    'AQR3 AUT_05 AuthorityInstance -> eea_authorityinstance, keyed by concept name '
    '(nuts0..nuts3 | zone | network | station | samplingpoint | model)';

comment on table authorities is
    'Reportnet3 authority contacts, feeding AQR3 AUT. Keyed on (AuthorityInstanceId, '
    'AuthorityRole, Email) as AQR3 specifies; CountryCode, the fourth key attribute, '
    'is instance-wide and comes from settings.country_code_id';

-- ---------------------------------------------------------------------------
-- Networks
-- ---------------------------------------------------------------------------

create table if not exists networks
(
    id                              varchar(100) not null primary key,
    name                            varchar(255) not null,
    network_organisational_level_id varchar(100)
        references eea_administrativelevels
            on update cascade,
    timezone_id                     varchar(100)
        references eea_timezones
            on update cascade,
    network_document_id             varchar(255)
        references documents
            on update cascade
);

comment on column networks.name is 'AQR3 STA_04 NetworkName';
comment on column networks.network_organisational_level_id is 'AQR3 STA_05 NetworkOrganisationalLevel -> eea_administrativelevels';
comment on column networks.timezone_id is 'AQR3 STA_06 Timezone';
comment on column networks.network_document_id is 'AQR3 STA_09 NetworkDocumentId';

comment on table networks is 'Reportnet3 network table with timezone';

create table if not exists groupnetwork
(
    groupid   integer      not null
        references "group"
            on update cascade on delete cascade,
    networkid varchar(100) not null
        references networks
            on update cascade on delete cascade,
    primary key (groupid, networkid)
);

-- ---------------------------------------------------------------------------
-- Stations
-- ---------------------------------------------------------------------------

create table if not exists stations
(
    id                     varchar(100)   not null primary key,
    -- Nullable since 4.502.13: an EOI code is assigned by EIONET, so a site outside
    -- any EEA reporting obligation (industrial, internal) simply has none. NULL means
    -- no EEA identifier applies; such stations are excluded from AQR3 exports.
    station_eoi_code       varchar(20),
    name                   varchar(255)   not null,
    station_national_code  varchar(50),
    latitude               numeric(10, 7) not null,
    longitude              numeric(10, 7) not null,
    altitude               numeric(6, 1),
    -- AQR3 SPL_08: Y, N or X (not applicable), migration 036.
    supersite              varchar(1) default 'N'
        constraint stations_supersite_yna check (supersite in ('Y', 'N', 'X')),
    station_area_id        varchar(100)
        references eea_areaclassifications
            on update cascade,
    document_id            varchar(255)
        references documents
            on update cascade,
    network_id             varchar(100)   not null
        references networks
            on update cascade on delete cascade,
    -- Intent, where station_eoi_code above is capability. See migration 022.
    report_to_eea          boolean        not null default true
);

comment on table stations is 'v4.502 stations. Reports as MeasurementStation (STA) plus the default location values for SamplingPointLocation (SPL).';
comment on column stations.report_to_eea is 'Intent, not capability: true when this site is part of the EEA reporting obligation. Distinct from station_eoi_code, which is the identifier EIONET assigned and which AQR3 additionally requires -- a station is exported only when both hold. Backfilled by migration 022 from station_eoi_code IS NOT NULL.';
comment on column stations.station_eoi_code is 'AQR3 STA_02 StationEoICode, assigned by EIONET. NULL for sites with no EEA identifier (industrial and internal monitoring points), which are not reportable: core/reporting/aqr3/spec.py excludes them from STA and SPO, and their sampling points get no sampling_point_reference_id.';
comment on column stations.name is 'AQR3 STA_08 StationName';
comment on column stations.station_national_code is 'AQR3 STA_07 StationNationalCode';
comment on column stations.station_area_id is 'AQR3 SPL_05 StationArea -> eea_areaclassifications';
comment on column stations.document_id is 'Raven-internal station document. No AQR3 equivalent (STA_09 is the network document, on networks).';

-- ---------------------------------------------------------------------------
-- Sampling points
-- ---------------------------------------------------------------------------

create table if not exists sampling_points
(
    id                          varchar(100)          not null primary key,
    sampling_point_reference_id  varchar(32),
    inlet_height                numeric(32, 3),
    building_distance           numeric(32, 3),
    kerb_distance               numeric(32, 3),
    emission_source_distance    numeric(10, 1),
    hotspot                     varchar(1) default 'N' not null
        constraint sampling_points_hotspot_yna check (hotspot in ('Y', 'N', 'X')),
    logger_id                   varchar(255),
    private                     boolean default false not null,
    use_in_public_api           boolean default false not null,
    -- Active period ("Active From/To", AQR3 SPL_03/SPL_04). Set by the user; the
    -- observation trigger only fills an empty from_time. NULL to_time = still active.
    from_time                   timestamp,
    to_time                     timestamp,
    -- Data range: first observation's start, last observation's end. Kept by
    -- raven_timeserie_update_time (migration 043).
    data_from_time              timestamp,
    data_to_time                timestamp,
    -- Nullable since 4.502.12: NULL means no EEA vocabulary term applies, not that the
    -- value is unknown. The EEA vocabularies have nothing sub-hourly, no unit for
    -- non-concentrations, and no code for local components. See migration 012.
    pollutant_id                integer
        references eea_pollutants
            on update cascade on delete cascade,
    time_resolution_id          varchar(100)
        references eea_times
            on update cascade on delete cascade,
    unit_id                     varchar(100)
        references eea_concentrations
            on update cascade on delete cascade,
    sampling_point_category_id  varchar(100)
        references eea_spocategory
            on update cascade,
    station_id                  varchar(100)          not null
        references stations
            on update cascade on delete cascade,
    daily_check                 boolean default false not null,
    -- Intent, where pollutant_id above is capability. See migration 022.
    report_to_eea               boolean default true  not null,
    -- AQR3 OMP_17 Inversion, for a PNSD series. See migration 044.
    pnsd_inversion_id           varchar(100)
        references eea_pnsdinversion
            on update cascade on delete set null
);

comment on table sampling_points is 'v4.502 AQR3 v5.02: operational store for a sampling point. Reports as SamplingPoint (SPO) plus the current row of SamplingPointLocation (SPL).';
comment on column sampling_points.id is 'AQR3 SPO_02 AssessmentMethodId';
comment on column sampling_points.sampling_point_reference_id is 'AQR3 SPO_03. Mandatory format: SPOref_<StationEoICode>_<PollutantId>_<idx>';
comment on column sampling_points.pollutant_id is 'AQR3 SPO_04 PollutantId -> eea_pollutants. NULL when the component has no EEA pollutant code; the local component is then identified by plugin_sp_extended.plugin_pollutant_id (nilu-pollutants plugin). NULL is not reportable and is excluded from every AQR3 table.';
comment on column sampling_points.hotspot is 'AQR3 SPL_07 Hotspot: Y, N or X (not applicable). Default location value, overridable per period in sampling_point_locations.';
comment on column sampling_points.sampling_point_category_id is 'AQR3 SPL_06 SamplingPointCategory';
comment on column sampling_points.time_resolution_id is 'AQR3 OMR_11 TimeResolution -> eea_times (hour, day, etc.). NULL when the sampling interval has no aq/primaryObservation term - the vocabulary has nothing sub-hourly - in which case the true interval in seconds is in plugin_sp_extended.timestep.';
comment on column sampling_points.unit_id is 'AQR3 OMR_07 Unit -> eea_concentrations (ug.m-3, etc.). NULL when the measured quantity is not a concentration and so has no uom/concentration term (wind speed, temperature, pressure...); the real unit is then in plugin_sp_extended.unit.';
comment on column sampling_points.from_time is 'Sampling point active period start. Raven-internal; also the default SPL_03 LocationBegin.';
comment on column sampling_points.logger_id is 'Raven-internal: logger push identifier. No AQR3 equivalent.';
comment on column sampling_points.private is 'Raven-internal: hides the series from non-owning networks. No AQR3 equivalent.';
comment on column sampling_points.use_in_public_api is 'Raven-internal: exposes the series via the public API. No AQR3 equivalent.';
comment on column sampling_points.daily_check is 'Raven-internal: when true, the daily check feature is enabled (shows checkbox in dashboard). No AQR3 equivalent.';
comment on column sampling_points.report_to_eea is 'Intent, not capability: true when this series is part of the EEA reporting obligation. ANDed with the station''s own flag, so a station switched off takes its sampling points with it; set false on its own for a series that is not reported from a station that is -- a colocated research instrument, a meteorological parameter.';
comment on column sampling_points.pnsd_inversion_id is
    'AQR3 OMP_17 Inversion -> eea_pnsdinversion. Only meaningful for a PNSD series (pollutant 6004).';

create index if not exists idx_sp_station_pollutant
    on sampling_points (station_id, pollutant_id);

-- ---------------------------------------------------------------------------
-- Sampling point locations (AQR3 SPL)
--
-- Additive location history. sampling_points and stations remain the
-- authoritative operational store and the default location values; a row here
-- overrides them for a given period. The SPL export COALESCEs this table over
-- sampling_points/stations, so an instance that never records a location change
-- still reports one complete SPL row per sampling point.
-- ---------------------------------------------------------------------------

create table if not exists sampling_point_locations
(
    sampling_point_id           varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    location_begin              timestamp    not null,
    location_end                timestamp,
    station_area_id             varchar(100)
        references eea_areaclassifications
            on update cascade,
    sampling_point_category_id  varchar(100)
        references eea_spocategory
            on update cascade,
    hotspot                     varchar(1)
        constraint sampling_point_locations_hotspot_yna check (hotspot in ('Y', 'N', 'X')),
    supersite                   varchar(1)
        constraint sampling_point_locations_supersite_yna check (supersite in ('Y', 'N', 'X')),
    latitude                    numeric(10, 7),
    longitude                   numeric(10, 7),
    altitude                    numeric(6, 1),
    inlet_height                numeric(32, 3),
    building_distance           numeric(32, 3),
    kerb_distance               numeric(32, 3),
    emission_source_distance    numeric(10, 1),
    primary key (sampling_point_id, location_begin),
    constraint sampling_point_locations_period
        check (location_end is null or location_end > location_begin)
);

comment on table sampling_point_locations is 'v4.502 AQR3 SPL. Optional per-period location overrides; PK matches the AQR3 key (CountryCode + AssessmentMethodId + LocationBegin). All attribute columns are nullable and fall back to sampling_points/stations.';
comment on column sampling_point_locations.location_begin is 'AQR3 SPL_03';
comment on column sampling_point_locations.location_end is 'AQR3 SPL_04. NULL means still current.';

create index if not exists idx_spl_sp_begin
    on sampling_point_locations (sampling_point_id, location_begin desc);

-- ---------------------------------------------------------------------------
-- Processes
-- ---------------------------------------------------------------------------

create table if not exists processes
(
    id                                    varchar(150) not null,
    process_activity_begin                timestamp    not null,
    process_activity_end                  timestamp,
    measurement_type_id                   varchar(100)
        references eea_measurementtypes
            on update cascade,
    method_id                             varchar(100)
        references eea_measurementmethods
            on update cascade,
    equipment_id                          varchar(100)
        references eea_measurementequipments
            on update cascade,
    analytical_technique_id               varchar(100)
        references eea_analyticaltechnique
            on update cascade,
    equivalence_demonstrated_id           varchar(100)
        references eea_equivalencedemonstrated
            on update cascade,
    sampling_point_id                     varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    data_quality_document_id              varchar(255)
        references documents
            on update cascade,
    equivalence_demonstration_document_id varchar(255)
        references documents
            on update cascade,
    process_document_id                   varchar(255)
        references documents
            on update cascade,
    equipment_identifier                  varchar(255),
    -- AQR3 marks ProcessId, AssessmentMethodId and ProcessActivityBegin all as primary
    -- key, so one equipment configuration serves several sampling points and several
    -- operating periods. CountryCode is the fourth key attribute and is instance-wide
    -- (settings.country_code_id), not a column here. `id` leads so a lookup by
    -- ProcessId alone still uses this index.
    primary key (id, sampling_point_id, process_activity_begin)
);

comment on table processes is
    'v4.502 AQR3 SamplingProcess (SPP). Keyed on (ProcessId, AssessmentMethodId, '
    'ProcessActivityBegin) as AQR3 specifies; CountryCode, the fourth key attribute, '
    'is instance-wide and comes from settings.country_code_id';
comment on column processes.id is
    'AQR3 SPP_02 ProcessId. One third of the primary key: the same ProcessId is '
    're-used for the same equipment configuration under different sampling points';
comment on column processes.sampling_point_id is
    'AQR3 SPP_03 AssessmentMethodId -> sampling_points. Part of the primary key, and '
    'the SPP export inner joins it -- a process without one is not reported at all';
comment on column processes.process_activity_begin is
    'AQR3 SPP_04 ProcessActivityBegin. Part of the primary key: one sampling point may '
    'carry the same ProcessId over several distinct operating periods';
comment on column processes.process_activity_end is 'AQR3 SPP_05';
comment on column processes.equipment_identifier is 'Raven-internal: serial/asset tag of the physical analyser. No AQR3 equivalent.';

create index if not exists idx_processes_sp
    on processes (sampling_point_id);

-- ---------------------------------------------------------------------------
-- Observations
-- ---------------------------------------------------------------------------

create table if not exists observations
(
    id                         bigserial primary key,
    sampling_point_id          varchar(100)                  not null
        references sampling_points
            on update cascade on delete cascade,
    value                      numeric(255, 5)               not null,
    observationverification_id integer default 3             not null
        references eea_observationverification,
    observationvalidity_id     integer default '-1'::integer not null
        references eea_observationvalidity,
    touched                    timestamp(6)                  not null,
    from_time                  timestamp                     not null,
    to_time                    timestamp                     not null,
    import_value               numeric(255, 5)               not null,
    scaled_value               numeric(255, 5),
    data_capture               numeric(5, 2),
    meta                       jsonb,
    data_changed_at            timestamp(6),
    constraint un_obs_spoid_fromto
        unique (sampling_point_id, from_time, to_time)
);

comment on table observations is 'v4.6.0: FK to eea_observationvalidity/verification (INTEGER id)';
comment on column observations.observationverification_id is '1=verified, 2=preliminary, 3=not verified';
comment on column observations.observationvalidity_id is '-99=maintenance, -1=not valid, 1=valid, 2=below detection, 3=below+substituted, 4=ozone CCQM';
comment on column observations.import_value is 'Original imported value (before scaling)';
comment on column observations.scaled_value is 'Value after calibration scaling';
comment on column observations.data_capture is 'AQR3 OMR_10 DataCapture (percent). Backfilled from meta->>''instrument_validity'' where ADACS supplied it.';
comment on column observations.meta is 'NILU instrument metadata: {"instrument_flag": N, "instrument_validity": N.N}. Set by ADACS at import, never modified by QC.';
comment on column observations.touched is
    'When the row was last written, by anything (trigger raven_observations_set_timestamp)';
comment on column observations.data_changed_at is
    'When value, scaled_value or observationvalidity_id last changed, or the row was inserted. '
    'NULL: unchanged since before migration 041. Drives UTD and the AQR3 ResultTime';

-- INCLUDE lets Verify count per verification level with an index-only scan
-- (migration 040). No separate (sampling_point_id) index: this one and
-- un_obs_spoid_fromto already lead with it.
create index if not exists idx_observations_spid_ft
    on observations (sampling_point_id, from_time) include (observationverification_id);

create index if not exists idx_obs_spoid_day
    on observations (sampling_point_id, date_trunc('day'::text, from_time));

-- Particle number size distribution, one row per bin (migration 044).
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

-- One row per import, manual or API (migration 045). See api/core/import_log.py.
create table if not exists import_log
(
    id              bigserial primary key,
    kind            varchar(10)  not null,
    endpoint        varchar(100) not null,
    username        varchar(255),
    file_name       varchar(500),
    file_size       bigint,
    status          varchar(20)  not null default 'queued',
    stage           varchar(100),
    queued_at       timestamptz  not null default now(),
    started_at      timestamptz,
    finished_at     timestamptz,
    heartbeat_at    timestamptz  not null default now(),
    rows_in_file    integer,
    rows_written    integer,
    inserted        integer,
    updated         integer,
    sampling_points text[],
    data_from       timestamp,
    data_to         timestamp,
    error           text
);

create index if not exists idx_import_log_queued_at on import_log (queued_at desc);
create index if not exists idx_import_log_open on import_log (status)
    where status in ('queued', 'running');

create index if not exists idx_obs_spoid_year
    on observations (sampling_point_id, date_trunc('year'::text, from_time));

-- UTD export (GET /api/dataflow/utd) filters on data_changed_at > last_request.
-- Partial: rows unchanged since before migration 041 are NULL and never match.
create index if not exists idx_observations_data_changed_at
    on observations (data_changed_at)
    where data_changed_at is not null;

-- ---------------------------------------------------------------------------
-- Observation change log (partitioned by year)
-- ---------------------------------------------------------------------------

create extension if not exists btree_gist;

create sequence if not exists observation_log_id_seq;

create table if not exists observation_log
(
    id                bigint       not null default nextval('observation_log_id_seq'),
    sampling_point_id varchar(100) not null,
    period            tsrange      not null,
    old_verification  integer,
    new_verification  integer,
    old_validity      integer,
    new_validity      integer,
    old_value         numeric(255, 5),
    new_value         numeric(255, 5),
    old_scaled_value  numeric(255, 5),
    new_scaled_value  numeric(255, 5),
    changed_by        text,
    change_source     text,
    changed_at        timestamp    not null default now(),
    primary key (id, changed_at)
) partition by range (changed_at);

comment on table observation_log is 'Audit log of QC state changes to observations (verification, validity, value, scaled_value), partitioned by year';
comment on column observation_log.period is 'tsrange covering min(from_time)..max(to_time) of all affected observations in the triggering statement';
comment on column observation_log.changed_by is 'JWT username from SET LOCAL app.username; NULL = system/ADACS';
comment on column observation_log.change_source is 'qc_verify | qc_validate | scaling | adacs_import | ai_flag_accept';
comment on column observation_log.old_value is 'Only populated for single-row manual value edits; NULL for bulk operations';
comment on column observation_log.new_value is 'Only populated for single-row manual value edits; NULL for bulk operations';
comment on column observation_log.old_scaled_value is 'Only populated for single-row scaled_value edits; NULL for bulk rescaling';
comment on column observation_log.new_scaled_value is 'Only populated for single-row scaled_value edits; NULL for bulk rescaling';

-- Yearly partitions (2000-2035) + default catch-all for out-of-range data
create table if not exists observation_log_default partition of observation_log default;
do $$
declare
    y integer;
begin
    for y in 2000..2035 loop
        execute format(
            'create table if not exists observation_log_%s partition of observation_log for values from (''%s-01-01'') to (''%s-01-01'')',
            y, y, y + 1
        );
    end loop;
end;
$$;

-- GiST index for range overlap queries: WHERE sampling_point_id = X AND period && tsrange(...)
create index if not exists idx_obs_log_sp_period
    on observation_log using gist (sampling_point_id, period);

-- btree index for timeline queries: WHERE sampling_point_id = X ORDER BY changed_at DESC
create index if not exists idx_obs_log_sp_changed_at
    on observation_log (sampling_point_id, changed_at desc);

-- index for admin/audit queries by source type
create index if not exists idx_obs_log_source
    on observation_log (change_source, changed_at desc);

-- ---------------------------------------------------------------------------
-- Observation change log trigger
-- ---------------------------------------------------------------------------

create or replace function trg_observation_log_fn()
    returns trigger
    language plpgsql
as
$$
declare
    v_username text;
    v_source   text;
begin
    v_username := current_setting('app.username', true);
    v_source   := current_setting('app.change_source', true);

    insert into observation_log (sampling_point_id,
                                 period,
                                 old_verification, new_verification,
                                 old_validity, new_validity,
                                 old_value, new_value,
                                 old_scaled_value, new_scaled_value,
                                 changed_by,
                                 change_source)
    select n.sampling_point_id,
           tsrange(min(n.from_time), max(n.to_time), '[)'),
           -- verification: uniform across bulk QC ops; use max() safely
           case when bool_or(n.observationverification_id is distinct from o.observationverification_id)
                    then max(o.observationverification_id) end,
           case when bool_or(n.observationverification_id is distinct from o.observationverification_id)
                    then max(n.observationverification_id) end,
           -- validity
           case when bool_or(n.observationvalidity_id is distinct from o.observationvalidity_id)
                    then max(o.observationvalidity_id) end,
           case when bool_or(n.observationvalidity_id is distinct from o.observationvalidity_id)
                    then max(n.observationvalidity_id) end,
           -- value: only meaningful for single-row manual edits, NULL for bulk ops
           case when bool_or(n.value is distinct from o.value) and count(*) = 1
                    then max(o.value) end,
           case when bool_or(n.value is distinct from o.value) and count(*) = 1
                    then max(n.value) end,
           -- scaled_value: only meaningful for single-row edits
           case when bool_or(n.scaled_value is distinct from o.scaled_value) and count(*) = 1
                    then max(o.scaled_value) end,
           case when bool_or(n.scaled_value is distinct from o.scaled_value) and count(*) = 1
                    then max(n.scaled_value) end,
           nullif(v_username, ''),
           nullif(v_source, '')
    from new_table n
             join old_table o on n.id = o.id
    where n.observationverification_id is distinct from o.observationverification_id
       or n.observationvalidity_id is distinct from o.observationvalidity_id
       or n.value is distinct from o.value
       or n.scaled_value is distinct from o.scaled_value
    group by n.sampling_point_id;

    return null;
end;
$$;

drop trigger if exists trg_observation_log on observations;
create trigger trg_observation_log
    after update
    on observations
    referencing new table as new_table old table as old_table
    for each statement
execute function trg_observation_log_fn();

-- ---------------------------------------------------------------------------
-- Sampling point log (manual narrative log per sampling point)
-- ---------------------------------------------------------------------------

create table if not exists sampling_point_log
(
    id                bigserial primary key,
    sampling_point_id varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    type              varchar(50)  not null default 'manual',
    comment           text         not null,
    created_at        timestamptz  not null default now(),
    created_date      date         not null default current_date,
    created_by        varchar(250),
    period_from       timestamp    not null,
    period_to         timestamp    not null
);

comment on table sampling_point_log is 'Manual narrative log per sampling point. Equivalent to Oracle AQTL_TIMESERIESLOG.';
comment on column sampling_point_log.type is '''manual'' = management entry, ''daily_check'' = operator daily check, ''migration'' = imported from Oracle';
comment on column sampling_point_log.created_date is 'Calendar date of entry (from created_at, stored explicitly for indexing since timestamptz::date is non-immutable)';
comment on column sampling_point_log.period_from is 'Start of the period this log entry covers (required)';
comment on column sampling_point_log.period_to is 'End of the period this log entry covers (required)';

create index if not exists idx_spl_spid
    on sampling_point_log (sampling_point_id);

create index if not exists idx_spl_spid_created
    on sampling_point_log (sampling_point_id, created_at desc);

create unique index if not exists uq_spl_daily_check_per_day
    on sampling_point_log (sampling_point_id, created_date)
    where type = 'daily_check';

-- ---------------------------------------------------------------------------
-- Scaling, calculated, and converted series
-- ---------------------------------------------------------------------------

create table if not exists scaling_points
(
    id                bigserial primary key,
    sampling_point_id varchar(100)    not null
        references sampling_points
            on update cascade on delete cascade,
    zero_point        numeric(255, 5) not null,
    span_value        numeric(255, 5) not null,
    gas_concentration numeric(255, 5) not null,
    timestamp         timestamp(6)    not null,
    createdby         varchar(255)    not null,
    constraint un_scaling_points_oc_id_timestamp
        unique (sampling_point_id, timestamp)
);

comment on table scaling_points is 'Calibration points for instrument rescaling';

create table if not exists calculated_series
(
    id        bigserial primary key,
    "primary" varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    secondary varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    result    varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    operator  char         not null,
    constraint un_cs_p_s_r
        unique ("primary", secondary, result)
);

comment on table calculated_series is 'Derived measurements from mathematical operations';

create table if not exists converted_series
(
    id                bigserial primary key,
    sampling_point_id varchar(100)    not null unique
        references sampling_points
            on update cascade on delete cascade,
    source            varchar(100)    not null
        references eea_concentrations
            on update cascade on delete cascade,
    target            varchar(100)    not null
        references eea_concentrations
            on update cascade on delete cascade,
    factor            numeric(255, 3) not null,
    createdby         varchar(255)    not null
);

comment on table converted_series is 'Unit conversion factors per sampling point';

-- ---------------------------------------------------------------------------
-- Autovalidated series
-- ---------------------------------------------------------------------------

create table if not exists autovalidated_series
(
    id           serial primary key,
    pollutant_id integer              not null unique
        references eea_pollutants
            on update cascade on delete cascade,
    max          double precision     not null,
    min          double precision     not null,
    rep          integer              not null,
    enabled      boolean default true not null
);

comment on table autovalidated_series is 'QC rules: min/max thresholds and repetition detection';
comment on column autovalidated_series.pollutant_id is 'FK to eea_pollutants.id (numeric)';

-- ---------------------------------------------------------------------------
-- Zones
-- ---------------------------------------------------------------------------

create table if not exists zones
(
    id                 varchar(100) not null primary key,
    zone_national_code varchar(100) not null,
    name               varchar(254) not null,
    geom             geometry     not null
        constraint enforce_dims_geom
            check (st_ndims(geom) = 2)
        constraint enforce_srid_geom
            check (st_srid(geom) = 4326),
    zone_area          numeric      not null,
    zone_category_id   varchar(100)
        references eea_zonecategory
            on update cascade,
    zone_type_id     varchar(100)
        references eea_zonetypes
            on update cascade
);

comment on table zones is 'v4.502 zones. Reports as ZoneGeometry (ZGE) and feeds AssessmentRegimeZone (ARZ).';
comment on column zones.id is 'AQR3 ARZ_03 / ZGE_02 ZoneId';
comment on column zones.zone_national_code is 'AQR3 ARZ_04 ZoneNationalCode';
comment on column zones.name is 'AQR3 ARZ_08 ZoneName';
comment on column zones.zone_area is 'AQR3 ARZ_05 ZoneArea (km2)';

create index if not exists zones_geom_gist
    on zones using gist (geom);

-- ---------------------------------------------------------------------------
-- Assessment regimes
-- ---------------------------------------------------------------------------

create table if not exists assessment_regimes
(
    id                                 varchar(100) not null primary key,
    fixed_measurement_reduction        varchar(1) default 'N'
        constraint assessment_regimes_fixed_measurement_reduction_yna
            check (fixed_measurement_reduction in ('Y', 'N', 'X')),
    zone_resident_population_year      integer,
    zone_resident_population           integer,
    classification_year                integer,
    postponement_year                  integer,
    classification_document_id         varchar(255),
    assessment_threshold_exceedance_id varchar(100)
        references eea_assessmentthresholdexceedances
            on update cascade,
    pollutant_id                       integer      not null
        references eea_pollutants
            on update cascade on delete cascade,
    protection_target_id               varchar(100)
        references eea_protectiontargets
            on update cascade,
    objective_type_id                  varchar(100)
        references eea_objectivetypes
            on update cascade,
    reporting_metric_id                varchar(100)
        references eea_reportingmetrics
            on update cascade,
    zone_id                            varchar(100)
        references zones
            on update cascade on delete cascade
);

comment on table assessment_regimes is 'v4.502 AQR3 AssessmentRegimeZone (ARZ)';
comment on column assessment_regimes.id is 'AQR3 ARZ_02 AssessmentRegimeId. Mandatory format: ARE_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<ClassificationYear>_<idx>';
comment on column assessment_regimes.postponement_year is 'AQR3 ARZ_14 PostponementYear';
comment on column assessment_regimes.fixed_measurement_reduction is 'AQR3 ARZ_15 FixedMeasurementReduction: Y, N or X (not applicable).';
comment on column assessment_regimes.classification_document_id is 'AQR3 ARZ_19 ClassificationDocumentId';
comment on column assessment_regimes.pollutant_id is 'FK to eea_pollutants.id (numeric)';

-- ---------------------------------------------------------------------------
-- Spatial representativeness (AQR3 SRS / SRI / SRE)
--
-- These were previously created only by the NILU-only sql/migrate_airquis.py,
-- so the spatialrepresentativeness module and its exports failed on a fresh
-- install. They belong in the core schema.
-- ---------------------------------------------------------------------------

-- One row per SRS application (SRS_03), the key the cells (SRI) and the GeoTIFF
-- (SRE) belong to. srs_id (SRS_02) names the area and is shared by up to one row
-- per application; CAM_16 links to it. Migration 029 turned the table round from
-- the old shape, keyed on the SRSId, which allowed one application per area.
create table if not exists spatial_representativeness
(
    srs_application_id                      varchar(100) not null primary key,
    srs_application                         varchar(100),
    representativeness_assessment_method_id varchar(255),
    result_encoding_id                      varchar(100)
        references eea_resultencoding
            on update cascade,
    created_at                              timestamp default CURRENT_TIMESTAMP,
    srs_id                                  varchar(100) not null,
    constraint spatial_representativeness_srs_id_application_key
        unique (srs_id, srs_application)
);

comment on table spatial_representativeness is 'AQR3 SRS SpatialRepresentativeness. One row per SRS application: a use (SPO representativeness or exceedance extent) of an area, which CAM_16 links to by its SRSId.';
comment on column spatial_representativeness.srs_id is 'AQR3 SRS_02 SRSId. Names the area; up to one row per SRS_04 application shares it. CAM_16 points here.';
comment on column spatial_representativeness.srs_application_id is 'AQR3 SRS_03 SRSApplicationId. The key: SRI and SRE rows belong to it.';
comment on column spatial_representativeness.srs_application is 'AQR3 SRS_04 SRSApplication -> eea_srapplication (spo_sr | exc_sr)';
comment on column spatial_representativeness.result_encoding_id is 'AQR3 SRS_05 ResultEncoding -> eea_resultencoding: inline (SRI cells) or external (an SRE GeoTIFF)';
comment on column spatial_representativeness.representativeness_assessment_method_id is 'AQR3 SRS_06 RepresentativenessAssessmentMethodId. The model/OBE that defined the area -> models.id, checked by the API.';

create table if not exists srs_inline
(
    id                 serial primary key,
    srs_application_id varchar(100)
        constraint srs_inline_srs_application_id_fkey references spatial_representativeness
            on update cascade on delete cascade,
    x                  bigint,
    y                  bigint,
    spatial_resolution integer
);

comment on table srs_inline is 'AQR3 SRI. Grid cells of an SR application''s area.';
comment on column srs_inline.srs_application_id is 'AQR3 SRI_02 SRSApplicationId';
comment on column srs_inline.x is 'AQR3 SRI_03. EPSG:3035 easting, snapped to spatial_resolution.';
comment on column srs_inline.y is 'AQR3 SRI_04. EPSG:3035 northing, snapped to spatial_resolution.';
comment on column srs_inline.spatial_resolution is 'AQR3 SRI_05 SpatialResolution in metres (10 | 100 | 1000 | 10000)';

create index if not exists idx_srs_inline_sr
    on srs_inline (srs_application_id);

create table if not exists srs_external
(
    srs_application_id varchar(100) not null
        constraint srs_external_srs_application_id_fkey references spatial_representativeness
            on update cascade on delete cascade,
    spatial_resolution integer,
    geotiff_attachment varchar(250),
    primary key (srs_application_id)
);

comment on table srs_external is 'AQR3 SRE. SR area supplied as an attached GEOTIFF instead of inline grid cells.';
comment on column srs_external.srs_application_id is 'AQR3 SRE_02 SRSApplicationId';
comment on column srs_external.geotiff_attachment is 'AQR3 SRE_04 GeoTiffAttachment. The filename of the GeoTIFF uploaded to Reportnet3; varchar(250) per the online guide.';

create table if not exists srs_uploads
(
    token              varchar(32)  not null primary key,
    filename           varchar(255) not null,
    point_count        integer      not null,
    fill_resolution    integer,
    uploaded_at        timestamp    not null default current_timestamp
);

comment on table srs_uploads is 'A spatial file parsed for a Spatial representativeness area and not yet saved. Its points are in srs_upload_points; a save consumes it, and parse deletes those older than a day.';
comment on column srs_uploads.fill_resolution is 'The cell size, in metres, that the file''s polygons and lines were filled with; NULL when it held only points or a raster. A save at another resolution must parse the file again.';

create table if not exists srs_upload_points
(
    token varchar(32)       not null
        references srs_uploads (token) on delete cascade,
    x     double precision  not null,
    y     double precision  not null
);

comment on table srs_upload_points is 'The points of an srs_uploads file, in EPSG:3035 and not yet snapped: the resolution is the record''s, chosen when it is saved.';

create index if not exists idx_srs_upload_points_token
    on srs_upload_points (token);

-- ---------------------------------------------------------------------------
-- Assessment data
-- ---------------------------------------------------------------------------

create table if not exists assessmentdata
(
    id                           varchar(100) not null primary key,
    assessment_regime_id         varchar(100) not null
        references assessment_regimes
            on update cascade on delete cascade,
    -- AQR3 CAM_05 spans two tables, so it is stored as two nullable foreign keys and
    -- read through one generated column. Both still cascade on delete, which is what a
    -- validating trigger over a single free-text column could not do.
    sampling_point_id            varchar(100)
        constraint assessmentdata_sampling_point_fkey references sampling_points
            on update cascade on delete cascade,
    -- The foreign key to `models` is added after that table is created, further down
    -- this file; it cannot be inline because assessmentdata is declared first.
    model_id                     varchar(100),
    assessmentlocal_id           varchar(100)
        generated always as (coalesce(sampling_point_id, model_id)) stored,
    assessmenttype               varchar(100) not null
        references eea_assessmenttypes
            on update cascade on delete cascade,
    assessmentmethodedescription varchar(500),
    from_time                    timestamp,
    to_time                      timestamp,
    constraint assessmentdata_one_method
        check (num_nonnulls(sampling_point_id, model_id) = 1),
    constraint assessmentdata_period_ordered
        check (to_time is null or from_time is null or to_time > from_time)
);

comment on column assessmentdata.sampling_point_id is 'AQR3 CAM_05 when the regime is assessed by measurement. Exactly one of this and model_id is set; assessmentlocal_id is generated from the pair.';
comment on column assessmentdata.model_id is 'AQR3 CAM_05 when the regime is assessed by a model or objective estimation (models.id, MOD_ or OBE_). Exactly one of this and sampling_point_id is set.';
comment on column assessmentdata.assessmentlocal_id is 'AQR3 CAM_05 AssessmentMethodId, generated from sampling_point_id / model_id so every reader sees one column regardless of which kind of method it is.';
comment on column assessmentdata.from_time is 'When this method started assessing this regime. NULL means unbounded. Deliberately NOT derived from assessment_regimes.classification_year, which is when the zone classification was made rather than a validity window.';
comment on column assessmentdata.to_time is 'When this method stopped assessing this regime. NULL means still current. Close a link rather than deleting it, so recalculating an earlier reporting year still reproduces what was submitted for it.';

-- One link per regime, method and period. Coalesced because NULLs are distinct in a
-- plain unique index and UNIQUE NULLS NOT DISTINCT needs PG15.
create unique index if not exists assessmentdata_regime_method_period_uq
    on assessmentdata (assessment_regime_id, assessmentlocal_id,
                       coalesce(from_time, '-infinity'::timestamp));

-- ---------------------------------------------------------------------------
-- Attainments
-- ---------------------------------------------------------------------------

create table if not exists attainments
(
    id                   varchar(100) not null primary key,
    name                 varchar(100) not null,
    assessment_regime_id varchar(100) not null
        references assessment_regimes
            on update cascade on delete cascade,
    comment              varchar(500)
);

-- ---------------------------------------------------------------------------
-- Exceedance descriptions
-- ---------------------------------------------------------------------------

create table if not exists exceedancedescriptions
(
    id                            varchar(100) not null primary key,
    attainment_id                 varchar(100) not null
        references attainments
            on update cascade on delete cascade,
    exceedances                   boolean      not null,
    excedance_type                integer      not null
        references eea_exceedancetype,
    max_value                     numeric      not null,
    adjustment_type               varchar(100)
        references eea_adjustmenttypes,
    surface_area                  numeric,
    exposed_population            integer,
    population_reference_year     integer,
    vegetation_area               numeric,
    area_classification           varchar(100)
        references eea_areaclassifications
            on update cascade on delete cascade,
    exceedance_reason             varchar(100)
        references eea_exceedancereason,
    other_exceedance_reason       varchar(500),
    exceedancedescription_element integer      not null
        references eea_exceedancedescription
            on update cascade on delete cascade,
    adjustment_source             varchar(100)
        references eea_adjustmentsourcetype
            on update cascade on delete cascade,
    constraint if_exceed_rea_is_other_then_other_exceed_rea_is_not_null
        check ((NOT ((exceedance_reason)::text = 'other'::text)) OR (other_exceedance_reason IS NOT NULL)),
    constraint if_exceedances_then_area_classification_is_not_null
        check ((NOT exceedances) OR (area_classification IS NOT NULL)),
    constraint if_exceedances_then_exceedance_reason_is_not_null
        check ((NOT exceedances) OR (exceedance_reason IS NOT NULL)),
    constraint if_exceedances_then_exposed_population_is_not_null
        check ((NOT exceedances) OR (exposed_population IS NOT NULL)),
    constraint if_exceedances_then_population_reference_year_is_not_null
        check ((NOT exceedances) OR (population_reference_year IS NOT NULL)),
    constraint if_exceedances_then_adjustment_type_is_not_null
        check ((NOT exceedances) OR (adjustment_type IS NOT NULL)),
    constraint if_exceedances_then_surface_area_is_not_null
        check ((NOT exceedances) OR (surface_area IS NOT NULL))
);

-- ---------------------------------------------------------------------------
-- Exceeding methods
-- ---------------------------------------------------------------------------

create table if not exists exceedingmethods
(
    id                       varchar(100) not null primary key,
    exceedancedescription_id varchar(100) not null
        references exceedancedescriptions
            on update cascade on delete cascade,
    assessmentdata_id        varchar(100) not null
        references assessmentdata
            on update cascade on delete cascade,
    constraint exceedingmethods_unique
        unique (exceedancedescription_id, assessmentdata_id)
);

-- ---------------------------------------------------------------------------
-- Directives
-- ---------------------------------------------------------------------------

create table if not exists directives
(
    pollutant_id    integer not null
        references eea_pollutants
            on update cascade on delete cascade,
    pollutant       text    not null,
    mean_type       integer not null,
    limitvalue_type integer not null,
    valid_from_year integer not null,
    value           numeric,
    count           integer,
    vegetaion_value numeric,
    eco_value       integer,
    reportingmetric text,
    objectivetype   text
);

comment on column directives.pollutant_id is 'FK to eea_pollutants.id (numeric)';

-- ---------------------------------------------------------------------------
-- Statistics
-- ---------------------------------------------------------------------------

create table if not exists statistics
(
    pollutant_id           integer               not null
        references eea_pollutants
            on update cascade on delete cascade,
    aggregation_process_id varchar(100)          not null
        references eea_aggregationprocess
            on update cascade on delete cascade,
    directive_2008_50      boolean default false not null,
    directive_2024_2881    boolean default false not null
);

comment on column statistics.pollutant_id is 'FK to eea_pollutants.id (numeric)';

-- ---------------------------------------------------------------------------
-- Air Quality Index (AQI)
-- ---------------------------------------------------------------------------

create table if not exists aqi
(
    calculation_type text         not null
        constraint aqi_calculation_type_check
            check (calculation_type = ANY (ARRAY ['EEA'::text, 'LOCAL'::text])),
    level            integer      not null,
    description      text         not null,
    color            text         not null,
    range            numrange     not null,
    pollutant_id     integer      not null
        references eea_pollutants
            on update cascade on delete cascade,
    timestep         varchar(100) not null
        references eea_times
            on update cascade on delete cascade,
    primary key (pollutant_id, level, timestep, calculation_type)
);

comment on column aqi.pollutant_id is 'FK to eea_pollutants.id (numeric)';

create index if not exists aqi_range_idx
    on aqi using gist (range);

create index if not exists aqi_pollutant_timestep_idx
    on aqi (pollutant_id, timestep, calculation_type);

-- ---------------------------------------------------------------------------
-- Notifications
-- ---------------------------------------------------------------------------

create table if not exists notifications
(
    name    text                 not null primary key,
    emails  text                 not null,
    enabled boolean default true not null
);

create table if not exists notifications_runs
(
    id                   serial primary key,
    run_timestamp        timestamp with time zone default now() not null,
    missing_data_count   integer                                not null,
    notifications_sent   integer                                not null,
    notifications_failed integer                                not null,
    smtp_server          text,
    execution_time_ms    integer,
    status               text                                   not null,
    error_message        text,
    details              jsonb
);

create index if not exists idx_notifications_runs_timestamp
    on notifications_runs (run_timestamp);

create index if not exists idx_notifications_runs_status
    on notifications_runs (status);

create table if not exists notifications_samplingpoints
(
    notification_id   text         not null
        references notifications
            on update cascade on delete cascade,
    sampling_point_id varchar(100) not null
        references sampling_points
            on update cascade on delete cascade,
    primary key (sampling_point_id, notification_id)
);

-- ---------------------------------------------------------------------------
-- Models / objective estimation (AQR3 MOE, MRI, MRE)
-- ---------------------------------------------------------------------------

create table if not exists models
(
    id                          varchar(100) not null primary key,
    data_aggregation_process_id varchar(100) not null
        references eea_aggregationprocess
            on update cascade,
    assessment_method_name      varchar(150),
    pollutant_id                integer
        references eea_pollutants
            on update cascade,
    result_encoding_id          varchar(100)
        references eea_resultencoding
            on update cascade,
    method_application_id       varchar(100)
        references eea_modelapplication
            on update cascade,
    generic_mqi                 numeric(5, 2),
    data_quality_document_id    varchar(255)
        references documents
            on update cascade,
    method_document_id          varchar(255)
        references documents
            on update cascade,
    constraint models_id_prefix
        check (id like 'MOD\_%' or id like 'OBE\_%')
);

comment on table models is 'AQR3 MOE ModelObjectiveEstimation. A model or objective-estimation application.';
comment on column models.id is 'AQR3 MOE_02 AssessmentMethodId. Mandatory format: MOD_<specific> or OBE_<specific>.';
comment on column models.data_aggregation_process_id is 'AQR3 MOE_03 DataAggregationProcessId';
comment on column models.assessment_method_name is 'AQR3 MOE_04 AssessmentMethodName';
comment on column models.result_encoding_id is 'AQR3 MOE_06 ResultEncoding — inline (moe_result_inline) or external (moe_result_external)';
comment on column models.method_application_id is 'AQR3 MOE_07 MethodApplication';
comment on column models.generic_mqi is 'AQR3 MOE_08 GenericMQI (modelling quality indicator)';

-- assessmentdata.model_id is declared above, before this table exists, so its foreign
-- key is attached here. AQR3 CAM_05 spans sampling points and models, and a regime
-- assessed by modelling has no compliance row without it.
do $$
begin
    if not exists (select 1 from pg_constraint where conname = 'assessmentdata_model_fkey') then
        alter table assessmentdata
            add constraint assessmentdata_model_fkey
            foreign key (model_id) references models
            on update cascade on delete cascade;
    end if;
end $$;

-- Gridded model results. Highest-volume table in the schema: a national 100 m
-- grid at hourly resolution runs to billions of rows, so it is range-partitioned
-- by year and carries no per-row FKs (integrity is enforced at ingest).
create table if not exists moe_result_inline
(
    assessment_method_id        varchar(100) not null,
    start_time                  timestamp    not null,
    data_aggregation_process_id varchar(100) not null,
    x                           bigint       not null,
    y                           bigint       not null,
    pollutant_id                integer,
    end_time                    timestamp,
    value                       numeric(10, 2),
    unit_id                     varchar(100),
    validity_id                 integer,
    spatial_resolution          integer,
    result_time                 timestamp,
    primary key (assessment_method_id, start_time, data_aggregation_process_id, x, y)
) partition by range (start_time);

comment on table moe_result_inline is 'AQR3 MRI MOEResultInline. X/Y are EEA INSPIRE grid coordinates in EPSG:3035, snapped to spatial_resolution.';
comment on column moe_result_inline.x is 'AQR3 MRI_05. EPSG:3035 easting.';
comment on column moe_result_inline.y is 'AQR3 MRI_06. EPSG:3035 northing.';
comment on column moe_result_inline.spatial_resolution is 'AQR3 MRI_12 SpatialResolution in metres (10 | 100 | 1000 | 10000)';

create table if not exists moe_result_inline_default
    partition of moe_result_inline default;

do
$$
    declare
        y integer;
    begin
        for y in 2000..2035
            loop
                execute format(
                        'create table if not exists moe_result_inline_%s partition of moe_result_inline for values from (''%s-01-01'') to (''%s-01-01'')',
                        y, y, y + 1);
            end loop;
    end
$$;

create index if not exists idx_mri_method_start
    on moe_result_inline (assessment_method_id, start_time);

create table if not exists moe_result_external
(
    assessment_method_id        varchar(100) not null
        references models
            on update cascade on delete cascade,
    start_time                  timestamp    not null,
    data_aggregation_process_id varchar(100) not null
        references eea_aggregationprocess
            on update cascade,
    pollutant_id                integer
        references eea_pollutants
            on update cascade,
    end_time                    timestamp,
    unit_id                     varchar(100)
        references eea_concentrations
            on update cascade,
    validity_id                 integer
        references eea_observationvalidity
            on update cascade,
    spatial_resolution          integer,
    result_time                 timestamp,
    geotiff_attachment          varchar(250),
    primary key (assessment_method_id, start_time, data_aggregation_process_id)
);

comment on table moe_result_external is 'AQR3 MRE MOEResultExternal. Gridded model results supplied as an attached GEOTIFF.';
comment on column moe_result_external.geotiff_attachment is 'AQR3 MRE_11 GeoTiffAttachment. The filename of the GeoTIFF uploaded to Reportnet3; varchar(250) per the online guide.';

-- ---------------------------------------------------------------------------
-- Pollution level adjustment (AQR3 ADJ)
-- ---------------------------------------------------------------------------

create table if not exists pollution_level_adjustment
(
    attainment_id                   varchar(100) not null,
    adjustment_source_id            varchar(100) not null
        references eea_adjustmentsourcetype
            on update cascade,
    adjustment_assessment_method_id varchar(100),
    adjustment_document_id          varchar(255)
        references documents
            on update cascade,
    primary key (attainment_id, adjustment_source_id)
);

comment on table pollution_level_adjustment is 'AQR3 ADJ. Deductions for natural sources or winter salting/sanding, per attainment situation.';
comment on column pollution_level_adjustment.attainment_id is 'AQR3 ADJ_02 AttainmentId — matches compliance_assessment_method.attainment_id';
comment on column pollution_level_adjustment.adjustment_source_id is 'AQR3 ADJ_03 AdjustmentSource';

-- ---------------------------------------------------------------------------
-- Compliance assessment method (AQR3 CAM)
-- ---------------------------------------------------------------------------

create table if not exists compliance_assessment_method
(
    reporting_year              integer      not null,
    assessment_regime_id        varchar(100) not null
        references assessment_regimes
            on update cascade on delete cascade,
    data_aggregation_process_id varchar(100) not null
        references eea_aggregationprocess
            on update cascade,
    assessment_method_id        varchar(100) not null,
    pollutant_id                integer
        references eea_pollutants
            on update cascade,
    assessment_type_id          varchar(100)
        references eea_assessmenttypes
            on update cascade,
    -- CAM_08 and CAM_14: Y, N or X (not applicable), NULL unknown -- migration 036.
    is_exceedance               varchar(1)
        constraint compliance_assessment_method_is_exceedance_yna
            check (is_exceedance in ('Y', 'N', 'X')),
    data_coverage               numeric(5, 2),
    pollution_level             numeric(10, 3),
    pollution_level_adjusted    numeric(10, 3),
    relative_uncertainty_limit  numeric(10, 2),
    assessment_mqi              numeric(5, 2),
    correction_flag             varchar(1)
        constraint compliance_assessment_method_correction_flag_yna
            check (correction_flag in ('Y', 'N', 'X')),
    attainment_id               varchar(100),
    attainment_index            integer default 1 not null
        constraint cam_attainment_index_range check (attainment_index between 1 and 99),
    srs_id                      varchar(255),
    preliminary_reason_id       varchar(100)
        references eea_exceedancereason
            on update cascade,
    deletion                    boolean default false not null,
    calculated_at               timestamp default CURRENT_TIMESTAMP,
    primary key (reporting_year, assessment_regime_id, data_aggregation_process_id, assessment_method_id)
);

comment on table compliance_assessment_method is 'AQR3 CAM. Persisted yearly compliance results, regenerated by the exceedance/attainment calculation.';
comment on column compliance_assessment_method.assessment_method_id is 'AQR3 CAM_05. Either a sampling_points.id (measurement) or a models.id (model/OBE) — deliberately not a FK, since it spans both.';
comment on column compliance_assessment_method.attainment_id is 'AQR3 CAM_15 AttainmentId. Mandatory format: ATT_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<ReportingYear>_<idx>. Derived from this row''s assessment_regime_id, which carries the same five components: one attainment per regime per reporting year, shared by every assessment method assessing it, with attainment_index as the trailing <idx>.';
comment on column compliance_assessment_method.attainment_index is 'AQR3 CAM_15 ordering index (1-99). The operator''s, never restated by a recalculation: the guide gives one attainment per zone/assessment regime unless an exceedance covers only part of the zone, or different exceedances have different causes. Raise it to split a regime into more than one compliance situation.';
comment on column compliance_assessment_method.srs_id is 'AQR3 CAM_16 SRSId. Entered, not derived. Matches spatial_representativeness.srs_id, which is not unique (one row per application), so the API checks it rather than a foreign key.';
comment on column compliance_assessment_method.deletion is 'AQR3 CAM_18 Deletion — flags a previously reported row for withdrawal.';

create index if not exists idx_cam_year
    on compliance_assessment_method (reporting_year);
create index if not exists idx_cam_attainment
    on compliance_assessment_method (attainment_id);

-- ---------------------------------------------------------------------------
-- Operations: failed sign-ins (api/core/signin_limit.py), refreshes of the pre-aggregated
-- views, and which series have stopped delivering. See migration 049.
-- ---------------------------------------------------------------------------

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

-- ---------------------------------------------------------------------------
-- Schema version tracking
-- ---------------------------------------------------------------------------

create table if not exists schema_version
(
    version     varchar(20) not null primary key,
    description text,
    applied_at  timestamp default CURRENT_TIMESTAMP
);

-- ===========================================================================
-- Functions
-- ===========================================================================

-- Trigger: owns touched (row last written, by anything) and data_changed_at
-- (value, scaled_value or validity last changed; a supplied value is kept on
-- INSERT, e.g. the v3 touched passed by the v3 -> v4 migrator). No code sets them.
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

-- Trigger: prevent changes to verified observations
create or replace function raven_observations_check_verification() returns trigger
    language plpgsql
as
$$
BEGIN
    IF OLD.observationverification_id = 1 AND (OLD.value <> NEW.value OR OLD.observationvalidity_id <> NEW.observationvalidity_id)
    THEN
        RAISE EXCEPTION 'Cannot change data when verification flag is set to 1 (verified)';
    END IF;
    RETURN NEW;
END;
$$;

-- Trigger: keep a sampling point's data range (data_from_time/data_to_time) on
-- observation insert. The active period (from_time/to_time) belongs to the user: only
-- an empty from_time is filled, as the default LocationBegin. See migration 043.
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

-- Trigger: limit notification_runs rows to prevent unbounded growth
create or replace function raven_limit_notification_runs() returns trigger
    language plpgsql
as
$$
BEGIN
    DELETE FROM notifications_runs
    WHERE id NOT IN (
        SELECT id FROM notifications_runs
        ORDER BY run_timestamp DESC
        LIMIT 1000
    );
    RETURN NULL;
END;
$$;

-- Scaling function (single calibration point)
create or replace function raven_scale_value(zero double precision, span double precision, gas double precision,
                                             value double precision) returns double precision
    language plpgsql
as
$$
BEGIN
    RETURN ROUND(((gas / (span - zero)) * (value - zero))::numeric, 3);
END;
$$;

-- Scaling function (interpolated between two calibration points)
create or replace function raven_scale_value(prev_zero double precision, prev_span double precision,
                                             prev_gas double precision, prev_timestamp timestamp without time zone,
                                             next_zero double precision, next_span double precision,
                                             next_gas double precision, next_timestamp timestamp without time zone,
                                             value double precision,
                                             value_timestamp timestamp without time zone) returns double precision
    language plpgsql
as
$$
DECLARE
    prev_epoch       DOUBLE PRECISION;
    next_epoch       DOUBLE PRECISION;
    value_epoch      DOUBLE PRECISION;
    zero_diff        DOUBLE PRECISION;
    epoch_diff       DOUBLE PRECISION;
    epoch_value_diff DOUBLE PRECISION;
    span_diff        DOUBLE PRECISION;
    zero             DOUBLE PRECISION;
    span             DOUBLE PRECISION;
BEGIN
    prev_epoch = extract(epoch from prev_timestamp);
    next_epoch = extract(epoch from next_timestamp);
    value_epoch = extract(epoch from value_timestamp);

    zero_diff = next_zero - prev_zero;
    epoch_diff = next_epoch - prev_epoch;
    epoch_value_diff = value_epoch - prev_epoch;
    span_diff = next_span - prev_span;

    zero = prev_zero + (zero_diff / epoch_diff) * epoch_value_diff;
    span = prev_span + (span_diff / epoch_diff) * epoch_value_diff;

    RETURN raven_scale_value(zero, span, prev_gas, value);
END;
$$;

-- ===========================================================================
-- Triggers
-- ===========================================================================

create trigger raven_observations_set_timestamp_trigger
    before insert or update
    on observations
    for each row
execute procedure raven_observations_set_timestamp();

create trigger raven_observations_check_verification_trigger
    before update
    on observations
    for each row
execute procedure raven_observations_check_verification();

create trigger raven_timeserie_update_time_trigger
    after insert
    on observations
    for each row
execute procedure raven_timeserie_update_time();

create trigger raven_observations_pnsd_set_timestamp_trigger
    before insert or update
    on observations_pnsd
    for each row
execute procedure raven_observations_pnsd_set_timestamp();

create trigger raven_observations_pnsd_update_time_trigger
    after insert or update
    on observations_pnsd
    for each row
execute procedure raven_timeserie_update_time();

create trigger limit_notification_runs_trigger
    after insert
    on notifications_runs
    for each row
execute procedure raven_limit_notification_runs();

-- Plugin registry: tracks installed plugins and their configuration
CREATE TABLE IF NOT EXISTS plugin_registry (
    id               VARCHAR PRIMARY KEY,
    name             VARCHAR NOT NULL,
    version          VARCHAR,
    description      TEXT,
    enabled          BOOLEAN NOT NULL DEFAULT TRUE,
    config           JSONB NOT NULL DEFAULT '{}',
    restart_required BOOLEAN NOT NULL DEFAULT FALSE,
    installed_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ===========================================================================
-- Pre-aggregates and sampling point groups (migration 025)
--
-- Statistics, Exceedances and compliance read observations through these
-- materialized views. raven_refresh_aggregates() -- called by cron/refresh_views.py
-- and Misc -> Pre-aggregation -- refreshes them CONCURRENTLY, which needs the
-- unique index each one carries. Same DDL as migration 025 and
-- sql/pre_aggregates.sql.
-- ===========================================================================

CREATE INDEX IF NOT EXISTS idx_obs_spoid_day ON public.observations USING btree (sampling_point_id, date_trunc('day'::text, from_time));

------------------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_obs_spoid_year ON public.observations USING btree (sampling_point_id, date_trunc('year'::text, from_time));

------------------------------------------------------------------------------------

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

------------------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.raven_refresh_aggregates() RETURNS void
    LANGUAGE plpgsql
    AS $$
begin
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_year;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_aot40f;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_aot40v;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_winter_season;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_summer_year;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_winter_year;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_day;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_day_8hmax;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_year_hour;
    REFRESH MATERIALIZED VIEW CONCURRENTLY observations_year_day;
end
$$;

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_year AS
 SELECT yearly.sampling_point_id,
    yearly.timestep,
    yearly."time",
    yearly.val,
    yearly.min,
    yearly.max,
    yearly.count_all,
    yearly.count_valid,
    yearly.count_verified,
    public.raven_coverage(yearly."time", (yearly.count_valid)::integer, yearly.timestep, 'year'::text) AS cov,
    now() AS created
   FROM ( WITH timeseries AS (
                 SELECT s.id AS sampling_point_id,
                    t_1.timestep
                   FROM public.sampling_points s,
                    public.eea_times t_1
                  WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
                )
         SELECT hourly.sampling_point_id,
            t.timestep,
            date_trunc('year'::text, hourly.datetime) AS "time",
            avg(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN hourly.val
                    ELSE NULL::numeric
                END) AS val,
            min(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN hourly.val
                    ELSE NULL::numeric
                END) AS min,
            max(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN hourly.val
                    ELSE NULL::numeric
                END) AS max,
            count(*) AS count_all,
            count(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN 1
                    ELSE NULL::integer
                END) AS count_valid,
            count(
                CASE
                    WHEN (hourly.count_verified = hourly.count_all) THEN 1
                    ELSE 0
                END) AS count_verified
           FROM ( SELECT observations.sampling_point_id,
                    date_trunc('hour'::text, observations.from_time) AS datetime,
                    round(avg(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS val,
                    (count(observations.value))::integer AS count_all,
                    (count(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)))::integer AS count_valid,
                    (count(*) FILTER (WHERE (observations.observationverification_id = 1)))::integer AS count_verified
                   FROM public.observations
                  GROUP BY observations.sampling_point_id, (date_trunc('hour'::text, observations.from_time))) hourly,
            timeseries t
          WHERE ((hourly.sampling_point_id)::text = (t.sampling_point_id)::text)
          GROUP BY hourly.sampling_point_id, (date_trunc('year'::text, hourly.datetime)), t.timestep) yearly
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_year_sampling_point_id_time_idx
    ON public.observations_year (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_aot40f AS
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

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_aot40v AS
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

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_winter_season AS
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

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_summer_year AS
 WITH timeseries AS (
         SELECT s.id AS sampling_point_id,
            t_1.timestep
           FROM public.sampling_points s,
            public.eea_times t_1
          WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
        )
 SELECT a.sampling_point_id,
    a."time",
    a.val,
    a.min,
    a.max,
    a.count_all,
    a.count_valid,
    a.count_verified,
    public.raven_coverage(a."time", a.count_valid, t.timestep, 'summeryear'::text) AS cov,
    now() AS created
   FROM ( SELECT observations.sampling_point_id,
            date_trunc('year'::text, observations.from_time) AS "time",
            round(avg(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS val,
            round(min(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS min,
            round(max(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS max,
            (count(observations.value))::integer AS count_all,
            (count(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)))::integer AS count_valid,
            (count(*) FILTER (WHERE (observations.observationverification_id = 1)))::integer AS count_verified
           FROM public.observations
          WHERE (to_char(observations.from_time, 'MM'::text) = ANY (ARRAY['04'::text, '05'::text, '06'::text, '07'::text, '08'::text, '09'::text]))
          GROUP BY observations.sampling_point_id, (date_trunc('year'::text, observations.from_time))) a,
    timeseries t
  WHERE ((a.sampling_point_id)::text = (t.sampling_point_id)::text)
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_summer_year_sampling_point_id_time_idx
    ON public.observations_summer_year (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_winter_year AS
 WITH timeseries AS (
         SELECT s.id AS sampling_point_id,
            t_1.timestep
           FROM public.sampling_points s,
            public.eea_times t_1
          WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
        )
 SELECT a.sampling_point_id,
    a."time",
    a.val,
    a.min,
    a.max,
    a.count_all,
    a.count_valid,
    a.count_verified,
    public.raven_coverage(a."time", a.count_valid, t.timestep, 'winteryear'::text) AS cov,
    now() AS created
   FROM ( SELECT observations.sampling_point_id,
            date_trunc('year'::text, observations.from_time) AS "time",
            round(avg(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS val,
            round(min(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS min,
            round(max(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS max,
            (count(observations.value))::integer AS count_all,
            (count(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)))::integer AS count_valid,
            (count(*) FILTER (WHERE (observations.observationverification_id = 1)))::integer AS count_verified
           FROM public.observations
          WHERE (to_char(observations.from_time, 'MM'::text) = ANY (ARRAY['01'::text, '02'::text, '03'::text, '10'::text, '11'::text, '12'::text]))
          GROUP BY observations.sampling_point_id, (date_trunc('year'::text, observations.from_time))) a,
    timeseries t
  WHERE ((a.sampling_point_id)::text = (t.sampling_point_id)::text)
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_winter_year_sampling_point_id_time_idx
    ON public.observations_winter_year (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_day AS
 WITH timeseries AS (
         SELECT s.id AS sampling_point_id,
            t_1.timestep
           FROM public.sampling_points s,
            public.eea_times t_1
          WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
        )
 SELECT a.sampling_point_id,
    a."time",
    a.val,
    a.min,
    a.max,
    a.count_all,
    a.count_valid,
    a.count_verified,
    public.raven_coverage(a."time", a.count_valid, t.timestep, 'day'::text) AS cov,
    now() AS created
   FROM ( SELECT observations.sampling_point_id,
            date_trunc('day'::text, observations.from_time) AS "time",
            round(avg(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS val,
            round(min(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS min,
            round(max(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS max,
            (count(observations.value))::integer AS count_all,
            (count(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)))::integer AS count_valid,
            (count(*) FILTER (WHERE (observations.observationverification_id = 1)))::integer AS count_verified
           FROM public.observations
          GROUP BY observations.sampling_point_id, (date_trunc('day'::text, observations.from_time))) a,
    timeseries t
  WHERE ((a.sampling_point_id)::text = (t.sampling_point_id)::text)
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_day_sampling_point_id_time_idx
    ON public.observations_day (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_day_8hmax AS
 SELECT running_8hours_max.sampling_point_id,
    running_8hours_max.timestep,
    running_8hours_max."time",
    running_8hours_max.val,
    running_8hours_max.min,
    running_8hours_max.max,
    running_8hours_max.count_all,
    running_8hours_max.count_valid,
    running_8hours_max.count_verified,
    public.raven_coverage(running_8hours_max."time", (running_8hours_max.count_valid)::integer, running_8hours_max.timestep, 'day'::text) AS cov,
    now() AS created
   FROM ( WITH timeseries AS (
                 SELECT s.id AS sampling_point_id,
                    t_1.timestep
                   FROM public.sampling_points s,
                    public.eea_times t_1
                  WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
                )
         SELECT running_8hours.sampling_point_id,
            t.timestep,
            date_trunc('day'::text, running_8hours.datetime) AS "time",
            max(
                CASE
                    WHEN ((running_8hours.count_valid)::double precision >= ((0.75 * (28800.0 / (t.timestep)::numeric)))::double precision) THEN running_8hours.val
                    ELSE NULL::numeric
                END) AS val,
            min(
                CASE
                    WHEN ((running_8hours.count_valid)::double precision >= ((0.75 * (28800.0 / (t.timestep)::numeric)))::double precision) THEN running_8hours.val
                    ELSE NULL::numeric
                END) AS min,
            max(
                CASE
                    WHEN ((running_8hours.count_valid)::double precision >= ((0.75 * (28800.0 / (t.timestep)::numeric)))::double precision) THEN running_8hours.val
                    ELSE NULL::numeric
                END) AS max,
            count(*) AS count_all,
            count(
                CASE
                    WHEN ((running_8hours.count_valid)::double precision >= ((0.75 * (28800.0 / (t.timestep)::numeric)))::double precision) THEN 1
                    ELSE NULL::integer
                END) AS count_valid,
            count(
                CASE
                    WHEN (running_8hours.count_verified = running_8hours.count_all) THEN 1
                    ELSE 0
                END) AS count_verified
           FROM ( SELECT o.from_time AS datetime,
                    o.sampling_point_id,
                    avg(
                        CASE
                            WHEN (o.observationvalidity_id >= 1) THEN o.value
                            ELSE NULL::numeric
                        END) OVER (PARTITION BY o.sampling_point_id ORDER BY o.from_time RANGE BETWEEN '07:00:00'::interval PRECEDING AND CURRENT ROW) AS val,
                    count(*) OVER (PARTITION BY o.sampling_point_id ORDER BY o.from_time RANGE BETWEEN '07:00:00'::interval PRECEDING AND CURRENT ROW) AS count_all,
                    count(
                        CASE
                            WHEN (o.observationvalidity_id >= 1) THEN 1
                            ELSE NULL::integer
                        END) OVER (PARTITION BY o.sampling_point_id ORDER BY o.from_time RANGE BETWEEN '07:00:00'::interval PRECEDING AND CURRENT ROW) AS count_valid,
                    count(
                        CASE
                            WHEN (o.observationverification_id = 1) THEN 1
                            ELSE NULL::integer
                        END) OVER (PARTITION BY o.sampling_point_id ORDER BY o.from_time RANGE BETWEEN '07:00:00'::interval PRECEDING AND CURRENT ROW) AS count_verified
                   FROM public.observations o) running_8hours,
            timeseries t
          WHERE ((running_8hours.sampling_point_id)::text = (t.sampling_point_id)::text)
          GROUP BY running_8hours.sampling_point_id, (date_trunc('day'::text, running_8hours.datetime)), t.timestep) running_8hours_max
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_day_8hmax_sampling_point_id_time_idx
    ON public.observations_day_8hmax (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_year_hour AS
 SELECT yearly.sampling_point_id,
    yearly.timestep,
    yearly."time",
    yearly.val,
    yearly.min,
    yearly.max,
    yearly.count_all,
    yearly.count_valid,
    yearly.count_verified,
    public.raven_coverage(yearly."time", (yearly.count_valid)::integer, yearly.timestep, 'year'::text) AS cov,
    now() AS created
   FROM ( WITH timeseries AS (
                 SELECT s.id AS sampling_point_id,
                    t_1.timestep
                   FROM public.sampling_points s,
                    public.eea_times t_1
                  WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
                )
         SELECT hourly.sampling_point_id,
            t.timestep,
            date_trunc('year'::text, hourly.datetime) AS "time",
            avg(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN hourly.val
                    ELSE NULL::numeric
                END) AS val,
            min(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN hourly.val
                    ELSE NULL::numeric
                END) AS min,
            max(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN hourly.val
                    ELSE NULL::numeric
                END) AS max,
            count(*) AS count_all,
            count(
                CASE
                    WHEN ((hourly.count_valid)::double precision >= ((0.75 * (3600.0 / (t.timestep)::numeric)))::double precision) THEN 1
                    ELSE NULL::integer
                END) AS count_valid,
            count(
                CASE
                    WHEN (hourly.count_verified = hourly.count_all) THEN 1
                    ELSE 0
                END) AS count_verified
           FROM ( SELECT observations.sampling_point_id,
                    date_trunc('hour'::text, observations.from_time) AS datetime,
                    round(avg(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS val,
                    (count(observations.value))::integer AS count_all,
                    (count(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)))::integer AS count_valid,
                    (count(*) FILTER (WHERE (observations.observationverification_id = 1)))::integer AS count_verified
                   FROM public.observations
                  GROUP BY observations.sampling_point_id, (date_trunc('hour'::text, observations.from_time))) hourly,
            timeseries t
          WHERE ((hourly.sampling_point_id)::text = (t.sampling_point_id)::text)
          GROUP BY hourly.sampling_point_id, (date_trunc('year'::text, hourly.datetime)), t.timestep) yearly
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_year_hour_sampling_point_id_time_idx
    ON public.observations_year_hour (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS public.observations_year_day AS
 SELECT yearly.sampling_point_id,
    yearly.timestep,
    yearly."time",
    yearly.val,
    yearly.min,
    yearly.max,
    yearly.p99,
    yearly.count_all,
    yearly.count_valid,
    yearly.count_verified,
    public.raven_coverage(yearly."time", (yearly.count_valid)::integer, yearly.timestep, 'year'::text) AS cov,
    now() AS created
   FROM ( WITH timeseries AS (
                 SELECT s.id AS sampling_point_id,
                    t_1.timestep
                   FROM public.sampling_points s,
                    public.eea_times t_1
                  WHERE ((s.time_resolution_id)::text = (t_1.id)::text)
                )
         SELECT daily.sampling_point_id,
            t.timestep,
            date_trunc('year'::text, daily.datetime) AS "time",
            avg(
                CASE
                    WHEN ((daily.count_valid)::double precision >= ((0.75 * (86400.0 / (t.timestep)::numeric)))::double precision) THEN daily.val
                    ELSE NULL::numeric
                END) AS val,
            min(
                CASE
                    WHEN ((daily.count_valid)::double precision >= ((0.75 * (86400.0 / (t.timestep)::numeric)))::double precision) THEN daily.val
                    ELSE NULL::numeric
                END) AS min,
            max(
                CASE
                    WHEN ((daily.count_valid)::double precision >= ((0.75 * (86400.0 / (t.timestep)::numeric)))::double precision) THEN daily.val
                    ELSE NULL::numeric
                END) AS max,
            (percentile_cont((0.99)::double precision) WITHIN GROUP (ORDER BY ((
                CASE
                    WHEN ((daily.count_valid)::double precision >= ((0.75 * (86400.0 / (t.timestep)::numeric)))::double precision) THEN daily.val
                    ELSE NULL::numeric
                END)::double precision)))::numeric AS p99,
            count(*) AS count_all,
            count(
                CASE
                    WHEN ((daily.count_valid)::double precision >= ((0.75 * (86400.0 / (t.timestep)::numeric)))::double precision) THEN 1
                    ELSE NULL::integer
                END) AS count_valid,
            count(
                CASE
                    WHEN (daily.count_verified = daily.count_all) THEN 1
                    ELSE 0
                END) AS count_verified
           FROM ( SELECT observations.sampling_point_id,
                    date_trunc('day'::text, observations.from_time) AS datetime,
                    round(avg(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)), 10) AS val,
                    (count(observations.value))::integer AS count_all,
                    (count(observations.value) FILTER (WHERE (observations.observationvalidity_id >= 1)))::integer AS count_valid,
                    (count(*) FILTER (WHERE (observations.observationverification_id = 1)))::integer AS count_verified
                   FROM public.observations
                  GROUP BY observations.sampling_point_id, (date_trunc('day'::text, observations.from_time))) daily,
            timeseries t
          WHERE ((daily.sampling_point_id)::text = (t.sampling_point_id)::text)
          GROUP BY daily.sampling_point_id, (date_trunc('year'::text, daily.datetime)), t.timestep) yearly
  WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS observations_year_day_sampling_point_id_time_idx
    ON public.observations_year_day (sampling_point_id, "time");

------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.sampling_point_groups
(
    group_id          bigint       NOT NULL,
    sampling_point_id varchar(100) NOT NULL,
    CONSTRAINT sampling_point_groups_pkey PRIMARY KEY (sampling_point_id),
    CONSTRAINT sampling_point_groups_sp_fk FOREIGN KEY (sampling_point_id)
        REFERENCES public.sampling_points (id)
);

-- group_id of a new group (Groups, and "Also create a sampling point group" on Calculate).
CREATE SEQUENCE IF NOT EXISTS public.sampling_point_group_id_seq;

-- ---------------------------------------------------------------------------
-- Migration baseline
--
-- This file IS the whole schema, so a database created from it has nothing to
-- migrate. It records the current schema version so sql/apply_migrations.py --
-- and the boot-time apply in docker-entrypoint.sh:15-21 and
-- raven-v4-deploy/docker/Dockerfile.api:46-49, both of which exit 1 on failure --
-- see a fresh install as up to date instead of reporting migrations pending.
--
-- ONE row, the newest. Not one per migration file. The old form listed every
-- version and drifted: it stopped at 4.502.5 while eleven migrations existed, so
-- every fresh install reported six migrations pending forever, and applying them
-- re-ran renames against a schema that already had the new names.
--
-- Version scheme: 4 = Raven 4, 502 = AQR3 v5.02 schema, last component = the
-- highest sql/migrations/NNN_*.sql. Deployed image tags in raven-v4-deploy add a
-- fourth build component (RAVEN.EEASCHEMA.DB.PATCH, e.g. 4.502.11.3): three
-- parts = a schema version, four = an image. The fourth component is declared by
-- hand in raven-v4-deploy and is not derived from anything here.
--
-- History: migrations 001-010 were folded into this file at 4.502.11 and moved to
-- sql/migrations/archive/, which apply_migrations.py cannot see -- its
-- migration_files() (:35) globs *.sql NON-recursively.
-- sql/migrations/011_migration_baseline.sql is the only file left: it holds the
-- version slot so the next migration is 012, and it refuses to record itself
-- against a database that predates the fold-in.
--
-- MAINTENANCE for the next migration (012):
--   1. add its DDL above, and
--   2. REPLACE the version below with 4.502.12 -- do not append.
-- tests/integration/test_schema_migration_parity.py enforces both halves: it
-- builds a database from this file and asserts apply_migrations.py --dry-run
-- reports nothing pending, and that replaying sql/migrations/archive/ on top
-- changes no column, index, constraint or trigger. `apply_migrations.py
-- --baseline` is the equivalent one-off for a database that already exists.
-- ---------------------------------------------------------------------------

-- One row per LIVE migration in sql/migrations/, because this file embodies all of
-- them. Anything seeded here is skipped on a fresh install; anything missing is
-- reported as pending and run. 001-010 are folded in and archived, so they are
-- covered by 4.502.11 rather than listed individually — that is the drift this
-- replaced, where one row was appended per migration and the list stopped at
-- 4.502.5 while eleven existed.
--
-- MAINTENANCE: fold each new migration's DDL into this file and add its version
-- here in the same commit. tests/unit/test_migration_layout.py asserts these rows
-- match what sql/migrations/ declares.
insert into schema_version (version, description)
values ('4.502.11', 'baseline: schema.sql embodies migrations 001-011'),
       ('4.502.12', 'baseline: schema.sql embodies migration 012 '
                    '(pollutant_id / unit_id / time_resolution_id nullable)'),
       ('4.502.13', 'baseline: schema.sql embodies migration 013 '
                    '(station_eoi_code nullable)'),
       ('4.502.14', 'baseline: schema.sql embodies migration 014 '
                    '(observation log filter rules and per-user history preferences)'),
       -- 015-017 correct vocabulary data rather than DDL, and a fresh install never takes
       -- the defect any more: populate_vocabularies.py derives the meteoparameter notation
       -- from the label, and data.sql / statistics.sql / meteo.sql seed only ids that
       -- follow the convention. All three match zero rows here, so they are recorded
       -- rather than run.
       ('4.502.15', 'baseline: no-op on a fresh install -- the loader already stores the '
                    'aq/meteoparameter label as the notation (migration 015)'),
       ('4.502.16', 'baseline: no-op on a fresh install -- the seeds already use the short '
                    'EEA code as eea_*.id and the full URI as uri (migration 016)'),
       ('4.502.17', 'baseline: no-op on a fresh install -- meteo.sql already seeds '
                    'aq/meteoparameter under id = the URI last segment (migration 017)'),
       ('4.502.18', 'baseline: schema.sql embodies migration 018 '
                    '(authorities keys on id, authority_role_id and email)'),
       -- 019 moves vocabulary rows rather than DDL, and data.sql deliberately leaves
       -- aq/authorityinstance unseeded, so there is never anything here to move.
       ('4.502.19', 'baseline: no-op on a fresh install -- vocabularies.py loads '
                    'aq/authorityinstance under id = the concept name (migration 019)'),
       -- 020 drops a table this file no longer creates, so there is nothing to drop.
       ('4.502.20', 'baseline: no-op on a fresh install -- schema.sql no longer creates '
                    'assessmentregime_zones (migration 020)'),
       ('4.502.21', 'baseline: schema.sql embodies migration 021 '
                    '(processes keys on id, sampling_point_id and '
                    'process_activity_begin)'),
       -- 022 backfills report_to_eea from station_eoi_code. A fresh install has no
       -- stations to backfill, and the column default is already what 022 would set.
       ('4.502.22', 'baseline: schema.sql declares stations.report_to_eea and '
                    'sampling_points.report_to_eea (migration 022)'),
       -- 023 restates stored AttainmentIds and remaps PollutionLevelAdjustment onto
       -- them. A fresh install has no compliance rows to restate, so only the DDL --
       -- attainment_index and the srs_id foreign key -- matters here.
       ('4.502.23', 'baseline: schema.sql declares '
                    'compliance_assessment_method.attainment_index and the srs_id '
                    'foreign key to spatial_representativeness (migration 023)'),
       -- 024 backfills sampling_point_id from the old assessmentlocal_id. A fresh
       -- install has no links to backfill, and the column is generated here from the
       -- start, so only the DDL matters.
       ('4.502.24', 'baseline: schema.sql declares assessmentdata.sampling_point_id, '
                    'model_id, the generated assessmentlocal_id and the link validity '
                    'period (migration 024)'),
       ('4.502.25', 'baseline: schema.sql declares the pre-aggregate materialized views, '
                    'raven_coverage(), raven_refresh_aggregates() and sampling_point_groups '
                    '(migration 025)'),
       ('4.502.26', 'baseline: schema.sql declares document_files (migration 026)'),
       -- 027 also moves URLs uploads wrote to documentattachment; a fresh install has none.
       ('4.502.27', 'baseline: schema.sql comments document_original_url as where an '
                    'uploaded PDF is served (migration 027)'),
       ('4.502.28', 'baseline: schema.sql declares srs_uploads and srs_upload_points '
                    '(migration 028)'),
       ('4.502.29', 'baseline: schema.sql keys spatial_representativeness on '
                    'srs_application_id, and CAM_16 srs_id has no foreign key (migration 029)'),
       -- 030 fills empty notations; data.sql's own backfill already did that here.
       ('4.502.30', 'baseline: no-op on a fresh install -- sql/data.sql already fills '
                    'an empty eea_*.notation from the id (migration 030)'),
       ('4.502.31', 'baseline: schema.sql declares eea_environmentalobjective.id as text '
                    '(migration 031)'),
       -- 032 seeds an empty statistics table; a fresh install runs sql/statistics.sql.
       ('4.502.32', 'baseline: no-op on a fresh install -- sql/statistics.sql seeds '
                    'statistics (migration 032)'),
       -- 033 moves authorities off retired aq/authorityinstance spellings; a fresh
       -- install loads the current concepts and has no authorities to move.
       ('4.502.33', 'baseline: no-op on a fresh install -- vocabularies.py loads the '
                    'current aq/authorityinstance concepts (migration 033)'),
       -- 034 moves retired vocabulary spellings and fills SamplingPointReferenceIds; a
       -- fresh install loads the current concepts and has no sampling points yet.
       ('4.502.34', 'baseline: no-op on a fresh install -- data.sql and vocabularies.py '
                    'carry the current modelapplication, datatable and DocumentType '
                    'concepts (migration 034)'),
       ('4.502.35', 'baseline: schema.sql declares group.importing (migration 035)'),
       ('4.502.36', 'baseline: schema.sql declares the Y/N/X columns; no zones or SR '
                    'areas to repair on a fresh install (migration 036)'),
       ('4.502.37', 'baseline: schema.sql builds observations_winter_season with validity 4 (migration 037)'),
       -- 038's touched index was replaced by 041's data_changed_at index.
       ('4.502.38', 'baseline: superseded by migration 041 (idx_observations_data_changed_at)'),
       -- 039 repairs stored -9900 rows; a fresh install has no observations.
       ('4.502.39', 'baseline: no-op on a fresh install -- no observations to repair '
                    '(migration 039)'),
       ('4.502.40', 'baseline: schema.sql declares idx_observations_spid_ft with INCLUDE '
                    '(observationverification_id) (migration 040)'),
       ('4.502.41', 'baseline: schema.sql declares observations.data_changed_at, its index and '
                    'the trigger that sets it (migration 041)'),
       ('4.502.42', 'baseline: schema.sql declares settings.default_palette and '
                    'settings.show_palette_switcher (migration 042)'),
       ('4.502.43', 'baseline: schema.sql declares sampling_points.data_from_time/data_to_time '
                    'and the trigger that keeps them (migration 043)'),
       ('4.502.44', 'baseline: schema.sql declares observations_pnsd, eea_pnsdinversion and '
                    'sampling_points.pnsd_inversion_id (migration 044)'),
       ('4.502.45', 'baseline: schema.sql declares import_log (migration 045)'),
       ('4.502.46', 'baseline: schema.sql declares the online AQR3 guide widths and data.sql '
                    'seeds ResultEncoding zone (migration 046)'),
       ('4.502.47', 'baseline: schema.sql declares sampling_point_group_id_seq (migration 047)'),
       ('4.502.48', 'baseline: schema.sql declares the AOT40 views and yearly coverage of migration 048'),
       ('4.502.49', 'baseline: schema.sql declares signin_failures, aggregation_runs and '
                    'raven_missing_data() (migration 049)')
on conflict (version) do nothing;
