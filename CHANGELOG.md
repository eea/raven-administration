# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

- Ultrafine particles (AAQD 2024/2881): particle number size distribution (PNSD)
  is stored in `observations_pnsd`, imported through `POST /api/imports/pnsd` and
  reported in AQR3 OMP `ObservationMeasurementResultPNSD.csv`. Sampling points get a
  PNSD Inversion field (OMP_17, `aq/PNSDinversion`). The unit `particles.cm-3`, used
  by UFP total number series in OMR, is now in the offline seed. Migration 044.
- AQR3 export follows the online reporting guide, which supersedes the June 2026
  workbook: Value 3 decimals, latitude/longitude 6 decimals, CAM_12 renamed
  `RelativeUncertaintyValue`, and the guide's column widths.
- Vocabulary loader: AUT_03, SPP_08 and SPP_09 try the online guide's vocabularies
  first (`aq/authorityrole`, `aq/samplingprocessmethod`, `aq/samplingprocessequipment`),
  then fall back to the old ones. DOC_03 reads `aq/documenttype`. The six Y/N/X flags
  stay CHECK-constrained columns. Deletion stays boolean and is exported Y/N.
- Recalculate compliance checks the online guide's CAM key (AttainmentId +
  AssessmentMethodId + DataAggregationProcessId). Two regimes that give a sampling
  point the same AttainmentId are reported as `attainment_clash` rather than
  exported as duplicate keys. The CAM CSV is ordered by AttainmentId.

## [4.0.0]

- Upgraded frontend and backend packages
- Refactor to use ag-grid
- Small design changes
