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
from core import import_log

observations_endpoint = Blueprint('observations', __name__)


@observations_endpoint.route('/api/imports/observations', methods=['POST'])
# Management includes importing; the importing permission allows it without metadata editing.
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def import_obs():
    """Observations CSV (E1a).

    With form field background=1 (what the web client sends) the file is accepted
    at once and imported in the background: the response is 202 with the
    import_log id, and the outcome is on Import process -> Import log. Without it
    the request waits for the import, as scripts calling this API expect.
    """
    if "file" not in request.files:
        raise BadRequest("File form does not contain the key 'file'")
    f = request.files["file"]
    content = f.stream.read()
    run = import_log.ImportRun("observations", file_name=f.filename, file_size=len(content))

    def work(run):
        bench = time.perf_counter()
        run.stage("Reading the file")
        df = pd.read_csv(io.StringIO(content.decode("utf-8")))
        with CursorFromPool() as cursor:
            stats = Importing.Import(cursor, df, progress=run.stage)
        printcol(f"- Total time used {time.perf_counter() - bench} seconds")
        return stats

    if request.form.get("background") in ("1", "true"):
        import_log.submit(run, work)
        return jsonify({"success": True, "import_id": run.id, "status": "queued"}), 202

    stats = import_log.run_logged(run, work)
    return jsonify({"success": True, "import_id": run.id,
                    "inserted": stats["inserted"], "updated": stats["updated"]})


@observations_endpoint.route('/api/imports/logger', methods=['POST'])
# Management includes importing; the importing permission allows it without metadata editing.
@jwt_required_with_any_claim("management", "importing")
@jwt_required_with_allnetworks_claim()
def import_logger():
    values = request.json['values']
    run = import_log.ImportRun("logger", file_name=None)
    import_log.run_logged(run, lambda run: _import_logger(values, run))
    return jsonify({"success": True, "import_id": run.id})


def _import_logger(values, run):
    sampling_point_id = None
    df = None
    stats = {}

    with CursorFromPool() as cursor:
        bench = time.perf_counter()
        # Read list into a pandas DataFrame
        df = DataFrame(values)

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
        stats = Importing.Import(cursor, df, progress=run.stage)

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

    return stats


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
    content = f.stream.read()
    run = import_log.ImportRun("pnsd", file_name=f.filename, file_size=len(content))

    def work(run):
        try:
            df = pnsd.prepare(pd.read_csv(io.StringIO(content.decode("utf-8"))))
            with CursorFromPool() as cursor:
                pnsd.check_against_db(cursor, df, Common.get_settings_timezone(cursor))
                written = pnsd.upsert(cursor, df)
        except pnsd.PnsdImportError as e:
            raise BadRequest(str(e))
        return {"df": df, "written": written, "rows_in_file": len(df), "rows_written": written,
                "sampling_points": sorted(str(x) for x in df["sampling_point_id"].unique()),
                "data_from": None, "data_to": None}

    stats = import_log.run_logged(run, work)
    df, written = stats["df"], stats["written"]
    return jsonify({"success": True, "bins": written,
                    "sampling_points": sorted(df["sampling_point_id"].unique().tolist())})
