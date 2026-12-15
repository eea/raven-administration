# RAVEN 3 to RAVEN 4: what changed

This guide is for people who know RAVEN 3 and are moving to RAVEN 4: users, administrators
and anyone who reads the database. It describes the differences and does not repeat the
other guides:

- [raven_pages.md](raven_pages.md) describes every RAVEN 4 page.
- [raven_db_vs_reporting_schema.md](raven_db_vs_reporting_schema.md) maps the RAVEN 4 database
  onto the AQR3 v5.02 reporting tables.
- `sql/raven4_migrate/README.md` explains how to copy a RAVEN 3 database into RAVEN 4.

## Contents

1. [In short](#1-in-short)
2. [Reporting](#2-reporting)
3. [Database](#3-database)
4. [Pages](#4-pages)
5. [Users, groups and permissions](#5-users-groups-and-permissions)
6. [Installing and running](#6-installing-and-running)
7. [Moving a RAVEN 3 database to RAVEN 4](#7-moving-a-raven-3-database-to-raven-4)

---

## 1. In short

| Area | RAVEN 3 | RAVEN 4 |
|---|---|---|
| What is reported | INSPIRE/AQD **XML** for dataflows B, C, D, E1a, E2a and G | **AQR3 v5.02 CSV** tables for **Reportnet 3** (AUT, STA, SPO, SPL, SPP, MOE, OMR, MRI, MRE, ZGE, ARZ, CAM, SRS, SRI, SRE, ADJ, DOC) |
| Up-to-date data | E2a XML | UTD: the OMR CSV, rows changed since the last request |
| Compliance | Attainments and exceedances entered by hand (dataflow G) | Compliance rows (CAM) **calculated** from the measurements; hand-entered figures are kept between recalculations |
| Code lists | Foreign keys held full EEA URIs | Foreign keys hold the code-list **notation or id**; the URI is a column of the code-list table |
| Model | Separate tables for samples and observing capabilities | Samples folded into sampling points, observing capabilities folded into sampling processes |
| New reporting entities | – | Documents, spatial representativeness, models and objective estimation, pollution level adjustments, sampling point location history |
| Pages | Plain tables | AG Grid tables with column chooser, filters, context menu, deep links and CSV upload/download; new Dashboard, Statistics, Exceedances, R Notebook, Plugins and Finish the upgrade pages |
| Checks before submitting | – | Dataflow's *Before you submit* panel, *Check column widths*, and Misc → Finish the upgrade |
| Database upgrades | Run SQL scripts by hand | Numbered migrations applied automatically when the API starts |
| Extensions | – | Plugin system, R Notebook, read-only MCP server for AI assistants |

---

## 2. Reporting

### 2.1 From XML dataflows to AQR3 tables

RAVEN 3 built one XML document per dataflow. RAVEN 4 builds the AQR3 v5.02 tables, which
Reportnet 3 takes as CSV. The XML generators are gone. The `SHOWREPORTNET3` switch, which
enabled an early Reportnet 3 CSV export, is gone as well: the AQR3 export is the
only export.

| RAVEN 3 dataflow | Content | RAVEN 4 AQR3 tables |
|---|---|---|
| B | Zones | **ZGE** (zone geometry). The zone attributes are reported in **ARZ**. |
| C | Assessment regimes | **ARZ** |
| D | Networks, stations, sampling points, processes, samples | **STA**, **SPO**, **SPL**, **SPP** |
| D1b (not supported in RAVEN 3) | Models and objective estimation | **MOE** |
| E1a | Validated measurements | **OMR** |
| E1b (not supported in RAVEN 3) | Modelled data | **MRI**, **MRE** |
| E2a | Up-to-date measurements | **UTD** (OMR columns), see [2.2](#22-e2a-becomes-utd) |
| G | Attainments, exceedance descriptions | **CAM**, plus **ADJ** for pollution level adjustments |
| Responsible authority in every XML | – | **AUT** |
| – | Spatial representativeness | **SRS**, **SRI**, **SRE** (new) |
| – | Documentation | **DOC** (new) |

Settings that only made sense for XML are gone: the INSPIRE `namespace`, `observation_prefix`,
`language_code` and the `uom_m` unit. RAVEN 4 settings hold the **country** (CountryCode in
every table) and the **reporting time zone** (the UTC offset every exported datetime carries).

### 2.2 E2a becomes UTD

`GET /api/dataflow/e2a` is replaced by `GET /api/dataflow/utd?last_request=`. It answers with
the OMR CSV columns rather than XML, so one parser reads both the yearly export and the
updates. A row is sent when its data changed after `last_request`: a new value, or a change to
the value, scaled value or validity. A change to verification alone is not sent. See
[dataflow_e2a.md](dataflow_e2a.md).

### 2.3 Compliance is calculated

In RAVEN 3 attainments were generated or typed in on the Attainments page, exceedance
descriptions were entered on the Exceedances page, and both were reported as dataflow G. In RAVEN 4:

1. **Assessment regimes** get an AQR3 identifier (`ARE_<zone>_<pollutant>_<objective>_…_<year>_<n>`)
   and a classification year. Management → Assessment can generate the missing ones for a
   year, proposing the classification from the previous five years.
2. **Assessment data** links sampling points, models (`MOD_`) or objective estimates (`OBE_`)
   to regimes, each over a period.
3. **Recalculate compliance** (Dataflow, or Assessment step 3) writes the CAM rows:
   exceedance, data coverage, pollution level and the AttainmentId. Figures the calculation
   cannot produce are entered on the Compliance assessment method page and survive
   recalculation.
4. **Pollution level adjustments** (ADJ) replace the deductions in RAVEN 3's exceedance
   descriptions.

The RAVEN 3 tables `attainments`, `exceedancedescriptions` and `exceedingmethods` are still
copied by the migration, but nothing reports them, and there is no page for them.

### 2.4 Checks before submitting

RAVEN 3 had no checks before submitting: errors showed up when the XML was validated. RAVEN 4
checks first:

- **Dataflow → Before you submit** lists:
  - stations and sampling points left out of the export;
  - meteorological series, which are never exported;
  - code-list terms Reportnet 3 rejects;
  - a missing reporting time zone;
  - adjustments that no compliance row refers to.
- **Dataflow → Check column widths** lists values longer than the AQR3 column allows.
- **Misc → Finish the upgrade** lists what a database still lacks before it can be
  submitted, with a link to the page that fixes each item.

---

## 3. Database

### 3.1 Code lists

| | RAVEN 3 | RAVEN 4 |
|---|---|---|
| Foreign key value | The full URI, e.g. `http://dd.eionet.europa.eu/vocabulary/aq/measurementtype/automatic` | The notation, e.g. `automatic`; pollutants by number (`5` for PM10) |
| URI | Was the key | `uri` column on every `eea_*` table |
| Loading | `data.sql` | `populate_vocabularies.py` fetches the current lists from dd.eionet; `data.sql` is the offline fallback |
| Meteorological parameters | Mixed in with pollutants | Share the pollutant id space (`aq/meteoparameter`), but are never exported |
| Units that are not concentrations | `meteo_concentration.sql` put `uom/meteo` units in `eea_concentrations` | Sampling point `unit_id` stays empty, and the unit is kept as text by the sp-extended plugin |
| Organisational level | `aq/organisationallevel`, six terms | `aq/administrativelevel`: `local`, `national`, `regional`. `municipality` and `localauthority` become `local`; `international` is dropped. |

Nineteen code-list tables are new, among them `eea_authorityinstance`, `eea_zonecategory`,
`eea_spocategory`, `eea_modelapplication`, `eea_observationvalidity`,
`eea_observationverification`, `eea_aggregationprocess` and `eea_datatable`.

### 3.2 Tables merged, renamed or replaced

| RAVEN 3 | RAVEN 4 | What changed |
|---|---|---|
| `samples` | `sampling_points` | Inlet height, building distance and kerb distance are now sampling point columns |
| `observing_capabilities` | `processes` | A process belongs to one sampling point. Key: (id, sampling point, activity begin), so one process id can serve several points |
| `responsible_authorities` | `authorities` | Keyed like AQR3 AUT: authority instance, role and e-mail. One instance can have several authorities. |
| `assessmentregimes` | `assessment_regimes` | AQR3 ARZ columns, `ARE_` identifiers, classification year, classification document, resident population |
| `eea_organisationallevels` | `eea_administrativelevels` | See [3.1](#31-code-lists) |

### 3.3 Columns, table by table

Only the main differences are listed here. Columns marked AQR3 are named after the attribute
they report.

| Table | Gone | New or renamed |
|---|---|---|
| `settings` | `namespace`, `observation_prefix`, `language_code`, `uom_m` | `country_code_id`, `timezone_id`, `observation_log_config` |
| `networks` | `media_monitored`, `organisational`, `responsible_authority_id`, `begin_position`/`end_position`, `aggregation_timezone` | `network_organisational_level_id`, `timezone_id`, `network_document_id` |
| `stations` | `geom` (now separate coordinates), `city`, `municipality`, `area_classification`, the traffic fields (`distance_junction`, `traffic_volume`, `heavy_duty_fraction`, `street_width`, `height_facades`), `mobile`, `measurement_regime`, `media_monitored`, `begin_position`/`end_position` | `station_eoi_code` (was `eoi_code`), `station_national_code`, `latitude`/`longitude`/`altitude`, `station_area_id`, `supersite`, `report_to_eea`, `document_id` |
| `sampling_points` | `pollutant` (URI), `timestep`, `concentration`, `station_classification`, `assessment_type` (now per regime link), `mobile`, `measurement_regime`, `media_monitored`, the emission fields (`main_emission_sources`, `traffic_emissions`, `heating_emissions`, `industrial_emissions`), `used_aqd`, `change_aei_stations`, `begin_position`/`end_position` | `pollutant_id`, `time_resolution_id`, `unit_id`, `sampling_point_category_id`, `sampling_point_reference_id` (SPO), `emission_source_distance` (was `distance_source`), the `samples` columns, `hotspot`, `report_to_eea`, `use_in_public_api`, `daily_check` |
| `processes` | The free-text `other_*` fields, `cadence_*`, `duration_*`, `detection_limit*`, `uncertainty_estimate`, `documentation`, `qa_report`, `equiv_demonstration_report`, `responsible_authority_id` | `sampling_point_id`, `process_activity_begin`/`end`, `measurement_type_id`, `method_id`, `equipment_id`, `analytical_technique_id`, `equivalence_demonstrated_id`, `equipment_identifier`, and three document ids instead of the report fields |
| `zones` | `code`, `area`, `type`, `zone_type_uri`, `population`/`population_year`/`year` (population is now per regime), `responsible_authority_id` | `zone_national_code`, `zone_area`, `zone_category_id`, `zone_type_id` |
| `assessmentdata` | `assessmentregime_id` | `assessment_regime_id`, `sampling_point_id` or `model_id`, `from_time`/`to_time` |
| `observations` | `validation_flag`, `verification_flag`, `begin_position`/`end_position` | `observationvalidity_id`, `observationverification_id`, `data_capture`, `meta`, `data_changed_at` |
| `group` | – | `importing`, `plugin_permissions` |

### 3.4 Measurements

- **Validity** uses the EEA `observationvalidity` values. These are the numbers RAVEN 3 used
  (-99, -1, 1, 2, 3, 4), so they are copied unchanged.
- **Verification** uses the EEA `observationverification` values: 1 verified, 2 preliminary,
  3 not verified. RAVEN 3 had only 0 and 1. The migration maps 0 to 3 and 1 to 1.
- **One row per sampling point and period.** (sampling point, from, to) is unique in RAVEN 4.
  RAVEN 3 allowed duplicates. The migration keeps the valid one, and between equals the
  later import.
- **`data_changed_at`** records when a row's data last changed. UTD selects on it, and it is
  the OMR ResultTime.
- **`observation_log`** records changes to values, scaled values, validity and verification:
  who made each change, when, and from what to what. **`sampling_point_log`** keeps comments
  and events per sampling point. Neither existed in RAVEN 3.

### 3.5 New tables

| Table | Purpose |
|---|---|
| `documents`, `document_files` | AQR3 DOC, and the PDFs uploaded with it |
| `sampling_point_locations` | Location history of a sampling point (SPL) |
| `compliance_assessment_method` | Calculated compliance (CAM) |
| `pollution_level_adjustment` | ADJ |
| `models`, `moe_result_inline`, `moe_result_external` | Models and objective estimation (MOE, MRI, MRE) |
| `spatial_representativeness`, `srs_inline`, `srs_external`, `srs_uploads`, `srs_upload_points` | SRS, SRI, SRE |
| `directives`, `statistics` | Thresholds and aggregation settings for Data → Exceedances and Data → Statistics. A few RAVEN 3 installations had `directives`. |
| `aqi`, `notifications*` | Created by separate scripts in RAVEN 3; `schema.sql` now creates the tables |
| `observation_log`, `sampling_point_log` | See [3.4](#34-measurements) |
| `sampling_point_groups` | Groups of sampling points for processing |
| `user_favorites`, `user_log_preferences` | Saved views per user, and each user's choice of observation log rules |
| `plugin_registry` | Installed plugins and their settings |
| `schema_version` | Which migrations have been applied |

---

## 4. Pages

The menu groups have the same names in both versions. Their contents differ:

| Group | RAVEN 3 | RAVEN 4 |
|---|---|---|
| Management | Authorities, Zones, Networks, Stations, Sampling Points, Processes, Samples, Observing Capabilities, Assessment Regimes, Attainments, Exceedances | **Documents**, Authorities, Zones, Networks, Stations, Sampling Points (now with samples), **Sampling Processes** (processes and observing capabilities), **Assessment** (instead of Assessment Regimes, Attainments and Exceedances), **Spatial Representativeness**, **Models / OBE**, **Pollution Level Adjustments** |
| Data | Latest data, Historical data, Dataflow, Map | **Dashboard**, Latest data, Historical data, Dataflow, **Statistics**, **Exceedances**, Map, **R Notebook** |
| Import process | Manual import, Auto validate, Convert, Calculate, Scale | The same, plus **Groups** (sampling point groups). Manual import is now **Import**, with the import log below the upload |
| Quality control | Validate, Verify | Validate, Verify. Every change is recorded in the observation log and can be viewed per timestamp. |
| Misc | Settings, Pre aggregation, Local AQI, Notifications | The same, plus **Plugins** and **Finish the upgrade** |
| Access | Users, Groups | Users, Groups. Groups have more permissions; see [5](#5-users-groups-and-permissions). |

Three RAVEN 4 pages have no menu entry. They open from Assessment: Assessment regime
zones, Assessment data and Compliance assessment method.

**Exceedances moved.** RAVEN 3's Management → Exceedances was where exceedance descriptions
for dataflow G were entered. RAVEN 4's Data → Exceedances is something else: it checks every
sampling point of a pollutant against a directive's thresholds for a year.

**Common to all pages:**

- **Tables:** AG Grid, with sorting and a filter on every column, a column chooser that is
  remembered, and a context menu (edit, duplicate, delete, copy as CSV).
- **Deep links:** `?focus=` opens a page with the given rows selected.
- **CSV:** most management tables can be uploaded and downloaded as CSV.
- **Navigation:**
  - quick jump to any page (Ctrl+/);
  - a sidebar that collapses to icons, with a page filter;
  - six colour palettes;
  - Dashboard or Latest data as the start page.
- **Session:** a warning before it expires, with **Stay signed in**.

---

## 5. Users, groups and permissions

- **Importing:** a group can import measurements with the new *importing* permission. RAVEN 3
  required *management*, which also allows editing metadata. Groups with *management* can
  still import.
- **Plugin permissions:** plugins can add permissions, and they appear on the group page.
- **Session renewal:** `POST /api/auth/refresh` issues a new token before the old one expires.
- **Favourites:** users can save views, kept per user in `user_favorites`.
- **Unchanged:** the *network* limits on what a user sees, and the *allnetworks* claim.

---

## 6. Installing and running

| | RAVEN 3 | RAVEN 4 |
|---|---|---|
| Python / Node | 3.10 / 18 | 3.12+ / 24 |
| Frontend | Vue 3.2, Vite 3 | Vue 3.5, Vite 7, AG Grid, Chart.js |
| New database | Ten SQL scripts run in order | `schema.sql`, `data.sql` and a few seed scripts. `pre_aggregates.sql` and `meteo_concentration.sql` are no longer part of setup. |
| Upgrades | Run new scripts by hand | Migrations in `sql/migrations/` are applied each time the API starts, and recorded in `schema_version`. If one fails, the API does not start. |
| Version | – | `4.502.<DB>.<build>`, where 502 is AQR3 v5.02, read from the `VERSION` file that comes with the code; nothing to configure. Each release is tagged `v.4.502.<DB>.<build>` on GitHub, and Raven shows a notice when a newer one exists. |
| Containers | api, client (cron in a second compose file) | `api`, `client`, `cron` and `mcp` in one `docker-compose.yml`; `rnotebook` is optional |
| E-mail | SMTP | SMTP, or Microsoft Graph (`MAIL_METHOD=graph`) |
| Extensions | – | Plugins (Misc → Plugins); R Notebook with a read-only database role; read-only MCP server for AI assistants (`MCP_ENABLED=true`) |
| Documentation | README | README and the guides in `guides/`, also built as one HTML page (`node guides/build_html.mjs`) |

---

## 7. Moving a RAVEN 3 database to RAVEN 4

`sql/raven4_migrate/migrate_v3_to_v4.py` copies a RAVEN 3 database into a new, empty RAVEN 4
database and never changes the RAVEN 3 database. It runs in one transaction, so it either
completes or writes nothing. `--dry-run` runs everything and then rolls it back. How to run
it is in `sql/raven4_migrate/README.md`. It needs `psycopg2-binary`, `python-dotenv` and
`requests` (`sql/raven4_migrate/requirements.txt`), best in a virtual environment. Without
access to dd.eionet it uses the code lists bundled with Raven and loads them itself. Do not
run the fresh-install scripts on a migrated database.

**What it does:**

- converts URIs to code-list notations and ids, including the case and retired terms of
  [3.1](#31-code-lists);
- folds samples into sampling points and observing capabilities into processes;
- takes the country from the settings, or from the station EoI codes;
- takes the reporting time zone from the networks' aggregation time zone (RAVEN 3 had no
  setting for it);
- gives meteorological series `report_to_eea = false`;
- removes duplicate measurements (see [3.4](#34-measurements));
- copies attainments, exceedance descriptions and exceeding methods. Running it again
  replaces what was entered in those tables in RAVEN 4.

RAVEN 3 has no data for several AQR3 entities. Fill these in RAVEN 4 after the migration:

- sampling point location history;
- models and their results;
- spatial representativeness;
- pollution level adjustments;
- document attachments.

Compliance is not copied. Calculate it with **Dataflow → Recalculate compliance**.

**Afterwards**, open **Misc → Finish the upgrade** and work through it until it is empty.
Typical items:

- regime identifiers not in the `ARE_` format;
- missing classification documents;
- stations without an EoI code;
- authorities without an e-mail;
- sampling points that are not linked to a regime;
- compliance that has not been calculated.
