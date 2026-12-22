# Raven v4 database vs. the EEA reporting schema (AQR3 v5.02)

This guide compares the Raven v4 PostgreSQL schema with the AQR3 v5.02 CSV tables that are
uploaded to Reportnet 3. It shows which Raven columns feed each AQR3 column, how the values
are transformed, and where data enters and leaves Raven.

The normative reference is the online EEA reporting guide,
<https://eeadata.github.io/AQ.Documentation.ReportingGuide/tables/>, one page per table. It
supersedes `R3_v502_AQ_Reporting_guide_v2 - June2026.xlsx`, which differs from it in 80
places (widths, scales, the CAM_12 name, the CAM key, Y/N/X codelists). The Raven export is
checked against the online pages (see §2.1); `tests/scripts/compare_aqr3_online_guide.py`
shows how the test fixtures compare with them.

---

## 1. Overview

| | Raven v4 | AQR3 v5.02 |
|---|---|---|
| Purpose | Operational store: import, QC, statistics, compliance, management UI | Submission format for Reportnet 3 |
| Shape | Normalised, with foreign keys. Many tables are not reported. | 17 flat CSV tables (in scope here), one row per entity, denormalised |
| Keys | Raven ids, which double as EEA identifiers wherever AQR3 needs one (`sampling_points.id` = AssessmentMethodId, `stations.station_eoi_code`, `zones.id` = ZoneId, ...). Plus surrogate keys (`observations.id bigserial`, `srs_inline.id serial`). | EEA identifiers (StationEoICode, AssessmentMethodId, AssessmentRegimeId, ...), with CountryCode in every key |
| Code lists | `eea_*` tables (`id`, `label`, `notation`, `uri`), loaded from dd.eionet.europa.eu. Columns hold `eea_*.id`. | Codelist values. The export almost always writes `eea_*.notation` (see §6). |
| Country / timezone | Set once per instance in `settings.country_code_id` and `settings.timezone_id` | Repeated as CountryCode on every row. The timezone offset is appended to every datetime. |
| Scope | Holds everything: internal sites, meteorology, sub-hourly series, local components | Only rows that are both marked for reporting and expressible in EEA terms |
| Extensions | Optional plugin tables `plugin_*`. They are never reported. | none |

### Data lineage

```mermaid
flowchart LR
  subgraph Sources
    UI[Manual entry<br/>Management UI]
    CSV[CSV / GPKG import<br/>/api/imports, /api/v2/imports<br/>page imports]
    OBS[Observation import<br/>/api/imports/observations<br/>/api/imports/logger]
    EXT[External importers / dataloggers<br/>direct DB write]
    VOC[EEA vocabularies<br/>dd.eionet.europa.eu]
    V3[Raven v3 DB<br/>v3 to v4 migration]
  end

  subgraph Raven["Raven v4 (PostgreSQL)"]
    META[authorities, networks, stations,<br/>sampling_points, sampling_point_locations,<br/>processes, documents, zones]
    ASS[assessment_regimes, assessmentdata,<br/>models, moe_result_*, spatial_representativeness,<br/>srs_*, pollution_level_adjustment]
    OBST[(observations)]
    LOG[(observation_log<br/>audit only)]
    MV[observations_* materialized views]
    CAMT[compliance_assessment_method]
    EEA[eea_* vocabularies]
    PLG[plugin_* tables]
  end

  subgraph Outputs
    AQR3[AQR3 v5.02 CSVs<br/>/api/dataflow/csv/*<br/>18 tables, ZIP]
    PP[raven-plan-program<br/>/api/exports/exceedances/plans-and-programs]
    RT[Management CSV round-trip<br/>/api/exports, /api/v2/exports]
    OEXP[Observation CSV<br/>/api/exports/observations]
    UTD[UTD, formerly E2a<br/>/api/dataflow/utd<br/>OMR rows changed since last_request]
  end

  UI --> META & ASS
  CSV --> META & ASS
  OBS --> OBST
  EXT --> OBST
  VOC --> EEA
  V3 --> META & ASS & OBST & EEA
  OBST -- trigger on UPDATE --> LOG
  OBST --> MV --> CAMT
  ASS --> CAMT
  META --> AQR3
  ASS --> AQR3
  OBST -- OMR --> AQR3
  OBST -- data_changed_at > last_request --> UTD
  CAMT -- CAM --> AQR3
  EEA -. notation .-> AQR3
  CAMT --> PP
  META --> RT
  OBST --> OEXP
  PLG -. not reported .- META
```

RAVEN 4 does not produce the E1a/E2a XML dataflows. The up-to-date (UTD) delivery that
replaces E2a returns OMR rows too (see §5.3), so OMR is the only measurement format.

---

## 2. Summary: AQR3 table to Raven source

Raven exports 18 AQR3 tables. A ZIP from `POST /api/dataflow/csv/download_all` contains every
table. A table with no rows is written as a header-only file.

Scope predicates:

- **P** `pollutant_id > 0`: the row has a real EEA pollutant.
- **St** `st.report_to_eea AND st.station_eoi_code IS NOT NULL`
- **SP** = P + `sp.report_to_eea` + St.

