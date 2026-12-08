import math
from flask import jsonify, Blueprint
from core.database import CursorFromPool
from core.jwt_ext_custom import jwt_required_with_data_claim
from core.query import Q
from core import series_metadata as smeta
latest_endpoint = Blueprint('latest', __name__)


@latest_endpoint.route('/api/data/latest', methods=['GET'])
@jwt_required_with_data_claim()
def latest():
    with CursorFromPool() as cursor:
        with_network_sql, n_param = Q.with_networks_by_access_as_sql()
        # Local component / unit / timestep for series that have no EEA vocabulary term.
        # Plugin-supplied, same pattern as the dashboard's sampling_points endpoint.
        pollutant = smeta.expr('pollutant', "NULLIF(p.notation, '')", 'p.label')
        timestep = smeta.expr('timestep', 't.notation')
        unit = smeta.expr('unit', 'u.notation')
        sql = f"""
            {with_network_sql}
            SELECT
                sp.id AS id,
                -- Both are endDates, in the network's time zone (observations are
                -- stored without one). sp.data_from_time is the first observation's
                -- *start*, so the first endDate comes from the observation itself.
                to_char(f.to_time,  'yyyy-mm-dd HH24:mi') AS from_time,
                to_char(sp.data_to_time, 'yyyy-mm-dd HH24:mi') AS to_time,
                tz.notation          AS timezone,
                o.observationvalidity_id,
                o.observationverification_id,
                {pollutant} AS pollutant,
                {timestep} AS timestep,
                s.name               AS station,
                n.name               AS network,
                {unit} AS unit,
                COALESCE(NULLIF(me.notation, ''), me.label) AS equipment,
                pr.equipment_identifier,
                CASE
                    WHEN sp.data_to_time > NOW() - INTERVAL '3 hours'  THEN 0
                    WHEN sp.data_to_time > NOW() - INTERVAL '6 months' THEN 1
                    ELSE 2
                END                   AS status,
                NULLIF(o.value, 'NaN')::double precision AS value,
                EXISTS (SELECT 1 FROM calculated_series cs WHERE cs.result = sp.id) AS is_calculated,
                
                a_local.level        AS local_aqi_level,
                a_local.description  AS local_aqi_desc,
                a_local.color        AS local_aqi_color,
                
                a_eea.level          AS eea_aqi_level,
                a_eea.description    AS eea_aqi_desc,
                a_eea.color          AS eea_aqi_color
            FROM
                sampling_points          sp
                -- The series' newest observation, found through the
                -- (sampling_point_id, from_time, to_time) index. A plain join on
                -- o.to_time = sp.data_to_time has no usable index and scans every
                -- observation (8 s at 110M rows).
                CROSS JOIN LATERAL (
                    SELECT o.value, o.observationvalidity_id, o.observationverification_id
                    FROM observations o
                    WHERE o.sampling_point_id = sp.id
                      AND o.from_time <= sp.data_to_time
                      AND o.to_time    = sp.data_to_time
                    ORDER BY o.from_time DESC
                    LIMIT 1
                ) o
                -- The series' first observation, through the same index.
                CROSS JOIN LATERAL (
                    SELECT o1.to_time
                    FROM observations o1
                    WHERE o1.sampling_point_id = sp.id
                      AND o1.from_time >= sp.data_from_time
                    ORDER BY o1.from_time, o1.to_time
                    LIMIT 1
                ) f
                -- LEFT: nullable measurement config since migration 012. Access is
                -- enforced by network_access below, not by the vocabulary joins.
                LEFT JOIN eea_pollutants p  ON sp.pollutant_id    = p.id
                LEFT JOIN eea_times      t  ON sp.time_resolution_id = t.id
                JOIN stations            s  ON sp.station_id       = s.id
                JOIN network_access      n  ON s.network_id        = n.id
                LEFT JOIN eea_timezones  tz ON tz.id               = n.timezone_id
                LEFT JOIN eea_concentrations u ON sp.unit_id       = u.id
                {smeta.joins('sp')}
                LEFT JOIN (
                    SELECT DISTINCT ON (pr.sampling_point_id)
                        pr.sampling_point_id,
                        pr.equipment_identifier,
                        pr.equipment_id
                    FROM processes pr
                    ORDER BY pr.sampling_point_id, pr.process_activity_begin DESC
                ) pr ON pr.sampling_point_id = sp.id
                LEFT JOIN eea_measurementequipments me ON me.id = pr.equipment_id
                
                -- The index is only given for a valid value (validity > 0). An invalid
                -- reading (-1, -99) would otherwise colour the series, and through the
                -- worst-pollutant rule the whole station, from data that was rejected.
                LEFT JOIN public.aqi AS a_local
                    ON o.observationvalidity_id > 0
                  AND a_local.pollutant_id    = sp.pollutant_id
                  AND a_local.timestep         = sp.time_resolution_id
                  AND a_local.calculation_type = 'LOCAL'
                  AND a_local.range @> ROUND(NULLIF(o.value, 'NaN')::numeric)
                
                LEFT JOIN public.aqi AS a_eea
                    ON o.observationvalidity_id > 0
                  AND a_eea.pollutant_id      = sp.pollutant_id
                  AND a_eea.timestep           = sp.time_resolution_id
                  AND a_eea.calculation_type   = 'EEA'
                  AND a_eea.range @> ROUND(NULLIF(o.value, 'NaN')::numeric)
            ORDER BY
                sp.data_to_time DESC,
                station,
                pollutant,
                timestep;
        """
        # The planner over-estimates the per-series lookup, which pushes the query past
        # the JIT threshold: compiling then costs ~750 ms against <100 ms of execution.
        # SET LOCAL ends with this transaction, so the pooled connection is unaffected.
        cursor.execute("SET LOCAL jit = off")
        cursor.execute(sql, n_param)
        values = cursor.fetchall()

        return jsonify(values)
