# Ultrafine particles and PNSD in Raven

This guide covers how Raven handles ultrafine particles (UFP) and particle number size
distribution (PNSD), from 4.502.44 onwards. The Air Quality Directive recast (2024/2881)
requires both at supersites, and AQR3 v5.02 reports them in two places.

| What | Pollutant | Unit | Stored in | Imported through | Reported in |
|---|---|---|---|---|---|
| UFP total number concentration | 6003 `UFPs`, 6023 `UFPs >3nm`, 6024 `UFPs >4nm`, 6027 `UFPs >7nm` | `particles.cm-3` | `observations` (an ordinary series) | Processing → Import, or `POST /api/imports/observations` | OMR `ObservationMeasurementResult.csv` |
| Particle number size distribution | 6004 `PNSD` | `particles.cm-3` | `observations_pnsd`, one row per size bin | `POST /api/imports/pnsd` | OMP `ObservationMeasurementResultPNSD_<year>.csv` |

**About the screenshots.** They were taken on dev-raven4 (Malta / MT demo data) running
4.502.44.1. Dialogs were only opened, never saved.

## 1. UFP total number concentration

A UFP total number series works like any other series:

1. On **Management → Sampling Points**, create a sampling point with pollutant `6003`
   (or `6023`, `6024` or `6027` for a stated lower size limit) and unit `particles.cm-3`.
   Mark the station a supersite on **Management → Stations** (SPL_08 Supersite).
2. Import the data on **Processing → Import**, or through `POST /api/imports/observations`.
3. Validate and verify it on **Quality control** as usual.
4. It is exported in OMR with the other series.

The directive sets no limit or target values for UFP, so there is nothing to evaluate
exceedances against, and the AQI does not use it.

## 2. PNSD: how it is stored

A PNSD scan is one value per **size bin** per time step, and every bin of a scan belongs
to the **same sampling point**. This is how AQR3 OMP reports it: the key is CountryCode +
AssessmentMethodId + Start + LowerRange. The ordinary `observations` table holds one value
per sampling point and time step, so PNSD has its own table, `observations_pnsd`.

| Column | Meaning | AQR3 |
|---|---|---|
| `sampling_point_id` | The PNSD sampling point (pollutant 6004) | OMP_02 AssessmentMethodId |
| `from_time`, `to_time` | Start and end of the scan | OMP_03 Start, OMP_06 End |
| `lower_range`, `upper_range` | Bin edges in nm, whole numbers | OMP_04 LowerRange, OMP_13 UpperRange |
| `value` | Number concentration in the bin | OMP_07 Value (3 decimals) |
| `observationvalidity_id`, `observationverification_id` | Flags, as for other series | OMP_09 Validity, OMP_10 Verification |
| `temperature`, `relative_humidity`, `pressure` | Ambient conditions of the scan (°C, %, hPa) | OMP_14–16 |
| `data_changed_at` | Set when a row changes | OMP_12 ResultTime |

The inversion method (OMP_17 Inversion, vocabulary `aq/PNSDinversion`) is a property of
the instrument, not of each scan. It is therefore set once, on the sampling point.

## 3. Set up a PNSD sampling point

1. On **Management → Stations**, make sure the station is marked a supersite.
2. On **Management → Sampling Points**, add a sampling point with pollutant **6004 PNSD**,
   unit `particles.cm-3` and the scan's time resolution.
3. Set **PNSD Inversion**, the last field of the Add/Edit dialog, below Pollutant. EEA's
   vocabulary has one value today, `none`. In the grid the column is hidden by default;
   show it from **Columns**.

![The Edit Sampling Point dialog with the PNSD Inversion dropdown open](assets/screenshots/pnsd_samplingpoints__pnsd_inversion.png)

The process (Management → Sampling Processes) describes the instrument as usual: for example an
SMPS or a CPC from the measurement equipment list.

## 4. Import PNSD data

PNSD is imported through the API only. There is no import page for it yet. The file is a
CSV in long format, with one row per bin. The sampling point id below is an example:

```csv
sampling_point_id,from_time,to_time,lower_range,upper_range,value,temperature,relative_humidity,pressure
SPO_MT00010_6004_1,2025-03-01 10:00:00,2025-03-01 10:05:00,10,15,1523.457,18.2,61,1013.25
SPO_MT00010_6004_1,2025-03-01 10:00:00,2025-03-01 10:05:00,15,20,2210.004,18.2,61,1013.25
SPO_MT00010_6004_1,2025-03-01 10:00:00,2025-03-01 10:05:00,20,30,2874.910,18.2,61,1013.25
```

- **Required:** `sampling_point_id`, `from_time`, `to_time`, `lower_range` and `value`.
- **Optional:** `upper_range`, `validity` (default `1`, valid), `verification` (default
  `3`, not verified), `temperature`, `relative_humidity` and `pressure`.
- **Bin edges** are whole numbers of nm.
- **Times** are in Raven's timezone (Settings). A time with a different UTC offset is
  rejected.