| Code | File | Main Raven sources | Row filter | Year |
|---|---|---|---|---|
| AUT | `Authority.csv` | `authorities` + `eea_authorityobject/instance/status` | none | no |
| STA | `MeasurementStation.csv` | `stations` JOIN `networks` + `eea_administrativelevels`, `eea_timezones` | St | no |
| SPO | `SamplingPoint.csv` | `sampling_points` JOIN `stations` | SP | no |
| SPL | `SamplingPointLocation.csv` | `sampling_points`, `stations`, `sampling_point_locations` (overrides) + `eea_areaclassifications`, `eea_spocategory` | SP | no |
| SPP | `SamplingProcess.csv` | `processes` JOIN `sampling_points`, `stations` + 5 `eea_measurement*` tables | SP | no |
| MOE | `ModelObjectiveEstimation.csv` | `models` + `eea_resultencoding`, `eea_modelapplication` | P | no |
| OMR | `ObservationMeasurementResult.csv` | `observations` JOIN `sampling_points`, `stations`, INNER JOIN `eea_concentrations`, `eea_times` | SP + `from_time` in the year + unit and time resolution not NULL | **yes** |
| MRI | `MOEResultInline.csv` | `moe_result_inline` + `eea_concentrations` | P + `start_time` in the year | **yes** |
| MRE | `MOEResultExternal.csv` | `moe_result_external` + `eea_concentrations` | P + `start_time` in the year | **yes** |
| ZGE | `ZoneGeometry.csv` | `zones` | none | no |
| ARZ | `AssessmentRegimeZone.csv` | `assessment_regimes` LEFT JOIN `zones` + 6 `eea_*` tables | P | no |
| CAM | `ComplianceAssessmentMethod.csv` | `compliance_assessment_method` (derived) + `eea_assessmenttypes`, `eea_exceedancereason` | P + `reporting_year` = year. Scope is applied when the rows are derived, not at export. | **yes** |
| SRS | `SpatialRepresentativeness.csv` | `spatial_representativeness` + `eea_srapplication`, `eea_resultencoding` | none | no |
| SRI | `SRSInline.csv` | `srs_inline` JOIN `spatial_representativeness` | none | no |
| SRE | `SRSExternal.csv` | `srs_external` JOIN `spatial_representativeness` | none | no |
| ADJ | `PollutionLevelAdjustment.csv` | `pollution_level_adjustment` + `eea_adjustmentsourcetype` | none | no |
| DOC | `Documentation.csv` | `documents` + `eea_datatable`, `eea_documentobject` | none | no |
| OMP | `ObservationMeasurementResultPNSD.csv` | `observations_pnsd` JOIN `sampling_points`, `stations`, INNER JOIN `eea_concentrations`, `eea_times`, LEFT JOIN `eea_pnsdinversion` | SP + `from_time` in the year | **yes** |

Out of scope: CPL, PSC, SAP, SME and MEA belong to raven-plan-program.
See §4.3.

### 2.1 Comparison with the reporting guide

The Raven export headers were compared with every attribute in the attribute table
of each online guide page. For all 18 tables in scope, the names, number and **order** of columns match the
guide exactly. **No AQR3 attribute in an implemented table is missing from the Raven
export.** The attributes Raven does not export all belong to tables it does not implement:

| Table | Guide attributes | Raven |
|---|---|---|
| CPL CompliancePlanLink | 12 | not exported (raven-plan-program) |
| PSC PlanScenario | 11 | not exported (raven-plan-program) |
| SAP SourceApportionment | 8 | not exported (raven-plan-program) |
| SME ScenarioMeasure | 6 | not exported (raven-plan-program) |
| MEA Measure | 16 | not exported (raven-plan-program) |

A matching column name does not mean the value conforms. See gotchas 9 (Unit and
TimeResolution spellings) and 12 (-9900 values).

---

## 3. Column-level mapping

### Conventions used in every table

| Rule | Behaviour |
|---|---|
| **CountryCode** (first column of every table) | Constant from `settings.country_code_id`. No Raven table stores it per row. |
| **Vocabulary columns** | `LEFT JOIN eea_x ON col = eea_x.id`, output `eea_x.notation`. The exceptions write `eea_x.id`: AUT AuthorityInstance and DOC DataTable. A missing notation gives an empty cell. |
| **PollutantId** | `pollutant_id` (an integer `eea_pollutants.id`, the numeric URI suffix), written as an integer with no zero padding |
| `DATETIME` | `YYYY-MM-DD HH:MM:SS` + `eea_timezones.timezone_offset` of **`settings.timezone_id`** (e.g. `+01:00`, `Z`). No offset is written if the setting is NULL. |
| Y/N/X | Y / N / X. NULL gives an empty cell, never X. |
| Boolean | Y / N. Used only for CAM Deletion. |
| Numerics | Rounded to the scale AQR3 declares, not the scale Raven stores: coordinate = 4 dp, metres = 1 dp, percent = 2 dp, concentration = 2 dp, level = 3 dp |
| NULL | Always an empty cell. `0` and `N` are real values. |
| CSV | Every field quoted, UTF-8, streamed |

### 3.1 AUT Authority

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | `settings.country_code_id` | constant | key |
| AuthorityInstanceId | `authorities.id` | text | key, part of PK `(id, authority_role_id, email)` |
| AuthorityRole | `authorities.authority_role_id` → `eea_authorityobject.notation` | notation | key. As of November 2026 the aq/authorityobject codelist cannot be downloaded from dd.eionet.europa.eu (HTTP 500), so Raven loads a built-in fallback list. |
| Email | `authorities.email` | text | key, NOT NULL |
| AuthorityInstance | `authorities.authority_instance_id` = `eea_authorityinstance.id` | **id, not notation** | The notation of this vocabulary is an attribute cross-reference (`AUTH_01`), so the concept name (`nuts0`, `network`, ...) is written instead. |
| AuthorityName | `authorities.authority_name` | text | v1 import header: `organisation_name` |
| AuthorityURL | `authorities.authority_url` | text | |
| AuthorityAddress | `authorities.authority_address` | text | |
| PersonName | `authorities.person_name` | text | |
| AuthorityStatus | `authorities.authority_status_id` → `eea_authoritystatus.notation` | notation | |

