from flask import jsonify, Blueprint, request
from werkzeug.exceptions import BadRequest
from core.database import CursorFromPool
from endpoints.management.samplingpoints.models import SamplingPointsModel
from core.jwt_ext_custom import jwt_required_with_management_claim
from core.query import Q, DeleteModel, vocab_option
from core.query_access import Access
from core.eea.id_generator import (EEAIDGenerator, IdentifierError,
                                   SEP, SPO_INDEX_MAX, SPO_INDEX_MIN,
                                   validate_identifier)


samplingpoints_endpoint = Blueprint('samplingpoints', __name__)


@samplingpoints_endpoint.route('/api/management/samplingpoints', methods=['GET'])
@jwt_required_with_management_claim()
def samplingpoints():
    with CursorFromPool() as cursor:
        with_samplingpoints_sql, n_param = Q.with_sampling_points_by_networks_access()
        cursor.execute(f"""        
            {with_samplingpoints_sql}
            SELECT
              sp.id,
              sp.sampling_point_reference_id,
              to_char(sp.from_time, 'YYYY-MM-DD HH24:MI') as from_time,
              to_char(sp.to_time,   'YYYY-MM-DD HH24:MI') as to_time,
              sp.inlet_height,
              sp.building_distance,
              sp.kerb_distance,
              sp.emission_source_distance,
              sp.hotspot,
              sp.logger_id,
              sp.private,
              sp.use_in_public_api,
              sp.daily_check,
              sp.pollutant_id, COALESCE(NULLIF(p.notation, ''), p.label) as pollutant,
              sp.time_resolution_id, COALESCE(NULLIF(tr.notation, ''), tr.label) as time_resolution,
              sp.unit_id, u.notation as unit,
              sp.station_id, st.name as station,
              sp.sampling_point_category_id, sc.label as sampling_point_category,
              sp.report_to_eea,
              sp.pnsd_inversion_id, inv.notation as pnsd_inversion
          FROM
              sampling_points sp
              LEFT JOIN eea_pollutants p ON sp.pollutant_id = p.id
              LEFT JOIN eea_times tr ON sp.time_resolution_id = tr.id
              LEFT JOIN eea_concentrations u ON sp.unit_id = u.id
              LEFT JOIN eea_spocategory sc ON sp.sampling_point_category_id = sc.id
              LEFT JOIN eea_pnsdinversion inv ON sp.pnsd_inversion_id = inv.id
              INNER JOIN stations st ON sp.station_id = st.id
              INNER JOIN sampling_point_access spa ON sp.id = spa.id
          ORDER BY LOWER(st.name), COALESCE(NULLIF(p.notation, ''), p.label)
        """, n_param)
        samplingpoints = cursor.fetchall()
        return jsonify(samplingpoints)


@samplingpoints_endpoint.route('/api/management/samplingpoints/lookups', methods=['GET'])
@jwt_required_with_management_claim()
def samplingpoints_lookups():
    with CursorFromPool() as cursor:
        # Get stations accessible to user
        with_network_sql, n_param = Q.with_networks_by_access_as_sql()
        cursor.execute(f"""
            {with_network_sql}
            SELECT st.id as value, st.name as label
            FROM stations st
            INNER JOIN networks n ON st.network_id = n.id
            INNER JOIN network_access na ON n.id = na.id
            ORDER BY LOWER(st.name)
        """, n_param)
        stations = cursor.fetchall()
        
        pollutants = Q.pollutants_lookup()
        
        # Both lists show 'notation — label': the notation alone is not enough to pick from.
        # 80 unit notations are near-indistinguishable (mg/m3, mg/l, mg/m3.h, mgS.m-1), and
        # eea_times carries two rows with the same notation. See core.query.vocab_option.
        cursor.execute(f"SELECT id as value, {vocab_option()} as label FROM eea_times "
                       f"ORDER BY LOWER(notation), LOWER(label)")
        time_resolutions = cursor.fetchall()

        cursor.execute(f"SELECT id as value, {vocab_option()} as label FROM eea_concentrations "
                       f"ORDER BY LOWER(notation), LOWER(label)")
        units = cursor.fetchall()
        
        cursor.execute("SELECT id as value, label FROM eea_spocategory ORDER BY LOWER(label)")
        sampling_point_categories = cursor.fetchall()

        cursor.execute(f"SELECT id as value, {vocab_option()} as label FROM eea_pnsdinversion "
                       f"ORDER BY LOWER(notation), LOWER(label)")
        pnsd_inversions = cursor.fetchall()

        return jsonify({
            "stations": stations,
            "pollutants": pollutants,
            "time_resolutions": time_resolutions,
            "units": units,
            "sampling_point_categories": sampling_point_categories,
            "pnsd_inversions": pnsd_inversions
        })


