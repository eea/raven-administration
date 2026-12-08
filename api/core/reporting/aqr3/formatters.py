"""Value formatting for AQR3 v5.02 CSV output.

AQR3 has a small fixed set of value rules applied identically across all 17
tables. They live here so a fix lands once rather than in every table's row
builder.

Two rules are easy to get wrong and worth stating explicitly:

  * Empty means NULL, and only NULL. `0` is a legitimate BuildingDistance and
    `N` a legitimate Hotspot, so nothing here may use a falsy test.
  * Numerics are quantised to the scale the spec declares, not to whatever the
    database happens to store. Latitude is decimal(9,6) in AQR3 but
    numeric(10,7) in `stations`; emitting 7 decimals overruns the declared scale.

The declared types are the online reporting guide's (eeadata.github.io), which
supersedes the June 2026 workbook.
"""
import json
from core.reporting.aqr3.yesno import to_code


def text(value):
    """Plain string. NULL -> empty."""
    return '' if value is None else str(value)


def integer(value):
    """AQR3 numeric with no decimals (PollutantId, X, Y, years, resolutions)."""
    if value is None:
        return ''
    return str(int(value))


def decimals(dp):
    """Build a formatter quantising to `dp` decimal places.

    Mirrors the scale of the spec's SQL type, e.g. decimal(8,4) -> decimals(4).
    """
    def fmt(value):
        if value is None:
            return ''
        return f'{float(value):.{dp}f}'
    fmt.__name__ = f'decimals{dp}'
    return fmt


def boolean(value):
    """AQR3 `bit`/`boolean` as `Y`/`N`.

    The guide's normative `Attributes` sheet gives the remark "Y/N" for every `bit`
    attribute (SPL_07, SPL_08, ARZ_15, CAM_14, CAM_18 and the plans tables), and
    4sFera's review of the Raven 4 CSVs against the guide (2026-11-20) asked for
    exactly that. The example sheets disagree with each other (`Y`/`N`, `0`,
    `TRUE`/`FALSE`), so the remark is what is followed.

    EEA's only value-domain QC rule for a boolean, `Airquality_R3.qc.[SPL_07_A]`,
    accepts Y, N, YES, NO, TRUE and FALSE, so `Y`/`N` passes it.

    Five of those booleans are controlled by a vocabulary with a third value, X (not
    applicable), and are written by `yes_no_na` instead; this one is left for the
    plain bits (CAM_18 Deletion and the plans tables). yesno.to_code is the reading
    half; tests/unit/test_aqr3_boolean_literal.py fails if the two drift apart.
    """
    if value is None:
        return ''
    return 'Y' if value else 'N'


def yes_no_na(value):
    """A vocabulary-controlled AQR3 boolean: Y, N or X (not applicable).

    SPL Hotspot, SPL Supersite, ARZ FixedMeasurementReduction, CAM IsExceedance and
    CAM CorrectionFlag (4sFera, 2026-11-25; see core/reporting/aqr3/yesno.py). The
    columns store the code, so it is written as it is; a legacy boolean is converted.
    NULL -- unknown or unset -- is an empty cell, never X.
    """
    code = to_code(value)
    return code or ''


def datetime_with(offset):
    """Build a datetime formatter appending the reporting timezone offset.

    AQR3 datetimes are 'YYYY-MM-DD HH:MM:SS' plus the offset of the timezone the
    country reports in (eea_timezones.timezone_offset, e.g. '+01:00' or 'Z').
    """
    def fmt(value):
        if value is None:
            return ''
        stamp = value.strftime('%Y-%m-%d %H:%M:%S')
        return f'{stamp}{offset}' if offset else stamp
    fmt.__name__ = 'datetime'
    return fmt


def geojson_feature(value):
    """Wrap a PostGIS GeoJSON geometry as a Feature carrying its SRID.

    ZGE_03 ZoneGeometryGeoJson expects a Feature, not a bare geometry, and the
    EEA examples carry the SRID as a property.
    """
    if value is None:
        return ''
    return json.dumps(
        {'type': 'Feature', 'geometry': value, 'properties': {'srid': '4326'}},
        separators=(',', ':'))


# Convenience aliases matching the scales AQR3 actually uses.
coordinate = decimals(6)   # decimal(9,6)  — Latitude, Longitude (online guide; the
                           # June 2026 workbook had decimal(8,4))
metres = decimals(1)       # decimal(10,1) — Altitude, InletHeight, distances
percent = decimals(2)      # decimal(5,2)  — DataCoverage, MQI, DataCapture
concentration = decimals(2)  # decimal(10,2) — ZoneArea
value = decimals(3)        # decimal(10,3) — OMR, MRI and OMP Value (online guide; the
                           # June 2026 workbook had decimal(10,2))
level = decimals(3)        # decimal(10,3) — PollutionLevel
