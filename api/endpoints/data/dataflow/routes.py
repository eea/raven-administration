"""AQR3 v5.02 Reportnet3 CSV export endpoints.

Every table is served by the same two handlers, driven by the registry in
core/reporting/aqr3/spec.py — adding a reporting table needs no change here.
"""
from dataclasses import replace
from datetime import datetime

from flask import Blueprint, Response, jsonify, request, stream_with_context
from werkzeug.exceptions import BadRequest, NotFound

from core.database import CursorFromPool
from core.jwt_ext_custom import jwt_required_with_exporting_claim
from core.reporting.aqr3 import AQR3_TABLES, build_context, build_zip, resolve
from core.reporting.aqr3.compliance import persist_compliance
from core.reporting.aqr3.spec import OMR_UTD, is_meteo
from core.reporting.aqr3.widths import check_widths
from core.reporting.aqr3.writer import primed, stream_csv
from endpoints.data.dataflow.models import DataflowModelUtd

dataflow_endpoint = Blueprint('dataflow', __name__)


def _requested_year():
    """Reporting year from the JSON body, if present."""
    data = request.get_json(silent=True) or {}
    year = data.get('year')
    if year in (None, ''):
        return None
    try:
        return int(year)
    except (TypeError, ValueError):
        raise BadRequest('Year must be a valid integer')


@dataflow_endpoint.route('/api/dataflow/csv/tables', methods=['GET'])
@jwt_required_with_exporting_claim()
def list_tables():
    """The registry, so the client renders the export list from one source."""
    return jsonify([
        {
            'code': spec.code,
            'name': spec.name,
            'filename': spec.filename,
            'description': spec.description,
            'year_dependent': spec.year_dependent,
            'columns': spec.headers(),
        }
        for spec in AQR3_TABLES.values()
    ])


@dataflow_endpoint.route('/api/dataflow/csv/available_years', methods=['GET'])
@jwt_required_with_exporting_claim()
def get_available_years():
    """Years for which sampling points have observations."""
    with CursorFromPool() as cursor:
        cursor.execute("""
            SELECT DISTINCT EXTRACT(YEAR FROM year_date)::integer as year
            FROM (
                SELECT data_from_time as year_date FROM sampling_points WHERE data_from_time IS NOT NULL
                UNION
                SELECT data_to_time as year_date FROM sampling_points WHERE data_to_time IS NOT NULL
            ) years
            ORDER BY year DESC
        """)
        return jsonify([row['year'] for row in cursor.fetchall()])