### 3.2 STA MeasurementStation

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| StationEoICode | `stations.station_eoi_code` | text | key. NULL means the station is excluded. |
| NetworkId | `networks.id` via `stations.network_id` | text | The network is copied onto every station row. |
| NetworkName | `networks.name` | text | |
| NetworkOrganisationalLevel | `networks.network_organisational_level_id` → `eea_administrativelevels.notation` | notation | v3 levels that EEA retired are mapped to current levels or set to NULL by the v3 to v4 migration |
| Timezone | `networks.timezone_id` → `eea_timezones.notation` | notation | The **network's** timezone. Datetimes in other tables use `settings.timezone_id` instead (see §6). |
| StationNationalCode | `stations.station_national_code` | text | |
| StationName | `stations.name` | text | |
| NetworkDocumentId | `networks.network_document_id` | text | FK to `documents.id` |

### 3.3 SPO SamplingPoint

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AssessmentMethodId | `sampling_points.id` | text | key. Format is free. New points get `SPO_<EoI>_<pollutant 4 digits>_<100..999>`. Existing ids are never rebuilt. |
| SamplingPointReferenceId | `sampling_points.sampling_point_reference_id` | text | Required format `SPOref_<EoI>_<pollutant 4 digits>_<idx>`, varchar(32). Raven generates it when a point is created, and filled it for existing points on upgrade. |
| PollutantId | `sampling_points.pollutant_id` | integer | mandatory. NULL or ≤0 means the point is excluded. |
| StationEoICode | `stations.station_eoi_code` | text | |

### 3.4 SPL SamplingPointLocation

Each column is `COALESCE(override, default)`. The override comes from
`sampling_point_locations` (spl). The default comes from `sampling_points` (sp) or
`stations` (st). Each point's `[from_time, to_time)` is split into periods: one per override
row, plus fallback rows for any stretch no override covers. A point with no override rows
gets one row covering its whole life.

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AssessmentMethodId | `sampling_points.id` | text | key |
| LocationBegin | `GREATEST(spl.location_begin, sp.from_time)` or `sp.from_time` | DATETIME | key. `sp.from_time` is also moved earlier by a database trigger when an older observation is inserted. |
| LocationEnd | `LEAST(spl.location_end, sp.to_time)` or `sp.to_time` | DATETIME | `sp.to_time` is moved later by the same trigger, so an active point gets the time of its latest observation |
| StationArea | spl → st `station_area_id` → `eea_areaclassifications.notation` | notation | |
| SamplingPointCategory | spl → sp `sampling_point_category_id` → `eea_spocategory.notation` | notation | vocabulary aq/samplingpointcategory |
| Hotspot | spl → `sp.hotspot` | Y/N/X | `varchar(1)` Y/N/X |
| Supersite | spl → `st.supersite` | Y/N/X | stored on the station |
| Latitude | spl → `st.latitude` | coordinate (6 dp) | Raven stores numeric(10,7). WGS84. |
| Longitude | spl → `st.longitude` | coordinate (6 dp) | |
| Altitude | spl → `st.altitude` | metres (1 dp) | |
| InletHeight | spl → `sp.inlet_height` | metres | |
| BuildingDistance | spl → `sp.building_distance` | metres | |
| KerbDistance | spl → `sp.kerb_distance` | metres | |
| EmissionSourceDistance | spl → `sp.emission_source_distance` | metres | |

### 3.5 SPP SamplingProcess

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| ProcessId | `processes.id` | text | key. PK is `(id, sampling_point_id, process_activity_begin)`. |
| AssessmentMethodId | `processes.sampling_point_id` | text | key |
| ProcessActivityBegin | `processes.process_activity_begin` | DATETIME | key, NOT NULL |
| ProcessActivityEnd | `processes.process_activity_end` | DATETIME | |
| PollutantId | `sampling_points.pollutant_id` | integer | Taken from the sampling point. `processes` has no pollutant column. |
| MeasurementType | `measurement_type_id` → `eea_measurementtypes.notation` | notation | |
| Method | `method_id` → `eea_measurementmethods.notation` | notation | |
| Equipment | `equipment_id` → `eea_measurementequipments.notation` | notation | |
| AnalyticalTechnique | `analytical_technique_id` → `eea_analyticaltechnique.notation` | notation | Not filled by the v3 to v4 migration (it was free text in v3). Enter it after migrating. |
| EquivalenceDemonstrated | `equivalence_demonstrated_id` → `eea_equivalencedemonstrated.notation` | notation | |
| DataQualityDocumentId | `processes.data_quality_document_id` | text | FK to `documents` |
| EquivalenceDemonstrationDocumentId | `processes.equivalence_demonstration_document_id` | text | FK to `documents` |
| ProcessDocumentId | `processes.process_document_id` | text | FK to `documents` |

### 3.6 MOE ModelObjectiveEstimation

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AssessmentMethodId | `models.id` | text | CHECK `MOD_%` or `OBE_%` |
| DataAggregationProcessId | `models.data_aggregation_process_id` | text (the `eea_aggregationprocess.id`) | Written as the id, not joined for a notation |
| AssessmentMethodName | `models.assessment_method_name` | text | |
| PollutantId | `models.pollutant_id` | integer | P filter |
| ResultEncoding | `result_encoding_id` → `eea_resultencoding.notation` | notation | |
| MethodApplication | `method_application_id` → `eea_modelapplication.notation` | notation | Uses the notation `spatialrepresentativeness` (older data used `sr`, which an upgrade replaces) |
| GenericMQI | `models.generic_mqi` | percent | Also used as the default for CAM AssessmentMQI |
| DataQualityDocumentId | `models.data_quality_document_id` | text | |
| MethodDocumentId | `models.method_document_id` | text | |

