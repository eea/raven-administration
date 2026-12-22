"""Whether an SRSId names something that exists, not only whether it has the right shape.

AQR3 SRS_02 is SRS_<AssessmentMethodId>_<ReportingMetric>_<ReportingYear> for an
area around a sampling point (an older _<n> suffix is still accepted), and SRS_<ZoneId>_<PollutantId>_<ReportingMetric>_
<ReportingYear>_<n> for an area a model defined. `is_valid_identifier` checks only the
shape, so `SRS_TEST_SPO_VLT_PM10_aMean_2025_1` passed it although TEST_SPO_VLT_PM10 is
no assessment method (found in the Malta review, 4.502.45.2). The editor, the
Spatial Representativeness grid and Finish the upgrade all use `srs_id_problem`, so
they agree on which ids are wrong.
"""
from dataclasses import dataclass

from core.eea.id_generator import SEP, is_valid_identifier

WRONG_FORMAT = 'Wrong format'
UNKNOWN_SUBJECT = 'Unknown sampling point or zone'
UNKNOWN_METRIC = 'Unknown reporting metric'


@dataclass(frozen=True)
class SrsReferences:
    """What an SRSId's parts may refer to, read once per request."""
    sampling_points: frozenset
    zones: frozenset
    pollutants: frozenset
    metrics: frozenset

    @classmethod
    def load(cls, cursor):
        def ids(sql):
            cursor.execute(sql)
            return frozenset(str(next(iter(r.values())) if isinstance(r, dict) else r[0])
                             for r in cursor.fetchall())
        return cls(
            sampling_points=ids("SELECT id FROM sampling_points"),
            zones=ids("SELECT id FROM zones"),
            pollutants=ids("SELECT id FROM eea_pollutants WHERE id > 0"),
            metrics=ids("SELECT COALESCE(NULLIF(notation, ''), id) FROM eea_reportingmetrics"),
        )


def srs_id_problem(srs_id, refs: SrsReferences):
    """None when `srs_id` is a usable SRSId, else a short label for what is wrong."""
    if not is_valid_identifier('SRSId', srs_id):
        return WRONG_FORMAT
    # SRS_ is the prefix; metric, year and index carry no separator, the subject may.
    # The index is optional (none in the guide's sampling point format); a year has
    # four digits and an index at most two, so the last part tells which.
    rest = srs_id[len('SRS' + SEP):]
    if len(rest.rsplit(SEP, 1)[1]) <= 2:
        rest = rest.rsplit(SEP, 1)[0]
    subject, metric, _year = rest.rsplit(SEP, 2)
    if metric not in refs.metrics:
        return UNKNOWN_METRIC
    if subject in refs.sampling_points:
        return None
    zone, _, pollutant = subject.rpartition(SEP)
    if (zone in refs.zones and len(pollutant) == 4 and pollutant.isdigit()
            and str(int(pollutant)) in refs.pollutants):
        return None
    return UNKNOWN_SUBJECT