# --------------------------------------------------------------------------
# What the export leaves out.
#
# Since 4.502.22 reporting scope is a decision (stations.report_to_eea,
# sampling_points.report_to_eea) rather than an inference from whether an
# identifier happens to be present. That makes a new kind of row possible: one
# somebody marked for reporting that AQR3 still cannot express, because it has no
# EoI code, no EEA pollutant, no unit or no time resolution.
#
# Before the flag, such a row was indistinguishable from a site nobody intended to
# report, so dropping it quietly was the only sensible thing to do. Now it is a
# discrepancy, and a submission silently missing a station somebody meant to
# report is the expensive kind of mistake. So the export says what it is leaving
# out and why, and the Dataflow page shows it beside the download buttons.
#
# Read-only and year-independent: this is about metadata that is either present or
# not, not about a particular reporting year's data.
# --------------------------------------------------------------------------
# Since the scope check exists, it also carries the other things a submission can
# be wrong about without the export failing: a meteorological series marked for
# reporting (excluded by spec._reportable, see there), no reporting timezone (every
# DATETIME loses its offset), a unit or time resolution that is not a term of the
# AQR3 codelist (a database seeded with uom/time abbreviations: h, d, 5min), and
# pollution level adjustments whose AttainmentId no compliance row carries.
_SCOPE_SQL = f"""
    WITH in_scope_station AS (
        SELECT id, name, station_eoi_code
          FROM stations
         WHERE report_to_eea
    ),
    in_scope_point AS (
        SELECT sp.id, sp.pollutant_id, sp.unit_id, sp.time_resolution_id,
               s.name AS station, s.station_eoi_code,
               {is_meteo('sp')} AS meteo
          FROM sampling_points sp
          JOIN in_scope_station s ON s.id = sp.station_id
         WHERE sp.report_to_eea
    ),
    exported_point AS (
        SELECT * FROM in_scope_point
         WHERE station_eoi_code IS NOT NULL AND pollutant_id > 0 AND NOT meteo
    )
    SELECT
      (SELECT count(*) FROM in_scope_station)                                  AS stations_in_scope,
      (SELECT count(*) FROM in_scope_station WHERE station_eoi_code IS NOT NULL)
                                                                               AS stations_exported,
      (SELECT count(*) FROM in_scope_point)                                    AS points_in_scope,
      (SELECT count(*) FROM exported_point)                                    AS points_exported,
      (SELECT coalesce(json_agg(x), '[]'::json) FROM (
          SELECT id, name FROM in_scope_station
           WHERE station_eoi_code IS NULL ORDER BY name LIMIT 20) x)           AS stations_without_eoi,
      (SELECT coalesce(json_agg(x), '[]'::json) FROM (
          SELECT id, station,
                 (pollutant_id IS NULL OR pollutant_id <= 0) AS no_pollutant,
                 meteo,
                 unit_id IS NULL            AS no_unit,
                 time_resolution_id IS NULL AS no_time_resolution
            FROM in_scope_point
           WHERE station_eoi_code IS NOT NULL
             AND (pollutant_id IS NULL OR pollutant_id <= 0 OR meteo
                  OR unit_id IS NULL OR time_resolution_id IS NULL)
           ORDER BY station, id LIMIT 20) x)                                   AS points_not_reportable,
      (SELECT count(*) FROM in_scope_point
        WHERE station_eoi_code IS NOT NULL AND meteo)                          AS points_meteo,
      (SELECT coalesce(json_agg(x), '[]'::json) FROM (
          SELECT p.id, p.station,
                 c.notation AS unit, t.notation AS time_resolution,
                 position('/uom/concentration/' in c.uri) = 0      AS bad_unit,
                 position('/aq/primaryObservation/' in t.uri) = 0  AS bad_time_resolution
            FROM exported_point p
            JOIN eea_concentrations c ON c.id = p.unit_id
            JOIN eea_times t          ON t.id = p.time_resolution_id
           WHERE position('/uom/concentration/' in c.uri) = 0
              OR position('/aq/primaryObservation/' in t.uri) = 0
           ORDER BY p.station, p.id LIMIT 20) x)                               AS points_bad_vocabulary,
      NOT EXISTS (SELECT 1 FROM settings WHERE timezone_id IS NOT NULL)        AS timezone_missing,
      (SELECT coalesce(json_agg(x), '[]'::json) FROM (
          SELECT a.attainment_id, a.adjustment_source_id
            FROM pollution_level_adjustment a
           WHERE NOT EXISTS (SELECT 1 FROM compliance_assessment_method c
                              WHERE c.attainment_id = a.attainment_id)
           ORDER BY a.attainment_id, a.adjustment_source_id LIMIT 20) x)       AS adjustments_orphaned
"""