### 3.7 OMR ObservationMeasurementResult

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AssessmentMethodId | `observations.sampling_point_id` (= `sampling_points.id`) | text | key |
| Start | `observations.from_time` | DATETIME | key. The year filter uses `from_time`. |
| PollutantId | `sampling_points.pollutant_id` | integer | |
| End | `observations.to_time` | DATETIME | |
| Value | `observations.value` | value (3 dp) | This is the final value after scaling, calculation and conversion. `import_value` and `scaled_value` are not exported. Gap-fill rows (`-9900`) are exported too (see §6). |
| Unit | `sampling_points.unit_id` → `eea_concentrations.notation` | notation via INNER JOIN | The unit is set per sampling point, not per observation. A NULL unit excludes the series. |
| Validity | `observations.observationvalidity_id` | **integer id, not joined** | -99, -1, 1, 2, 3, 4. Default -1. |
| Verification | `observations.observationverification_id` | **integer id, not joined** | 1 verified, 2 preliminary, 3 not verified. Default 3. |
| DataCapture | `observations.data_capture` | percent | From the optional `data_capture` column of the observation import (CSV and API), from external importers that write directly to the database, or backfilled from `meta->>'instrument_validity'`. |
| TimeResolution | `sampling_points.time_resolution_id` → `eea_times.notation` | notation via INNER JOIN | Set per sampling point. A NULL time resolution excludes the series. |
| ResultTime | `COALESCE(observations.data_changed_at, observations.touched)` | converted to the reporting time zone, then DATETIME | When the reported data (value, scaled value or validity) last changed, set by a database trigger (since 4.502.41). Rows not changed since the upgrade to 4.502.41 have no `data_changed_at` and fall back to `touched`, the last write time. Both are `now()` in the database's time zone, while every other time is stored in the reporting zone, so the export converts them to the reporting zone. |

### 3.8 MRI MOEResultInline

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AssessmentMethodId | `moe_result_inline.assessment_method_id` | text | key. **No FK** to `models`: the table is partitioned by year and integrity is checked at ingest. |
| Start | `start_time` | DATETIME | key |
| DataAggregationProcessId | `data_aggregation_process_id` | text | key |
| X / Y | `x`, `y` | integer | key. EPSG:3035, snapped down to `spatial_resolution`. |
| PollutantId | `pollutant_id` | integer | P filter |
| End | `end_time` | DATETIME | |
| Value | `value` | value (3 dp) | |
| Unit | `unit_id` → `eea_concentrations.notation` | notation (LEFT JOIN) | |
| Validity | `validity_id` | integer | |
| SpatialResolution | `spatial_resolution` | integer | 10, 100, 1000 or 10000 |
| ResultTime | `result_time` | DATETIME | |

### 3.9 MRE MOEResultExternal

The columns are the same as MRI, without X, Y and Value, plus:

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| GeoTiffAttachment | `moe_result_external.geotiff_attachment` | text | Only the filename of a GeoTIFF uploaded to Reportnet 3, at most 100 characters, `.tif` or `.tiff`. Raven does not store the file. |

Unlike MRI, `moe_result_external` has FKs to `models`, `eea_aggregationprocess`,
`eea_pollutants`, `eea_concentrations` and `eea_observationvalidity`.

### 3.10 ZGE ZoneGeometry

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| ZoneId | `zones.id` | text | |
| ZoneGeometryGeoJson | `ST_AsGeoJSON(ST_Multi(zones.geom))` | wrapped in a GeoJSON Feature with `properties.srid = "4326"` | `zones.geom` must have SRID 4326 (CHECK). It is not reprojected to 3035 (see §6). |

### 3.11 ARZ AssessmentRegimeZone

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AssessmentRegimeId | `assessment_regimes.id` | text | Required format `ARE_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<ClassificationYear>_<idx>` |
| ZoneId | `assessment_regimes.zone_id` | text | |
| ZoneNationalCode | `zones.zone_national_code` | text | v1 header: `code` |
| ZoneArea | `zones.zone_area` | 2 dp | km² |
| ZoneCategory | `zones.zone_category_id` → `eea_zonecategory.notation` | notation | `aqzone` or `nuts` |
| ZoneType | `zones.zone_type_id` → `eea_zonetypes.notation` | notation | `agg` or `noagg` |
| ZoneName | `zones.name` | text | |
| PollutantId | `assessment_regimes.pollutant_id` | integer | NOT NULL in Raven. P filter. |
| ProtectionTarget | `protection_target_id` → `eea_protectiontargets.notation` | notation | |
| ObjectiveType | `objective_type_id` → `eea_objectivetypes.notation` | notation | Not the similarly named `eea_objecttypes` |
| ReportingMetric | `reporting_metric_id` → `eea_reportingmetrics.notation` | notation | |
| AssessmentThresholdExceedance | `assessment_threshold_exceedance_id` → `eea_assessmentthresholdexceedances.notation` | notation | |
| PostponementYear | `postponement_year` | integer | |
| FixedMeasurementReduction | `fixed_measurement_reduction` | Y/N/X | default `N` |
| ZoneResidentPopulationYear | `zone_resident_population_year` | integer | |
| ZoneResidentPopulation | `zone_resident_population` | integer | |
| ClassificationYear | `classification_year` | integer | |
| ClassificationDocumentId | `classification_document_id` | text | No FK to `documents` |

### 3.12 CAM ComplianceAssessmentMethod

`compliance_assessment_method` is the only reporting table whose rows Raven derives. Run
`POST /api/dataflow/compliance/recalculate` with the year. The evaluation reads the
`observations_*` materialized views through the statistics and exceedance calculations, and
takes the method links from `assessmentdata`. Columns fall into three tiers:

- **D** derived: restated on every run.
- **C** computed: `COALESCE(computed, stored)`.
- **O** operator only: never written by a recalculation.

