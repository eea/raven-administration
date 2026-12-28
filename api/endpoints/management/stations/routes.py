from flask import jsonify, Blueprint, request
from werkzeug.exceptions import BadRequest
from core.database import CursorFromPool
from endpoints.management.stations.models import StationModel
from core.jwt_ext_custom import jwt_required_with_management_claim
from core.query_access import Access
from core.query import Q, DeleteModel

stations_endpoint = Blueprint('stations', __name__)


@stations_endpoint.route('/api/management/stations', methods=['GET'])
@jwt_required_with_management_claim()
def stations():
    with CursorFromPool() as cursor:
        with_network_sql, n_param = Q.with_networks_by_access_as_sql()
        cursor.execute(f"""
          {with_network_sql} 
          SELECT st.id, st.station_eoi_code, st.name, st.station_national_code,
                 st.latitude, st.longitude, st.altitude, st.supersite,
                 st.station_area_id, COALESCE(NULLIF(ac.notation, ''), ac.label) as station_area,
                 st.network_id, n.name as network,
                 st.document_id, d.id || ' - ' || COALESCE(dobj.label, '') as document,
                 st.report_to_eea
          FROM stations st
          LEFT JOIN eea_areaclassifications ac ON st.station_area_id = ac.id
          INNER JOIN networks n ON st.network_id = n.id
          INNER JOIN network_access na ON n.id = na.id
          LEFT JOIN documents d ON st.document_id = d.id
          LEFT JOIN eea_documentobject dobj ON d.documentobject_id = dobj.id
          ORDER BY LOWER(st.name), st.id
        """, n_param)
        stations = cursor.fetchall()
        return jsonify(stations)


@stations_endpoint.route('/api/management/stations/lookups', methods=['GET'])
@jwt_required_with_management_claim()
def stations_lookups():
    with CursorFromPool() as cursor:
        # Get networks accessible to user
        with_network_sql, n_param = Q.with_networks_by_access_as_sql()
        cursor.execute(f"""
            {with_network_sql}
            SELECT n.id as value, n.name as label
            FROM networks n, network_access na
            WHERE n.id = na.id
            ORDER BY LOWER(n.name)
        """, n_param)
        networks = cursor.fetchall()
        
        cursor.execute("SELECT id as value, label FROM eea_areaclassifications ORDER BY LOWER(label)")
        areaclassifications = cursor.fetchall()
        
        cursor.execute("""
            SELECT d.id as value, d.id || ' - ' || COALESCE(dobj.label, '') as label
            FROM documents d
            LEFT JOIN eea_documentobject dobj ON d.documentobject_id = dobj.id
            -- eea_datatable.id is 'MeasurementStation'; `= 'station'` matched nothing,
            -- so the dropdown was always empty. Compared case-insensitively, as the
            -- fallback vocabulary (sql/vocabularies.py) spells its codes in lower case.
            WHERE lower(d.datatable_id) IN ('measurementstation', 'station')
            ORDER BY d.id
        """)
        documents = cursor.fetchall()
        
        return jsonify({
            "networks": networks,
            "areaclassifications": areaclassifications,
            "documents": documents
        })


@stations_endpoint.route('/api/management/stations/update', methods=['POST'])
@jwt_required_with_management_claim()
def stations_update():
    with CursorFromPool() as cursor:
        model = StationModel(**request.json)

        if not Access.to_station(model.id):
            raise BadRequest("Access denied for station")
        if not Access.to_network(model.network_id):
            raise BadRequest("Access denied for network")

        sql = """ 
            UPDATE stations
            SET station_eoi_code = %(station_eoi_code)s,
                name = %(name)s,
                station_national_code = %(station_national_code)s,
                latitude = %(latitude)s,
                longitude = %(longitude)s,
                altitude = %(altitude)s,
                supersite = %(supersite)s,
                station_area_id = %(station_area_id)s,
                network_id = %(network_id)s,
                document_id = %(document_id)s,
                report_to_eea = %(report_to_eea)s
            WHERE id = %(id)s
        """
        cursor.execute(sql, model)
        if cursor.rowcount == 0:
            raise BadRequest("Could not update for id " + model.id)

        return jsonify({"msg": "Station updated successfully"})


@stations_endpoint.route('/api/management/stations/insert', methods=['POST'])
@jwt_required_with_management_claim()
def stations_insert():
    with CursorFromPool() as cursor:
        model = StationModel(**request.json)

        if not Access.to_network(model.network_id):
            raise BadRequest("Access denied for network")

        sql = """ 
            INSERT INTO stations (id, station_eoi_code, name, station_national_code, latitude, longitude, 
                                 altitude, supersite, station_area_id, network_id, document_id, report_to_eea)
            VALUES (%(id)s, %(station_eoi_code)s, %(name)s, %(station_national_code)s, %(latitude)s, %(longitude)s,
                   %(altitude)s, %(supersite)s, %(station_area_id)s, %(network_id)s, %(document_id)s, %(report_to_eea)s)
        """
        cursor.execute(sql, model)
        if cursor.rowcount == 0:
            raise BadRequest("Could not insert for id " + model.id)

        return jsonify({"msg": "Station created successfully"})


@stations_endpoint.route("/api/management/stations/delete", methods=['POST'])
@jwt_required_with_management_claim()
def stations_delete():
    with CursorFromPool() as cursor:
        model = DeleteModel(**request.json)

        if not Access.to_stations(model.ids):
            raise BadRequest("Access denied for stations")

        rows = Q.delete("stations", model)
        if rows == 0:
            raise BadRequest("Could not delete for ids " + ",".join(model.ids))

        return jsonify({"msg": "Station deleted successfully"})
