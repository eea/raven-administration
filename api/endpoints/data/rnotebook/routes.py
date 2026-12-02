# api/r_runner/routes.py
from flask import Blueprint, request, jsonify
from core.jwt_ext_custom import jwt_required_with_data_claim, jwt_required_with_allnetworks_claim
from werkzeug.exceptions import BadRequest
import requests
import os

R_API_TIMEOUT = 300  # 5 minutes timeout for R operations

# Saved R scripts. Docker Compose sets RFILES_DIR to the persistent rfiles-data volume;
# otherwise api/rfiles.
RFILES_DIR = os.path.abspath(os.environ.get('RFILES_DIR')
                             or os.path.join(os.path.dirname(__file__), '../../../rfiles'))
os.makedirs(RFILES_DIR, exist_ok=True)


def _rfile_path(filename: str) -> str:
    """The path of filename inside RFILES_DIR. Rejects names that would point outside it
    (e.g. "../app.py" or an absolute path)."""
    root = os.path.realpath(RFILES_DIR)
    path = os.path.realpath(os.path.join(root, filename))
    try:
        inside = path != root and os.path.commonpath([path, root]) == root
    except ValueError:  # another drive on Windows
        inside = False
    if not inside:
        raise BadRequest("Invalid filename")
    return path

# Base URL of the R API
R_API_URL = os.environ.get('R_API_URL', 'http://127.0.0.1:8888')

r_notebook_endpoint = Blueprint('r_notebook', __name__)

# R code that makes sure `ravendb_conn` in the shared R session is a connection of the
# read-only notebook role. The R service connects with its own PG* environment
# (PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD); the API never sends credentials.
# A connection that can read the users table, or is not read-only, is refused. That
# also closes a connection made by an older API version with the app's own
# credentials, which would otherwise live on in the session.
ENSURE_CONN_R = r"""
ravendb_conn <- local({
  check <- function(con) tryCatch(
    DBI::dbIsValid(con) && isTRUE(DBI::dbGetQuery(con,
      "select not has_table_privilege('public.users', 'SELECT')
              and current_setting('transaction_read_only') = 'on' as ok")$ok[1]),
    error = function(e) FALSE)
  old <- get0("ravendb_conn", envir = parent.env(environment()), inherits = FALSE)
  if (!is.null(old) && inherits(old, "DBIConnection") && check(old)) {
    old
  } else {
    if (inherits(old, "DBIConnection")) try(DBI::dbDisconnect(old), silent = TRUE)
    con <- tryCatch(DBI::dbConnect(RPostgres::Postgres()), error = function(e)
      stop("R Notebook: no database connection. Set PGHOST, PGPORT, PGDATABASE, PGUSER ",
           "and PGPASSWORD on the R service (", conditionMessage(e), ")", call. = FALSE))
    if (!check(con)) {
      try(DBI::dbDisconnect(con), silent = TRUE)
      stop("R Notebook: refused the database connection, its user can read accounts or ",
           "write. Use the read-only role from sql/r_readonly_role.sql.", call. = FALSE)
    }
    con
  }
})
invisible(NULL)
"""