| AQR3 column | Raven source | Tier | Transformation | Notes |
|---|---|---|---|---|
| CountryCode | settings | | constant | |
| ReportingYear | `reporting_year` | D (table key) | integer | |
| AssessmentRegimeId | `assessment_regime_id` | D (table key) | text | from `assessmentdata.assessment_regime_id` |
| DataAggregationProcessId | `data_aggregation_process_id` | D (key) | text | Resolved from the regime's objective type and metric. A regime with no match is skipped as `incomplete_regime`. |
| AssessmentMethodId | `assessment_method_id` | D (key) | text | `assessmentdata.assessmentlocal_id` = `COALESCE(sampling_point_id, model_id)`. No FK, because it can point at either table. |
| PollutantId | `pollutant_id` | D | integer | |
| AssessmentType | `assessment_type_id` → `eea_assessmenttypes.notation` | D | notation | from `assessmentdata.assessmenttype` |
| IsExceedance | `is_exceedance` | C | Y/N/X | X when the regime has no threshold (a monitoring objective) |
| DataCoverage | `data_coverage` | C | percent | |
| PollutionLevel | `pollution_level` | C | level (3 dp) | |
| PollutionLevelAdjusted | `pollution_level_adjusted` | C | level | not computed yet |
| RelativeUncertaintyValue | `relative_uncertainty_limit` | C | percent | not computed yet. Called RelativeUncertaintyLimit in the June 2026 workbook |
| AssessmentMQI | `assessment_mqi` | C | level (3 dp) | computed, else stored, else `models.generic_mqi` |
| CorrectionFlag | `correction_flag` | C | Y/N/X | X for model rows, and for a sampling point whose processes in the year all have equivalence `ref` or `noRef`. Otherwise Y/N is entered; a stored value wins over the derived X. |
| AttainmentId | `attainment_id` | D (AQR3 key) | text | `ATT_<regime parts>_<ReportingYear>_<attainment_index>`. Built from the regime id with the operator's stored index. |
| SRSId | `srs_id` | C (linked or entered) | text | Never invented. On recalculation an empty SRSId is linked to an existing area whose id was built from this row's parts (`SRS_<AssessmentMethodId>_<metric>_<year>`, or an older `..._<n>`, or `SRS_<ZoneId>_<PollutantId>_<metric>_<year>_<n>` for a model; lowest index). A stored value wins. Matches `spatial_representativeness.srs_id` (no FK; Finish the upgrade flags a dangling one). |
| PreliminaryReason | `preliminary_reason_id` → `eea_exceedancereason.notation` | C | notation | |
| Deletion | `deletion` | O | boolean Y/N | AQR3 retraction flag. The guide types it char(1) with `aq/deletion` (Y/N); Raven keeps the boolean. |

`attainment_index` (1-99) is an operator column (O) and is not exported as a separate
column. `calculated_at` is not exported.

**Two keys.** The table's primary key is (`reporting_year`, `assessment_regime_id`,
`data_aggregation_process_id`, `assessment_method_id`), which is what the recalculation
upserts on. The online guide keys CAM on CountryCode + AttainmentId + AssessmentMethodId +
DataAggregationProcessId. The two agree as long as each regime gives its own AttainmentId,
and AttainmentId drops the regime's classification year and index. Two regimes that differ
only in those (a reclassified regime left linked next to its successor) give one
AttainmentId, so the recalculation keeps the first and skips the other as
`attainment_clash`.

### 3.13 SRS / SRI / SRE Spatial representativeness

| Table | AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|---|
| SRS | SRSId | `spatial_representativeness.srs_id` | text | Format `SRS_<...>` (`_<n>` index for a model). Not unique: one row per application. |
| SRS | SRSApplicationId | `srs_application_id` | text | PK. SRI and SRE rows hang off it. |
| SRS | SRSApplication | `srs_application` → `eea_srapplication.notation` | notation | `spo_sr` or `exc_sr` |
| SRS | ResultEncoding | `result_encoding_id` → `eea_resultencoding.notation` | notation | |
| SRS | RepresentativenessAssessmentMethodId | `representativeness_assessment_method_id` | text | Checked by the API against `models.id`, with no FK |
| SRI | SRSApplicationId, X, Y, SpatialResolution | `srs_inline.*` | integer | X and Y are EPSG:3035, snapped to the cell. `srs_inline.id` is not exported. |
| SRE | SRSApplicationId, SpatialResolution, GeoTiffAttachment | `srs_external.*` | text, integer | GeoTIFF filename only |

`srs_uploads` and `srs_upload_points` hold uploaded files that have been parsed but not yet
saved. They are not reported.

### 3.14 ADJ PollutionLevelAdjustment

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| AttainmentId | `pollution_level_adjustment.attainment_id` | text | Should match `compliance_assessment_method.attainment_id`. There is no FK (see §6). |
| AdjustmentSource | `adjustment_source_id` → `eea_adjustmentsourcetype.notation` | notation | |
| AdjustmentAssessmentMethodId | `adjustment_assessment_method_id` | text | |
| AdjustmentDocumentId | `adjustment_document_id` | text | FK to `documents` |

### 3.15 DOC Documentation

| AQR3 column | Raven source | Transformation | Notes |
|---|---|---|---|
| CountryCode | settings | constant | |
| DataTable | `documents.datatable_id` = `eea_datatable.id` | **id** (e.g. `AssessmentRegimeZone`, not `ARZ`) | The full table name is written, not the three-letter notation |
| DocumentType | `documentobject_id` → `eea_documentobject.notation` | notation | The vocabulary is aq/documenttype, even though the table is named `eea_documentobject` |
| DocumentId | `documents.id` | text | Suggested prefix `DOC_<type>_<table>_...` |
| DocumentAttachment | `documents.documentattachment` | text | PDF filename only, at most 100 characters |
| DocumentOriginalURL | `documents.document_original_url` | text | A URL the user gives, or `/api/public/documents/<token>.pdf` for a PDF stored in `document_files` |

---

## 4. What does not cross the boundary

### 4.1 Raven tables and columns that are not reported

