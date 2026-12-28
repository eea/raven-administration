from flask import jsonify, Blueprint, request
from werkzeug.exceptions import BadRequest
from core.database import CursorFromPool
from core.query import Q
from endpoints.processing.samplingpointgroups.models import (
    CreateGroupModel, DeleteGroupModel, AddMemberModel, RemoveMemberModel
)
from core.jwt_ext_custom import jwt_required_with_processing_claim


spgroups_endpoint = Blueprint('spgroups', __name__)


@spgroups_endpoint.route('/api/processing/samplingpointgroups', methods=['GET'])
@jwt_required_with_processing_claim()
def list_groups():
    with CursorFromPool() as cursor:
        network_sql, n_param = Q.networks_by_access_as_sql()
        cursor.execute(f"""
            WITH
            {network_sql}
            SELECT
                g.group_id AS id,
                MIN(s.name) AS station,
                STRING_AGG(COALESCE(NULLIF(p.notation, ''), p.label), ', ' ORDER BY p.notation) AS members,
                COUNT(*) AS member_count
            FROM sampling_point_groups g
            JOIN sampling_points sp ON sp.id = g.sampling_point_id
            JOIN stations s ON sp.station_id = s.id
            JOIN network_access n ON s.network_id = n.id
            -- LEFT: pollutant_id nullable since migration 012. As an inner join a member
            -- with a local pollutant was dropped from both members and member_count.
            LEFT JOIN eea_pollutants p ON sp.pollutant_id = p.id
            GROUP BY g.group_id
            ORDER BY MIN(LOWER(s.name)), g.group_id
        """, n_param)
        return jsonify(cursor.fetchall())


@spgroups_endpoint.route('/api/processing/samplingpointgroups/insert', methods=['POST'])
@jwt_required_with_processing_claim()
def create_group():
    with CursorFromPool() as cursor:
        model = CreateGroupModel(**request.json)
        sp_ids = model.sampling_point_ids or []

        if not sp_ids:
            raise BadRequest("At least one sampling point is required")

        station_id = None
        for sp_id in sp_ids:
            if Q.has_no_access(sp_id):
                raise BadRequest("Access denied for sampling point")

            cursor.execute(
                "SELECT sp.station_id FROM sampling_points sp WHERE sp.id = %(id)s",
                {"id": sp_id}
            )
            sp = cursor.fetchone()
            if sp is None:
                raise BadRequest("Sampling point not found")

            cursor.execute(
                "SELECT 1 FROM sampling_point_groups WHERE sampling_point_id = %(id)s",
                {"id": sp_id}
            )
            if cursor.fetchone():
                raise BadRequest("One or more sampling points are already assigned to a group")

            if station_id is None:
                station_id = sp["station_id"]
            elif sp["station_id"] != station_id:
                raise BadRequest("All sampling points must belong to the same station")

        cursor.execute("SELECT nextval('sampling_point_group_id_seq') AS group_id")
        group_id = cursor.fetchone()["group_id"]

        cursor.execute(
            "INSERT INTO sampling_point_groups (group_id, sampling_point_id) "
            "SELECT %(group_id)s, unnest(%(sp_ids)s::varchar[])",
            {"group_id": group_id, "sp_ids": sp_ids}
        )

        return jsonify({"id": group_id, "success": True})


@spgroups_endpoint.route('/api/processing/samplingpointgroups/delete', methods=['POST'])
@jwt_required_with_processing_claim()
def delete_group():
    with CursorFromPool() as cursor:
        model = DeleteGroupModel(**request.json)
        cursor.execute("SELECT sampling_point_id AS id FROM sampling_point_groups WHERE group_id = %(id)s", model)
        members = [r["id"] for r in cursor.fetchall()]
        if members and Q.any_has_no_access(members):
            raise BadRequest("Access denied for sampling point")
        cursor.execute("DELETE FROM sampling_point_groups WHERE group_id = %(id)s", model)
        return jsonify({"success": True})