# Fields AQR3 or the export needs that the forms deliberately leave optional,
# because they are generated, recalculated or only matter for reported data
# (4.502.46, from the required-fields audit against the online guide). Each query
# returns the offending ids; `_METADATA_CHECKS` says what is wrong and where to fix it.
_METADATA_SQL = {
    'network-timezone': """
        SELECT n.id FROM networks n
         WHERE n.timezone_id IS NULL
           AND EXISTS (SELECT 1 FROM stations s WHERE s.network_id = n.id AND s.report_to_eea)
         ORDER BY n.id""",
    'point-no-location-begin': """
        SELECT sp.id FROM sampling_points sp
          JOIN stations s ON s.id = sp.station_id AND s.report_to_eea
         WHERE sp.report_to_eea AND sp.from_time IS NULL
           AND NOT EXISTS (SELECT 1 FROM sampling_point_locations l
                            WHERE l.sampling_point_id = sp.id)
         ORDER BY sp.id""",
    'point-no-reference-id': """
        SELECT sp.id FROM sampling_points sp
          JOIN stations s ON s.id = sp.station_id AND s.report_to_eea
         WHERE sp.report_to_eea AND s.station_eoi_code IS NOT NULL AND sp.pollutant_id > 0
           AND COALESCE(sp.sampling_point_reference_id, '') = ''
         ORDER BY sp.id""",
    'model-no-pollutant': """
        SELECT id FROM models WHERE pollutant_id IS NULL OR pollutant_id <= 0 ORDER BY id""",
    'external-result-incomplete': """
        SELECT DISTINCT assessment_method_id FROM moe_result_external
         WHERE pollutant_id IS NULL OR pollutant_id <= 0
            OR COALESCE(geotiff_attachment, '') = ''
         ORDER BY 1""",
    'regime-no-fixed-reduction': """
        SELECT id FROM assessment_regimes
         WHERE COALESCE(fixed_measurement_reduction, '') = '' ORDER BY id""",
    'adjustment-no-method': """
        SELECT a.attainment_id || ' / ' || a.adjustment_source_id FROM pollution_level_adjustment a
         WHERE a.adjustment_assessment_method_id IS NULL
            OR NOT EXISTS (SELECT 1 FROM models m WHERE m.id = a.adjustment_assessment_method_id)
         ORDER BY 1""",
    'cam-no-pollution-level': """
        SELECT reporting_year || ': ' || count(*), count(*) FROM compliance_assessment_method
         WHERE pollution_level IS NULL AND NOT COALESCE(deletion, false)
           AND reporting_year < extract(year FROM now())
         GROUP BY reporting_year ORDER BY reporting_year DESC""",
    'cam-no-uncertainty': """
        SELECT c.reporting_year || ': ' || count(*), count(*) FROM compliance_assessment_method c
         WHERE c.relative_uncertainty_limit IS NULL AND NOT COALESCE(c.deletion, false)
           AND c.reporting_year < extract(year FROM now())
           AND EXISTS (SELECT 1 FROM sampling_points sp WHERE sp.id = c.assessment_method_id)
         GROUP BY c.reporting_year ORDER BY c.reporting_year DESC""",
}

# id -> (what is wrong, why it matters, where to fix it)
_METADATA_CHECKS = {
    'network-timezone': (
        'networks with stations marked for EEA reporting have no timezone',
        'STA_06 TimeZone "must be provided and will be used for calculations of AQ statistics".',
        'Management → Networks'),
    'point-no-location-begin': (
        'sampling points marked for EEA reporting have no Active From and no location period',
        'SPL_03 LocationBegin is part of the SamplingPointLocation key, so the row is exported with it empty.',
        'Management → Sampling Points (Active From, or Locations)'),
    'point-no-reference-id': (
        'reported sampling points have no SamplingPointReferenceId',
        'SPO_03 is generated when a point is saved; points saved before it existed have none.',
        'Management → Sampling Points (open and save the point)'),
    'model-no-pollutant': (
        'models have no pollutant',
        'MOE, MRI, MRE and compliance leave out a model without a pollutant (MOE_05).',
        'Management → Models'),
    'external-result-incomplete': (
        'models have external results without a pollutant or a GeoTIFF',
        'MRE rows without a pollutant are left out; without MRE_11 GeoTiffAttachment the row has no content.',
        'Management → Models → External results'),
    'regime-no-fixed-reduction': (
        'assessment regimes have no Fixed Measurement Reduction',
        'ARZ_15 is Y, N or X; an empty value fails QC.',
        'Management → Assessment Regimes'),
    'adjustment-no-method': (
        'pollution level adjustments have no adjustment method, or one that is not a model',
        'ADJ_04 AdjustmentAssessmentMethodId must name a ModelObjectiveEstimation.',
        'Management → Pollution Level Adjustment'),
    'cam-no-pollution-level': (
        'compliance rows of past reporting years have no PollutionLevel',
        'CAM_10 "must be reported for every AssessmentMethodId"; model rows are not computed.',
        'Assessment → Compliance table'),
    'cam-no-uncertainty': (
        'sampling point compliance rows of past reporting years have no RelativeUncertaintyValue',
        'CAM_12 "must be reported for every AssessmentMethodId which refer to sampling points"; Raven does not compute it.',
        'Assessment → Compliance table'),
}


