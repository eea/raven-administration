# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

- **User interface: keyboard, forms and clearer messages.** No migration.
  - Everything can be used with the keyboard. Dialogs keep the focus, close with Escape and
    give the focus back. Every grid with row actions has a "⋮" button at the end of the row;
    Shift+F10 or the menu key opens the same menu, and Enter does what a double-click does.
  - Forms with unsaved changes, and the R Notebook, ask before they are closed or the page is
    left. Save is locked while saving, so a double click no longer sends a row twice.
  - Delete questions name what is deleted, and Cancel has the focus.
  - The server's reason for a failure stays on the screen; several pages hid it at once or
    replaced it with a general text. An old message no longer closes a newer one early.
  - Pages that fail to load say so, with "Try again", instead of showing an empty grid.
  - Quick changes of year, period or series no longer show the slower, older answer.
  - CSV downloads quote values that hold commas, quotes or line breaks. The filter on
    Sampling point groups and the import log filters the rows; it only highlighted them.
  - Latest data writes "(late)" or "(stopped)" after the date, not only a colour.
  - Fields have labels for screen readers, and faint text and the default green are darker
    (WCAG AA contrast).
  - Import process -> Groups is now called "Sampling point groups". The addresses
    `/acess/users` and `/acess/groups` are now `/access/...`; the old ones still work.
  - The sign-in page loads without the grid library. Unused components and the
    `chartjs-plugin-autocolors` package are removed, and only the icon sets in use are
    installed (28 MB instead of 395 MB).

- **Operations (migration 049).**
  - Nightly refresh: a failure makes the job exit 1, is written to the container's output
    and is shown on Misc -> Pre aggregation, with the error. The page also warns when the
    last refresh is more than 36 hours old. A failure used to go to a file inside the
    container, and statistics could stand still unnoticed.
  - Sign-in: after 10 wrong passwords in 15 minutes for one user from one address, or 50
    from anywhere, sign-in for that user is refused (429) until the oldest is 15 minutes
    old. Others are not affected.
  - Historical, Dashboard and the observations export send rows as they are read. A year of
    24 hourly series took 420 MB in the API; now 15 MB. An export without data is an empty
    file, not an error.
  - Missing data: the e-mails and the Notifications page use the same rule. Series whose
    active period is over are left out, daily and slower series are late one step after
    their last value, and times are compared in the reporting time zone.
  - Cron container: works with environment variables only, without an `.env` file. The job
    schedule it prints at start holds no passwords.
  - AOT40 views: migration 048 and the nightly refresh could take hours on a large database
    (67 million observations). The vegetation view now takes 45 seconds there. Same values.
  - Python and client packages updated; pip-audit and npm audit report nothing. The unused
    `vue-follow-tooltip` is removed.

- **Calculations follow the directives' text (migration 048).** Reported numbers can change:
  recalculate the compliance table after upgrading.
  - Rounding: a level is rounded once, half up, to the limit's decimals just before it is
    compared (Decision 2011/850/EU, Annex I). An NO2 mean of 20.3 is not above 20; 20.5 is.
    Lead and benzene keep one decimal, and so do As, Cd and BaP under 2024/2881, which
    prints 6,0, 5,0 and 1,0. The Exceedances page, the compliance table and the proposed
    assessment threshold classification did not round. Stored levels are not rounded.
  - AOT40 is scaled to the possible hours of the period (2008/50/EC, Annex VII), not to the
    rows that happen to be stored; a series never above 80 has 0, not nothing. The five-year
    mean uses years with at least 85 % of the hours.
  - Historical showed no AOT40 and 0 % coverage unless every hour was valid.
  - Ozone days above 120, three-year mean: one valid year is enough (2024/2881, Annex I), and
    coverage is the share of valid days. A few days a year used to count as full coverage.
  - "3 days above": the days must follow each other. A missing day used to be skipped.
  - Series with steps shorter than an hour: averaged to hours before hours are counted, and
    their yearly coverage is of hours (a complete 10-minute series had 17 %).
  - Plans & Programs export: `eea_code` is the vocabulary's pollutant code. It was wrong for
    NO2, O3, NOx and As, and empty for several others.

