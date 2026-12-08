from flask import jsonify, Blueprint, request
from flask_jwt_extended import jwt_required
from werkzeug.exceptions import BadRequest
from core.database import CursorFromPool
from endpoints.data.historical.models import HistoricalModel
from core.data.mean import Mean, MeanType
from core.jwt_ext_custom import jwt_required_with_data_claim
from core.query import Q

historical_endpoint = Blueprint('historical', __name__)


@historical_endpoint.route('/api/data/historical', methods=['POST'])
@jwt_required_with_data_claim()
def historical():
    with CursorFromPool() as cursor:
        m = HistoricalModel(**request.json)
        sampling_point_ids = Q.sampling_point_ids_by_networks_access(m.sampling_point_ids)
        # pluginMetadata: series with a local (plugin) pollutant or unit get their name and
        # unit in the legend and table, and their own y-axis, like on the dashboard.
        meanvalues = Mean.Aggregate(cursor, MeanType(m.meantype), sampling_point_ids, m.from_dt, m.to_dt, m.coverage, 3, 3, True, pluginMetadata=True)
        return jsonify(meanvalues)


## LOOKUPS ##

@historical_endpoint.route('/api/data/historical/timeseries', methods=['GET'])
@jwt_required_with_data_claim()
def timeseries():
    timeseries = Q.timeseries_columns_with_time_by_access()
    return jsonify(timeseries)


@historical_endpoint.route('/api/data/pnsd', methods=['POST'])
@jwt_required_with_data_claim()
def pnsd():
    """Particle number size distribution bins of one sampling point, in long format:
    {from_time, to_time, lower_range, upper_range, value, validity, verification}.

    Body: {"sampling_point_id": ..., "from_dt": ..., "to_dt": ...}. Capped, because a
    PNSD year is bins x time steps; ask for a shorter period when `truncated` is true.
    """
    body = request.json or {}
    sampling_point_id = body.get('sampling_point_id')
    if not sampling_point_id or not body.get('from_dt') or not body.get('to_dt'):
        raise BadRequest('sampling_point_id, from_dt and to_dt are required')
    if Q.has_no_access(sampling_point_id):
        raise BadRequest('Access denied for sampling point')
    limit = 200000
    with CursorFromPool() as cursor:
        cursor.execute("""
            SELECT from_time, to_time, lower_range, upper_range, value,
                   observationvalidity_id AS validity, observationverification_id AS verification,
                   temperature, relative_humidity, pressure
              FROM observations_pnsd
             WHERE sampling_point_id = %(id)s
               AND from_time >= %(from_dt)s AND from_time < %(to_dt)s
             ORDER BY from_time, lower_range
             LIMIT %(limit)s
        """, {'id': sampling_point_id, 'from_dt': body['from_dt'], 'to_dt': body['to_dt'],
              'limit': limit + 1})
        rows = cursor.fetchall()
    return jsonify({'sampling_point_id': sampling_point_id, 'truncated': len(rows) > limit,
                    'rows': rows[:limit]})
