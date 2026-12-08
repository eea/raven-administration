"""Import of particle number size distribution (PNSD) data into observations_pnsd.

A PNSD scan is one value per size bin per time step, all under ONE sampling point
(pollutant 6004), which is how AQR3 OMP reports it. `observations` is unique on
(sampling_point_id, from_time, to_time) and cannot hold it, so PNSD has its own table
(migration 044) and this, its own import. UFP total number concentration is an
ordinary series and goes through the normal observation import.

The input is long format, one row per bin:

    sampling_point_id, from_time, to_time, lower_range, upper_range, value
    [, validity][, verification][, temperature][, relative_humidity][, pressure]

lower_range/upper_range are the bin edges in nm. validity defaults to 1 (valid) and
verification to 3 (not verified), as for the logger push.

`prepare` is pure (no database) so its rules can be tested; `check_against_db` and
`upsert` need a cursor.
"""
import io
import time

import pandas as pd

from core.printcol import printcol

PNSD_POLLUTANT_ID = 6004

REQUIRED = ('sampling_point_id', 'from_time', 'to_time', 'lower_range', 'value')
OPTIONAL = ('upper_range', 'validity', 'verification',
            'temperature', 'relative_humidity', 'pressure')
KEY = ['sampling_point_id', 'from_time', 'lower_range']

# Column order of the COPY into the temp table, and of the INSERT.
_COPY_COLUMNS = ('sampling_point_id', 'from_time', 'to_time', 'lower_range', 'upper_range',
                 'value', 'observationvalidity_id', 'observationverification_id',
                 'temperature', 'relative_humidity', 'pressure')