| Raven object | Kind | Why not reported |
|---|---|---|
| `sampling_points.logger_id`, `private`, `use_in_public_api`, `daily_check` | operational | Raven-internal |
| `sampling_points.report_to_eea`, `stations.report_to_eea` | scope flag | Used only as a filter |
| `stations.document_id` | internal | No AQR3 equivalent. STA_09 is the *network's* document. |
| `processes.equipment_identifier` | internal | Serial number or asset tag |
| `observations.id`, `import_value`, `scaled_value`, `meta` | operational | Only `value` is reported. `meta` holds instrument flags from external importers. |
| `observation_log` (partitioned by year) | audit | Records QC changes, written by a database trigger. Not a data source. |
| `sampling_point_log`, `scaling_points`, `calculated_series`, `converted_series`, `autovalidated_series`, `sampling_point_groups` | QC and processing | They shape `observations.value` but are not reported themselves |
| `observations_*` materialized views | pre-aggregates | Feed CAM indirectly through statistics |
| `attainments`, `exceedancedescriptions`, `exceedingmethods` | legacy (v3 XML flow G) | Migrated from v3. AQR3 v5.02 uses CAM and ADJ instead. |
| `directives`, `statistics`, `aqi`, `notifications*` | configuration | Feed evaluation and the UI |
| `document_files` | binary store | Serves the PDF behind DOC_06 |
| `srs_uploads`, `srs_upload_points` | staging | |
| `users`, `group`, `usergroup`, `groupnetwork`, `user_*`, `settings.observation_log_config` | access control and UI | |
| `plugin_*` tables | plugin extensions, never reported | No AQR3 table reads any `plugin_*` table. Plugins can hold what EEA vocabularies cannot express (sub-hourly steps, non-concentration units, local components), so such series keep NULL EEA columns and drop out of the export. The tables stay in the schema after a plugin is uninstalled. |
| `eea_stationclassifications`, `eea_adjustmenttypes`, `eea_measurementregimevalues`, `eea_mediavalues`, `eea_processtypevalues`, `eea_resultnaturevalues`, `eea_objecttypes`, `eea_exceedancetype`, `eea_exceedancedescription`, `eea_environmentalobjective` | vocabularies | Legacy or helper lists, not AQR3 attributes. `eea_environmentalobjective` drives the bulk fill of assessment regimes. |

### 4.2 AQR3 columns with no stored Raven source

| Column | Source |
|---|---|
| CountryCode (all tables) | Constant from `settings.country_code_id` |
| SPL LocationBegin / LocationEnd (no override row) | `sampling_points.from_time` / `to_time`, kept up to date by an observation trigger |
| SPP PollutantId | Taken from `sampling_points` |
| SPL StationArea, Supersite, Latitude, Longitude, Altitude (no override row) | Taken from `stations` |
| OMR PollutantId, Unit, TimeResolution | Taken from `sampling_points`. Not stored per observation. |
| OMR ResultTime | `observations.data_changed_at` (falling back to `touched`), a change timestamp rather than a recorded result time. Also the UTD change marker. |
| CAM AttainmentId, PollutantId, AssessmentType | Derived on recalculation |
| CAM PollutionLevelAdjusted, RelativeUncertaintyValue, PreliminaryReason | Not computed. Empty unless an operator enters them. |
| CAM SRSId | Linked to an existing SRS area with the matching id, else entered. |
| ZGE `properties.srid` | Constant `"4326"` |
| DOC_05 / MRE_11 / SRE_04 attachment content | Filenames only. The files are uploaded to Reportnet 3 by hand. |

### 4.3 Tables out of scope

| AQR3 table | Owner and status |
|---|---|
| CPL, PSC, SAP, SME, MEA | Plans and programmes (former flows H-K), owned by **raven-plan-program**. Raven supplies the exceedance input through `POST /api/exports/exceedances/plans-and-programs`. |

---

## 5. Time-series data path

### 5.1 Where measurements live

| Object | Role |
|---|---|
| `observations` | **The single source of measurement values.** Unique key `(sampling_point_id, from_time, to_time)`. Times are naive local time in `settings.timezone_id`. |
| `observation_log` | Audit trail of value, validity and verification changes. Partitioned by `changed_at`. `change_source` is `qc_verify`, `qc_validate` or `scaling`, plus one value reserved for external importers that write directly to the database. **OMR does not read it.** |
| `observations_year`, `_day`, `_day_8hmax`, `_aot40*`, ... | Materialized pre-aggregates. They count only `observationvalidity_id >= 1` (1, 2, 3, 4) as valid, and set coverage with `raven_coverage()`. `observations_winter_season` counts flag 4 since 4.502.37. Refreshed by `raven_refresh_aggregates()`. They feed statistics, exceedances and CAM. |
| `moe_result_inline` / `moe_result_external` | Modelled results, which feed MRI and MRE |

### 5.2 How values enter

| Path | Entry point | Notes |
|---|---|---|
| CSV upload | `POST /api/imports/observations` | Columns: `sampling_point_id, from_time, to_time, value, observationverification_id, observationvalidity_id` |
| Logger JSON | `POST /api/imports/logger` | Maps `logger_id` to a sampling point. Sets verification 3. Sets validity 1, or -1 when `validity < 75`. |
| External importers / dataloggers | Direct database writes | May set `meta` and `data_capture` |
| v3 migration | Raven v3 to v4 migration | `verification_flag` / `validation_flag` become `observationverification_id` / `observationvalidity_id`. Duplicate periods are resolved by keeping the valid, later row. |

The API import pipeline runs these steps:

1. Validate the input.
2. `import_value := value`. An empty value becomes **-9900** with validity -1 (since 4.502.39).
3. Refuse the whole import if any verified data exists in its range.
4. Check timestep and timezone.
5. Scale (`scaling_points`).
6. Calculate (`calculated_series`) and convert units (`converted_series`). -9900 is never converted, and a missing input gives a missing calculated value.
7. **Gap fill**: missing timestamps get rows with value -9900, validity -1 and verification 3.
8. Auto-flag: rows outside min/max or with repeated values get validity -1.
9. Write the rows and upsert them into `observations`.

### 5.3 How values leave

