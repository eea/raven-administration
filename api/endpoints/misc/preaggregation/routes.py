import logging
import threading

from flask import jsonify, Blueprint, request
from endpoints.misc.preaggregation.models import AggModel
from core import aggregation
from core.database import CursorFromPool
from core.jwt_ext_custom import jwt_required_with_management_claim
from core.query import Q
preagg_endpoint = Blueprint('preagg', __name__)

logger = logging.getLogger(__name__)


@preagg_endpoint.route('/api/misc/preaggregation', methods=['GET'])
@jwt_required_with_management_claim()
def preagg():
    with CursorFromPool() as cursor:
        sql = f"""
            select 'year' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_year
            union
            select 'day' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_day
            union
            select 'winter season' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time,to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_winter_season
            union
            select 'winter year' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_winter_year
            union
            select 'summer year' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_summer_year
            union
            select 'aot40 vegetation' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_aot40v
            union
            select 'aot40 forrest' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_aot40f
            union
            select 'day 8h max' as type, round(avg(cov)) as avg_cov, count(*) as count_val, count(distinct sampling_point_id) count_sp, to_char(min(time),'yyyy-mm-dd HH24:mi') as first_time, to_char(max(time),'yyyy-mm-dd HH24:mi') as last_time, to_char(max(created),'yyyy-mm-dd HH24:mi') as created from observations_day_8hmax
            order by 1
        """
        cursor.execute(sql)
        values = cursor.fetchall()
        return jsonify(values)


def _refresh():
    try:
        aggregation.refresh('web')
    except Exception:
        logger.exception('Pre-aggregation refresh failed')


# The refresh outlives an HTTP request: ten materialized views over every observation
# took longer than the ingress waits, so the page reported a failure while the database
# went on and finished. It runs in the background now, and the page polls /status.
@preagg_endpoint.route('/api/misc/preaggregation/update', methods=['GET'])
@jwt_required_with_management_claim()
def preagg_update():
    with CursorFromPool() as cursor:
        if aggregation.is_running(cursor):
            return jsonify({'running': True})
    threading.Thread(target=_refresh, name='preaggregation-refresh', daemon=True).start()
    return jsonify({'started': True, 'running': True}), 202


@preagg_endpoint.route('/api/misc/preaggregation/status', methods=['GET'])
@jwt_required_with_management_claim()
def preagg_status():
    with CursorFromPool() as cursor:
        return jsonify({'running': aggregation.is_running(cursor), 'last_run': aggregation.last_run(cursor),
                        'age_hours': aggregation.age_hours(cursor)})
