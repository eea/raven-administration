"""Send large results without holding them in memory.

One request for 24 hourly series over a year took a worker from 170 to 590 MB, in a pod
that is killed at its limit. Rows now go from a server-side cursor to the client in
batches, compressed on the way.
"""
import csv
import io
import zlib
from itertools import islice

from flask import Response, current_app, request, stream_with_context

BATCH_ROWS = 2000


def primed(generator):
    """Pull the first chunk eagerly, keeping errors on the pre-response side.

    A streamed response commits its status and headers as soon as the first byte
    is yielded, so a failing query would otherwise reach the client as a
    truncated 200. Drawing one chunk here means SQL and context errors still
    raise inside the route and become a normal 500.
    """
    try:
        first = next(generator)
    except StopIteration:
        return iter(())

    def chained():
        yield first
        yield from generator

    return chained()


def _batches(rows):
    rows = iter(rows)
    while batch := list(islice(rows, BATCH_ROWS)):
        yield batch


def _json(rows):
    """The same JSON array jsonify() makes of the whole list."""
    dumps = current_app.json.dumps
    separator = '['
    for batch in _batches(rows):
        yield separator + dumps(batch, separators=(',', ':'))[1:-1]
        separator = ','
    yield '[]' if separator == '[' else ']'


def _csv(rows, columns):
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL, lineterminator='\n')
    writer.writerow(columns.values())
    for batch in _batches(rows):
        writer.writerows([row[key] for key in columns] for row in batch)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate()
    yield buffer.getvalue()


def _gzip(chunks):
    compressor = zlib.compressobj(6, zlib.DEFLATED, 31)
    for chunk in chunks:
        yield compressor.compress(chunk)
    yield compressor.flush()


def _response(text, mimetype):
    chunks = (chunk.encode('utf-8') for chunk in text)
    # Compressed here, not by Flask-Compress: that one reads the whole response first.
    gzipped = bool(request.accept_encodings['gzip'])
    if gzipped:
        chunks = _gzip(chunks)
    response = Response(stream_with_context(primed(chunks)), mimetype=mimetype)
    if gzipped:
        response.headers['Content-Encoding'] = 'gzip'
    return response


def json_response(rows):
    return _response(_json(rows), 'application/json')


def csv_response(rows, columns, filename):
    """columns: {key in the row: column header}."""
    response = _response(_csv(rows, columns), 'text/csv')
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    return response