def _new_sampling_point_id(cursor, model):
    """AQR3 SPO_02 AssessmentMethodId for a sampling point created without one.

    SPO_<StationEoICode>_<PollutantId, 4 digits>_<n>, the shape of the guide's example
    (SPO_DUST0003_0008_100), with the lowest free index from 100. SPO_02 is free, so a
    typed id is kept as typed and this only fills an empty one; an existing point's id
    is never rebuilt, since it is persistent across reporting years.
    """
    cursor.execute("SELECT station_eoi_code FROM stations WHERE id = %s", (model.station_id,))
    eoi = ((cursor.fetchone() or {}).get('station_eoi_code') or '').strip()
    hint = ('Type an Id, or give the station an EoI code and the point an EEA pollutant '
            'to have it generated as SPO_<StationEoICode>_<PollutantId>_<n>.')
    if not eoi or not model.pollutant_id or model.pollutant_id <= 0:
        raise BadRequest(f'The sampling point has no Id. {hint}')

    prefix = SEP.join(['SPO', eoi, f'{int(model.pollutant_id):04d}'])
    cursor.execute("SELECT id FROM sampling_points WHERE id LIKE %s",
                   (prefix.replace('_', r'\_') + r'\_%',))
    used = {r['id'].rsplit(SEP, 1)[1] for r in cursor.fetchall()}
    index = next((n for n in range(SPO_INDEX_MIN, SPO_INDEX_MAX + 1) if str(n) not in used), None)
    if index is None:
        raise BadRequest(f'All indexes of {prefix}_<n> are taken. Type an Id.')
    try:
        return EEAIDGenerator.generate_sampling_point_id(eoi, model.pollutant_id, index)
    except IdentifierError as e:
        raise BadRequest(f'{e}. {hint}')


def _reference_id(cursor, model):
    """AQR3 SPO_03 SamplingPointReferenceId for a sampling point about to be written.

    The format is fully mandatory -- SPOref_<StationEoICode>_<PollutantId, 4 digits>_<idx>
    -- and until 2026-11 nothing here built or checked it, so most databases export
    the column empty (609 of 609 reportable points on raven_local) and 4sFera's review
    found hand-typed ones with an unpadded pollutant id.

    Left empty, it is generated from the station's EoI code and the pollutant with
    the lowest free ordering index. Typed, it must match the format and name this
    point's own station and pollutant, so moving a point to another station or
    pollutant cannot leave a reference to the old one; clearing the field
    regenerates it. A point that cannot be reported (no EoI code or no EEA pollutant)
    keeps whatever it has, since SPO never exports it.
    """
    typed = (model.sampling_point_reference_id or '').strip() or None
    cursor.execute("SELECT station_eoi_code FROM stations WHERE id = %s", (model.station_id,))
    row = cursor.fetchone()
    eoi = (row or {}).get('station_eoi_code')
    if not eoi or not model.pollutant_id or model.pollutant_id <= 0:
        return typed

    prefix = SEP.join(['SPOref', str(eoi).strip(), f'{int(model.pollutant_id):04d}'])
    if typed:
        try:
            validate_identifier('SamplingPointReferenceId', typed)
        except IdentifierError as e:
            raise BadRequest(f'{e}. Leave it empty to have it generated as {prefix}_<n>.')
        if typed.rsplit(SEP, 1)[0] != prefix:
            raise BadRequest(
                f"SamplingPointReferenceId {typed!r} does not name this sampling point's "
                f'station and pollutant ({prefix}_<n>). Clear it to have it regenerated.')
        return typed

    cursor.execute("""
        SELECT sampling_point_reference_id AS ref FROM sampling_points
         WHERE sampling_point_reference_id LIKE %s AND id <> %s
    """, (prefix.replace('_', r'\_') + r'\_%', model.id))
    used = {r['ref'].rsplit(SEP, 1)[1] for r in cursor.fetchall()}
    index = next((n for n in range(1, 100) if str(n) not in used), None)
    if index is None:
        raise BadRequest(f'All 99 ordering indexes of {prefix}_<n> are taken.')
    try:
        return EEAIDGenerator.generate_sampling_point_reference_id(eoi, model.pollutant_id, index)
    except IdentifierError:
        # An EoI code that cannot form one (an underscore in it, or too long for
        # varchar(32)). Not a reason to refuse the rest of the edit; the export's
        # scope check is where the missing reference shows.
        return None


