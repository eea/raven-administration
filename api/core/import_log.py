"""One import_log row per import, manual or API (migration 045).

Every import endpoint goes through `run_logged` (synchronous) or `submit`
(background). Both write the row on their own short transactions, never the
import's, so a failed import, whose own transaction is rolled back, still leaves
its error, and a running one is visible while it runs.

A heartbeat thread touches the row every minute until the import ends. A row
still open with a heartbeat older than five minutes belonged to an API process
that stopped (a restart, an OOM kill); `close_stale` marks it interrupted.

Background imports run one at a time per API process (ThreadPoolExecutor with one
worker): a large E1a file uses a lot of memory, and two in one worker would
double it. A second upload waits as `queued`.
"""
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from flask import request

from core.database import CursorFromPool
from core.printcol import printcol

HEARTBEAT_SECONDS = 60
STALE_MINUTES = 5
KEEP_DAYS = 90

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="raven-import")
_last_prune = 0.0
_prune_lock = threading.Lock()


def request_kind() -> str:
    """'manual' when the RAVEN web client sent it, 'api' for everything else."""
    try:
        return "manual" if request.headers.get("X-Raven-Source") == "web" else "api"
    except RuntimeError:  # outside a request
        return "api"


def current_username():
    try:
        from core.jwt_ext_custom import get_name
        return get_name()
    except Exception:
        return None


def _execute(sql, params):
    with CursorFromPool() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone() if cursor.description else None


class ImportRun:
    """The log row of one import. Pass `run.stage` to the import as its progress callback."""

    def __init__(self, endpoint, kind=None, username=None, file_name=None, file_size=None):
        _prune()
        row = _execute("""
            insert into import_log (kind, endpoint, username, file_name, file_size, status)
            values (%(kind)s, %(endpoint)s, %(username)s, %(file_name)s, %(file_size)s, 'queued')
            returning id
        """, {"kind": kind or request_kind(), "endpoint": endpoint,
              "username": username if username is not None else current_username(),
              "file_name": file_name, "file_size": file_size})
        self.id = row["id"]
        self._stop = threading.Event()
        self._beat = threading.Thread(target=self._heartbeat, daemon=True,
                                      name=f"import-log-{self.id}")
        self._beat.start()

    def _heartbeat(self):
        while not self._stop.wait(HEARTBEAT_SECONDS):
            try:
                _execute("update import_log set heartbeat_at = now() where id = %(id)s",
                         {"id": self.id})
            except Exception:
                pass

    def start(self):
        _execute("""update import_log set status = 'running', started_at = now(),
                    heartbeat_at = now() where id = %(id)s""", {"id": self.id})

    def stage(self, text):
        try:
            _execute("update import_log set stage = %(s)s, heartbeat_at = now() where id = %(id)s",
                     {"s": text, "id": self.id})
        except Exception:
            pass

    def succeed(self, stats=None):
        s = stats or {}
        self._finish("success", None, s)

    def fail(self, error):
        self._finish("failed", error, {})

    def _finish(self, status, error, s):
        self._stop.set()
        try:
            _execute("""
                update import_log set
                    status = %(status)s, finished_at = now(), heartbeat_at = now(),
                    stage = null, error = %(error)s,
                    rows_in_file = coalesce(%(rows_in_file)s, rows_in_file),
                    rows_written = %(rows_written)s,
                    inserted = %(inserted)s, updated = %(updated)s,
                    sampling_points = %(sampling_points)s,
                    data_from = %(data_from)s, data_to = %(data_to)s
                where id = %(id)s
            """, {"id": self.id, "status": status, "error": error,
                  "rows_in_file": s.get("rows_in_file"),
                  "rows_written": s.get("rows_written"),
                  "inserted": s.get("inserted"), "updated": s.get("updated"),
                  "sampling_points": s.get("sampling_points"),
                  "data_from": s.get("data_from"), "data_to": s.get("data_to")})
        except Exception:
            printcol(f"- import_log {self.id}: could not record the outcome\n{traceback.format_exc()}")


def error_text(e: Exception) -> str:
    """The message a user can act on: werkzeug's description, else str(e)."""
    return getattr(e, "description", None) or str(e) or e.__class__.__name__


def run_logged(run: ImportRun, fn):
    """Run fn(run) now, inside the request. Returns its result; re-raises its error."""
    run.start()
    try:
        stats = fn(run)
    except Exception as e:
        run.fail(error_text(e))
        raise
    run.succeed(stats if isinstance(stats, dict) else None)
    return stats


def submit(run: ImportRun, fn):
    """Run fn(run) in the background. The caller returns run.id to the client."""
    def job():
        run.start()
        try:
            stats = fn(run)
        except Exception as e:
            printcol(f"- import {run.id} failed\n{traceback.format_exc()}")
            run.fail(error_text(e))
            return
        run.succeed(stats if isinstance(stats, dict) else None)
    _executor.submit(job)


def close_stale(cursor):
    cursor.execute(f"""
        update import_log
           set status = 'interrupted', finished_at = coalesce(finished_at, heartbeat_at),
               stage = null,
               error = coalesce(error, 'The API stopped while this import was running '
                                       '(restart or out of memory). Nothing from it was saved; '
                                       'upload the file again.')
         where status in ('queued', 'running')
           and heartbeat_at < now() - interval '{STALE_MINUTES} minutes'
    """)


def _prune():
    """Delete rows older than KEEP_DAYS, at most once an hour per process."""
    global _last_prune
    now = time.monotonic()
    if _last_prune and now - _last_prune < 3600:
        return
    with _prune_lock:
        if _last_prune and now - _last_prune < 3600:
            return
        _last_prune = now
    try:
        _execute(f"delete from import_log where queued_at < now() - interval '{KEEP_DAYS} days'", {})
    except Exception:
        pass
