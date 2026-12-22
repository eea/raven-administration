"""Validation for the AQR3 `attachment` reference columns.

DOC_05 DocumentAttachment, MRE_11 GeoTiffAttachment and SRE_04 GeoTiffAttachment
are Reportnet3 `attachment` cells. The cell carries the *filename* of a file the
reporting country uploads to Reportnet3 alongside the CSVs — raven records the
reference and does not store the file, so what is validated here is the name, not
its contents.

Kept in one module because the same two rules apply to all three, and a rule
enforced in one route and forgotten in another is how a reference Reportnet3
rejects reaches a submission:

  * at most the width the online guide declares: 100 characters for DOC_05,
    250 for the two GeoTiffAttachments (100 until migration 046);
  * an extension appropriate to the attribute — the guide says "Attached PDF."
    for DOC_05 and "Attached GEOTIFF." for the other two.

A bare filename is expected rather than a path: it has to match what was uploaded
to Reportnet3, and a directory component would not.

A URL is not an attachment. Where a document is published -- a URL the user has,
or the one Raven gives a PDF uploaded to it (/api/public/documents/<token>.pdf) --
goes in DOC_06 DocumentOriginalURL, a plain string column. DOC_05 carries the
filename only.
"""
import re

# DOC_05's width. The GeoTIFF references are wider; see MAX_LENGTHS.
MAX_LENGTH = 100
MAX_LENGTHS = {'DOC_05': 100, 'MRE_11': 250, 'SRE_04': 250}

# DOC_06 DocumentOriginalURL, a plain string column (not an attachment).
DOC_06_MAX_LENGTH = 250

# attribute code -> (permitted extensions, what the guide calls it)
KINDS = {
    'DOC_05': (('.pdf',), 'PDF'),
    'MRE_11': (('.tif', '.tiff'), 'GeoTIFF'),
    'SRE_04': (('.tif', '.tiff'), 'GeoTIFF'),
}

_PATH_SEPARATOR = re.compile(r'[\\/]')


class AttachmentReferenceError(ValueError):
    """A filename Reportnet3 would not accept for this attribute."""


def validate_reference(kind, value):
    """Check an attachment filename, returning it unchanged so it can be used inline.

    None and '' pass: an attachment is optional for every one of the three
    attributes, and a document may instead be referenced by DOC_06
    DocumentOriginalURL.
    """
    if value in (None, ''):
        return value

    extensions, label = KINDS[kind]
    limit = MAX_LENGTHS[kind]

    if len(value) > limit:
        raise AttachmentReferenceError(
            f'{kind}: the attachment reference is {len(value)} characters; Reportnet3 allows '
            f'at most {limit}. Rename the file before uploading it.')

    if _PATH_SEPARATOR.search(value):
        raise AttachmentReferenceError(
            f'{kind}: give the file name only ({value.split("/")[-1].split(chr(92))[-1]}), not a '
            f'path — it has to match the name of the file uploaded to Reportnet3.'
            + (' A URL belongs in Original URL (DOC_06).' if kind == 'DOC_05' else ''))

    if not value.lower().endswith(extensions):
        raise AttachmentReferenceError(
            f'{kind}: expected {label} ({", ".join(extensions)}), got {value!r}.')

    return value
