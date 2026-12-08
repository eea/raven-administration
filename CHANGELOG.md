# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

- **PNSD heatmap in Historical data.** A PNSD sampling point (pollutant 6004) is drawn as
  a heatmap: time × particle size (log), concentration as colour (log, 2nd–98th
  percentile), with a tooltip per cell. Raw shows every scan with invalid ones grey;
  Hour/Day/Month show the mean of each bin over the valid scans.
- `POST /api/data/pnsd` takes an optional `aggregate` (`raw`, `hour`, `day`, `month`),
  returns times as `YYYY-MM-DD HH:MM:SS` instead of RFC 1123 text, and includes the
  sampling point's station and unit.
- The Historical data series list includes `pollutant_id`.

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
