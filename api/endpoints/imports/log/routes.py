"""Import log: what was imported, when, by whom, and how it ended (migration 045).

Read-only apart from close_stale, which marks imports whose API process stopped
as interrupted before they are listed.
"""
from flask import Blueprint, jsonify, request
from werkzeug.exceptions import NotFound

from core import import_log
from core.database import CursorFromPool
from core.jwt_ext_custom import jwt_required_with_allnetworks_claim, jwt_required_with_any_claim

import_log_endpoint = Blueprint("import_log", __name__)

# Times as ISO strings: UTC with Z for the log's own times (the browser shows them
# in local time), the data range as stored, like everywhere else in RAVEN.
_UTC = "to_char({c} at time zone 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"') as {c}"
_COLUMNS = f"""
    id, kind, endpoint, username, file_name, file_size, status, stage,
    {_UTC.format(c="queued_at")}, {_UTC.format(c="started_at")}, {_UTC.format(c="finished_at")},
    rows_in_file, rows_written, inserted, updated, sampling_points,
    to_char(data_from, 'YYYY-MM-DD HH24:MI') as data_from,
    to_char(data_to, 'YYYY-MM-DD HH24:MI') as data_to,
    error,
    extract(epoch from (coalesce(finished_at, now()) - coalesce(started_at, queued_at)))::int
        as duration_seconds
"""


@import_log_endpoint.route("/api/imports/log", methods=["GET"])
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def list_imports():
    """Newest first. ?kind=manual|api, ?status=..., ?include_logger=1, ?limit=500."""
    where, params = [], {}
    kind = request.args.get("kind")
    if kind in ("manual", "api"):
        where.append("kind = %(kind)s")
        params["kind"] = kind
    status = request.args.get("status")
    if status:
        where.append("status = %(status)s")
        params["status"] = status
    if request.args.get("include_logger") not in ("1", "true"):
        where.append("endpoint <> 'logger'")
    try:
        params["limit"] = max(1, min(int(request.args.get("limit", 500)), 5000))
    except ValueError:
        params["limit"] = 500

    with CursorFromPool() as cursor:
        import_log.close_stale(cursor)
        cursor.execute(f"""
            select {_COLUMNS} from import_log
            {"where " + " and ".join(where) if where else ""}
            order by queued_at desc, id desc
            limit %(limit)s
        """, params)
        rows = cursor.fetchall()
    return jsonify(rows)


@import_log_endpoint.route("/api/imports/log/<int:import_id>", methods=["GET"])
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def get_import(import_id):
    with CursorFromPool() as cursor:
        import_log.close_stale(cursor)
        cursor.execute(f"select {_COLUMNS} from import_log where id = %(id)s", {"id": import_id})
        row = cursor.fetchone()
    if not row:
        raise NotFound(f"No import with id {import_id}")
    return jsonify(row)
