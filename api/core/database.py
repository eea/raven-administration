from psycopg2 import pool, InterfaceError, OperationalError
from psycopg2.extras import RealDictCursor


class Database:
    # The pool closes a returned connection when this many are idle already. A worker has
    # two threads, and with one idle connection the second thread kept opening new ones.
    IDLE_CONNECTIONS = 2

    __connection_pool = None

    @classmethod
    def init_app(cls, app):
        dsn = app.config["DB_URI"]
        cls.__connection_pool = pool.ThreadedConnectionPool(cls.IDLE_CONNECTIONS, 100, dsn, connect_timeout=10)

    @classmethod
    def get_connection(cls):
        # A connection dropped while idle (server restart, firewall) is discarded. The
        # others were probably dropped too, so go on until the pool has to open a new one.
        for _ in range(cls.IDLE_CONNECTIONS):
            conn = cls.__connection_pool.getconn()
            try:
                conn.cursor().execute("SELECT 1")
                return conn
            except (OperationalError, InterfaceError):
                cls.__connection_pool.putconn(conn, close=True)
        return cls.__connection_pool.getconn()

    @classmethod
    def return_connection(cls, connection, close=False):
        cls.__connection_pool.putconn(connection, close=close)

    @classmethod
    def close_all_connections(cls):
        cls.__connection_pool.closeall()


def _finish(connection, cursor, failed):
    """Commit, or roll back when the block raised, and always return the connection.

    A failed commit is raised: the work was not saved, and saying nothing made the
    endpoint answer success. A failed rollback is not, because the block's own error is
    already on its way and is the one to report. Either way the connection is broken,
    so it is closed instead of being handed to the next request.
    """
    broken = True
    try:
        if failed:
            try:
                connection.rollback()
            except Exception:
                return
        else:
            cursor.close()
            connection.commit()
        broken = False
    finally:
        Database.return_connection(connection, close=broken)


class NamedCursorFromPool:
    """A server-side cursor, for result sets too large to hold in the worker.

    A plain cursor buffers the whole result inside psycopg2 before the first row
    is available, so iterating it lazily saves nothing — the AQR3
    ObservationMeasurementResult export measured ~2.2 kB of RSS per row, which is
    gigabytes for a full reporting year and OOM-kills the pod.

    A named cursor leaves the rows on the database and fetches them in batches of
    `itersize`, so the worker's memory stays flat no matter how many rows there
    are. PostgreSQL requires a transaction for this, which pooled connections
    already are, and the cursor must be closed before the commit.

    all_rows: plan the query for reading everything. PostgreSQL otherwise assumes that
    only the first tenth of a cursor is read, and may choose a slower plan.
    """

    def __init__(self, name, itersize=5000, all_rows=False):
        self.all_rows = all_rows
        self.name = name
        self.itersize = itersize
        self.connection = None
        self.cursor = None

    def __enter__(self):
        self.connection = Database.get_connection()
        if self.all_rows:
            with self.connection.cursor() as cursor:
                cursor.execute("SET LOCAL cursor_tuple_fraction = 1")
        self.cursor = self.connection.cursor(name=self.name,
                                             cursor_factory=RealDictCursor)
        self.cursor.itersize = self.itersize
        return self.cursor

    def __exit__(self, ex_type, ex_value, ex_traceback):
        _finish(self.connection, self.cursor, failed=ex_value is not None)


class CursorFromPool:
    def __init__(self):
        self.connection = None
        self.cursor = None

    def __enter__(self):
        self.connection = Database.get_connection()
        self.cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        return self.cursor

    def __exit__(self, ex_type, ex_value, ex_traceback):
        _finish(self.connection, self.cursor, failed=ex_value is not None)