def _metadata_warnings(cursor, limit=20):
    """The checks above that found something, as {id, count, ids, more, title, why,
    where}: `ids` holds at most `limit` entries, `more` how many were left out."""
    warnings = []
    for check_id, sql in _METADATA_SQL.items():
        cursor.execute(sql)
        # One column: an offending id per row. Two: a label and how many rows it
        # stands for (the compliance checks, one row per reporting year).
        rows = [list(r.values()) if isinstance(r, dict) else list(r)
                for r in cursor.fetchall()]
        if rows:
            title, why, where = _METADATA_CHECKS[check_id]
            warnings.append({'id': check_id,
                             'count': sum(r[1] if len(r) > 1 else 1 for r in rows),
                             'more': max(0, len(rows) - limit),
                             'ids': [r[0] for r in rows[:limit]],
                             'title': title, 'why': why, 'where': where})
    return warnings


@dataflow_endpoint.route('/api/dataflow/scope', methods=['GET'])
@jwt_required_with_exporting_claim()
def export_scope():
    """Counts of what is in scope, what will export, and what cannot, plus the
    metadata problems that would make a submission fail QC."""
    with CursorFromPool() as cursor:
        cursor.execute(_SCOPE_SQL)
        row = cursor.fetchone()
        metadata = _metadata_warnings(cursor)
    return jsonify({
        'stations': {'in_scope': row['stations_in_scope'],
                     'exported': row['stations_exported'],
                     'without_eoi_code': row['stations_without_eoi']},
        'sampling_points': {'in_scope': row['points_in_scope'],
                            'exported': row['points_exported'],
                            'meteo': row['points_meteo'],
                            'not_reportable': row['points_not_reportable'],
                            'bad_vocabulary': row['points_bad_vocabulary']},
        'settings': {'timezone_missing': row['timezone_missing']},
        'adjustments': {'orphaned': row['adjustments_orphaned']},
        'metadata': metadata,
    })


@dataflow_endpoint.route('/api/dataflow/widths', methods=['GET'])
@jwt_required_with_exporting_claim()
def export_widths():
    """Exported values longer than AQR3 v5.02 allows (Reportnet 3 rejects them).

    `year` (optional) also checks the year-dependent tables. On demand rather than
    with the scope check, because it renders every table, grids included.
    """
    year = request.args.get('year')
    try:
        year = int(year) if year not in (None, '') else None
    except ValueError:
        raise BadRequest('year must be an integer')
    with CursorFromPool() as cursor:
        ctx = build_context(cursor, year)
    findings, truncated = check_widths(ctx)
    return jsonify({'year': year, 'findings': findings, 'truncated': truncated})


@dataflow_endpoint.route('/api/dataflow/csv/download_all', methods=['POST'])
@jwt_required_with_exporting_claim()
def export_all_csv():
    """Every in-scope table as a ZIP.

    Tables with no rows are included as a header-only file; only the
    year-dependent ones are left out, and only when no year was given. Which
    files are empty and which were omitted come back in headers so the export
    page can say so rather than leaving it to be discovered file by file.
    """
    year = _requested_year()
    payload, included, skipped, empty = build_zip(year)

    def stream():
        """The archive spools to disk, so send it back in chunks and close it."""
        try:
            while True:
                block = payload.read(64 * 1024)
                if not block:
                    return
                yield block
        finally:
            payload.close()

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    response = Response(stream_with_context(stream()), mimetype='application/zip')
    response.headers['Content-Disposition'] = f'attachment; filename=aqr3_export_{timestamp}.zip'
    response.headers['X-AQR3-Included'] = ','.join(included)
    # Included but header-only. Every table is now exported, so without this the
    # page cannot tell a table with nothing to report from one full of data.
    response.headers['X-AQR3-Empty'] = ','.join(empty)
    if skipped:
        response.headers['X-AQR3-Skipped'] = '; '.join(skipped)
    return response