| Output | Status |
|---|---|
| **AQR3 OMR** | `observations` filtered by the year's `from_time` and the SP scope. Streamed, with gzip. A full year can be several hundred MB of CSV. |
| **UTD (up-to-date, formerly E2a)** | `GET /api/dataflow/utd?last_request=<ISO datetime>`, since 4.502.38. Needs only the `exporting` claim. Like the yearly export it is not filtered by the user's networks, so give it only to users who may see every network (a group with All networks). Returns the OMR CSV (same columns, formatting and SP scope as the yearly export) for every observation with `data_changed_at > last_request`, ordered by sampling point and time. Streamed, gzip when asked. `observations.data_changed_at` is indexed. Details below the table. |
| **E1a / E2a XML** | **Removed** in RAVEN 4. UTD replaces E2a. E1a (yearly primary data) is the yearly OMR table. |
| Observation CSV | `POST /api/exports/observations`. Aggregated means for users, not an EEA format. |

**What UTD counts as a change.** Since 4.502.41 `observations` has two timestamps, both set
by a database trigger (no application code sets them):

| Column | Moves when |
|---|---|
| `touched` | The row is written, by anything. Only used as the ResultTime fallback described below. |
| `data_changed_at` | The row is inserted, or `value`, `scaled_value` or `observationvalidity_id` actually change. Drives UTD and ResultTime. |

So a poll returns:

- new values and re-imported values that changed (API import, logger, direct database imports), and rescaled values;
- validity changes from Validate (including the grouped sampling points it updates), so EEA receives QC corrections.

It does **not** return:

- verification changes from Verify;
- updates that set a column to the value it already had (re-importing an identical file, re-applying the same flag);
- updates to other columns, such as `data_capture` backfills or plugin flags;
- rows a schema upgrade rewrites without changing their data.

**Upgrading to 4.502.41.** The upgrade fills `data_changed_at` from `touched` only for rows
written in the 7 days before it, so UTD polling carries on across the deploy without
rewriting the whole table. Older rows keep `data_changed_at` empty: UTD never returns them
until their data changes, and their ResultTime falls back to `touched`. A RAVEN 3 migration
keeps the RAVEN 3 `touched` as `data_changed_at`.

A delete is never reported: the row is gone, and `observation_log` only records updates.
Rows of sampling points outside the export scope are left out. -9900 rows are included, with
validity -1, as in the yearly OMR.

Request rules:

- A `last_request` in the future returns the header only.
- A missing or invalid `last_request` gives 400.
- A request without a token gives 401.
- A `last_request` without an offset is read in the database's time zone, not the reporting
  zone. Always send an offset.

### 5.4 Validation and verification flags

AQR3 OMR_08 and OMR_09 use the aq/observationvalidity and aq/observationverification
codelists. Raven stores their integer ids and the export writes them unchanged. In these
codelists the notations equal the ids.

| Raven `observationvalidity_id` | Meaning | How it is set |
|---|---|---|
| -99 | Not valid because of station maintenance or calibration | QC (`qc_validate`) |
| -1 | Not valid | Default. Also set by gap fill, auto-flagging and the logger rule (validity < 75). |
| 1 | Valid | import, QC |
| 2 | Valid, below detection limit | import, QC |
| 3 | Valid, below detection limit, replaced by 0.5 × the limit | import, QC |
| 4 | Valid, ozone measured with CCQM.O3.2019 | import, QC. The Validate menu offers it since 4.502.37. |

| Raven `observationverification_id` | Meaning | Rules |
|---|---|---|
| 1 | Verified | Locked. A database trigger blocks any change to value or validity. The API import refuses a whole file that overlaps verified data. |
| 2 | Preliminary verified | |
| 3 | Not verified | default |

---

## 6. Gotchas