@samplingpoints_endpoint.route('/api/management/samplingpoints/update', methods=['POST'])
@jwt_required_with_management_claim()
def samplingpoints_update():
    with CursorFromPool() as cursor:
        model = SamplingPointsModel(**request.json)
        if not model.id:
            raise BadRequest('id is required to update a sampling point')

        if not Access.to_sampling_point(model.id):
            raise BadRequest("Access denied for samplingpoint")
        if not Access.to_station(model.station_id):
            raise BadRequest("Access denied for station")

        model.sampling_point_reference_id = _reference_id(cursor, model)

        sql = """ 
          UPDATE sampling_points
          SET
            sampling_point_reference_id=%(sampling_point_reference_id)s,
            from_time=%(from_time)s::timestamp,
            to_time=%(to_time)s::timestamp,
            inlet_height=%(inlet_height)s,
            building_distance=%(building_distance)s,
            kerb_distance=%(kerb_distance)s,
            emission_source_distance=%(emission_source_distance)s,
            hotspot=%(hotspot)s,
            logger_id=%(logger_id)s,
            private=%(private)s,
            use_in_public_api=%(use_in_public_api)s,
            daily_check=%(daily_check)s,
            pollutant_id=%(pollutant_id)s,
            time_resolution_id=%(time_resolution_id)s,
            unit_id=%(unit_id)s,
            station_id=%(station_id)s,
            sampling_point_category_id=%(sampling_point_category_id)s,
            report_to_eea=%(report_to_eea)s,
            pnsd_inversion_id=%(pnsd_inversion_id)s
          WHERE id = %(id)s
        """

        cursor.execute(sql, model)
        if cursor.rowcount == 0:
            raise BadRequest("Could not update for id " + model.id)

        return jsonify({"msg": "Sampling point updated successfully"})


@samplingpoints_endpoint.route('/api/management/samplingpoints/insert', methods=['POST'])
@jwt_required_with_management_claim()
def samplingpoints_insert():
    with CursorFromPool() as cursor:
        model = SamplingPointsModel(**request.json)

        if not Access.to_station(model.station_id):
            raise BadRequest("Access denied for station")

        # The id first: the reference id's free-index lookup excludes this point by id.
        if not model.id:
            model.id = _new_sampling_point_id(cursor, model)
        model.sampling_point_reference_id = _reference_id(cursor, model)

        sql = """
          INSERT INTO sampling_points (
            id, sampling_point_reference_id, from_time, to_time,
            inlet_height, building_distance, kerb_distance,
            emission_source_distance, hotspot, logger_id, private, use_in_public_api, daily_check,
            pollutant_id, time_resolution_id, unit_id, station_id, sampling_point_category_id,
            report_to_eea, pnsd_inversion_id
          )
          VALUES (
            %(id)s, %(sampling_point_reference_id)s, %(from_time)s::timestamp, %(to_time)s::timestamp,
            %(inlet_height)s, %(building_distance)s, %(kerb_distance)s,
            %(emission_source_distance)s, %(hotspot)s, %(logger_id)s, %(private)s, %(use_in_public_api)s, %(daily_check)s,
            %(pollutant_id)s, %(time_resolution_id)s, %(unit_id)s, %(station_id)s, %(sampling_point_category_id)s,
            %(report_to_eea)s, %(pnsd_inversion_id)s
          )
        """

        cursor.execute(sql, model)
        if cursor.rowcount == 0:
            raise BadRequest("Could not insert for id " + model.id)

        return jsonify({"msg": f"Sampling point {model.id} created successfully", "id": model.id})


@samplingpoints_endpoint.route('/api/management/samplingpoints/delete', methods=['POST'])
@jwt_required_with_management_claim()
def samplingpoints_delete():
    with CursorFromPool() as cursor:
        model = DeleteModel(**request.json)

        if not Access.to_sampling_points(model.ids):
            raise BadRequest("Access denied for samplingpoint")

        rows = Q.delete("sampling_points", model)
        if rows == 0:
            raise BadRequest("Could not delete for ids " + ','.join(model.ids))

        return jsonify({"msg": "Sampling point deleted successfully"})
