"""AQR3 v5.02 identifier construction and validation.

Five identifier formats are **fully mandatory** in AQR3 v5.02 (see the reporting
guide's `Identifiers` sheet) and two are partially mandatory. Reportnet3 rejects
a submission whose identifiers do not match, so these are generated from a single
place and validated before write rather than discovered by the EEA's QC.

    AssessmentRegimeId  ARE_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<ClassificationYear>_<idx>
    AttainmentId        ATT_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<ReportingYear>_<idx>
    ScenarioId          SCE_<ZoneId>_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>_<idx>
    SamplingPointRef    SPOref_<StationEoICode>_<PollutantId>_<idx>
    SRSId               SRS_<ZoneId>_<PollutantId>_<ReportingMetric>_<ReportingYear>_<idx>       (models)
                        SRS_<AssessmentMethodId>_<ReportingMetric>_<ReportingYear>_<idx>     (sampling points)
    AssessmentMethodId  MOD_<specific> | OBE_<specific>          (models only)
    PlanId              PLA_<ZoneId>[_<PollutantId>_<ObjectiveType>_<ProtectionTarget>_<ReportingMetric>]

Two more are generated here without being mandated at all:

    ProcessId           SPP_<MeasurementType>[_<Method>[_<Equipment>]]   (SPP_02)
    AssessmentMethodId  SPO_<StationEoICode>_<PollutantId>_<idx>         (SPO_02, new sampling points)

AQR3 leaves SPP_02's and SPO_02's formats to the data provider, so they are built in
one place for consistency but deliberately have no `PATTERNS` entry --
`validate_identifier` must keep accepting an operator's own choice of name. A sampling
point id is only generated for a point created without one; existing ids are persistent.

The separator must be an underscore for the fully mandatory ones. Everything is
derived from its inputs, so regenerating always yields the same identifier.

The pre-v5.02 formats this replaced (`AD_REGIME_ESCALDES_NO2_2024`,
`ATT_AD_2024_ESCALDES_NO2`, `AD_COMP_2024_005`) were all non-conformant, and the
`complianceid` concept is gone: CAM keys on AttainmentId.
"""
import re
from typing import Optional

SEP = '_'

# Identifier widths from the online AQR3 v5.02 guide (see core/reporting/aqr3/widths.py):
# varchar(100) for AssessmentRegimeId, AttainmentId, SRSId and AssessmentMethodId
# (SPO, MOD, OBE), varchar(150) for ProcessId, varchar(32) for SamplingPointReferenceId.
# These were 50 until 4.502.46, taken from the older xlsx; migration 046 widened the
# columns to match. ScenarioId and PlanId live in raven-plan-program; kept at 50.
MAX_LEN = {'ARE': 100, 'ATT': 100, 'SCE': 50, 'PLA': 50, 'SPOref': 32, 'MOD': 100, 'OBE': 100,
           'SPP': 150, 'SRS': 100, 'SPO': 100}

# SRSId's ordering index, like the other fully mandatory ones: max length 2.
SRS_INDEX_MAX = 99

# A generated sampling point id's ordering index starts at 100, as in the guide's
# example (SPO_DUST0003_0008_100) and the e-Reporting convention it comes from.
SPO_INDEX_MIN, SPO_INDEX_MAX = 100, 999


class IdentifierError(ValueError):
    """An identifier does not match its mandatory AQR3 format."""


def _part(value, what):
    """Normalise one identifier segment and reject an embedded separator."""
    if value is None or str(value).strip() == '':
        raise IdentifierError(f'{what} is required to build the identifier')
    text = str(value).strip()
    if SEP in text:
        raise IdentifierError(
            f'{what} ({text!r}) contains "{SEP}", which is the mandatory AQR3 separator')
    return text


def _slug(value):
    """Make one identifier segment out of a vocabulary notation or an instrument name.

    EEA notations are mostly already safe (`UV-FL`, `TEOM1405DF-FDMS`, `API200`), but a
    few carry spaces, a slash or a plus -- `Thermo-optical EC/OC measurement`,
    `nephelometry+beta`, `GRIMM EDM 180` -- and instrument names are free text. Anything
    outside the identifier alphabet collapses to a single hyphen so the underscore stays
    the separator and nothing else in the segment can be mistaken for one.
    """
    return re.sub(r'[^A-Za-z0-9.+-]+', '-', str(value).strip()).strip('-')


