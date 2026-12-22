from flask import jsonify, Blueprint, request
from werkzeug.exceptions import BadRequest
from core.query import Q, DeleteModel
from core.database import CursorFromPool
from endpoints.management.zones.models import ZoneModel
from core.jwt_ext_custom import jwt_required_with_management_claim, jwt_required_with_allnetworks_claim


zones_endpoint = Blueprint('zones', __name__)


# Zones are stored in EPSG:4326. An uploaded geometry in another CRS is transformed on
# the way in, exactly once: issue #17 was a 3035 zone transformed a second time when it
# was opened and saved again, because the editor still said 3035 for the stored (by then
# 4326) geometry. The check below refuses the two mix-ups that produce such a zone.
SUPPORTED_EPSG = (4326, 4258, 3035)


def _geom_sql(cursor, geojson, source_epsg):
    """SQL for the 4326 geometry, after checking the coordinates fit `source_epsg`."""
    epsg = int(source_epsg or 4326)
    if epsg not in SUPPORTED_EPSG:
        raise BadRequest(f'Source EPSG {epsg} is not supported; use one of '
                         f'{", ".join(map(str, SUPPORTED_EPSG))}.')
    try:
        cursor.execute("""
            SELECT ST_XMin(g) AS xmin, ST_XMax(g) AS xmax, ST_YMin(g) AS ymin, ST_YMax(g) AS ymax
              FROM (SELECT ST_GeomFromGeoJSON(%s) AS g) x
        """, (geojson,))
        b = cursor.fetchone()
    except Exception as e:  # invalid GeoJSON: say so instead of a 500
        raise BadRequest(f'The geometry is not valid GeoJSON: {str(e).splitlines()[0]}')
    in_degrees = -180 <= b['xmin'] and b['xmax'] <= 180 and -90 <= b['ymin'] and b['ymax'] <= 90
    if epsg in (4326, 4258) and not in_degrees:
        raise BadRequest(f'The coordinates are not longitude/latitude (x {b["xmin"]:.0f} to '
                         f'{b["xmax"]:.0f}), so the geometry is not EPSG:{epsg}. Choose the '
                         f"file's own EPSG code, e.g. 3035 (LAEA).")
    if epsg == 3035 and in_degrees:
        raise BadRequest('The coordinates are longitude/latitude, so the geometry is not '
                         'EPSG:3035 (LAEA, in metres). Choose EPSG:4326.')
    if epsg == 4326:
        return "ST_SetSRID(ST_GeomFromGeoJSON(%(geojson)s), 4326)"
    return f"ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%(geojson)s), {epsg}), 4326)"


@zones_endpoint.route('/api/management/zones/preview', methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def zones_preview():
    """An uploaded geometry in EPSG:4326, so the editor can draw (and save) it as stored."""
    data = request.get_json(silent=True) or {}
    geojson = data.get('geojson')
    if not geojson:
        raise BadRequest('geojson is required')
    with CursorFromPool() as cursor:
        geom_sql = _geom_sql(cursor, geojson, data.get('source_epsg'))
        cursor.execute(f"SELECT ST_AsGeoJSON({geom_sql}) AS geojson", {'geojson': geojson})
        return jsonify(cursor.fetchone())


@zones_endpoint.route('/api/management/zones', methods=['GET'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def zones():
    with CursorFromPool() as cursor:
        cursor.execute("""
          select 
            z.id, 
            z.zone_national_code, 
            z.name, 
            z.zone_area, 
            z.zone_type_id, 
            zt.notation as zone_type,
            z.zone_category_id,
            COALESCE(NULLIF(zc.notation, ''), zc.label) as zone_category,
            ST_AsGeoJSON(z.geom) as geojson          
          from zones z
          left join eea_zonetypes zt on z.zone_type_id = zt.id
          left join eea_zonecategory zc on z.zone_category_id = zc.id
        """)
        zones = cursor.fetchall()
        return jsonify(zones)


@zones_endpoint.route('/api/management/zones/update', methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def zones_update():
    with CursorFromPool() as cursor:
        model = ZoneModel(**request.json)
        
        geom_sql = _geom_sql(cursor, model.geojson, model.source_epsg)
        
        sql = f""" 
            UPDATE zones
            SET
                zone_national_code = %(zone_national_code)s,
                name = %(name)s,
                zone_area = %(zone_area)s,
                zone_type_id = %(zone_type_id)s,
                zone_category_id = %(zone_category_id)s,
                geom = {geom_sql}
            where id = %(id)s
        """
        cursor.execute(sql, model)
        if cursor.rowcount == 0:
            raise BadRequest("Could not update for id " + model.id)

        return jsonify({"success": True})


# ARZ_03 / ZGE_02 ZoneId, varchar(50) in the online guide. Checked when a zone is
# created: the id cannot be changed afterwards, so an older longer one stays editable.
ZONE_ID_MAX = 50


@zones_endpoint.route('/api/management/zones/add', methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def zones_add():
    with CursorFromPool() as cursor:
        model = ZoneModel(**request.json)
        if len(model.id) > ZONE_ID_MAX:
            raise BadRequest(f'Zone Id {model.id!r} is {len(model.id)} characters; AQR3 '
                             f'ZoneId allows {ZONE_ID_MAX}.')
        
        geom_sql = _geom_sql(cursor, model.geojson, model.source_epsg)
        
        sql = f"""
            INSERT INTO zones (id, zone_national_code, name, zone_area, zone_type_id, zone_category_id, geom)
            VALUES (%(id)s, %(zone_national_code)s, %(name)s, %(zone_area)s, %(zone_type_id)s, %(zone_category_id)s, 
                    {geom_sql})
        """
        cursor.execute(sql, model)
        return jsonify({"success": True})


@zones_endpoint.route("/api/management/zones/delete", methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def zones_delete():
    model = DeleteModel(**request.json)
    rows = Q.delete("zones", model)
    if rows == 0:
        raise BadRequest("Could not delete for ids " + ','.join(model.ids))

    return jsonify({"success": True})
