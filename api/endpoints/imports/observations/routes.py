from datetime import datetime
from flask import jsonify, Blueprint, request
from flask_jwt_extended import jwt_required
from werkzeug.exceptions import BadRequest, InternalServerError
from core.database import CursorFromPool
from core.printcol import printcol
from core.data.processing.importing import Importing
import io
import pandas as pd
import time
from endpoints.imports.observations.models import LoggerLastValue
from pandas import DataFrame
from core.jwt_ext_custom import jwt_required_with_allnetworks_claim, jwt_required_with_any_claim

observations_endpoint = Blueprint('observations', __name__)


@observations_endpoint.route('/api/imports/observations', methods=['POST'])
# Management includes importing; the importing permission allows it without metadata editing.
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def import_obs():
    with CursorFromPool() as cursor:
        bench = time.perf_counter()

        if "file" not in request.files:
            raise BadRequest("File form does not contain the key 'file'")

        # Read csv into a pandas DataFrame
        f = request.files["file"]
        df = pd.read_csv(io.StringIO(f.stream.read().decode("utf-8")))

        # Import values
        Importing.Import(cursor, df)

        printcol(f"- Total time used {time.perf_counter() - bench} seconds")
    return jsonify({"success": True})


@observations_endpoint.route('/api/imports/logger', methods=['POST'])
# Management includes importing; the importing permission allows it without metadata editing.
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def import_logger():
    sampling_point_id = None
    df = None

    with CursorFromPool() as cursor:
        bench = time.perf_counter()
        # Read list into a pandas DataFrame
        df = DataFrame(request.json['values'])

        if not len(set(df.logger_id.tolist())) == 1:
            raise Exception("Only one logger_id at a time allowed")

        # Convert logger df to import df
        logger_id = df.logger_id[0]

        sql = """
            select sp.id
            from sampling_points sp
            where sp.logger_id = %(id)s
        """
        cursor.execute(sql, {"id": logger_id})
        sp_row = cursor.fetchone()
        if sp_row is None:
            raise Exception(f"Could not find sampling point for logger_id '{logger_id}' — create it via RAVEN setup")
        sampling_point_id = sp_row["id"]

        df["logger_id"] = sampling_point_id
        df["verification_flag"] = 3
        df["validation_flag"] = 1
        df.loc[df['validity'] < 75, 'validation_flag'] = -1  # if validity is below 75, make it not valid

        df = df.rename(columns={"fromTime": "begin_position", "toTime": "end_position", "logger_id": "sampling_point_id"})

        df = df.drop(['validity'], axis=1)
        df = df.reset_index(drop=True)

        # Import values
        Importing.Import(cursor, df)

        printcol(f"- Total time used {time.perf_counter() - bench} seconds")

    # Post-commit: recalculate any calculated series affected by this import.
    # Handles race condition when primary+secondary are imported concurrently.
    if sampling_point_id and df is not None and "from_time" in df.columns:
        with CursorFromPool() as cursor:
            Importing.post_import_calculate(
                cursor,
                [str(sampling_point_id)],
                df["from_time"].min(),
                df["to_time"].max(),
            )

    return jsonify({"success": True})


@observations_endpoint.route('/api/imports/logger', methods=['GET'])
# Management includes importing; the importing permission allows it without metadata editing.
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def last_entry():
    with CursorFromPool() as cursor:
        m = LoggerLastValue(**request.args.to_dict())
        sql = """
			      select to_char(s.data_to_time,'yyyy-mm-dd HH24:mi:ss') as "lastEntry"
            from sampling_points s
            where s.logger_id = %(id)s
        """
        cursor.execute(sql, m)
        values = cursor.fetchone()
        return jsonify(values)


@observations_endpoint.route('/api/imports/pnsd', methods=['POST'])
# Same claims as /api/imports/observations.
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def import_pnsd():
    """Particle number size distribution: one CSV row per size bin. See core/data/processing/pnsd.py."""
    from core.data.processing import pnsd
    from core.data.processing.common import Common

    if "file" not in request.files:
        raise BadRequest("File form does not contain the key 'file'")
    f = request.files["file"]
    try:
        df = pnsd.prepare(pd.read_csv(io.StringIO(f.stream.read().decode("utf-8"))))
        with CursorFromPool() as cursor:
            pnsd.check_against_db(cursor, df, Common.get_settings_timezone(cursor))
            written = pnsd.upsert(cursor, df)
    except pnsd.PnsdImportError as e:
        raise BadRequest(str(e))
    return jsonify({"success": True, "bins": written,
                    "sampling_points": sorted(df["sampling_point_id"].unique().tolist())})