# The guide gives CAM_15's ordering index "max length 2 - numeric", and
# PATTERNS['AttainmentId'] enforces it. Kept as a constant because the generator, the
# validator and the compliance_assessment_method.attainment_index check all mean the
# same range.
ATTAINMENT_INDEX_MAX = 99


def _join_attainment(base, index):
    """Append the ordering index to an AttainmentId, and validate the result.

    Deliberately unlike `generate_assessment_regime_id` and
    `generate_sampling_point_reference_id`, which truncate an over-long index: this one
    raises. Truncating an identity merges two things that are not the same -- an index of
    147 sliced to 14 names a different attainment situation -- and silent truncation is
    how 444 of the 543 rows in the 2026-09-09 export came to carry a three-digit index
    that PATTERNS['AttainmentId'] itself rejects. Nothing validated what this module
    emitted, so the defect reached Reportnet3 rather than the caller.
    """
    try:
        idx = int(index)
    except (TypeError, ValueError):
        raise IdentifierError(
            f'AttainmentId ordering index {index!r} is not a number. CAM_15 gives it '
            f'"max length 2 - numeric".')
    if not 1 <= idx <= ATTAINMENT_INDEX_MAX:
        raise IdentifierError(
            f'AttainmentId ordering index {idx} is outside 1-{ATTAINMENT_INDEX_MAX}. '
            f'CAM_15 gives the ordering index max length 2 (numeric); it numbers the '
            f'compliance situations within one assessment regime, and is not a row '
            f'counter.')
    return validate_identifier('AttainmentId', SEP.join([base, str(idx)]))


