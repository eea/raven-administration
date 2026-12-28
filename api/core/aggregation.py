"""Refresh the pre-aggregated views, and record how it went.

cron/refresh_views.py does the same from its own container, which has no api code.
"""
import logging

from core.database import CursorFromPool

logger = logging.getLogger(__name__)

# Held for the whole refresh, here and in cron/refresh_views.py, so the two never refresh
# at once and the page can tell that one is running. Transaction-scoped, so it is released
# at commit and can never stay behind on a pooled connection.
REFRESH_LOCK = 4502025


def is_running(cursor):
    cursor.execute("""
        select exists (select 1 from pg_locks
                        where locktype = 'advisory' and classid = 0
                          and objid = %(key)s and objsubid = 1
                          and database = (select oid from pg_database
                                           where datname = current_database())) as running
    """, {'key': REFRESH_LOCK})
    return cursor.fetchone()['running']


def last_run(cursor):
    """The newest run, or None. Times are UTC, ISO 8601."""
    cursor.execute("""
        select source, error,
               to_char(started_at at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') as started_at,
               to_char(finished_at at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') as finished_at
          from aggregation_runs
         order by id desc limit 1
    """)
    return cursor.fetchone()


def age_hours(cursor):
    """Hours since the views were refreshed; None when they are empty."""
    cursor.execute("""
        select round(extract(epoch from now()::timestamp - max(created)::timestamp) / 3600)::int as hours
          from observations_year
    """)
    return cursor.fetchone()['hours']


def _record(sql, params):
    # Its own connection: a failed refresh is rolled back, and its record must not be.
    with CursorFromPool() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()['id']


def refresh(source):
    """Refresh every view. Returns False when a refresh is already running."""
    with CursorFromPool() as cursor:
        cursor.execute('select pg_try_advisory_xact_lock(%(key)s) as locked', {'key': REFRESH_LOCK})
        if not cursor.fetchone()['locked']:
            logger.info('Pre-aggregation refresh already running; not starting another')
            return False
        run_id = _record('insert into aggregation_runs (source) values (%s) returning id', (source,))
        try:
            cursor.execute('select raven_refresh_aggregates()')
        except Exception as error:
            _record('update aggregation_runs set finished_at = now(), error = %s where id = %s returning id',
                    (str(error).strip(), run_id))
            raise
    # After the commit: until then nothing is refreshed.
    _record('update aggregation_runs set finished_at = now() where id = %s returning id', (run_id,))
    return True
