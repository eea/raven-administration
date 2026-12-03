"""AQR3 CAM ComplianceAssessmentMethod CRUD.

CAM is derived, not entered: `core/reporting/aqr3/compliance.py` builds the row set
from the assessment regimes and the sampling points linked to them, and
POST /api/dataflow/compliance/recalculate rebuilds it. That is why this endpoint is
read-and-update only. There is no insert -- a hand-made row would need a key matching
a real regime and assessment method, and inventing one would report a compliance
situation that was never assessed -- and no delete, because AQR3's own way to retract
a row is the Deletion flag (CAM_18), which is editable here.

What *is* editable is the eight value columns. `core/data/plans_programs_export.py`
computes IsExceedance, DataCoverage and PollutionLevel for a sampling point with data
and a threshold; a model row, a row without data, and PollutionLevelAdjusted,
RelativeUncertaintyLimit, AssessmentMQI, CorrectionFlag and PreliminaryReason arrive
as NULL, and AQR3 wants PollutionLevel on every row. persist_compliance keeps whatever
is stored here until the evaluation produces a value of its own.

Composite primary key (reporting_year, assessment_regime_id,
data_aggregation_process_id, assessment_method_id), so this does not use the generic
Manager delete -- `Q.delete`'s `where id in (...)` cannot address it -- and the key
travels separately from the values on update.
"""
from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest

from core.database import CursorFromPool
from core.reporting.aqr3.compliance import persist_compliance
from core.jwt_ext_custom import (jwt_required_with_allnetworks_claim,
                                 jwt_required_with_management_claim)

from .models import ComplianceKey, ComplianceValues

compliance_endpoint = Blueprint('complianceassessmentmethod', __name__)

BASE = '/api/management/complianceassessmentmethod'

KEY = ('reporting_year', 'assessment_regime_id', 'data_aggregation_process_id',
       'assessment_method_id')

# The columns an operator maintains. Deliberately excludes the derived ones: a
# recalculation restates those, so an edit would be silently reverted.
VALUES = ('is_exceedance', 'data_coverage', 'pollution_level', 'pollution_level_adjusted',
          'relative_uncertainty_limit', 'assessment_mqi', 'correction_flag',
          'preliminary_reason_id', 'srs_id', 'attainment_index', 'deletion')