class EEAIDGenerator:
    """Build the AQR3 v5.02 mandatory-format identifiers."""

    @staticmethod
    def generate_assessment_regime_id(zone_id, pollutant_id, objective_type,
                                      protection_target, reporting_metric,
                                      classification_year, index=1) -> str:
        """AQR3 ARZ_02 AssessmentRegimeId.

        >>> EEAIDGenerator.generate_assessment_regime_id(
        ...     'ZON_DU000A', 5, 'LV', 'H', 'aMean', 2021, 1)
        'ARE_ZON_DU000A_0005_LV_H_aMean_2021_1'
        """
        return SEP.join([
            'ARE',
            str(zone_id).strip(),           # ZoneIds themselves contain '_' (ZON_DU000A)
            f'{int(pollutant_id):04d}',
            _part(objective_type, 'ObjectiveType'),
            _part(protection_target, 'ProtectionTarget'),
            _part(reporting_metric, 'ReportingMetric'),
            str(int(classification_year)),
            str(index)[:1],                 # guide: max length 1
        ])

    @staticmethod
    def generate_attainment_id(zone_id, pollutant_id, objective_type,
                               protection_target, reporting_metric,
                               reporting_year, index=1) -> str:
        """AQR3 CAM_15 AttainmentId, composed from the regime's own attributes.

        Prefer `attainment_id_from_regime` for a row that already has an
        AssessmentRegimeId: the regime id is the authoritative rendering of these six
        components, and rebuilding them here can disagree with it. This form documents
        the format and is what the guide's own examples are checked against.

        >>> EEAIDGenerator.generate_attainment_id(
        ...     'ZON_DU000A', 5, 'LV', 'H', 'daysAbove', 2024, 1)
        'ATT_ZON_DU000A_0005_LV_H_daysAbove_2024_1'
        """
        return _join_attainment(
            SEP.join([
                'ATT',
                str(zone_id).strip(),
                f'{int(pollutant_id):04d}',
                _part(objective_type, 'ObjectiveType'),
                _part(protection_target, 'ProtectionTarget'),
                _part(reporting_metric, 'ReportingMetric'),
                str(int(reporting_year)),
            ]),
            index)

    @staticmethod
    def attainment_base(assessment_regime_id, reporting_year) -> str:
        """The AttainmentId up to and including the reporting year, with no index.

        CAM_15 carries the same zone, pollutant, objective type, protection target and
        reporting metric as the row's own AssessmentRegimeId (ARZ_02) -- so those are
        read off the regime rather than rebuilt. The regime's classification year is
        replaced by the reporting year, which is the only difference between the two
        identifiers.

        Rebuilding from the regime's component columns instead looks equivalent and is
        not: `_derive_id` in endpoints/management/assessmentregimes/routes.py reads
        `notation` bare, while the CAM source query COALESCEs notation to the id
        (core/data/plans_programs_export.py) because sql/data.sql leaves those three
        vocabularies' notation NULL on a fresh install. On such a database the two
        renderings differ, and CAM_15 would not match its own CAM_03.

        >>> EEAIDGenerator.attainment_base('ARE_ZON_DU000A_0005_LV_H_aMean_2021_1', 2024)
        'ATT_ZON_DU000A_0005_LV_H_aMean_2024'
        """
        regime = str(assessment_regime_id or '').strip()
        if not regime.startswith('ARE' + SEP):
            raise IdentifierError(
                f'AttainmentId is built from the AssessmentRegimeId, and '
                f'{assessment_regime_id!r} does not start with "ARE{SEP}". A regime that '
                f'predates ARZ_02 validation cannot yield a conformant AttainmentId.')
        # The trailing two segments are the classification year and the ordering index;
        # everything between them and the prefix is what CAM_15 shares with ARZ_02.
        middle = regime[len('ARE' + SEP):].rsplit(SEP, 2)
        if len(middle) != 3:
            raise IdentifierError(
                f'AssessmentRegimeId {assessment_regime_id!r} has too few segments to '
                f'carry a classification year and an ordering index, so the attainment '
                f'situation it describes cannot be identified.')
        return SEP.join(['ATT', middle[0], str(int(reporting_year))])

    @staticmethod
    def attainment_id_from_regime(assessment_regime_id, reporting_year, index=1) -> str:
        """AQR3 CAM_15 AttainmentId for one assessment regime in one reporting year.

        One attainment per regime per year, shared by every assessment method assessing
        it -- which is what the guide describes: "If there is no exceedance in the
        zone/assessment regime, there will be only one AttainmentId." The index is how an
        operator splits that into more than one compliance situation; it is not a row
        number. The 2026-09-09 export gave all 543 rows their own AttainmentId for only
        166 regimes, 444 of them with an index too long for the guide.

        >>> EEAIDGenerator.attainment_id_from_regime(
        ...     'ARE_NO0001_0001_LV_H_aMean_2026_1', 2025)
        'ATT_NO0001_0001_LV_H_aMean_2025_1'
        """
        return _join_attainment(
            EEAIDGenerator.attainment_base(assessment_regime_id, reporting_year), index)

    @staticmethod
    def generate_scenario_id(zone_id, pollutant_id, objective_type,
                             protection_target, reporting_metric, index=1) -> str:
        """AQR3 CPL_04 ScenarioId. Owned by raven-plan-program; here for validation."""
        return SEP.join([
            'SCE',
            str(zone_id).strip(),
            f'{int(pollutant_id):04d}',
            _part(objective_type, 'ObjectiveType'),
            _part(protection_target, 'ProtectionTarget'),
            _part(reporting_metric, 'ReportingMetric'),
            str(int(index)),
        ])

    @staticmethod
    def generate_plan_id(zone_id, pollutant_id=None, objective_type=None,
                         protection_target=None, reporting_metric=None) -> str:
        """AQR3 CPL_03 PlanId. Only the PLA prefix is mandatory; the rest is
        recommended and included only where the plan is specific to it."""
        parts = ['PLA', str(zone_id).strip()]
        if pollutant_id is not None:
            parts.append(f'{int(pollutant_id):04d}')
        for value in (objective_type, protection_target, reporting_metric):
            if value:
                parts.append(str(value).strip())
        return SEP.join(parts)

    @staticmethod
    def generate_sampling_point_reference_id(station_eoi_code, pollutant_id, index=1) -> str:
        """AQR3 SPO_03 SamplingPointReferenceId.

        >>> EEAIDGenerator.generate_sampling_point_reference_id('DU0001', 5, 1)
        'SPOref_DU0001_0005_1'
        """
        identifier = SEP.join([
            'SPOref',
            _part(station_eoi_code, 'StationEoICode'),
            f'{int(pollutant_id):04d}',
            str(int(index))[:2],            # guide: max length 2
        ])
        if len(identifier) > MAX_LEN['SPOref']:
            raise IdentifierError(
                f'SamplingPointReferenceId {identifier!r} exceeds '
                f'{MAX_LEN["SPOref"]} characters (SPO_03 is varchar(32))')
        return identifier

    @staticmethod
    def generate_sampling_point_id(station_eoi_code, pollutant_id, index=SPO_INDEX_MIN) -> str:
        """A new sampling point's AQR3 SPO_02 AssessmentMethodId.

        SPO_02 is free ("given by data provider"), so this is only Raven's default for a
        point created without one, in the shape of the guide's example and with the
        pollutant as four digits like the mandatory formats (4sFera, 2026-11-25). An
        existing id is never rebuilt: it is persistent across reporting years.

        >>> EEAIDGenerator.generate_sampling_point_id('DUST0003', 8, 100)
        'SPO_DUST0003_0008_100'
        """
        index = int(index)
        if not SPO_INDEX_MIN <= index <= SPO_INDEX_MAX:
            raise IdentifierError(
                f'The sampling point ordering index must be {SPO_INDEX_MIN}-{SPO_INDEX_MAX}, got {index}')
        identifier = SEP.join([
            'SPO',
            _part(station_eoi_code, 'StationEoICode'),
            f'{int(pollutant_id):04d}',
            str(index),
        ])
        if len(identifier) > MAX_LEN['SPO']:
            raise IdentifierError(
                f'AssessmentMethodId {identifier!r} exceeds {MAX_LEN["SPO"]} characters '
                f'(SPO_02 is varchar({MAX_LEN["SPO"]}))')
        return identifier

    @staticmethod
    def srs_subject_for_model(zone_id, pollutant_id) -> str:
        """The `<ZoneId>_<PollutantId>` part of a model's SRSId.

        >>> EEAIDGenerator.srs_subject_for_model('ZON_DU000A', 5)
        'ZON_DU000A_0005'
        """
        if zone_id is None or str(zone_id).strip() == '':
            raise IdentifierError('ZoneId is required to build a model SRSId')
        if pollutant_id is None or str(pollutant_id).strip() == '':
            raise IdentifierError('PollutantId is required to build a model SRSId')
        return SEP.join([str(zone_id).strip(), f'{int(pollutant_id):04d}'])

    @staticmethod
    def generate_srs_id(subject, reporting_metric, reporting_year, index=1) -> str:
        """AQR3 SRS_02 / CAM_16 SRSId, fully mandatory since the 2026 guide update.

        `subject` is `<ZoneId>_<PollutantId>` for an area a model defined (see
        `srs_subject_for_model`) or the sampling point's AssessmentMethodId for an
        area that represents a sampling point. The subject is copied in as it is --
        a ZoneId or a sampling point id may itself contain underscores -- and the
        fixed-shape tail is what the pattern pins.

        >>> EEAIDGenerator.generate_srs_id('ZON_DU000A_0005', 'aMean', 2024, 1)
        'SRS_ZON_DU000A_0005_aMean_2024_1'
        >>> EEAIDGenerator.generate_srs_id('SPO_DUST0003_0008_100', 'aMean', 2024, None)
        'SRS_SPO_DUST0003_0008_100_aMean_2024'
        """
        if subject is None or str(subject).strip() == '':
            raise IdentifierError('A ZoneId and PollutantId, or a sampling point, is '
                                  'required to build the SRSId')
        parts = ['SRS', str(subject).strip(), _part(reporting_metric, 'ReportingMetric'),
                 str(int(reporting_year))]
        # The guide's sampling point format has no ordering index; the model one has.
        if index is not None:
            try:
                idx = int(index)
            except (TypeError, ValueError):
                raise IdentifierError(f'SRSId index {index!r} is not a number')
            if not 1 <= idx <= SRS_INDEX_MAX:
                raise IdentifierError(f'SRSId index {idx} is outside 1-{SRS_INDEX_MAX}')
            parts.append(str(idx))
        identifier = SEP.join(parts)
        if len(identifier) > MAX_LEN['SRS']:
            raise IdentifierError(
                f'SRSId {identifier!r} is {len(identifier)} characters; SRS_02 is '
                f'varchar({MAX_LEN["SRS"]})')
        return validate_identifier('SRSId', identifier)

    @staticmethod
    def generate_model_assessment_method_id(kind, specific) -> str:
        """AQR3 MOE_02 AssessmentMethodId for a model or objective estimation.

        >>> EEAIDGenerator.generate_model_assessment_method_id('MOD', 'DU_NO2')
        'MOD_DU_NO2'
        """
        prefix = str(kind).strip().upper()
        if prefix not in ('MOD', 'OBE'):
            raise IdentifierError(
                f'Model AssessmentMethodId must start with MOD or OBE, got {kind!r}')
        if not str(specific).strip():
            raise IdentifierError('A specific identifier is required after the MOD/OBE prefix')
        return f'{prefix}{SEP}{str(specific).strip()}'

    @staticmethod
    def generate_process_id(measurement_type=None, method=None, equipment=None,
                            equipment_identifier=None) -> str:
        """AQR3 SPP_02 ProcessId: a name for one equipment configuration.

        SPP_02 is the only identifier here whose format AQR3 does **not** mandate --
        the guide says "given by data provider" and adds the remark that decides the
        shape:

            "The same ProcessId can be re-used for the same equipment configurations
             under different sampling points (AssessmentMethodId)."

        So the identifier names the configuration, not the sampling point, and every
        sampling point running that configuration shares it. That is what migration
        021 widened the primary key to allow. Reportnet3's own sample data uses the
        same shape (SPP-MT_A_UV-FL_thermo43i).

        Only the parts that are known are included, because SPP_07-SPP_09 are all
        optional -- a series with a measurement type and nothing else must still get
        an identifier, and padding the gaps with a placeholder would make two
        different configurations look like variants of one.

        Pass each concept's **stable code**, that is its vocabulary URI's last segment,
        not its skos:notation. For eight concepts across the SPP vocabularies the EEA
        Data Dictionary's published notation is not its URI segment -- `GRIMM EDM 180`
        with spaces against `.../GRIMM-EDM180`, next to siblings `GRIMM-EDM180C` and
        `GRIMM-EDM180D` that do match. The export must emit the notation, because that
        is the codelist value; an identifier is permanent (a third of the primary key)
        and wants the machine-stable form.

        >>> EEAIDGenerator.generate_process_id('automatic', 'chemi', 'API200')
        'SPP_automatic_chemi_API200'
        >>> EEAIDGenerator.generate_process_id('automatic', 'light-scat', 'GRIMM-EDM180')
        'SPP_automatic_light-scat_GRIMM-EDM180'
        >>> EEAIDGenerator.generate_process_id('automatic')
        'SPP_automatic'
        >>> EEAIDGenerator.generate_process_id(equipment_identifier='Vaisala WXT MET')
        'SPP_Vaisala-WXT-MET'
        """
        parts = [_slug(value) for value in (measurement_type, method, equipment)
                 if value is not None and str(value).strip() != '']
        if not parts:
            # Nothing from the vocabularies. The instrument name is not an EEA concept,
            # but it does distinguish one configuration from another, which is the whole
            # job of SPP_02.
            fallback = _slug(equipment_identifier) if equipment_identifier else ''
            if not fallback:
                raise IdentifierError(
                    'ProcessId needs at least a measurement type, method, equipment or '
                    'equipment identifier; there is nothing to name the configuration by')
            parts = [fallback]

        identifier = SEP.join(['SPP'] + parts)
        if len(identifier) > MAX_LEN['SPP']:
            raise IdentifierError(
                f'ProcessId {identifier!r} exceeds {MAX_LEN["SPP"]} characters '
                f'(SPP_02 is varchar({MAX_LEN["SPP"]}))')
        return identifier


