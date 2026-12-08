"""AQR3 v5.02 column widths, and a check that an export fits them.

The export never truncates and never checks lengths: Raven's columns are often
wider than AQR3 allows (stations.station_eoi_code is varchar(20), STA_02 is
varchar(10)), and Reportnet 3 rejects the row. `check_widths` renders every table
the way the CSV writer does and reports values that are too long, so they can be
fixed before the submission rather than after Reportnet QC.

MAX_LENGTH holds every varchar(n) attribute of the tables in AQR3_TABLES, from the
online AQR3 v5.02 reporting guide (eeadata.github.io, authoritative since 2026-12;
the eea-raven tests/fixtures/aqr3_v502_attributes.json extract, made by
tests/scripts/extract_aqr3_online.py). A unit test there keeps the two in step.
"""
from core.database import CursorFromPool, NamedCursorFromPool
from core.reporting.aqr3.spec import AQR3_TABLES, _reportable_sampling_point
from core.reporting.aqr3.writer import BATCH_ROWS, iter_rendered_batches

MAX_LENGTH = {
    'AUT': {
        'CountryCode': 2,
        'AuthorityInstanceId': 50,
        'AuthorityRole': 50,
        'Email': 150,
        'AuthorityInstance': 20,
        'AuthorityName': 250,
        'AuthorityURL': 250,
        'AuthorityAddress': 500,
        'PersonName': 150,
        'AuthorityStatus': 10,
    },
    'STA': {
        'CountryCode': 2,
        'StationEoICode': 10,
        'NetworkId': 50,
        'NetworkName': 150,
        'NetworkOrganisationalLevel': 20,
        'Timezone': 20,
        'StationNationalCode': 50,
        'StationName': 100,
        'NetworkDocumentId': 150,
    },
    'SPO': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'SamplingPointReferenceId': 32,
        'StationEoICode': 10,
    },
    'SPL': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'StationArea': 50,
        'SamplingPointCategory': 50,
    },
    'SPP': {
        'CountryCode': 2,
        'ProcessId': 150,
        'AssessmentMethodId': 100,
        'MeasurementType': 50,
        'Method': 50,
        'Equipment': 50,
        'AnalyticalTechnique': 50,
        'EquivalenceDemonstrated': 20,
        'DataQualityDocumentId': 150,
        'EquivalenceDemonstrationDocumentId': 150,
        'ProcessDocumentId': 150,
    },
    'MOE': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'DataAggregationProcessId': 50,
        'AssessmentMethodName': 150,
        'ResultEncoding': 10,
        'MethodApplication': 20,
        'DataQualityDocumentId': 150,
        'MethodDocumentId': 150,
    },
    'OMR': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'Unit': 20,
        'TimeResolution': 10,
    },
    'MRI': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'DataAggregationProcessId': 50,
        'Unit': 20,
    },
    'MRE': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'DataAggregationProcessId': 50,
        'Unit': 20,
        'GeoTiffAttachment': 250,
    },
    'ZGE': {
        'CountryCode': 2,
        'ZoneId': 50,
    },
    'ARZ': {
        'CountryCode': 2,
        'AssessmentRegimeId': 100,
        'ZoneId': 50,
        'ZoneNationalCode': 50,
        'ZoneCategory': 20,
        'ZoneType': 20,
        'ZoneName': 150,
        'ProtectionTarget': 50,
        'ObjectiveType': 50,
        'ReportingMetric': 50,
        'AssessmentThresholdExceedance': 20,
        'ClassificationDocumentId': 150,
    },
    'CAM': {
        'CountryCode': 2,
        'AssessmentRegimeId': 100,
        'DataAggregationProcessId': 50,
        'AssessmentMethodId': 100,
        'AssessmentType': 50,
        'AttainmentId': 100,
        'SRSId': 100,
        'PreliminaryReason': 5,
    },
    'SRS': {
        'CountryCode': 2,
        'SRSId': 100,
        'SRSApplicationId': 100,
        'SRSApplication': 10,
        'ResultEncoding': 10,
        'RepresentativenessAssessmentMethodId': 100,
    },
    'SRI': {
        'CountryCode': 2,
        'SRSApplicationId': 100,
    },
    'SRE': {
        'CountryCode': 2,
        'SRSApplicationId': 100,
        'GeoTiffAttachment': 250,
    },
    'ADJ': {
        'CountryCode': 2,
        'AttainmentId': 100,
        'AdjustmentSource': 5,
        'AdjustmentAssessmentMethodId': 100,
        'AdjustmentDocumentId': 150,
    },
    'DOC': {
        'CountryCode': 2,
        'DataTable': 50,
        'DocumentType': 50,
        'DocumentId': 150,
        'DocumentAttachment': 100,
        'DocumentOriginalURL': 250,
    },
    'OMP': {
        'CountryCode': 2,
        'AssessmentMethodId': 100,
        'Unit': 20,
        'TimeResolution': 10,
        'Inversion': 20,
    },
}

