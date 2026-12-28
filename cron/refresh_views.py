"""Refresh the pre-aggregated views. Run every night by cron.

Exits 1 when it fails, and records each run in aggregation_runs, which the
Pre aggregation page shows.
"""
import os
import sys

import psycopg2
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.abspath(os.path.dirname(__file__)), '../.env'))

# The same lock as the Pre aggregation page's update button (api/core/aggregation.py), so
# the two never refresh at once. Transaction-scoped: released by the commit.
REFRESH_LOCK = 4502025


def record(sql, params):
    """Write to aggregation_runs on its own connection, so a rollback keeps the record.

    Never stops the refresh: the table may be missing until the API has migrated.
    """
    try:
        conn = psycopg2.connect(os.environ.get('DB_URI'), connect_timeout=30)
        try:
            with conn, conn.cursor() as curs:
                curs.execute(sql, params)
                return curs.fetchone()[0]
        finally:
            conn.close()
    except psycopg2.Error as error:
        print(f"Could not record the run: {error}", flush=True)


def finish(run_id, error=None):
    if run_id is not None:
        record("update aggregation_runs set finished_at = now(), error = %s where id = %s returning id",
               (error, run_id))


def main():
    try:
        conn = psycopg2.connect(os.environ.get('DB_URI'), connect_timeout=30)
    except psycopg2.Error as error:
        print(f"Pre-aggregation failed: cannot connect to the database: {error}", flush=True)
        return 1

    run_id = None
    try:
        with conn.cursor() as curs:
            curs.execute("select pg_try_advisory_xact_lock(%s)", (REFRESH_LOCK,))
            if not curs.fetchone()[0]:
                print("A refresh is already running (started from the Pre aggregation page). Skipped.", flush=True)
                return 0
            run_id = record("insert into aggregation_runs (source) values ('cron') returning id", ())
            print("Refreshing the pre-aggregated views. This may take a while...", flush=True)
            curs.execute("select raven_refresh_aggregates()")
        conn.commit()
    except psycopg2.Error as error:
        print(f"Pre-aggregation failed: {error}", flush=True)
        finish(run_id, str(error).strip())
        return 1
    finally:
        conn.close()

    finish(run_id)
    print("Pre-aggregation finished", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