# ---------------------------------------------------------------------------
# Validation
#
# Applied at write time so a malformed identifier is rejected here rather than by
# Reportnet3's QC after submission.
# ---------------------------------------------------------------------------

_YEAR = r'(?:19|20)\d{2}'
_CODE = r'[A-Za-z0-9.+-]+'

PATTERNS = {
    # ZoneId may itself contain underscores, so it is matched non-greedily and the
    # tail is pinned by the fixed-shape trailing segments.
    'AssessmentRegimeId':
        re.compile(rf'^ARE_(?P<zone>.+?)_(?P<pollutant>\d+)_(?P<objective>{_CODE})'
                   rf'_(?P<target>{_CODE})_(?P<metric>{_CODE})_(?P<year>{_YEAR})_(?P<idx>\w)$'),
    'AttainmentId':
        re.compile(rf'^ATT_(?P<zone>.+?)_(?P<pollutant>\d+)_(?P<objective>{_CODE})'
                   rf'_(?P<target>{_CODE})_(?P<metric>{_CODE})_(?P<year>{_YEAR})_(?P<idx>\d{{1,2}})$'),
    'ScenarioId':
        re.compile(rf'^SCE_(?P<zone>.+?)_(?P<pollutant>\d+)_(?P<objective>{_CODE})'
                   rf'_(?P<target>{_CODE})_(?P<metric>{_CODE})_(?P<idx>\d{{1,2}})$'),
    'SamplingPointReferenceId':
        # The pollutant id is four digits in every example of the guide's Identifiers
        # sheet (SPOref_DU0001_0005_1), which 4sFera checks against.
        re.compile(rf'^SPOref_(?P<station>{_CODE})_(?P<pollutant>\d{{4}})_(?P<idx>\d{{1,2}})$'),
    'SRSId':
        # One pattern for both shapes: the subject (ZoneId_PollutantId for a model,
        # the AssessmentMethodId for a sampling point) is free, the tail is not. The
        # guide's Identifiers page gives SRS_<SamplingPointId>_<ReportingMetric>_
        # <ReportingYear> for a sampling point -- no index -- and adds _<Index> for a
        # model. The index stays optional for both, so ids Raven generated with one
        # before 4.502.46 remain valid. A year is 4 digits and an index at most 2, so
        # the tail is never ambiguous.
        re.compile(rf'^SRS_(?P<subject>.+?)_(?P<metric>{_CODE})_(?P<year>{_YEAR})'
                   rf'(?:_(?P<idx>\d{{1,2}}))?$'),
    'PlanId':
        re.compile(r'^PLA_.+$'),
    'ModelAssessmentMethodId':
        re.compile(r'^(?:MOD|OBE)_.+$'),
}