@compliance_endpoint.route(f'{BASE}/recalculate', methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def compliance_recalculate():
    """Recalculate a year from this page -- the same as Dataflow's button.

    Dataflow's route wants the exporting claim; the people who set up regimes and their
    links on the Management pages hold the management claim, and the wizard that
    chains those pages ends here. Same function, same summary, so the page shows the
    same feedback with the same links.
    """
    data = request.get_json(silent=True) or {}
    year = data.get('year')
    if not isinstance(year, int):
        raise BadRequest('A "year" is required to recalculate compliance')
    with CursorFromPool() as cursor:
        summary = persist_compliance(cursor, reporting_year=year)
    return jsonify(summary)


@compliance_endpoint.route(BASE, methods=['GET'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def compliance_rows():
    """One reporting year's rows, joined for display.

    A year is required rather than defaulted: the table holds every year that has been
    calculated, and showing them mixed together would make two rows that differ only
    by year look like duplicates.
    """
    year = request.args.get('year', type=int)
    if year is None:
        raise BadRequest('A "year" query parameter is required')

    with CursorFromPool() as cursor:
        cursor.execute("""
            SELECT c.reporting_year,
                   c.assessment_regime_id,
                   c.data_aggregation_process_id,
                   c.assessment_method_id,
                   -- CAM_05 is either a sampling_points.id or a models.id (schema.sql:1646),
                   -- so it is resolved against both. Each join is on a primary key, so
                   -- neither can fan out; an id in neither table stays NULL and the grid
                   -- falls back to showing the id itself.
                   COALESCE(m.assessment_method_name, st.name)  as assessment_method,
                   c.pollutant_id,
                   COALESCE(NULLIF(p.notation, ''), p.label)   as pollutant,
                   c.assessment_type_id,
                   COALESCE(NULLIF(t.notation, ''), t.label)   as assessment_type,
                   COALESCE(NULLIF(ap.notation, ''), ap.label) as data_aggregation_process,
                   c.attainment_id,
                   c.attainment_index,
                   c.srs_id,
                   sr.applications                             as srs,
                   c.calculated_at,
                   z.id                                        as zone_id,
                   z.name                                      as zone_name,
                   ot.notation                                 as objective_type,
                   rm.notation                                 as reporting_metric,
                   c.is_exceedance,
                   c.data_coverage,
                   c.pollution_level,
                   c.pollution_level_adjusted,
                   c.relative_uncertainty_limit,
                   c.assessment_mqi,
                   c.correction_flag,
                   c.preliminary_reason_id,
                   COALESCE(NULLIF(er.notation, ''), er.label) as preliminary_reason,
                   c.deletion
            FROM compliance_assessment_method c
            LEFT JOIN eea_pollutants p          ON p.id  = c.pollutant_id
            LEFT JOIN eea_assessmenttypes t     ON t.id  = c.assessment_type_id
            LEFT JOIN eea_aggregationprocess ap ON ap.id = c.data_aggregation_process_id
            LEFT JOIN eea_exceedancereason er   ON er.id = c.preliminary_reason_id
            LEFT JOIN assessment_regimes ar     ON ar.id = c.assessment_regime_id
            LEFT JOIN zones z                   ON z.id  = ar.zone_id
            LEFT JOIN eea_objectivetypes ot     ON ot.id = ar.objective_type_id
            LEFT JOIN eea_reportingmetrics rm   ON rm.id = ar.reporting_metric_id
            LEFT JOIN models m                  ON m.id  = c.assessment_method_id
            LEFT JOIN sampling_points sp        ON sp.id = c.assessment_method_id
            -- CAM_16 names the area; it has one row per application, so they are
            -- folded into one label rather than joined, which would repeat the row.
            LEFT JOIN (SELECT srs_id,
                              srs_id || ' (' || string_agg(srs_application, ', '
                                         ORDER BY srs_application DESC) || ')' AS applications
                       FROM spatial_representativeness GROUP BY srs_id) sr
                   ON sr.srs_id = c.srs_id
            LEFT JOIN stations st               ON st.id = sp.station_id
            WHERE c.reporting_year = %(year)s
            ORDER BY c.assessment_regime_id, c.assessment_method_id,
                     c.data_aggregation_process_id
        """, {'year': year})
        return jsonify(cursor.fetchall())


@compliance_endpoint.route(f'{BASE}/lookups', methods=['GET'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def compliance_lookups():
    """The one vocabulary an operator picks from, plus the calculated years.

    Years come from the table itself rather than from the Dataflow page's
    available_years: this screen can only show rows that exist, and that endpoint is
    behind the exporting claim, which a management user need not have.
    """
    with CursorFromPool() as cursor:
        cursor.execute("""
            SELECT id as value, COALESCE(NULLIF(notation, ''), label) as label
            FROM eea_exceedancereason
            ORDER BY LOWER(label)
        """)
        reasons = cursor.fetchall()

        cursor.execute("""
            SELECT DISTINCT reporting_year as value
            FROM compliance_assessment_method
            ORDER BY reporting_year DESC
        """)
        years = [row['value'] for row in cursor.fetchall()]

        # CAM_16. Nothing derives it, so the areas an operator has uploaded on
        # Management -> Spatial Representativeness are the only candidates; the list is
        # empty until one exists.
        # One entry per area (SRS_02), with the applications it has.
        cursor.execute("""
            SELECT srs_id as value,
                   srs_id || ' (' || string_agg(srs_application, ', '
                              ORDER BY srs_application DESC) || ')' as label
            FROM spatial_representativeness
            GROUP BY srs_id
            ORDER BY srs_id
        """)
        srs = cursor.fetchall()

        return jsonify({'reasons': reasons, 'years': years, 'srs': srs})


@compliance_endpoint.route(f'{BASE}/update', methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def compliance_update():
    """Update the operator-maintained columns of one row, identified by `key`.

    The key is addressed, never rewritten: it is derived from the regime and the
    assessment method, and changing it here would describe a different compliance
    situation rather than correct this one.
    """
    body = request.json or {}
    if 'key' not in body or 'values' not in body:
        raise BadRequest('Body must be {key: {reporting_year, assessment_regime_id, '
                         'data_aggregation_process_id, assessment_method_id}, '
                         'values: {...}}')

    key = ComplianceKey(**body['key'])
    model = ComplianceValues(**body['values'])

    assignments = ', '.join(f'{c} = %({c})s' for c in VALUES)
    params = {c: model[c] for c in VALUES}
    # `deletion` and `attainment_index` are NOT NULL with a default, unlike the rest, so
    # an omitted checkbox or a cleared number has to become the default rather than NULL.
    params['deletion'] = bool(model.deletion)
    params['attainment_index'] = int(model.attainment_index or 1)

    # AttainmentId is derived and not editable -- but its trailing ordering index is
    # exactly what an operator changes here, so the identifier is recomposed in the same
    # statement. regexp_replace reads the OLD attainment_id, which still carries the OLD
    # index; that is what makes the substitution well defined. Appended to `assignments`
    # rather than added to VALUES so the key and the derived columns stay untouchable.
    assignments += (", attainment_id = regexp_replace(attainment_id, '_[0-9]{1,2}$', "
                    "'_' || %(attainment_index)s::text)")
    params.update({c: key[c] for c in KEY})

    with CursorFromPool() as cursor:
        # No foreign key can hold CAM_16: an SRSId is shared by its applications, so it
        # is not unique in spatial_representativeness. Checked here instead.
        if model.srs_id:
            cursor.execute('SELECT 1 FROM spatial_representativeness WHERE srs_id = %s',
                           (model.srs_id,))
            if not cursor.fetchone():
                raise BadRequest(f'SRS Id {model.srs_id!r} is not an area on Management -> '
                                 f'Spatial Representativeness.')
        # The AttainmentId before the change, so adjustments can follow a renamed one.
        cursor.execute("""
            SELECT attainment_id FROM compliance_assessment_method
            WHERE reporting_year = %(reporting_year)s
              AND assessment_regime_id = %(assessment_regime_id)s
              AND data_aggregation_process_id = %(data_aggregation_process_id)s
              AND assessment_method_id = %(assessment_method_id)s
        """, params)
        before = cursor.fetchone()
        if before is None:
            raise BadRequest(
                f'No compliance row for {key.assessment_regime_id} / '
                f'{key.assessment_method_id} / {key.data_aggregation_process_id} in '
                f'{key.reporting_year}. Recalculate compliance on the Dataflow page if '
                f'the row set is out of date.')
        cursor.execute(f"""
            UPDATE compliance_assessment_method
            SET {assignments}
            WHERE reporting_year = %(reporting_year)s
              AND assessment_regime_id = %(assessment_regime_id)s
              AND data_aggregation_process_id = %(data_aggregation_process_id)s
              AND assessment_method_id = %(assessment_method_id)s
            RETURNING attainment_id
        """, params)
        old_id, new_id = before['attainment_id'], cursor.fetchone()['attainment_id']
        moved, left = _follow_attainment(cursor, old_id, new_id)

    # `notice` is shown by the Manager component after the save.
    notice = []
    if moved:
        notice.append(f'{moved} pollution level adjustment(s) moved to {new_id}.')
    if left:
        notice.append(f'{left} pollution level adjustment(s) stay on {old_id}, because {new_id} '
                      f'already has one for the same source. Check Pollution Level Adjustment.')
    return jsonify({'msg': 'Compliance row updated successfully',
                    'notice': ' '.join(notice) or None,
                    'notice_level': 'warning' if left else 'success',
                    'adjustments_moved': moved, 'adjustments_left': left})


def _follow_attainment(cursor, old_id, new_id):
    """Re-point pollution level adjustments when an AttainmentId changes.

    pollution_level_adjustment.attainment_id (ADJ_02) has no foreign key: an
    AttainmentId is shared by every assessment method of the regime, so it is not
    unique in compliance_assessment_method. Changing the attainment index renames it,
    and without this the adjustments would be left on an id nothing reports. They
    move only when no compliance row still carries the old id, and never onto a
    (new id, source) pair that already exists. Returns (moved, left behind).
    """
    if not old_id or not new_id or old_id == new_id:
        return 0, 0
    cursor.execute('SELECT 1 FROM compliance_assessment_method WHERE attainment_id = %s '
                   'LIMIT 1', (old_id,))
    if cursor.fetchone():
        return 0, 0
    cursor.execute("""
        UPDATE pollution_level_adjustment a
           SET attainment_id = %(new)s
         WHERE a.attainment_id = %(old)s
           AND NOT EXISTS (SELECT 1 FROM pollution_level_adjustment b
                            WHERE b.attainment_id = %(new)s
                              AND b.adjustment_source_id = a.adjustment_source_id)
    """, {'old': old_id, 'new': new_id})
    moved = cursor.rowcount
    cursor.execute('SELECT count(*) AS n FROM pollution_level_adjustment '
                   'WHERE attainment_id = %s', (old_id,))
    return moved, cursor.fetchone()['n']