Send it as the form field `file`. The user needs the *management* or *importing* claim and
access to all networks, the same as for the observation import. To get a token, see
[Import and export via API](import_via_api.md#authentication).

```bash
curl -X POST https://<raven>/api/imports/pnsd \
     -H "Authorization: Bearer <token>" \
     -F "file=@smps_2025-03.csv"
```

The reply gives the number of bins written and the sampling points they belong to:

```json
{"success": true, "bins": 4320, "sampling_points": ["SPO_MT00010_6004_1"]}
```

**Re-importing** a scan replaces its bins: a bin that exists with the same sampling point,
start time and lower edge is updated.

The whole file is **rejected**, and nothing is written, when:

- a sampling point does not exist, or is not a PNSD series (pollutant 6004). UFP totals go
  to `/api/imports/observations`;
- a bin appears twice in one scan, or `upper_range` is not above `lower_range`;
- `to_time` is not after `from_time`;
- a time carries a different UTC offset than Raven's timezone;
- any bin in the file's period is already **verified**. Verified data is not overwritten.

## 5. Plot and read PNSD data

### In Historical data

Select a PNSD sampling point on **Data → Historical data** and press **Plot data**. A PNSD
series is drawn as a **heatmap** rather than a line: time along the x-axis, particle size
(nm, log scale) up the y-axis, and the concentration in each bin as colour.

- The colour scale is logarithmic and runs from the 2nd to the 98th percentile of the
  plotted values, so a few spikes do not wash out the rest. The colour bar on the right
  gives the values.
- Hover over a cell to see its time, size bin and value.
- **Aggregation** chooses what each cell is:
  - *Raw* and *Original*: every stored scan. Invalid scans (validity below 1) are grey.
  - *Hour*, *Day*, *Month*: the mean of each bin over the valid scans of that period. The
    tooltip says how many scans the mean is based on. The seasonal and yearly choices
    also show monthly means. Moving means and AOT40 are not meaningful for a spectrum,
    so they show daily means.
- Each selected PNSD series gets its own heatmap. Ordinary series selected at the same
  time are still drawn as lines above them.
- At most 200 000 bin values are drawn. For a longer period with raw scans, the heatmap
  says so; choose a shorter period or Hour/Day.
- The values are also listed in a **PNSD** table under the plot. **Row view** has one row
  per size bin; **Pivot view** has one row per scan and one column per size bin, as most
  instruments write it. The table has its own Row/Pivot toggle on its title line. Invalid bins are tinted, and left empty in the pivot.
- **Download** (toolbar) saves the PNSD table as its own CSV, `historical_pnsd` or
  `historical_pnsd_pivot`, next to the file for any ordinary series. It holds the same
  values as the table, so the 200 000 limit applies to it too.

![A synthetic day of 5-minute scans, Original: a nucleation event from 10:00 grows to about 50 nm; the invalid hour 20:00–21:00 is grey](assets/screenshots/pnsd_historical__heatmap_raw.png)

![The same day with Aggregation Hour: hourly means per bin, the invalid hour left out](assets/screenshots/pnsd_historical__heatmap_hour.png)

A PNSD sampling point appears in the list once it has data.

### Through the API

```bash
curl -X POST https://<raven>/api/data/pnsd      -H "Authorization: Bearer <token>" -H "Content-Type: application/json"      -d '{"sampling_point_id": "SPO_MT00010_6004_1", "from_dt": "2025-03-01", "to_dt": "2025-03-02", "aggregate": "hour"}'
```

`aggregate` is `raw` (the default), `hour`, `day` or `month`, as in the heatmap. The
reply has the bins in long format (`from_time`, `to_time`, `lower_range`, `upper_range`,
`value`, `validity`, `verification`, the ambient conditions, and `n`, the number of scans
behind a mean), ordered by time and bin. Times are `YYYY-MM-DD HH:MM:SS` in Raven's
timezone. When `truncated` is `true`, ask for a shorter period or a coarser aggregate.

PNSD does not show on the Latest data or Quality control pages yet.

## 6. Report: AQR3 OMP

On **Data → Dataflow**, OMP is the last of the 18 tables, as
`ObservationMeasurementResultPNSD_<year>.csv`. Download it on its own, or with the others
in **Download all (ZIP)**. It holds every bin of the selected reporting year for the
reportable PNSD sampling points: the same sampling points `SamplingPoint.csv` reports.

![Data → Dataflow, with OMP in the last row](assets/screenshots/pnsd_dataflow__omp.png)

| AQR3 attribute | Written as |
|---|---|
| OMP_01 CountryCode | from Settings |
| OMP_02 AssessmentMethodId | the sampling point id |
| OMP_03 Start, OMP_06 End | the scan's `from_time`, `to_time` |
| OMP_04 LowerRange, OMP_13 UpperRange | integers |
| OMP_05 PollutantId | `6004` |
| OMP_07 Value | 3 decimals |
| OMP_08 Unit | the sampling point's unit |
| OMP_09 Validity, OMP_10 Verification | the stored flags |
| OMP_11 TimeResolution | the sampling point's time resolution |
| OMP_12 ResultTime | when the row last changed |
| OMP_14 Temperature, OMP_15 RelativeHumidity, OMP_16 Pressure | 3 decimals |
| OMP_17 Inversion | the sampling point's PNSD Inversion |

A record is withdrawn by reporting it again with Validity `-1`, as for OMR.

## 7. Limits today

- Import is API only, without a page in Raven.
- PNSD has no validation or verification screens; flags are set in the imported file.
- EEA has not yet published quality-control rules for OMP; the guide says they are
  "to be established".