def ensure_ravendb_conn():
    """Ensure `ravendb_conn` in the R session is a read-only notebook connection.

    Returns None when it is, or an error message for the user."""
    try:
        resp = requests.post(f"{R_API_URL}/run", json={"code": ENSURE_CONN_R}, timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        result = resp.json()
    except (requests.RequestException, ValueError) as e:
        return f"R service unavailable: {e}"
    error = result.get("error") if isinstance(result, dict) else None
    if isinstance(error, list):
        error = " ".join(str(e) for e in error)
    return error or None

# List objects in R workspace
@r_notebook_endpoint.route('/api/rnotebook/ls', methods=['GET'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def r_ls():
    try:
        resp = requests.get(f"{R_API_URL}/ls", timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.RequestException as e:
        return jsonify({"msg": str(e)}), 500

# Run arbitrary R code
@r_notebook_endpoint.route('/api/rnotebook/run', methods=['POST'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def r_run():
    # Make sure ravendb_conn exists in the R session before running arbitrary code
    conn_error = ensure_ravendb_conn()
    if conn_error:
        return jsonify({"msg": conn_error}), 500

    data = request.get_json(force=True)
    code = data.get('code', '')

    if not code:
        return jsonify({"msg": "No code provided"}), 400
    try:
        resp = requests.post(f"{R_API_URL}/run", json={"code": code}, timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.RequestException as e:
        return jsonify({"msg": str(e)}), 500

# Reset R workspace
@r_notebook_endpoint.route('/api/rnotebook/reset', methods=['POST'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def r_reset():
    try:
        resp = requests.post(f"{R_API_URL}/reset", timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.RequestException as e:
        return jsonify({"msg": str(e)}), 500

# Upload a file to R workspace
@r_notebook_endpoint.route('/api/rnotebook/files/upload', methods=['POST'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def r_upload_file():
    if 'file' not in request.files:
        return jsonify({"msg": "No file uploaded"}), 400
    file = request.files['file']
    try:
        resp = requests.post(f"{R_API_URL}/files/upload", files={'file': (file.filename, file.stream)}, timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.RequestException as e:
        return jsonify({"msg": str(e)}), 500

# Download a file from R workspace
@r_notebook_endpoint.route('/api/rnotebook/files/download', methods=['GET'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def r_download_file():
    name = request.args.get('name')
    if not name:
        return jsonify({"msg": "No file name provided"}), 400
    try:
        resp = requests.get(f"{R_API_URL}/files/download", params={"name": name}, timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        return (resp.content, resp.status_code, resp.headers.items())
    except requests.RequestException as e:
        return jsonify({"msg": str(e)}), 500


# Import a saved .R file into the R persistent session (.PERSIST_ENV)
@r_notebook_endpoint.route('/api/rnotebook/import', methods=['POST'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def r_import_file():
    data = request.get_json(force=True)
    filename = data.get('filename')
    if not filename:
        return jsonify({"msg": "No filename provided"}), 400

    safe_path = _rfile_path(filename)
    if not os.path.isfile(safe_path):
        return jsonify({"msg": "File not found"}), 404

    try:
        with open(safe_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        return jsonify({"msg": f"Could not read file: {str(e)}"}), 500

    if not content:
        return jsonify({"msg": "Empty file"}), 400

    conn_error = ensure_ravendb_conn()
    if conn_error:
        return jsonify({"msg": conn_error}), 500

    # Post the file content to the R API /run endpoint so it's evaluated in .PERSIST_ENV
    try:
        resp = requests.post(f"{R_API_URL}/run", json={"code": content}, timeout=R_API_TIMEOUT)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.RequestException as e:
        return jsonify({"msg": str(e)}), 500
    
@r_notebook_endpoint.route('/api/rnotebook/rfiles', methods=['GET'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def list_rfiles():
    files = [f for f in os.listdir(RFILES_DIR) if f.endswith('.R')]
    return jsonify(files)

@r_notebook_endpoint.route('/api/rnotebook/rfiles/<filename>', methods=['GET'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def get_rfile(filename):
    path = _rfile_path(filename)
    if not os.path.isfile(path):
        from flask import abort
        abort(404)
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    return jsonify({'filename': filename, 'content': content})

@r_notebook_endpoint.route('/api/rnotebook/rfiles', methods=['POST'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def save_rfile():
    data = request.get_json()
    filename = data.get('filename')
    content = data.get('content')
    if not filename or not content:
        from flask import abort
        abort(400)
    if not filename.endswith('.R'):
        filename += '.R'
    path = _rfile_path(filename)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    return jsonify({'success': True, 'filename': filename})

@r_notebook_endpoint.route('/api/rnotebook/rfiles/<filename>', methods=['PUT'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def update_rfile(filename):
    data = request.get_json()
    content = data.get('content')
    if not content:
        from flask import abort
        abort(400)
    path = _rfile_path(filename)
    if not os.path.isfile(path):
        from flask import abort
        abort(404)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    return jsonify({'success': True, 'filename': filename})

@r_notebook_endpoint.route('/api/rnotebook/rfiles/<filename>', methods=['DELETE'])
@jwt_required_with_data_claim()
@jwt_required_with_allnetworks_claim()
def delete_rfile(filename):
    path = _rfile_path(filename)
    if not os.path.isfile(path):
        from flask import abort
        abort(404)
    os.remove(path)
    return jsonify({'success': True, 'filename': filename})