def validate_identifier(kind, value, required=True):
    """Check `value` against the mandatory AQR3 format for `kind`.

    Returns the value unchanged so it can be used inline. Raises IdentifierError
    with the expected shape when it does not match.
    """
    if value in (None, ''):
        if required:
            raise IdentifierError(f'{kind} is required')
        return value

    pattern = PATTERNS.get(kind)
    if pattern is None:
        raise IdentifierError(f'No AQR3 format defined for {kind!r}')

    if not pattern.match(str(value)):
        raise IdentifierError(
            f'{kind} {value!r} does not match its mandatory AQR3 v5.02 format. '
            f'Expected {pattern.pattern}')

    limit = MAX_LEN.get(str(value).split(SEP)[0])
    if limit and len(str(value)) > limit:
        raise IdentifierError(f'{kind} {value!r} exceeds {limit} characters')

    return value


def is_valid_identifier(kind, value):
    """Non-raising form of validate_identifier."""
    try:
        validate_identifier(kind, value)
        return True
    except IdentifierError:
        return False


def get_country_code_from_settings(cursor) -> Optional[str]:
    """
    Extract country code from settings table.
    
    RAVEN v4 instances are single-tenant per country.
    Country code is a FK in settings.country_code_id -> eea_countries.id
    
    Args:
        cursor: Database cursor (psycopg2)
        
    Returns:
        2-letter country code (uppercase) or None if not found
    
    Example:
        >>> # settings.country_code_id = 'AD' (FK to eea_countries)
        >>> get_country_code_from_settings(cursor)
        'AD'
    
    Raises:
        None - returns None if settings table is empty or cannot be read
    """
    # A savepoint, because this function is documented to fail gracefully. Without
    # one, a failure here (an old settings shape, a missing table) aborts the
    # caller's whole transaction, and the *next* unrelated statement on the same
    # cursor dies with InFailedSqlTransaction — which reads like a bug somewhere
    # else entirely.
    #
    # Only inside a transaction, though: SAVEPOINT is an error in autocommit mode,
    # where there is also nothing to protect — each statement is its own
    # transaction, so a failure cannot poison the next one. The app's pool
    # (core/database.py CursorFromPool) uses transactions; scripts often do not.
    use_savepoint = True
    try:
        use_savepoint = not cursor.connection.autocommit
    except Exception:
        use_savepoint = False

    if use_savepoint:
        cursor.execute("SAVEPOINT country_code_lookup")
    try:
        cursor.execute("""
            SELECT s.country_code_id, c.notation
            FROM settings s
            LEFT JOIN eea_countries c ON s.country_code_id = c.id
            LIMIT 1
        """)
        row = cursor.fetchone()
        if use_savepoint:
            cursor.execute("RELEASE SAVEPOINT country_code_lookup")

        if row:
            # notation from joined eea_countries table
            notation = row.get('notation') if hasattr(row, 'get') else (row[1] if len(row) > 1 else None)
            if notation:
                return notation.upper()
            # Fallback: country_code_id itself might be the code (e.g., 'NO')
            country_code_id = row.get('country_code_id') if hasattr(row, 'get') else row[0]
            if country_code_id:
                return str(country_code_id).upper()

        return None
    except Exception:
        # Fail gracefully if settings table doesn't exist or other DB error, and
        # leave the transaction usable for whatever the caller does next.
        if use_savepoint:
            try:
                cursor.execute("ROLLBACK TO SAVEPOINT country_code_lookup")
            except Exception:
                pass
        return None