- **Fixes from the December 2026 audit (migration 047).** Data:
  - Auto validate: flags are no longer lost when a stored value next to the import was
    involved, repeats are counted across imports and in daily and slower series, and a
    flag reaches the sampling point group whichever member it was set on.
  - Calculated series give the same result whether both inputs come in one file, in two,
    or from a logger each. Converted inputs were converted twice, and with a logger per
    input the result was stored as missing. Already stored results are not changed:
    import or rescale the period again to recalculate them.
  - A failed database commit is an error. It was answered as success, and the database
    connection was lost to the pool.
  - Creating a sampling point group failed on databases without its id sequence;
    migration 047 adds it.
  - Verify: Set verification and View history use the year of the row, not of the Year
    list, which may have been changed since.
  - Assessment links: dates no longer shift by the browser's time zone when saved.

  Exceedances:
  - Every sampling point is evaluated; one without a value used to stop the ones after it.
  - "Unknown" is shown when there is no value, or nothing over the threshold but less data
    than the directive asks for. These were counted as compliant.
  - Levels are converted to the threshold's unit; NOx, Pb, As, Cd, Ni and BaP are found
    under the vocabulary's names; deposition and other size fractions are left out.
  - The page, a single regime and the compliance table use one rule.

  Access:
  - Exceedances and Statistics show a network-limited user their own networks' series.
    Exceedances showed all, Statistics none.
  - Changing or deleting stations, sampling points, calculations, scaling points and
    groups needs access to every row involved, before and after the change.
  - Users without management rights no longer end in an endless /forbidden reload; Home
    opens the first page they may use.
  - An uploaded area file's name cannot point outside the temporary folder, and stored
    text is no longer run as HTML in grids.

  Docker Compose: GeoTIFF areas can be uploaded (the image lacked a library rasterio needs).

- **Forms and API agree on what is required.** The follow-up to the AQR3 form audit:
  - Zones: Save says which required fields are missing and outlines them, like the
    other forms; Category starts at aqzone (the select was blank).
  - Optional dropdowns on the edit forms have a "(none)" choice, so a value can be
    cleared again (e.g. an authority's Instance or Status, a regime's threshold).
  - Models: Result Encoding and Method Application are required by the API too.
  - Spatial Representativeness: an external area's Spatial Resolution is checked
    against the AQR3 grid steps, as an inline one's is.
  - Assessment Regimes: a new regime needs Zone, Objective Type, Protection Target,
    Reporting Metric and Classification Year in the API as in the form; existing
    regimes without them can still be edited.
  - Location periods: overriding the category to traffic, industrial, port or
    airport needs the distances that category requires (on the period or the
    sampling point); overriding the station area shows the guide's warning.
  - Widths from the online guide are checked on save: ZoneId 50, National Code 50,
    Zone Name 150, DocumentId 150, authority Instance Id 50, Email 150, Name and URL
    250. Ids that cannot be changed are checked when created only.

- **Input forms checked against the online AQR3 guide (migration 046).** Every
  management form's required fields were compared with the online reporting guide
  and with what the export needs. Raven no longer refuses what the guide allows:
  - Sampling point → Locations: a current period (no end) and a cleared number can be
    saved again; both failed (500 and 400).
  - Stations: Document is optional; it is Raven-internal and never reported.
  - Sampling points: Time resolution and Unit are required only when the series is
    reported to the EEA (a sub-hourly or weather series has no AQR3 term).
  - SRSId: a sampling point's id follows the guide, `SRS_<AssessmentMethodId>_<Metric>_<Year>`
    without an index; Generate builds that form. Older ids with `_<n>` stay valid.
  - Widths from the online guide: AssessmentRegimeId, AttainmentId, SRSId,
    SRSApplicationId and model ids up to 100 characters (was 50), ProcessId 150,
    StationNationalCode 50, AuthorityAddress 500, DocumentOriginalURL and the GeoTIFF
    attachments 250. Longer values used to fail with a 500.
  - Models: ResultEncoding `zone` (one value for the zone, e.g. an objective estimation).
  - Compliance: an Attainment Index outside 1–99 is a message, not a 500.

  And now requires what the guide requires: a network's Timezone (STA_06), and an
  authority's Person (AUT_09), which starts as "Not Reported" as the guide asks; the
  export writes "Not Reported" for older empty rows. Fields that are generated or
  recalculated are not made required; instead **Data → Dataflow → Before you submit**
  lists networks without a timezone, reported points without Active From or
  SamplingPointReferenceId, models without a pollutant, external results without a
  pollutant or GeoTIFF, regimes without Fixed Measurement Reduction, adjustments
  without a model, and compliance rows of past years without PollutionLevel (CAM_10)
  or RelativeUncertaintyValue (CAM_12).
- **Update from the web page (Docker Compose, opt-in).** "New version available" now
  opens a dialog with what is new and how to update. With the new `updater` container
  turned on (`COMPOSE_PROFILES=updater` and `UPDATER_TOKEN` in `.env`), users with
  Management and All networks get **Update now**: it fast-forwards the checkout to the
  release tag and runs `docker compose up -d --build`, shows the log, and reloads the
  page when the new version is up. The updater has the Docker socket, so it is off by
  default, publishes no port and only obeys the api. See "Updating from the web page"
  in the README.