# Columns whose value is a codelist term (the guide's `Codelist` attribute). A term
# longer than the column is a conflict inside the guide itself -- MOE_07
# MethodApplication is varchar(20), but aq/modelapplication has
# `spatialrepresentativeness` (25), `airqualityconcentrations` (24) and
# `airqualityforecasting` (21) -- so the operator cannot fix it by editing data.
# Findings say so. RAVEN assumes EEA accepts varchar(50) for MOE_07 (see
# guides/raven_db_vs_reporting_schema.md, gotcha 23).
CODELIST_COLUMNS = {
    'AUT': {'AuthorityRole', 'AuthorityInstance', 'AuthorityStatus'},
    'STA': {'NetworkOrganisationalLevel', 'Timezone'},
    'SPL': {'StationArea', 'SamplingPointCategory'},
    'SPP': {'MeasurementType', 'Method', 'Equipment', 'AnalyticalTechnique', 'EquivalenceDemonstrated'},
    'MOE': {'DataAggregationProcessId', 'ResultEncoding', 'MethodApplication'},
    'OMR': {'Unit', 'TimeResolution'},
    'MRI': {'DataAggregationProcessId', 'Unit'},
    'MRE': {'DataAggregationProcessId', 'Unit'},
    'ARZ': {'ZoneCategory', 'ZoneType', 'ProtectionTarget', 'ObjectiveType', 'ReportingMetric', 'AssessmentThresholdExceedance'},
    'CAM': {'DataAggregationProcessId', 'AssessmentType', 'PreliminaryReason'},
    'SRS': {'SRSApplication', 'ResultEncoding'},
    'ADJ': {'AdjustmentSource'},
    'DOC': {'DataTable', 'DocumentType'},
    'OMP': {'Unit', 'TimeResolution', 'Inversion'},
}

# The column that names the offending row in a finding: the table's identifier.
KEY_COLUMN = {
    'AUT': 'AuthorityInstanceId', 'STA': 'StationEoICode', 'SPO': 'AssessmentMethodId',
    'SPL': 'AssessmentMethodId', 'SPP': 'ProcessId', 'MOE': 'AssessmentMethodId',
    'OMR': 'AssessmentMethodId', 'MRI': 'AssessmentMethodId', 'MRE': 'AssessmentMethodId',
    'ZGE': 'ZoneId', 'ARZ': 'AssessmentRegimeId', 'CAM': 'AttainmentId',
    'SRS': 'SRSId', 'SRI': 'SRSApplicationId', 'SRE': 'SRSApplicationId',
    'ADJ': 'AttainmentId', 'DOC': 'DocumentId', 'OMP': 'AssessmentMethodId',
}

# A year of OMR is millions of rows, but every text column it has comes from the
# sampling point: AssessmentMethodId, Unit and TimeResolution. So OMR is checked
# per exported sampling point instead of per measurement.
# OMP likewise (a PNSD year is bins x time steps), with Inversion added; it is
# limited to the sampling points that hold PNSD values.
_OMR_TEXT_SQL = f"""
    SELECT DISTINCT sp.id AS "AssessmentMethodId", c.notation AS "Unit",
           t.notation AS "TimeResolution"
      FROM sampling_points sp
      JOIN stations st          ON st.id = sp.station_id
      JOIN eea_concentrations c ON c.id = sp.unit_id
      JOIN eea_times t          ON t.id = sp.time_resolution_id
     WHERE {_reportable_sampling_point('sp', 'st')}
"""

_OMP_TEXT_SQL = f"""
    SELECT DISTINCT sp.id AS "AssessmentMethodId", c.notation AS "Unit",
           t.notation AS "TimeResolution", inv.notation AS "Inversion"
      FROM sampling_points sp
      JOIN stations st          ON st.id = sp.station_id
      JOIN eea_concentrations c ON c.id = sp.unit_id
      JOIN eea_times t          ON t.id = sp.time_resolution_id
      LEFT JOIN eea_pnsdinversion inv ON inv.id = sp.pnsd_inversion_id
     WHERE {_reportable_sampling_point('sp', 'st')}
       AND EXISTS (SELECT 1 FROM observations_pnsd o WHERE o.sampling_point_id = sp.id)
"""

# Checked per sampling point by the SQL above rather than by rendering the table.
PER_SAMPLING_POINT = {'OMR': _OMR_TEXT_SQL, 'OMP': _OMP_TEXT_SQL}

LIMIT = 50


def check_widths(ctx):
    """Values longer than AQR3 allows, at most LIMIT of them, plus whether the list
    was cut short. Year-dependent tables are checked only when ctx has a year. Each
    table is read through its own server-side cursor, so a large grid (MRI, SRI) is
    never held in memory, as in the export itself."""
    findings = []

    def measure(code, rows):
        for row in rows:
            for column, width in MAX_LENGTH.get(code, {}).items():
                value = row.get(column) or ''
                if len(value) > width:
                    findings.append({'table': code, 'column': column,
                                     'key': row.get(KEY_COLUMN[code]) or '',
                                     'value': value, 'length': len(value), 'max': width,
                                     'codelist': column in CODELIST_COLUMNS.get(code, ())})
        return len(findings) > LIMIT

    with CursorFromPool() as cursor:
        for code, sql in PER_SAMPLING_POINT.items():
            cursor.execute(sql)
            if measure(code, cursor.fetchall()):
                return findings[:LIMIT], True

    for code, spec in AQR3_TABLES.items():
        if code in PER_SAMPLING_POINT or (spec.year_dependent and ctx.year is None):
            continue
        with NamedCursorFromPool(f'aqr3_widths_{code.lower()}', itersize=BATCH_ROWS) as cursor:
            for batch in iter_rendered_batches(spec, ctx, cursor):
                if measure(code, batch):
                    return findings[:LIMIT], True
    return findings, False
