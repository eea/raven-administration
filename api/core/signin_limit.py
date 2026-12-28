"""A limit on password guessing at /api/auth/signin.

Failures are counted in the database (signin_failures, migration 049), because several
API processes serve one site and each would otherwise count on its own.

Two limits, both over the last WINDOW_MINUTES:
- per username and address, low: someone guessing, or a script with an old password.
- per username from any address, higher: guessing spread over many addresses.

There is no limit per address alone. Behind some proxies every user has the same address,
and one person guessing would then lock everyone out.

An attempt made while blocked is refused without checking the password and is not
counted, so the block ends by itself.
"""
from flask import request

from core.database import CursorFromPool

WINDOW_MINUTES = 15
MAX_PER_ADDRESS = 10
MAX_PER_USERNAME = 50


def client_address():
    """The address the nearest proxy saw.

    That is the last one in X-Forwarded-For. The ones before it are sent by the client,
    who could use a new one for every guess.
    """
    forwarded = request.headers.get('X-Forwarded-For', '').split(',')[-1].strip()
    return (forwarded or request.remote_addr or 'unknown')[:100]


def seconds_blocked(username, address):
    """How long until this user may try again from this address; 0 when they may now."""
    with CursorFromPool() as cursor:
        # The nth newest failure is the one that has to become too old.
        cursor.execute("""
            select ceil(extract(epoch from max(until) - now()))::int as seconds
              from (
                (select failed_at + %(window)s * interval '1 minute' as until
                   from signin_failures
                  where username = %(username)s and address = %(address)s
                  order by failed_at desc offset %(per_address)s - 1 limit 1)
                union all
                (select failed_at + %(window)s * interval '1 minute'
                   from signin_failures
                  where username = %(username)s
                  order by failed_at desc offset %(per_username)s - 1 limit 1)
              ) limits
        """, {'username': username[:255], 'address': address, 'window': WINDOW_MINUTES,
              'per_address': MAX_PER_ADDRESS, 'per_username': MAX_PER_USERNAME})
        return max(cursor.fetchone()['seconds'] or 0, 0)


def record_failure(username, address):
    with CursorFromPool() as cursor:
        cursor.execute("delete from signin_failures where failed_at < now() - interval '1 day'")
        cursor.execute("insert into signin_failures (username, address) values (%s, %s)",
                       (username[:255], address))


def clear(username, address):
    """After a correct password. Failures from other addresses still count."""
    with CursorFromPool() as cursor:
        cursor.execute("delete from signin_failures where username = %s and address = %s",
                       (username[:255], address))