- **Edit forms say why Save is disabled.** The Save button was disabled without saying
  why. The edit/create form now shows "Fill in the required fields: …" next to it (also
  as the button's hover text). Empty required fields are outlined in red, right away
  when editing an existing record and after a click on Save when creating one.
- **Docker upgrade rebuilds the client.** The `api` container only built the Vue client
  when the `client-dist` volume was empty, so after `docker compose up -d --build` the old
  client was served against the new API unless the manual rebuild step was run. The
  entrypoint now records the version the client was built from and rebuilds when it
  differs from the image's `VERSION`.
- **Sampling point distances required only where they apply.** Building, Kerb and
  Emission source distance were required for every sampling point, so a background
  point could not be saved without a distance to an emission source it does not have
  (and points migrated from Raven 3 have none). Now Building and Kerb distance are
  required only for a Traffic point and Emission source distance only for an
  Industrial, Port or Airport point; the fields move between Required and Optional as
  the Category changes, and the API checks the same rule. AQR3 makes none of SPL_13–15
  mandatory.
- **PNSD in Historical: table and Download.** A PNSD series was only a heatmap. It now
  also gets a PNSD table under the plot: Row view (one row per size bin) or Pivot view
  (one row per scan, one column per bin). Download saves it as a separate CSV,
  `historical_pnsd` or `historical_pnsd_pivot`.
- **Generate regimes says why a combination cannot be generated.** An EEA objective
  that names a vocabulary term Raven lacks (O3 LTO-H names reporting metric
  `daysAbove4`) used to be listed and then skipped with only "skipped 3". The generator
  now shows such rows greyed with a **Problem** column, leaves them out of Generate, and
  a run that skips anything says which and why. An NA classification (the only value
  for objectives without an assessment threshold) is no longer shown green.
- **Assessment tables: full-page icon, one "Table" label.** The embedded tables on
  Management → Assessment have an icon-only *Open as full page* button next to Columns,
  replacing the text button in the step header; step 3's *Edit table* is now *Table*
  like steps 1 and 2.
- **Finish the upgrade: unlinked sampling points counted for the latest year only.**
  The check counts sampling points marked Report to EEA, with data in the latest year
  with data, measuring a pollutant some regime covers, and with no link valid that year.
  It used to count every point without any link (meteo, series that ended years ago,
  monitoring-only pollutants): 163 on Malta, none a gap.
- **Observation import takes DataCapture (issue #18).** An optional `data_capture`
  column (percent, 0-100) in the observation CSV, manual or API, is stored and exported
  as AQR3 OMR_10 DataCapture, as series with a variable timestep such as bulk filters
  need. An empty cell or a file without the column keeps the stored value.
- **Zones: a 3035 geometry is transformed once (issue #17).** The zone editor kept its
  *Source EPSG* choice between openings, while a stored zone is always EPSG:4326, so
  opening a zone uploaded in 3035 and saving it again transformed it a second time. The
  choice now applies only to the file being uploaded and resets each time; a `crs` in
  the GeoJSON file sets it; the preview shows the geometry as stored (transformed by
  the API); and the API refuses coordinates that do not fit the given EPSG.
- **Verify: every station with data, working year list.** The station list and its
  years now come from the data range rather than the activity period, so stations whose
  sampling points have no activity end are listed with their years (on Malta, Attard
  and St. Paul's Bay were missing, and Gharb and Zejtun had an empty year list). The
  chosen year is kept when you change station if that station has data for it. Two
  stations with the same name show their id (*Msida Station (STA-MT00005)*).
- **Stricter SRSId check.** An SRSId must also name something that exists: its middle
  part an existing sampling point (AssessmentMethodId) or an existing zone plus a 4-digit
  pollutant, and its metric a reporting metric. `SRS_TEST_SPO_VLT_PM10_aMean_2025_1` had
  the right shape and passed before. The editor refuses such ids, Spatial
  Representativeness shows them in red (Id format: *Unknown sampling point or zone* /
  *Unknown reporting metric*), and Finish the upgrade lists them with the reason.
- **CAM CorrectionFlag and SRSId filled where Raven can tell.** Recalculate compliance
  sets CorrectionFlag X (not applicable) for a sampling point whose processes in the year
  all use the reference method or have none (equivalence `ref`/`noRef`), as for model
  rows; Y/N for an equivalent method is still entered. An empty CAM SRSId is linked to an
  existing spatial representativeness area whose id was built from the row's own parts
  (assessment method or zone+pollutant, reporting metric, year). Typed values always win.
- **Finish the upgrade flags SRS identifiers.** An SRSId outside the mandatory AQR3
  format, and a CAM SRSId naming no area, are listed as blockers (also on Dataflow).
  On Spatial Representativeness such an SRSId is shown in red, and an optional **Id
  format** column lets you filter on them.
- **Import page with an import log; manual imports run in the background.** Import
  process → **Import** (was *Manual import*) has the upload on top and the import log
  below: every import, manual or API, with type, file, user, start and end time,
  duration, status (queued/running/done/failed/interrupted), the current stage, rows
  inserted and updated, sampling points, data period and the error, and a Columns
  button. An upload returns at once and imports in the background; RAVEN says when it
  is done, wherever you are in the app. Scripts calling `POST /api/imports/observations`
  without `background=1` still wait for the result, now with inserted/updated counts.
  Migration 045 (`import_log`); rows are kept 90 days.
- **Tables follow the window.** A table without flexible columns (Exceedances,
  Statistics) kept the column widths of the window it was opened in; it now fits
  again when the window is resized.
- **Import errors name the problem.** An unknown sampling point lists the ids, and
  duplicate timestamps name the first one.
- **Finish the upgrade leaves the menu when it is done.** Misc → Finish the upgrade is
  hidden once its checklist is empty; the page is still at `/misc/upgrade`.
- **PNSD heatmap in Historical data.** A PNSD sampling point (pollutant 6004) is drawn as
  a heatmap: time × particle size (log), concentration as colour (log, 2nd–98th
  percentile), with a tooltip per cell. Raw shows every scan with invalid ones grey;
  Hour/Day/Month show the mean of each bin over the valid scans.
- `POST /api/data/pnsd` takes an optional `aggregate` (`raw`, `hour`, `day`, `month`),
  returns times as `YYYY-MM-DD HH:MM:SS` instead of RFC 1123 text, and includes the
  sampling point's station and unit.
- The Historical data series list includes `pollutant_id`.
- **Raven 3 → 4 migration without dd.eionet** (feedback from Luxembourg)
  - Offline, the script loads `sql/data.sql` and `sql/meteo.sql` itself; there is no
    manual `psql` step any more.
  - `data.sql` can be run again: every insert is `ON CONFLICT DO NOTHING`, and the
    `settings` row is only added to an empty table. It now includes pollutant 3
    (Strong acidity, SA).
  - Before copying, the script adds every pollutant or meteoparameter the v3 data uses
    that the code list lacks, taken from v3's own `eea_pollutants`. Previously this
    stopped the run with a ForeignKeyViolation.
  - `sql/raven4_migrate/requirements.txt` includes `requests`, and the README has a
    virtual-environment recipe for Ubuntu 24.04 (`externally-managed-environment`).
    Without `requests`, the script says so and goes offline; `populate_vocabularies.py`
    exits with a clear message instead of a traceback.
- **Version comes with the code; `APP_VERSION` is gone.** The release version is in the
  `VERSION` file at the repository root, and each release is tagged `v.4.502.<DB>.<build>`
  on GitHub. Every install reports the same number for the same code, with nothing to
  configure; a checkout without the file reports `4.502.<newest migration>`. The update
  notice compares against v4 tags only, so the Raven 3 tags (3.6.0) no longer show as newer.

## [4.502.44.1] - 2026-12-08

- **Ultrafine particles (AAQD 2024/2881)**
  - Particle number size distribution (PNSD) stored per size bin in `observations_pnsd` (migration 044).
  - PNSD import `POST /api/imports/pnsd` and read `POST /api/data/pnsd`.
  - New AQR3 table OMP `ObservationMeasurementResultPNSD.csv` (18 tables in all).
  - Sampling points get a **PNSD Inversion** field (OMP_17, `aq/PNSDinversion`).
  - Unit `particles.cm-3` is available on every install, including ones that never loaded
    EEA's vocabularies (migration 044 and the offline seed). UFP and PNSD series use it.
  - User guide: `guides/pnsd_user_guide.md`.
- **AQR3 export follows the online reporting guide**, which supersedes the June 2026 workbook
  - Value written with 3 decimals; latitude and longitude with 6.
  - CAM_12 renamed `RelativeUncertaintyValue`.
  - Column widths as in the guide (ids up to 100 characters, Unit 20).
- **Vocabularies**
  - AuthorityRole, sampling method and sampling equipment try the new vocabularies first
    (`aq/authorityrole`, `aq/samplingprocessmethod`, `aq/samplingprocessequipment`),
    then fall back to the old ones.
  - DocumentType reads `aq/documenttype`.
  - The Y/N/X flags are codelists enforced by CHECK constraints.
  - Deletion stays a true/false field, exported as Y/N.
- **Compliance (CAM)**
  - Recalculate compliance checks the guide's key: AttainmentId + AssessmentMethodId +
    DataAggregationProcessId.
  - Two regimes giving a sampling point the same AttainmentId are skipped as
    `attainment_clash` instead of exported as duplicate keys.
  - The CAM CSV is ordered by AttainmentId.
- **Docs:** reporting schema, API import and pages guides updated.

## [4.0.0]

- Upgraded frontend and backend packages
- Refactor to use ag-grid
- Small design changes