@spgroups_endpoint.route('/api/processing/samplingpointgroups/<int:group_id>/members', methods=['GET'])
@jwt_required_with_processing_claim()
def list_members(group_id):
    with CursorFromPool() as cursor:
        network_sql, n_param = Q.networks_by_access_as_sql()
        cursor.execute(f"""
            WITH {network_sql}
            SELECT
                sp.id,
                s.id AS station_id,
                s.name AS station,
                COALESCE(NULLIF(p.notation, ''), p.label) AS pollutant,
                COALESCE(NULLIF(t.notation, ''), t.label) AS timestep
            FROM sampling_point_groups g
            JOIN sampling_points sp ON sp.id = g.sampling_point_id
            JOIN stations s ON sp.station_id = s.id
            JOIN network_access n ON n.id = s.network_id
            -- LEFT: nullable measurement config since migration 012, so every member of
            -- the group is listed and removable.
            LEFT JOIN eea_pollutants p ON sp.pollutant_id = p.id
            LEFT JOIN eea_times t ON sp.time_resolution_id = t.id
            WHERE g.group_id = %(group_id)s
            ORDER BY LOWER(p.notation)
        """, {**n_param, "group_id": group_id})
        return jsonify(cursor.fetchall())


@spgroups_endpoint.route('/api/processing/samplingpointgroups/<int:group_id>/members/add', methods=['POST'])
@jwt_required_with_processing_claim()
def add_member(group_id):
    with CursorFromPool() as cursor:
        model = AddMemberModel(**request.json)

        if Q.has_no_access(model.sampling_point_id):
            raise BadRequest("Access denied for sampling point")

        cursor.execute(
            "SELECT sp.station_id FROM sampling_points sp WHERE sp.id = %(id)s",
            {"id": model.sampling_point_id}
        )
        sp = cursor.fetchone()
        if sp is None:
            raise BadRequest("Sampling point not found")

        cursor.execute(
            "SELECT 1 FROM sampling_point_groups WHERE sampling_point_id = %(id)s",
            {"id": model.sampling_point_id}
        )
        if cursor.fetchone():
            raise BadRequest("Sampling point is already assigned to a group")

        cursor.execute(
            "SELECT sp.station_id FROM sampling_point_groups g "
            "JOIN sampling_points sp ON sp.id = g.sampling_point_id "
            "WHERE g.group_id = %(group_id)s LIMIT 1",
            {"group_id": group_id}
        )
        existing = cursor.fetchone()
        if existing and sp["station_id"] != existing["station_id"]:
            raise BadRequest("Sampling point must belong to the same station as the group members")

        cursor.execute(
            "INSERT INTO sampling_point_groups (group_id, sampling_point_id) VALUES (%(group_id)s, %(id)s)",
            {"group_id": group_id, "id": model.sampling_point_id}
        )
        return jsonify({"success": True})


@spgroups_endpoint.route('/api/processing/samplingpointgroups/<int:group_id>/members/remove', methods=['POST'])
@jwt_required_with_processing_claim()
def remove_member(group_id):
    with CursorFromPool() as cursor:
        model = RemoveMemberModel(**request.json)

        if Q.has_no_access(model.sampling_point_id):
            raise BadRequest("Access denied for sampling point")

        cursor.execute(
            "DELETE FROM sampling_point_groups WHERE sampling_point_id = %(id)s AND group_id = %(group_id)s",
            {"id": model.sampling_point_id, "group_id": group_id}
        )
        return jsonify({"success": True})


@spgroups_endpoint.route('/api/processing/samplingpointgroups/lookup/samplingpoints', methods=['GET'])
@jwt_required_with_processing_claim()
def lookup_samplingpoints():
    group_id = request.args.get('group_id', type=int)
    with CursorFromPool() as cursor:
        network_sql, n_param = Q.networks_by_access_as_sql()
        params = {**n_param}
        if group_id is not None:
            member_filter = "g.sampling_point_id IS NULL OR g.group_id = %(group_id)s"
            params["group_id"] = group_id
        else:
            member_filter = "g.sampling_point_id IS NULL"
        cursor.execute(f"""
            WITH
            {network_sql}
            SELECT
                sp.id AS value,
                sp.station_id,
                CONCAT(s.name, ', ', COALESCE(NULLIF(p.notation, ''), p.label), ', ', COALESCE(NULLIF(t.notation, ''), t.label), ', ', u.notation) AS label
            FROM sampling_points sp
            JOIN stations s ON sp.station_id = s.id
            JOIN network_access n ON s.network_id = n.id
            -- LEFT: nullable measurement config since migration 012, so a local-pollutant
            -- series can be added to a group at all. CONCAT treats NULL as empty.
            LEFT JOIN eea_pollutants p ON sp.pollutant_id = p.id
            LEFT JOIN eea_times t ON sp.time_resolution_id = t.id
            LEFT JOIN eea_concentrations u ON sp.unit_id = u.id
            LEFT JOIN sampling_point_groups g ON g.sampling_point_id = sp.id
            WHERE ({member_filter})
            ORDER BY LOWER(s.name), LOWER(p.notation)
        """, params)
        return jsonify(cursor.fetchall())