def validate_country_code(cursor, requested_code: Optional[str] = None) -> str:
    """
    Get and validate country code against database settings.
    
    If a country code is requested, validates it matches the database.
    If no code is requested, extracts it from database settings.
    
    Args:
        cursor: Database cursor
        requested_code: Optional country code from API request
        
    Returns:
        Validated 2-letter country code (uppercase)
        
    Raises:
        ValueError: If codes don't match or no country code available
    
    Example:
        >>> # Database has "AD.GovernAndorra.AQ"
        >>> validate_country_code(cursor, "AD")  # Valid
        'AD'
        >>> validate_country_code(cursor, "NO")  # Invalid
        ValueError: Country code mismatch...
        >>> validate_country_code(cursor)  # No request, use DB
        'AD'
    """
    db_country_code = get_country_code_from_settings(cursor)
    
    if requested_code:
        requested_upper = requested_code.upper()
        
        # Validate request matches database if DB has country code
        if db_country_code and requested_upper != db_country_code:
            raise ValueError(
                f"Country code mismatch: requested '{requested_upper}', "
                f"but this RAVEN instance is configured for '{db_country_code}' "
                f"(from settings.country_code_id)"
            )
        
        return requested_upper
    
    # No request - use database value
    if db_country_code:
        return db_country_code
    
    # No code in request or database
    raise ValueError(
        "Country code not found in settings.country_code_id and not provided in request. "
        "Please ensure settings table is configured or provide countrycode parameter."
    )


# Convenience function for common use case
def get_or_validate_country_code(cursor, requested_code: Optional[str] = None) -> str:
    """
    Alias for validate_country_code - preferred name for clarity.
    
    Gets country code from settings if not provided, or validates
    that provided code matches settings.
    
    Args:
        cursor: Database cursor
        requested_code: Optional country code from API request
        
    Returns:
        Validated 2-letter country code (uppercase)
    """
    return validate_country_code(cursor, requested_code)