| # | Gotcha |
|---|---|
| 1 | **Scope combines intent and capability.** A station is exported only when `report_to_eea` is true and `station_eoi_code IS NOT NULL`. A sampling point also needs its own `report_to_eea` and `pollutant_id > 0`. Turning a station off removes all its sampling points. `GET /api/dataflow/scope` (the Dataflow page's "Before you submit" panel) lists rows that are marked for reporting but cannot be exported. |
| 2 | **SPL, SPP and OMR use the full sampling point predicate.** They apply the same filter as SPO, so every exported location, process and measurement belongs to a sampling point declared in SamplingPoint.csv. |
| 3 | **The `> 0` test on pollutant ids is deliberate.** It drops NULL pollutants and also negative ids, which older plugin versions created as mirrored local pollutants. |
| 4 | **A series without unit or time resolution is left out of OMR.** A NULL `unit_id` or `time_resolution_id` is how a local series is stored (sub-hourly, or not a concentration). Such a series stays in SPO, SPL and SPP but is left out of OMR. To report its measurements, set both. |
| 5 | **Meteo parameters share the pollutant id space** (ids 51 and up, e.g. 51 = Wind velocity), so they pass `pollutant_id > 0`. aq/meteoparameter terms are not in the aq/pollutant codelist, so every table that requires a pollutant also leaves out pollutants whose URI is an aq/meteoparameter one. A meteo series marked for reporting is listed in the Dataflow page's "Before you submit" panel. The v3 to v4 migration sets `report_to_eea = false` on them. |
| 6 | **MOE, MRI, MRE, ARZ and CAM filter only on pollutant.** `models`, the MOE result tables, `assessment_regimes` and `compliance_assessment_method` have no `report_to_eea` column. CAM applies scope **when rows are derived**, so CAM is only current after a recalculation. |
| 7 | **AUT, ZGE, SRS, SRI, SRE, ADJ and DOC are not filtered at all.** Every zone, authority, SR area and document is exported. |
| 8 | **Vocabulary id convention.** `eea_*.id` holds the short EEA code and `uri` holds the full URI. Three rules produce the id: `notation`, `uri_suffix` (units, datatable, authorityinstance, environmentalobjective), and `numeric_uri_suffix` (pollutants, meteo). v3 databases had URI-keyed duplicates, which the upgrade merges. A careless delete in `eea_*` cascades into networks, stations and observations. |
| 9 | **The export writes `notation`, not the id**, except for AUT AuthorityInstance and DOC DataTable. Three consequences: <br>(a) An empty notation gives a blank column. <br>(b) **OMR Unit** is written as the vocabulary notation, e.g. `µg/m3`. The guide's OMR example writes `ug/m3` (varchar(20)). Check which spelling Reportnet QC accepts. <br>(c) **OMR TimeResolution depends on how the vocabulary was loaded.** With `eea_times` loaded from dd.eionet.europa.eu it exports `hour`, `day`, `var` and `week`, which matches the guide example (`hour`). A database seeded with uom/time abbreviations instead (`h`, `d`, `y or a`, `5min`) and never refreshed exports values that do not match the codelist. Refresh the vocabularies before reporting. The Dataflow page lists exported sampling points whose unit or time resolution URI is not from uom/concentration or aq/primaryObservation. |
| 10 | **Two timezone sources.** STA Timezone is the network's (`networks.timezone_id`). Every DATETIME offset comes from `settings.timezone_id`. If `settings.timezone_id` is NULL, all datetimes are written without an offset, and the Dataflow page warns. Observations are stored as naive times in the settings timezone, and the import rejects a file in any other timezone. |
| 11 | **The OMR year is filtered on `from_time`**, as naive local time with no conversion. |
| 12 | **Gap-fill values are exported.** Rows with value -9900 and validity -1 created by gap filling are not filtered, so OMR writes `Value = -9900.00, Validity = -1`. On a demo database they were about 6.5% of all observations. |
| 13 | **OMR Value has 3 decimals**, which is AQR3's decimal(10,3) (MRI and OMP Value too). Small mg/m³ or ng/m³ values still lose precision, while Raven stores numeric(255,5). |
| 14 | **Y/N/X booleans.** Hotspot, Supersite, FixedMeasurementReduction, IsExceedance and CorrectionFlag are `varchar(1)` holding Y, N or X. NULL means unknown and is written as an empty cell. Deletion stays boolean Y/N. The notations were taken from the guide because dd.eionet was down at the time, so verify them against the vocabulary. |
| 15 | **SamplingPointReferenceId** must be `SPOref_<EoI>_<4-digit pollutant>_<idx>` (varchar 32). **AssessmentMethodId** for a new point defaults to `SPO_<EoI>_<4-digit pollutant>_<100-999>`. SPO PollutantId itself is written without padding. |
| 16 | **AttainmentId is one per regime per year.** It is built from the regime id with the operator's `attainment_index`. `pollution_level_adjustment.attainment_id` has no FK, because an AttainmentId is shared by several CAM rows. When an operator changes the attainment index on Management → Assessment, step 3 (Compliance → Table), the adjustments move to the new AttainmentId once no CAM row still uses the old one. They stay behind only if the new id already has an adjustment for the same source, and the save message says so. Adjustments left on an AttainmentId that no CAM row has (for example after a recalculation removed it) are listed on the Dataflow page. |
| 17 | **Recalculating CAM preserves operator input.** Computed values override stored ones only when they are not NULL. `deletion` and `attainment_index` are never touched. Rows a run no longer produces are deleted, but only within the zones and pollutants of that run. |
| 18 | **CAM_05 can point to two tables.** `assessmentdata` has `sampling_point_id` *or* `model_id`, and `assessmentlocal_id` is a generated column. `compliance_assessment_method.assessment_method_id` has no FK. |
| 19 | **Grid.** MRI and SRI cells are snapped to the lower-left corner of their EPSG:3035 cell and de-duplicated. ZGE writes WGS84 (SRID 4326). The guide allows EPSG 3035, 4258 or 4326 for ZGE_03, so this is valid. |
| 20 | **Attachments are filenames, not files.** DOC_05 must be a `.pdf` and MRE_11 / SRE_04 a `.tif`, each at most 100 characters with no path. URLs belong in DOC_06. |
| 21 | **Management round-trip vs. AQR3.** `/api/exports/<table>` (v1) keeps the pre-AQR3 headers. `/api/v2/...` uses the AQR3-aligned database column names. Neither is the Reportnet format. See `import_via_api.md`. |
| 22 | **v3 lineage.** URI foreign keys become `eea_*.id`. `samples` and `observing_capabilities` are merged into `sampling_points` and `processes`. `sampling_points.from_time` falls back to `begin_position`. `settings.timezone_id` is taken from `networks.aggregation_timezone`. Zones get `aqzone`. SPL history, MOE results, ADJ, CAM and document attachments have no v3 source. |
| 23 | **Column widths are checked on demand.** Some Raven columns are wider than the guide allows. For example, `stations.station_eoi_code` is varchar(20) while STA_02 is varchar(10). The export never truncates. **Check column widths** on the Dataflow page (`GET /api/dataflow/widths?year=`) compares every exported value with the guide's varchar widths and lists the ones that are too long. One conflict is in the guide itself: MOE_07 MethodApplication is varchar(20), but three aq/modelapplication terms are longer: `spatialrepresentativeness` (25 characters), `airqualityconcentrations` (24) and `airqualityforecasting` (21). The check marks such codelist terms so they can be reported to EEA rather than "fixed". <br>**Assumptions (December 2026).** (a) RAVEN follows aq/modelapplication as it was loaded from dd.eionet.europa.eu while the site was up. Upgrading to 4.502.34 moved `sr` to `spatialrepresentativeness`, which EEA published on 2026-10-20. The guide's own MOE example rows still write `sr`, and dd.eionet could not be reached to check again. (b) EEA will accept these terms, that is, treat MOE_07 as varchar(50) like most codelist columns. Until EEA confirms this, Check column widths keeps listing them. If EEA says otherwise, a migration can move the rows back to `sr`. |
