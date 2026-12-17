from datetime import datetime

from flask import jsonify, Blueprint, request
from werkzeug.exceptions import BadRequest
from flask_jwt_extended import jwt_required
from core.database import CursorFromPool
from core.query import Q
from core import series_metadata as smeta
from endpoints.qualitycontrol.verify.models import DatasetModel, FlagModel
from core.jwt_ext_custom import jwt_required_with_qualitycontrol_claim
from core.log_context import set_log_context

verify_endpoint = Blueprint('verify', __name__)


@verify_endpoint.route('/api/qualitycontrol/verify/datasets', methods=['POST'])
@jwt_required_with_qualitycontrol_claim()
def datasets():
    m = DatasetModel(**request.json)
    with CursorFromPool() as cursor:
        with_network_sql, n_param = Q.with_networks_by_access_as_sql()
        # Half-open year window rather than EXTRACT(year FROM from_time): only a range
        # predicate can use idx_observations_spid_ft, which also INCLUDEs
        # observationverification_id so the counts can be answered from the index.
        params = {
            "station_id": m.station_id,
            "year": m.year,
            "year_start": datetime(m.year, 1, 1),
            "next_year": datetime(m.year + 1, 1, 1),
            "networkids": n_param["networkids"]
        }
        # Local (plugin) pollutant / timestep where the series has no EEA term.
        pollutant = smeta.expr('pollutant', "NULLIF(po.notation, '')", 'po.label')
        timestep = smeta.expr('timestep', "NULLIF(t.notation, '')", 't.label')
        # Count first, per sampling point and month, then join the metadata: the
        # pollutant/timestep expressions run once per row of the result, not once
        # per observation.
        cursor.execute(f"""
            {with_network_sql}
            , counts as (
                select o.sampling_point_id,
                       extract(month from o.from_time)::int as month,
                       count(*) filter (where o.observationverification_id = 1)::int as verified,
                       count(*) filter (where o.observationverification_id = 2)::int as pre_verified,
                       count(*) filter (where o.observationverification_id = 3)::int as not_verified
                from observations o
                where o.sampling_point_id in (
                        select sp.id from sampling_points sp where sp.station_id = %(station_id)s)
                  and o.from_time >= %(year_start)s
                  and o.from_time < %(next_year)s
                group by o.sampling_point_id, extract(month from o.from_time)
            )
            select s.name as station,
                   p.id,
                   %(year)s as year,
                   c.month,
                   {pollutant} as pollutant,
                   {timestep} as timestep,
                   c.verified,
                   c.pre_verified,
                   c.not_verified
            from counts c
            join sampling_points p on p.id = c.sampling_point_id
            join stations s on s.id = p.station_id
            join network_access n on n.id = s.network_id
            -- LEFT: pollutant_id / time_resolution_id are nullable since migration
            -- 012. As inner joins these hid whole months of a local-pollutant series
            -- from Verify, even though the observations were there to approve.
            left join eea_pollutants po on p.pollutant_id = po.id
            left join eea_times t on p.time_resolution_id = t.id
            {smeta.joins('p')}
            order by c.month, p.id
        """, params)
        datasets = cursor.fetchall()
        return jsonify(datasets)


@verify_endpoint.route('/api/qualitycontrol/verify/stations', methods=['GET'])
@jwt_required_with_qualitycontrol_claim()
def stations():
    with_network_sql, n_param = Q.with_networks_by_access_as_sql()
    with CursorFromPool() as cursor:
        cursor.execute(f"""
            {with_network_sql}
            -- The years come from the data range (data_from_time/data_to_time, kept by
            -- the observations trigger), so only points that hold data take part. This
            -- used to filter on the activity period (from_time/to_time) instead: a
            -- station whose points had data but no activity end was left out, or listed
            -- with no years at all, and the year list stopped at the activity end.
            -- data_to_time is the END of the last observation, so a series ending at
            -- 2027-01-01 00:00 ends in 2026.
            select
                st.id,
                st.name,
                min(extract(year from sp.data_from_time))::int as from_year,
                max(extract(year from sp.data_to_time - interval '1 microsecond'))::int as to_year,
                -- Lets the client narrow the station list to a favorite's series.
                array_agg(sp.id order by sp.id) as sampling_point_ids
            from stations st
            join sampling_points sp on sp.station_id = st.id
            join network_access n on n.id = st.network_id
            where sp.data_from_time is not null
              and sp.data_to_time is not null
            group by st.id, st.name
            order by LOWER(st.name), st.id
        """, n_param)
        stations = cursor.fetchall()
        return jsonify(stations)


@verify_endpoint.route('/api/qualitycontrol/verify/flag', methods=['POST'])
@jwt_required_with_qualitycontrol_claim()
def flag():
    m = FlagModel(**request.json)

    if Q.has_no_access(m.sampling_point_id):
        raise BadRequest("Access denied for samplingpoint")

    # Half-open month window rather than EXTRACT(year/month FROM from_time): only a
    # range predicate can use idx_observations_spid_ft (sampling_point_id, from_time).
    month_start = datetime(m.year, m.month, 1)
    next_month = datetime(m.year + 1, 1, 1) if m.month == 12 else datetime(m.year, m.month + 1, 1)

    with CursorFromPool() as cursor:
        set_log_context(cursor, 'qc_verify')
        cursor.execute("""
            update observations
            set observationverification_id = %(level)s
            where sampling_point_id = %(sampling_point_id)s
            and from_time >= %(month_start)s
            and from_time < %(next_month)s
        """, {
            "level": m.level,
            "sampling_point_id": m.sampling_point_id,
            "month_start": month_start,
            "next_month": next_month,
        })
        if cursor.rowcount == 0:
            raise BadRequest("Could set verification flag")
        return jsonify({"success": True})