class PnsdImportError(ValueError):
    """The file cannot be imported as it is; the message says why."""


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalise an uploaded PNSD frame. Raises PnsdImportError.

    Times stay timezone-aware if they were given that way; check_against_db compares
    the offset with the configured timezone and strips it.
    """
    df = df.rename(columns=lambda c: str(c).strip().lower())
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise PnsdImportError(f"Missing column(s): {', '.join(missing)}. Required: "
                              f"{', '.join(REQUIRED)}; optional: {', '.join(OPTIONAL)}")
    if df.empty:
        raise PnsdImportError('The file has no rows')

    for column in OPTIONAL:
        if column not in df.columns:
            df[column] = None

    df['sampling_point_id'] = df['sampling_point_id'].astype(str).str.strip()
    for column in ('from_time', 'to_time'):
        try:
            df[column] = pd.to_datetime(df[column])
        except (ValueError, TypeError) as e:
            raise PnsdImportError(f'{column} is not a date and time: {e}') from e

    def numeric(column, integer=False, default=None):
        values = pd.to_numeric(df[column], errors='coerce')
        given = df[column].notna() & (df[column].astype(str).str.strip() != '')
        bad = given & values.isna()
        if bad.any():
            row = df[bad].iloc[0]
            raise PnsdImportError(f'{column} is not a number at {row.sampling_point_id} '
                                  f'{row.from_time}: {row[column]!r}')
        if default is not None:
            values = values.fillna(default)
        if integer:
            fractional = values.notna() & (values != values.round())
            if fractional.any():
                row = df[fractional].iloc[0]
                raise PnsdImportError(f'{column} must be a whole number (AQR3 int) at '
                                      f'{row.sampling_point_id} {row.from_time}: {row[column]!r}')
            values = values.astype('Int64')
        df[column] = values

    numeric('lower_range', integer=True)
    numeric('upper_range', integer=True)
    numeric('value')
    numeric('validity', integer=True, default=1)
    numeric('verification', integer=True, default=3)
    for column in ('temperature', 'relative_humidity', 'pressure'):
        numeric(column)

    if df['lower_range'].isna().any():
        raise PnsdImportError('lower_range is empty on some rows; it is part of the key')
    if df['value'].isna().any():
        raise PnsdImportError('value is empty on some rows')
    if (df['to_time'] <= df['from_time']).any():
        row = df[df['to_time'] <= df['from_time']].iloc[0]
        raise PnsdImportError(f'to_time is not after from_time at {row.sampling_point_id} '
                              f'{row.from_time}')
    upper = df['upper_range']
    inverted = upper.notna() & (upper <= df['lower_range'])
    if inverted.any():
        row = df[inverted].iloc[0]
        raise PnsdImportError(f'upper_range is not above lower_range at {row.sampling_point_id} '
                              f'{row.from_time}, bin {row.lower_range}')
    duplicated = df.duplicated(KEY)
    if duplicated.any():
        row = df[duplicated].iloc[0]
        raise PnsdImportError(f'Bin {row.lower_range} appears twice at {row.sampling_point_id} '
                              f'{row.from_time}')
    return df


def check_against_db(cursor, df: pd.DataFrame, settings_offset_minutes: int):
    """Rules that need the database. Mutates df: strips a checked timezone."""
    ids = sorted(df['sampling_point_id'].unique().tolist())
    cursor.execute('SELECT id, pollutant_id FROM sampling_points WHERE id = ANY(%(ids)s)',
                   {'ids': ids})
    found = {row['id']: row['pollutant_id'] for row in cursor.fetchall()}
    unknown = [i for i in ids if i not in found]
    if unknown:
        raise PnsdImportError(f"Unknown sampling point(s): {', '.join(unknown[:5])}")
    not_pnsd = [i for i in ids if found[i] != PNSD_POLLUTANT_ID]
    if not_pnsd:
        raise PnsdImportError(
            f"Not a PNSD sampling point (pollutant {PNSD_POLLUTANT_ID}): {', '.join(not_pnsd[:5])}. "
            'UFP total number concentrations are ordinary series: import them through '
            '/api/imports/observations.')

    if df['from_time'].dt.tz is not None:
        offsets = df['from_time'].apply(lambda t: t.utcoffset().total_seconds() / 60).unique()
        if len(offsets) > 1:
            raise PnsdImportError('The file mixes timezones; all timestamps must share one')
        if offsets[0] != settings_offset_minutes:
            raise PnsdImportError(
                f'The file is in UTC{offsets[0] / 60:+g}, Raven is configured for '
                f'UTC{settings_offset_minutes / 60:+g}')
        if df['to_time'].dt.tz is None:
            raise PnsdImportError('from_time has a timezone and to_time does not')
        df['from_time'] = df['from_time'].dt.tz_localize(None)
        df['to_time'] = df['to_time'].dt.tz_localize(None)

    cursor.execute("""
        SELECT o.sampling_point_id, o.from_time, o.lower_range
          FROM observations_pnsd o
         WHERE o.sampling_point_id = ANY(%(ids)s)
           AND o.from_time BETWEEN %(min)s AND %(max)s
           AND o.observationverification_id = 1
         LIMIT 1
    """, {'ids': ids, 'min': df['from_time'].min().to_pydatetime(),
          'max': df['from_time'].max().to_pydatetime()})
    verified = cursor.fetchone()
    if verified:
        raise PnsdImportError(
            f"Import blocked: verified data already exists for {verified['sampling_point_id']} "
            f"at {verified['from_time']} (bin {verified['lower_range']}). Verified data "
            'cannot be overwritten.')


def _cell(value):
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return r'\N'
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return str(value)


def _to_copy(df: pd.DataFrame):
    frame = df.rename(columns={'validity': 'observationvalidity_id',
                               'verification': 'observationverification_id'})
    out = io.StringIO()
    for row in frame[list(_COPY_COLUMNS)].itertuples(index=False):
        out.write('\t'.join(_cell(v) for v in row) + '\n')
    out.seek(0)
    return out


def upsert(cursor, df: pd.DataFrame) -> int:
    """Write the bins. A bin already stored for the same scan is replaced."""
    bench = time.perf_counter()
    cursor.execute("""
        CREATE TEMP TABLE pnsd_source (
            sampling_point_id varchar(100), from_time timestamp, to_time timestamp,
            lower_range integer, upper_range integer, value numeric(255, 5),
            observationvalidity_id integer, observationverification_id integer,
            temperature numeric(10, 3), relative_humidity numeric(10, 3),
            pressure numeric(10, 3)
        ) ON COMMIT DROP
    """)
    cursor.copy_from(_to_copy(df), 'pnsd_source', columns=_COPY_COLUMNS, null=r'\N')
    cursor.execute(f"""
        INSERT INTO observations_pnsd ({', '.join(_COPY_COLUMNS)})
        SELECT {', '.join(_COPY_COLUMNS)} FROM pnsd_source
        ON CONFLICT (sampling_point_id, from_time, lower_range) DO UPDATE SET
            to_time                    = EXCLUDED.to_time,
            upper_range                = EXCLUDED.upper_range,
            value                      = EXCLUDED.value,
            observationvalidity_id     = EXCLUDED.observationvalidity_id,
            observationverification_id = EXCLUDED.observationverification_id,
            temperature                = EXCLUDED.temperature,
            relative_humidity          = EXCLUDED.relative_humidity,
            pressure                   = EXCLUDED.pressure
    """)
    written = cursor.rowcount
    cursor.execute('DROP TABLE pnsd_source')
    printcol(f'- PNSD upsert of {written} bins took {time.perf_counter() - bench} seconds')
    return written


# ---------------------------------------------------------------------------
# Reading, for the Historical data heatmap and POST /api/data/pnsd
# ---------------------------------------------------------------------------

# Averaging a spectrum keeps the bins: one mean per bin per period, over the valid
# scans only (validity >= 1, as the statistics do). 'raw' returns the stored scans,
# with their flags, so invalid ones can be shown as such.
AGGREGATES = {'raw': None, 'hour': '1 hour', 'day': '1 day', 'month': '1 month'}
READ_LIMIT = 200000


def read(cursor, sampling_point_id, from_dt, to_dt, aggregate='raw', limit=READ_LIMIT):
    """The bins of one PNSD sampling point in [from_dt, to_dt), in long format.

    Returns {'aggregate', 'truncated', 'rows', 'meta'}. Times are 'YYYY-MM-DD HH24:MI:SS'
    strings in Raven's timezone, as stored (jsonify would turn datetimes into RFC 1123
    text). `n` is the number of valid scans behind an averaged value (1 for raw).
    """
    if aggregate not in AGGREGATES:
        raise PnsdImportError(f"aggregate must be one of {', '.join(AGGREGATES)}")
    params = {'id': sampling_point_id, 'from_dt': from_dt, 'to_dt': to_dt, 'limit': limit + 1}
    fmt = "'YYYY-MM-DD HH24:MI:SS'"
    if AGGREGATES[aggregate] is None:
        sql = f"""
            SELECT to_char(from_time, {fmt}) AS from_time, to_char(to_time, {fmt}) AS to_time,
                   lower_range, upper_range, value::float AS value,
                   observationvalidity_id AS validity, observationverification_id AS verification,
                   temperature::float AS temperature, relative_humidity::float AS relative_humidity,
                   pressure::float AS pressure, 1 AS n
              FROM observations_pnsd
             WHERE sampling_point_id = %(id)s
               AND from_time >= %(from_dt)s AND from_time < %(to_dt)s
             ORDER BY from_time, lower_range
             LIMIT %(limit)s"""
    else:
        unit = aggregate                       # date_trunc field: hour, day, month
        params['step'] = AGGREGATES[aggregate]
        sql = f"""
            SELECT to_char(p, {fmt}) AS from_time,
                   to_char(p + %(step)s::interval, {fmt}) AS to_time,
                   lower_range, max(upper_range) AS upper_range, avg(value)::float AS value,
                   1 AS validity, min(observationverification_id) AS verification,
                   avg(temperature)::float AS temperature,
                   avg(relative_humidity)::float AS relative_humidity,
                   avg(pressure)::float AS pressure, count(*) AS n
              FROM (SELECT date_trunc('{unit}', from_time) AS p, * FROM observations_pnsd
                     WHERE sampling_point_id = %(id)s
                       AND from_time >= %(from_dt)s AND from_time < %(to_dt)s
                       AND observationvalidity_id >= 1) o
             GROUP BY p, lower_range
             ORDER BY p, lower_range
             LIMIT %(limit)s"""
    cursor.execute(sql, params)
    rows = cursor.fetchall()

    cursor.execute("""
        SELECT sp.id AS sampling_point_id, s.name AS station,
               COALESCE(NULLIF(u.notation, ''), u.id) AS unit,
               COALESCE(NULLIF(t.notation, ''), t.id) AS timestep
          FROM sampling_points sp
          JOIN stations s ON s.id = sp.station_id
          LEFT JOIN eea_concentrations u ON u.id = sp.unit_id
          LEFT JOIN eea_times t ON t.id = sp.time_resolution_id
         WHERE sp.id = %(id)s
    """, {'id': sampling_point_id})
    meta = cursor.fetchone()
    return {'aggregate': aggregate, 'truncated': len(rows) > limit,
            'rows': rows[:limit], 'meta': meta}