@dataflow_endpoint.route('/api/dataflow/compliance/recalculate', methods=['POST'])
@jwt_required_with_exporting_claim()
def recalculate_compliance():
    """Recompute and store the compliance results that CAM reports.

    CAM is the only reporting table whose contents are derived rather than
    entered, so it has to be refreshed before export. Replaces the given year.
    """
    year = _requested_year()
    if year is None:
        raise BadRequest('A "year" is required to recalculate compliance')

    data = request.get_json(silent=True) or {}
    with CursorFromPool() as cursor:
        summary = persist_compliance(
            cursor,
            reporting_year=year,
            directive=data.get('directive'),
            pollutants=data.get('pollutants'),
            zones=data.get('zones'),
        )
    return jsonify(summary)


@dataflow_endpoint.route('/api/dataflow/csv/<table>', methods=['POST'])
@jwt_required_with_exporting_claim()
def export_table_csv(table):
    """One AQR3 table, by code (`STA`) or legacy slug (`stations`)."""
    spec = resolve(table)
    if spec is None:
        raise NotFound(f'Unknown AQR3 table "{table}". '
                       f'Known codes: {", ".join(AQR3_TABLES)}')

    year = _requested_year()
    if spec.year_dependent and year is None:
        raise BadRequest(f'{spec.name} is reported per year — a "year" is required')

    filename = (f'{spec.name}_{year}.csv' if spec.year_dependent else spec.filename)

    with CursorFromPool() as cursor:
        ctx = build_context(cursor, year)

    # Compress only when the client said it can decode it; a plain script that
    # does not would otherwise save gzip bytes into a .csv. Every browser sends
    # this, so the download path always gets the compressed version.
    gzipped = bool(request.accept_encodings['gzip'])

    # Streamed, not built in memory: ObservationMeasurementResult is millions of
    # rows for a reporting year, and materialising it OOM-killed the worker —
    # which reached the browser as a 502. Compressed because nothing else does it
    # (Traefik routes /api straight to the pod, bypassing the client's nginx) and
    # a full year is ~330 MB of CSV. `primed` draws the first chunk here so a
    # query error is still a clean 500 rather than a truncated 200.
    response = Response(
        stream_with_context(primed(stream_csv(spec, ctx, gzipped=gzipped))),
        mimetype='text/csv',
    )
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    if gzipped:
        response.headers['Content-Encoding'] = 'gzip'
        response.headers['Vary'] = 'Accept-Encoding'
    return response


@dataflow_endpoint.route('/api/dataflow/utd', methods=['GET'])
@jwt_required_with_exporting_claim()
def export_utd_csv():
    """Up-to-date delivery (formerly E2a): ObservationMeasurementResult rows whose data changed since `last_request`.

    `last_request` is ISO 8601; give it an offset (2026-12-02T10:00:00+01:00).
    Without one it is read in the database's time zone, which `data_changed_at` is stored in.
    """
    m = DataflowModelUtd(**request.args.to_dict())

    with CursorFromPool() as cursor:
        ctx = replace(build_context(cursor), since=m.last_request)

    gzipped = bool(request.accept_encodings['gzip'])
    response = Response(
        stream_with_context(primed(stream_csv(OMR_UTD, ctx, gzipped=gzipped))),
        mimetype='text/csv',
    )
    response.headers['Content-Disposition'] = f'attachment; filename={OMR_UTD.filename}'
    if gzipped:
        response.headers['Content-Encoding'] = 'gzip'
        response.headers['Vary'] = 'Accept-Encoding'
    return response
