"""The Y/N/X code of AQR3's vocabulary-controlled booleans.

4sFera's second review (2026-11-25) explained that five of the guide's booleans are
controlled by an EEA vocabulary rather than being plain bits, and take Y, N or X, where
X means "Not applicable":

    SPL Hotspot, SPL Supersite, ARZ FixedMeasurementReduction,
    CAM IsExceedance, CAM CorrectionFlag

CAM Deletion stays Y/N (formatters.boolean). Raven stores these five as the code
itself (varchar(1), migration 036) so an operator can say "not applicable" and the
export writes what is stored.

X is written only where a value truly does not apply -- a regime with no directive
threshold for its aggregation, a model row's CorrectionFlag, or an operator's choice.
Unknown (too little data, not computed yet) is NULL and exports as an empty cell.

The vocabulary itself could not be read when this was written (dd.eionet was down), so
its notations are taken from the reporting guide as 4sFera quoted it. Jaume asked that
they follow the vocabulary: if it turns out to differ, change the codes here and add a
migration that rewrites the stored values.
"""

YES = 'Y'
NO = 'N'
NOT_APPLICABLE = 'X'
CODES = (YES, NO, NOT_APPLICABLE)

_YES = {'y', 'yes', 'true', '1', 't'}
_NO = {'n', 'no', 'false', '0', 'f'}
# Not 'na': that is how R and pandas show an empty cell, which means unknown.
_NOT_APPLICABLE = {'x', 'not applicable', 'notapplicable', 'n/a'}


def to_code(value):
    """Y, N, X or None from a bool, a code, or the evaluation's 'yes'/'no'/'unknown'.

    Anything not recognised -- 'unknown' included -- is None, so it is stored as NULL
    rather than as a misleading N.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return YES if value else NO
    text = str(value).strip().lower()
    if text in _YES:
        return YES
    if text in _NO:
        return NO
    if text in _NOT_APPLICABLE:
        return NOT_APPLICABLE
    return None


# The evaluation's and the PaPeRS payload's words for each code. X has no word of its
# own in that contract, so it reads as 'not applicable' only where the payload is new.
VERDICT = {YES: 'yes', NO: 'no', NOT_APPLICABLE: 'not applicable', None: 'unknown'}


def _coerce(value):
    """Pydantic's reading of an incoming value: a code, a legacy boolean, or empty."""
    if value is None or (isinstance(value, str) and value.strip() in ('', 'unknown')):
        return None
    code = to_code(value)
    if code is None:
        raise ValueError(f'{value!r} is not Y, N or X (not applicable)')
    return code


try:
    from typing import Annotated, Literal, Optional

    from pydantic import BeforeValidator

    # An API field holding one of these columns. Accepts true/false too, so a client
    # that still sends a checkbox value keeps working.
    YesNoNA = Annotated[Optional[Literal['Y', 'N', 'X']], BeforeValidator(_coerce)]
    # The same for a NOT NULL column (sampling_points.hotspot, stations.supersite).
    YesNoNARequired = Annotated[Literal['Y', 'N', 'X'], BeforeValidator(_coerce)]
except ImportError:  # pragma: no cover - pydantic is an API dependency, not the export's
    YesNoNA = YesNoNARequired = None
