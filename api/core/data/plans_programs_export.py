"""
Plans & Programs exceedances export logic.

This module transforms RAVEN exceedances data into EEA-compliant format
for integration with the Plans & Programs (Flow H-K) module.

The export:
1. Evaluates exceedances using existing RAVEN logic
2. Generates EEA-compliant IDs
3. Maps pollutants to EEA codes
4. Maps assessment types to EEA format
5. Includes context data for UI display
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

from core.eea.id_generator import (
    EEAIDGenerator,
    IdentifierError,
    SEP,
    get_or_validate_country_code,
)
from core.data.exceedances import (
    Exceedances,
    ASSESSMENT_TYPE_MAPPING,
    DIRECTIVE_THRESHOLDS,
    get_pollutant_eea_code,
    map_assessment_type,
    resolve_aggregation_process,
    _threshold_pollutant,
)
from core.data.statistics import Statistics
from core.eea.assessment_threshold import min_coverage, unit_factor
from core.reporting.aqr3.yesno import VERDICT, to_code

logger = logging.getLogger(__name__)


# Why a sampling point produced no compliance row. `None` already meant "formatting
# threw", and folding a deliberate exclusion in with a crash loses the one thing an
# operator can act on -- so a skip says which kind it is, and persist_compliance groups
# the summary by it.
# Is this sampling point part of the EEA reporting obligation at all?
#
# The same conjunction core/reporting/aqr3/spec.py applies to SPO, SPL, SPP and OMR --
# the operator's decision (report_to_eea, migration 022) AND the identifiers AQR3 needs
# to name the row. Spelled out here rather than imported, because the two modules own
# different halves of the rule: spec.py filters what is EXPORTED, and CAM's own export
# spec deliberately cannot -- compliance_assessment_method has no report_to_eea column
# and must not gain one (tests/unit/test_aqr3_registry.py pins that). So scope has to be
# applied here, when the row is DERIVED, or CAM ends up referencing sampling points that
# SamplingPoint.csv no longer contains.
_IN_SCOPE = ('sp.report_to_eea AND st.report_to_eea '
             'AND sp.pollutant_id > 0 AND st.station_eoi_code IS NOT NULL')

# Why a linked sampling point is outside _IN_SCOPE, one code per half of it. Keys are
# the column names of the out-of-scope query in _query_exceedances.
OUT_OF_SCOPE_LABELS = {
    'sp_not_reported': 'the sampling point is not marked Report to EEA',
    'st_not_reported': 'its station is not marked Report to EEA',
    'no_eoi_code': 'its station has no EoI code',
    'not_eea_pollutant': 'its pollutant is not an EEA pollutant',
}

# Was this method assessing this regime during the reporting year?
#
# NULL on either bound reads as unbounded, which is what makes a link written before
# 4.502.24 -- when assessmentdata gained a period at all -- still match every year. The
# same shape the query already applies to the sampling point's own validity window, so
# the two read alike. Without it, recalculating 2019 uses today's links and an earlier
# submission cannot be reproduced.
_LINK_IN_PERIOD = (
    '(ad.from_time IS NULL OR ad.from_time <= %(reportingyear_end)s::timestamp) '
    'AND (ad.to_time IS NULL OR ad.to_time >= %(reportingyear_start)s::timestamp)')

SKIP_POLLUTANT_MISMATCH = 'pollutant_mismatch'
SKIP_MALFORMED_REGIME = 'malformed_regime_id'
SKIP_FORMAT_FAILED = 'format_failed'


class Skipped:
    """A row the derivation deliberately did not produce, and why."""

    __slots__ = ('code', 'reason', 'assessment_method_id', 'assessment_regime_id',
                 'assessment_data_id')

    def __init__(self, code, reason, assessment_method_id=None,
                 assessment_regime_id=None, assessment_data_id=None):
        self.code = code
        self.reason = reason
        self.assessment_method_id = assessment_method_id
        self.assessment_regime_id = assessment_regime_id
        # The assessmentdata row, so the Dataflow page can open the link to fix.
        self.assessment_data_id = assessment_data_id

    def as_dict(self):
        return {'code': self.code, 'reason': self.reason,
                'assessment_method_id': self.assessment_method_id,
                'assessment_regime_id': self.assessment_regime_id,
                'assessment_data_id': self.assessment_data_id}


class PlansAndProgramsExport:
    """Export exceedances in Plans & Programs EEA-compliant format."""
    
    def __init__(self, cursor):
        """
        Initialize exporter.
        
        Args:
            cursor: Database cursor (psycopg2)
        """
        self.cursor = cursor
        self.exceedances = Exceedances(cursor)
        self.statistics = Statistics(cursor)
        self.id_generator = EEAIDGenerator()
        # {(aggregation process, pollutant, year): {sampling point id: row}}. Statistics
        # computes every sampling point of a pollutant at once, so one query serves all
        # the rows of a recalculation that share a statistic.
        self._statistics_cache = {}
        # Every SRSId on Management -> Spatial Representativeness, read once per run.
        self._srs_ids = None

    def _existing_srs_id(self, row, method_id, pollutant_id, reportingyear):
        """The existing SRSId built from this row's parts (without an index, else the
        lowest index), or None."""
        metric = row.get('reporting_metric')
        if not metric or not reportingyear:
            return None
        try:
            if row.get('method_kind') == 'model':
                subject = EEAIDGenerator.srs_subject_for_model(row.get('zone_id'), pollutant_id)
            else:
                subject = method_id
        except (IdentifierError, ValueError, TypeError):
            return None
        if not subject:
            return None
        if self._srs_ids is None:
            self.cursor.execute("SELECT DISTINCT srs_id FROM spatial_representativeness")
            self._srs_ids = [r['srs_id'] for r in self.cursor.fetchall() if r['srs_id']]
        stem = SEP.join(['SRS', str(subject), str(metric), str(reportingyear)])
        # The guide's sampling point format has no index (4.502.46); it wins over an
        # older id with one.
        if stem in self._srs_ids:
            return stem
        stem += SEP
        found = [(int(i[len(stem):]), i) for i in self._srs_ids
                 if i.startswith(stem) and i[len(stem):].isdigit()]
        return min(found)[1] if found else None

    # Threshold units a sampling point's own concentration unit has to be scaled to.
    # Counts (days, hours, events) are counted by Statistics in its own fixed level.
    _CONCENTRATION_UNITS = frozenset({'µg/m³', 'mg/m³', 'ng/m³'})

    # Objective types that set no threshold at all, so IsExceedance is X (not
    # applicable): MO, a monitoring objective, is measured and reported but has no
    # limit to exceed. Other regimes Raven holds no threshold for (an AEI, a 2008/50
    # objective such as LV-S2 under the recast) do have one in law, so they stay
    # unknown rather than claim it does not apply.
    _NO_THRESHOLD_OBJECTIVES = frozenset({'MO'})

    @staticmethod
    def _threshold(pollutant, objective_type, aggregation_process, directive):
        """(name, unit, {'value', 'operator'}) for the regime's objective, or None."""
        key = _threshold_pollutant(pollutant)
        if not (key and objective_type and aggregation_process):
            return None
        for name, data in DIRECTIVE_THRESHOLDS.get(key, {}).get(objective_type, {}).items():
            if data.get('statistic') == aggregation_process and directive in data:
                return name, data.get('unit'), data[directive]
        return None

    def _point_statistic(self, aggregation_process, pollutant, year, sampling_point_id):
        cache_key = (aggregation_process, pollutant, year)
        if cache_key not in self._statistics_cache:
            try:
                rows = self.statistics.generate(aggregation_process, pollutant, year) or []
            except Exception:
                # One statistic failing must not cost the rest of the recalculation;
                # those rows are left uncomputed, which is what they were before.
                logger.exception('Statistic %s for %s %s failed', aggregation_process,
                                 pollutant, year)
                rows = []
            self._statistics_cache[cache_key] = {r['spo']: r for r in rows if r.get('spo')}
        return self._statistics_cache[cache_key].get(sampling_point_id)

    def _evaluate(self, row, pollutant, pollutant_id, objective_type,
                  aggregation_process, directive, year):
        """IsExceedance, PollutionLevel and DataCoverage for one sampling point.

        PollutionLevel is the statistic CAM_04 names, in the threshold's unit (a count
        of days or hours for the count statistics). IsExceedance is 'yes' when it is
        over the threshold, whatever the coverage -- an exceedance measured is an
        exceedance -- but 'no' only when the year has the coverage the directive asks
        for (75 %, 14 % for the sampled pollutants); with less it is 'unknown', stored
        as NULL, because too little data cannot show compliance.

        A monitoring objective (MO) has no threshold to exceed: 'not applicable',
        exported as X (4sFera, 2026-11-25). A model row, which has no observations,
        and a regime Raven has no threshold for stay 'unknown' -- not computed is not
        the same as not applicable.
        """
        out = {'isexceedance': 'unknown', 'level': None, 'coverage': None,
               'objective': None, 'threshold': None, 'unit': None, 'operator': None,
               'exceeded_by': None, 'exceeded_by_percent': None}
        threshold = self._threshold(pollutant, objective_type, aggregation_process, directive)
        if threshold:
            out['objective'], out['unit'], limit = threshold
            out['threshold'], out['operator'] = limit['value'], limit['operator']
        elif objective_type in self._NO_THRESHOLD_OBJECTIVES:
            out['isexceedance'] = 'not applicable'

        # A model's id is never a key here: Statistics reads sampling points only.
        stat = (self._point_statistic(aggregation_process, pollutant, year,
                                      row.get('sampling_point_id'))
                if aggregation_process and pollutant and year else None)
        if stat is None or stat.get('value') is None:
            return out
        # The count statistics report 0 days at 0 % coverage for a point with no data
        # at all; that is no measurement, not a pollution level of zero.
        if stat.get('coverage') is not None and float(stat['coverage']) == 0:
            return out

        value = float(stat['value'])
        if out['unit'] in self._CONCENTRATION_UNITS:
            value *= unit_factor(row.get('unit_id'), out['unit'])
        out['level'] = round(value, 3)
        if stat.get('coverage') is not None:
            out['coverage'] = round(float(stat['coverage']), 2)

        if threshold:
            exceeded = self.exceedances.check_threshold(value, out['threshold'], out['operator'])
            if exceeded:
                out['isexceedance'] = 'yes'
                out['exceeded_by'] = round(value - out['threshold'], 3)
                if out['threshold']:
                    out['exceeded_by_percent'] = round(
                        (value - out['threshold']) / out['threshold'] * 100, 1)
            elif out['coverage'] is not None and out['coverage'] >= min_coverage(pollutant_id):
                out['isexceedance'] = 'no'
        return out

    def export_exceedances(
        self,
        countrycode: Optional[str],
        reportingyear: int,
        directive: str = "2024/2881",
        pollutants: List[str] = None,
        zones: List[str] = None,
        exceedances_only: bool = True,
        assessment_types: List[str] = None,
        with_stored_compliance: bool = False
    ) -> Dict[str, Any]:
        """
        Export exceedances formatted for Plans & Programs.
        
        Args:
            countrycode: ISO 2-letter country code (or None to use settings)
            reportingyear: Year to evaluate
            directive: EU directive ('2008/50', '2024/2881', 'WHO')
            pollutants: Filter by pollutant notations (empty = all)
            zones: Filter by zone IDs (empty = all)
            exceedances_only: Only return exceeded thresholds
            assessment_types: Filter by assessment type (empty = all)
            with_stored_compliance: Overlay what compliance_assessment_method holds
                for each row -- the verdict, the figures and the operator's
                AttainmentId index (see _overlay_stored_compliance). The HTTP
                endpoint asks for it; persist_compliance must not, or it would read
                its own stored values back as computed ones.
        
        Returns:
            Dictionary with metadata and formatted exceedances array
        """
        # Get and validate country code
        validated_country_code = get_or_validate_country_code(
            self.cursor,
            countrycode
        )
        
        # Query exceedances with full context
        exceedances_data, out_of_scope = self._query_exceedances(
            countrycode=validated_country_code,
            reportingyear=reportingyear,
            directive=directive,
            pollutants=pollutants or [],
            zones=zones or [],
            exceedances_only=exceedances_only,
            assessment_types=assessment_types or []
        )
        
        # Transform to EEA format.
        #
        # No running counter any more. It used to be passed in as the AttainmentId's
        # ordering index, which made the identifier a function of row position: the
        # 2026-09-09 export gave 543 rows 543 AttainmentIds for 166 regimes, and adding
        # one sampling point renumbered every row after it. CAM_15 is now derived from
        # the row's own AssessmentRegimeId in _format_exceedance.
        formatted_exceedances = []
        skipped = []

        for row in exceedances_data:
            formatted = self._format_exceedance(
                row,
                validated_country_code,
                reportingyear,
                directive
            )
            if isinstance(formatted, Skipped):
                skipped.append(formatted)
            elif formatted:  # None means formatting threw; it is logged there
                formatted_exceedances.append(formatted)

        if with_stored_compliance:
            self._overlay_stored_compliance(formatted_exceedances, reportingyear)
        
        # Generate metadata
        metadata = self._generate_metadata(
            validated_country_code,
            reportingyear,
            directive,
            formatted_exceedances
        )
        
        # Generate zone summaries
        zone_summaries = self._generate_zone_summaries(formatted_exceedances)
        
        # `skipped` and `out_of_scope` are additive: the raven-plan-program wizard reads
        # `metadata` and `exceedances` with .get() and ignores what it does not know.
        return {
            "success": True,
            "metadata": metadata,
            "exceedances": formatted_exceedances,
            "zone_summaries": zone_summaries,
            "skipped": [s.as_dict() for s in skipped],
            # The count stays for the raven-plan-program wizard; the points say which.
            "out_of_scope": len(out_of_scope),
            "out_of_scope_points": out_of_scope,
            "out_of_scope_labels": OUT_OF_SCOPE_LABELS,
        }
    
    # IsExceedance in this payload's own literal domain ('yes'/'no'/'unknown'),
    # which _generate_metadata and the raven-plan-program import read.
    _VERDICT = VERDICT

    def _overlay_stored_compliance(self, exceedances: List[Dict], reportingyear: int) -> None:
        """Fill each row from its stored CAM row, matched on the CAM key.

        The derivation computes IsExceedance, PollutionLevel and DataCoverage only
        where it can (a sampling point with data and a threshold), and its
        AttainmentId always ends in _1. compliance_assessment_method holds the stored
        result of the last recalculation, what an operator entered on the Compliance
        Assessment Method page, and the Compliance Situation No. -- that is what a
        consumer of this export needs.

        A row with no stored CAM row (compliance not recalculated for the year yet)
        is left as derived. Both the v5.02 keys and the pre-v5.02 ones the payload
        has always carried are set, so older consumers keep working.
        """
        if not exceedances:
            return
        self.cursor.execute("""
            SELECT c.assessment_regime_id, c.data_aggregation_process_id,
                   c.assessment_method_id, c.is_exceedance, c.data_coverage,
                   c.pollution_level, c.pollution_level_adjusted,
                   c.relative_uncertainty_limit, c.assessment_mqi, c.correction_flag,
                   c.attainment_id, c.attainment_index, c.srs_id, c.deletion,
                   COALESCE(NULLIF(er.notation, ''), c.preliminary_reason_id) AS preliminary_reason
            FROM compliance_assessment_method c
            LEFT JOIN eea_exceedancereason er ON er.id = c.preliminary_reason_id
            WHERE c.reporting_year = %(year)s
        """, {'year': reportingyear})
        stored = {(r['assessment_regime_id'], r['data_aggregation_process_id'],
                   r['assessment_method_id']): r for r in self.cursor.fetchall()}

        def num(value):
            return float(value) if value is not None else None

        for exc in exceedances:
            cam = stored.get((exc.get('assessmentregimeid'), exc.get('dataaggregationprocessid'),
                              exc.get('assessmentmethodid')))
            if cam is None:
                continue
            exc['isexceedance'] = self._VERDICT[to_code(cam['is_exceedance'])]
            exc['datacoverage'] = num(cam['data_coverage'])
            exc['pollutionlevel'] = exc['airpollutionlevel'] = num(cam['pollution_level'])
            exc['pollutionleveladjusted'] = exc['airpollutionleveladjusted'] =                 num(cam['pollution_level_adjusted'])
            exc['relativeuncertaintylimit'] = num(cam['relative_uncertainty_limit'])
            exc['assessmentmqi'] = num(cam['assessment_mqi'])
            # The stored Y/N/X code; the payload has carried a boolean here, and still
            # does for Y and N. X (not applicable) has no boolean, so it travels as
            # the code.
            exc['correctionflag'] = exc['correctionfactor'] = {
                'Y': True, 'N': False}.get(to_code(cam['correction_flag']),
                                           to_code(cam['correction_flag']))
            exc['attainmentindex'] = cam['attainment_index']
            if cam['attainment_id']:
                exc['attainmentid'] = cam['attainment_id']
            exc['srsid'] = cam['srs_id']
            exc['preliminaryreason'] = cam['preliminary_reason']
            exc['deletion'] = cam['deletion']
            if exc.get('measurement') is not None:
                exc['measurement']['value'] = exc['pollutionlevel']
                exc['measurement']['coverage'] = exc['datacoverage']

    def _query_exceedances(
        self,
        countrycode: str,
        reportingyear: int,
        directive: str,
        pollutants: List[str],
        zones: List[str],
        exceedances_only: bool,
        assessment_types: List[str]
    ) -> List[Dict]:
        """
        Query database for exceedances with full context.
        
        Uses spatial join for zones and includes all metadata needed
        for EEA format transformation.
        """
        # Build WHERE clauses
        where_clauses = []
        params = {
            'reportingyear': reportingyear,
            'reportingyear_start': f'{reportingyear}-01-01 00:00:00',
            'reportingyear_end': f'{reportingyear}-12-31 23:59:59'
        }
        
        # Filter by pollutants if specified
        if pollutants:
            where_clauses.append("p.notation = ANY(%(pollutants)s)")
            params['pollutants'] = pollutants
        
        # Filter by zones if specified
        if zones:
            where_clauses.append("z.id = ANY(%(zones)s)")
            params['zones'] = zones
        
        # Filter by assessment types if specified
        if assessment_types:
            # By id, which is the aq/assessmenttype code. The labels are kept for a
            # database whose notation still holds them (data.sql seeded notation =
            # label until migration 034); matching on the labels alone found nothing
            # once the notation was the code.
            labels = [k for k, v in ASSESSMENT_TYPE_MAPPING.items() if v in assessment_types]
            where_clauses.append("(eat.id = ANY(%(assessment_type_ids)s) "
                                 "OR eat.notation = ANY(%(assessment_types)s))")
            params['assessment_type_ids'] = list(assessment_types)
            params['assessment_types'] = labels
        
        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
        
        # Main query with spatial join for zones
        # v4 schema: assessment_type is on assessmentdata, zones have no year
        # v4 schema: stations have latitude/longitude columns directly (not PostGIS geom)
        # v4 schema: processes table doesn't have uncertainty_estimate/detection_limit
        def build(scope_sql, models_sql='true'):
            """The two branches of the row set, ordered as one.

            A UNION cannot carry per-branch ordering, so the union is wrapped and the
            ORDER BY applied to the whole -- which also means it names output aliases
            rather than table columns.
            """
            return f"""
        SELECT * FROM (
        SELECT 
            -- Sampling point & station
            sp.id as sampling_point_id,
            sp.id as sampling_point_code,
            st.name as station_name,
            st.station_eoi_code as station_code,
            st.longitude as longitude,
            st.latitude as latitude,
            
            -- Zone (via assessment_regimes) - v4 schema
            z.id as zone_id,
            z.zone_national_code as zone_code,
            z.name as zone_name,
            zc.notation as zone_category,

            -- Assessment regime. ar.id IS the AQR3 AssessmentRegimeId (ARZ_02) and
            -- already carries the mandatory ARE_ format, so it is read, not rebuilt.
            -- The component notations are what AttainmentId (CAM_15) is built from.
            ar.id as assessment_regime_id,
            -- COALESCE to the id because sql/data.sql seeds these three vocabularies as
            -- (id, label, uri) only, leaving notation NULL on a fresh install. The id is
            -- the short EEA code under the v4 convention, so it is the same string.
            -- Without this, objective_type and reporting_metric arrive as None and
            -- DataAggregationProcessId cannot be resolved for any row.
            COALESCE(NULLIF(ot.notation, ''), ot.id) as objective_type,
            COALESCE(NULLIF(pt.notation, ''), pt.id) as protection_target,
            COALESCE(NULLIF(rm.notation, ''), rm.id) as reporting_metric,
            
            -- Pollutant. AQR3 PollutantId is the numeric code, not the notation.
            --
            -- Both are selected because they can disagree. CAM_06 and the AttainmentId
            -- come from the REGIME -- that is what AQR3 files the compliance situation
            -- under, and ARZ reports the same number -- while the sampling point's is
            -- what the instrument actually measures. 12 of the 543 rows in the
            -- 2026-09-09 export reported PollutantId 8 (NO2) under a regime for
            -- pollutant 9 (NOX as NO2). _format_exceedance skips those and names both,
            -- because filing NO2 measurements under a NOX regime is a false statement
            -- about what was assessed, and only somebody looking at the link can fix it.
            ar.pollutant_id as regime_pollutant_id,
            COALESCE(NULLIF(rp.notation, ''), rp.label) as regime_pollutant,
            rp.label as regime_pollutant_label,
            rp.uri as regime_pollutant_uri,
            p.id as pollutant_id,
            p.notation as pollutant,
            p.label as pollutant_label,
            p.uri as pollutant_uri,
            
            -- Network
            n.name as network_name,
            n.id as network_id,
            
            -- Assessment type (from assessmentdata in v4 schema)
            eat.notation as assessment_type_notation,
            eat.label as assessment_type_label,
            -- The link row itself, so feedback can point at it (Management -> Assessment Data).
            ad.id as assessment_data_id,

            -- AQR3 MOE_08 GenericMQI, for the model branch below. NULL here: a sampling
            -- point has no modelling quality indicator, and CAM_12 is its analogue.
            NULL::numeric as model_generic_mqi,

            -- The point's concentration unit, so its statistic can be compared with a
            -- threshold stated in another one (ng/m³ against µg/m³).
            sp.unit_id::varchar as unit_id,
            'samplingpoint' as method_kind,

            -- CAM_14 CorrectionFlag certifies that values from a method EQUIVALENT to
            -- the reference method were corrected. It cannot apply when every process
            -- active in the year is the reference method (ref) or has no reference
            -- method to be equivalent to (noRef), so that is X. Any other or missing
            -- equivalence, or no process at all, leaves it to the operator.
            COALESCE((
                SELECT bool_and(pr.equivalence_demonstrated_id IN ('ref', 'noRef'))
                FROM processes pr
                WHERE pr.sampling_point_id = sp.id
                  AND pr.process_activity_begin <= %(reportingyear_end)s::timestamp
                  AND (pr.process_activity_end IS NULL
                       OR pr.process_activity_end >= %(reportingyear_start)s::timestamp)
            ), false) as correction_not_applicable

        FROM sampling_points sp
        JOIN stations st ON sp.station_id = st.id
        JOIN eea_pollutants p ON sp.pollutant_id = p.id
        JOIN networks n ON st.network_id = n.id
        -- v4: assessment_type is on assessmentdata, not sampling_points
        LEFT JOIN assessmentdata ad ON ad.sampling_point_id = sp.id
        LEFT JOIN eea_assessmenttypes eat ON ad.assessmenttype = eat.id
        -- v4: zones have no year column, join via assessment_regimes
        LEFT JOIN assessment_regimes ar ON ad.assessment_regime_id = ar.id
        LEFT JOIN zones z ON ar.zone_id = z.id
        LEFT JOIN eea_zonecategory zc ON z.zone_category_id = zc.id
        LEFT JOIN eea_objectivetypes ot ON ar.objective_type_id = ot.id
        LEFT JOIN eea_protectiontargets pt ON ar.protection_target_id = pt.id
        LEFT JOIN eea_reportingmetrics rm ON ar.reporting_metric_id = rm.id
        LEFT JOIN eea_pollutants rp ON ar.pollutant_id = rp.id
        
        WHERE 1=1
          AND sp.from_time <= %(reportingyear_end)s::timestamp
          AND (sp.to_time IS NULL OR sp.to_time >= %(reportingyear_start)s::timestamp)
          AND {_LINK_IN_PERIOD}
          AND {scope_sql}
          AND {where_sql}
        
        UNION ALL

        -- The same regimes, assessed by a model or objective estimation rather than by
        -- an instrument. AQR3 CAM_05 is "either a sampling_points.id or a models.id",
        -- and until 4.502.24 the link table could hold only the first, so a zone
        -- assessed by modelling reported no compliance at all.
        --
        -- A model has no station, no network, no location and no validity window of its
        -- own, so those columns are NULL here -- but they are still SELECTed, in the
        -- same order and with the same casts, because a UNION matches columns by
        -- position. The nested station dict downstream stays a dict with null fields
        -- rather than becoming None: the raven-plan-program wizard reads it as
        -- exc.get('station', {{}}).get('name'), which a None would turn into an
        -- AttributeError.
        --
        -- AssessmentType is read from the link, never inferred here. Links are
        -- validated on write (assessmentdata/routes.py _method_mismatch): a MOD_ model
        -- carries 'model' and an OBE_ one 'objective'. A row written before that check
        -- is reported as stored and flagged on Management -> Assessment data, because
        -- guessing would repeat the defect map_assessment_type was written to stop.
        --
        -- DataAggregationProcessId is NOT models.data_aggregation_process_id. That is
        -- MOE_03, describing what the model outputs; CAM_04 names the statistic AND the
        -- threshold level it is assessed against, which is directive-specific and comes
        -- from the regime.
        SELECT
            m.id as sampling_point_id,
            m.id as sampling_point_code,
            NULL::varchar as station_name,
            NULL::varchar as station_code,
            NULL::numeric as longitude,
            NULL::numeric as latitude,

            z.id as zone_id,
            z.zone_national_code as zone_code,
            z.name as zone_name,
            zc.notation as zone_category,

            ar.id as assessment_regime_id,
            COALESCE(NULLIF(ot.notation, ''), ot.id) as objective_type,
            COALESCE(NULLIF(pt.notation, ''), pt.id) as protection_target,
            COALESCE(NULLIF(rm.notation, ''), rm.id) as reporting_metric,

            ar.pollutant_id as regime_pollutant_id,
            COALESCE(NULLIF(rp.notation, ''), rp.label) as regime_pollutant,
            rp.label as regime_pollutant_label,
            rp.uri as regime_pollutant_uri,
            m.pollutant_id as pollutant_id,
            -- Aliased `p` to match the measurement branch: the caller's pollutant
            -- filter is interpolated into both branches as `p.notation = ANY(...)`.
            COALESCE(NULLIF(p.notation, ''), p.label) as pollutant,
            p.label as pollutant_label,
            p.uri as pollutant_uri,

            NULL::varchar as network_name,
            -- varchar, not integer: networks.id is varchar(100) in v4, and the
            -- measurement branch above selects n.id directly. An integer cast here
            -- makes the whole UNION fail with "types character varying and integer
            -- cannot be matched", which takes compliance recalculation -- and so
            -- the entire CAM table -- down with it.
            NULL::varchar as network_id,

            eat.notation as assessment_type_notation,
            eat.label as assessment_type_label,
            -- The link row itself, so feedback can point at it (Management -> Assessment Data).
            ad.id as assessment_data_id,

            -- MOE_08. A property of the method, so only a DEFAULT for CAM_13, which is
            -- the MQI of this assessment -- this regime, this pollutant, this year.
            -- persist_compliance puts it below anything typed, never above.
            m.generic_mqi as model_generic_mqi,

            -- A model has no observations, so nothing is computed for it.
            NULL::varchar as unit_id,
            'model' as method_kind,
            -- Position-matched with the measurement branch; a model row is X anyway.
            true as correction_not_applicable

        FROM models m
        JOIN assessmentdata ad ON ad.model_id = m.id
        JOIN assessment_regimes ar ON ad.assessment_regime_id = ar.id
        LEFT JOIN eea_assessmenttypes eat ON ad.assessmenttype = eat.id
        LEFT JOIN zones z ON ar.zone_id = z.id
        LEFT JOIN eea_zonecategory zc ON z.zone_category_id = zc.id
        LEFT JOIN eea_objectivetypes ot ON ar.objective_type_id = ot.id
        LEFT JOIN eea_protectiontargets pt ON ar.protection_target_id = pt.id
        LEFT JOIN eea_reportingmetrics rm ON ar.reporting_metric_id = rm.id
        LEFT JOIN eea_pollutants rp ON ar.pollutant_id = rp.id
        LEFT JOIN eea_pollutants p ON m.pollutant_id = p.id

        WHERE 1=1
          AND {_LINK_IN_PERIOD}
          -- `models` has no report_to_eea column and must not gain one, so the scope
          -- predicate does not apply here; a model exists only because somebody added
          -- it for reporting. The pollutant half still does: a CAM row whose
          -- PollutantId is not a real EEA code is dropped at export without a word.
          AND m.pollutant_id > 0
          AND {models_sql}
          AND {where_sql}
        ) rows

        -- Deterministic to the last column. The AttainmentId no longer depends on row
        -- position, but the winner of a duplicate key in persist_compliance does, and
        -- "the first one" has to mean the same row on every run.
        ORDER BY zone_code, pollutant, assessment_regime_id, sampling_point_id,
                 assessment_type_notation
        """

        self.cursor.execute(build(_IN_SCOPE), params)
        rows = self.cursor.fetchall()

        # The same row set with the scope predicate negated: a recalculation that quietly
        # produces fewer rows than last time is worse than one that says which sampling
        # points it left out and why. Sharing the query text is what keeps the two halves
        # in step. Only linked points are named -- a point assessing no regime would not
        # produce a row anyway -- one entry per point, with every check it fails.
        excluded = build(f'NOT ({_IN_SCOPE})', models_sql='false')
        self.cursor.execute(f"""
            SELECT sp.id AS sampling_point_id,
                   st.name AS station_name,
                   COALESCE(NULLIF(p.notation, ''), p.label) AS pollutant,
                   NOT COALESCE(sp.report_to_eea, false) AS sp_not_reported,
                   NOT COALESCE(st.report_to_eea, false) AS st_not_reported,
                   st.station_eoi_code IS NULL AS no_eoi_code,
                   NOT COALESCE(sp.pollutant_id > 0, false) AS not_eea_pollutant
              FROM sampling_points sp
              JOIN stations st ON st.id = sp.station_id
              LEFT JOIN eea_pollutants p ON p.id = sp.pollutant_id
             WHERE sp.id IN (SELECT sampling_point_id FROM ({excluded}) excluded
                              WHERE assessment_data_id IS NOT NULL)
             ORDER BY st.name, sp.id""", params)
        out_of_scope = []
        for row in self.cursor.fetchall():
            reasons = [code for code in OUT_OF_SCOPE_LABELS if row[code]]
            out_of_scope.append({
                'sampling_point_id': row['sampling_point_id'],
                'station_name': row['station_name'],
                'pollutant': row['pollutant'],
                'reasons': reasons,
            })

        return rows, out_of_scope
    
    def _format_exceedance(
        self,
        row: Dict,
        countrycode: str,
        reportingyear: int,
        directive: str
    ) -> Optional[Dict]:
        """
        Format a single exceedance row to EEA structure.

        Returns a `Skipped` when the row is deliberately not produced, and None when
        formatting threw. Those are different answers and used to be the same one.
        """
        try:
            assessment_regime_id = row.get('assessment_regime_id')
            method_id = row.get('sampling_point_id')

            # AQR3 files a compliance situation under an assessment regime, and the
            # regime names the pollutant it assesses. A sampling point measuring
            # something else is a broken link, not a compliance result -- reporting it
            # would state that pollutant X was assessed under a regime for pollutant Y.
            # Named on both sides, because fixing it means looking at the link.
            regime_pollutant_id = row.get('regime_pollutant_id')
            if (regime_pollutant_id is not None
                    and row.get('pollutant_id') is not None
                    and int(regime_pollutant_id) != int(row['pollutant_id'])):
                return Skipped(
                    SKIP_POLLUTANT_MISMATCH,
                    f"sampling point measures {row.get('pollutant')} "
                    f"(PollutantId {row['pollutant_id']}) but is linked to "
                    f"{assessment_regime_id}, a regime for "
                    f"{row.get('regime_pollutant')} (PollutantId {regime_pollutant_id}). "
                    f"Correct the link on Management -> Assessment, step 2 (Sampling points), or the "
                    f"regime's pollutant.",
                    method_id, assessment_regime_id, row.get('assessment_data_id'))

            # Past the check the two agree, so either would do -- but the regime's is the
            # one AQR3 reports and the one the identifiers are built from, so it is the
            # one read.
            pollutant = row.get('regime_pollutant') or row['pollutant']
            pollutant_id = regime_pollutant_id if regime_pollutant_id is not None                 else row.get('pollutant_id')
            zone_code = row.get('zone_code') or row.get('zone_id') or 'UNKNOWN'
            zone_name = row.get('zone_name') or zone_code

            # AQR3 v5.02 identifiers.
            #
            # AssessmentRegimeId already exists on the regime row in its mandatory ARE_
            # format, so it is read rather than rebuilt. AssessmentMethodId is simply the
            # sampling point id (CAM_05).
            #
            # AttainmentId is the same identifier with the classification year swapped
            # for the reporting year, so it too is read off the regime rather than
            # recomposed from the regime's component columns -- those can render
            # differently here than they did when the regime id was built, because this
            # query COALESCEs a missing notation to the id and _derive_id does not.
            #
            # `attainmentbase` is the identifier without its trailing ordering index.
            # persist_compliance appends the index stored on the row, so that an operator
            # who has split a regime into an exceedance and a non-exceedance situation
            # keeps that split across a recalculation. Here it is the index-1 form; the
            # HTTP endpoint replaces it with the stored one (_overlay_stored_compliance).
            assessment_method_id = method_id

            attainment_base = attainment_id = None
            if assessment_regime_id:
                try:
                    attainment_base = self.id_generator.attainment_base(
                        assessment_regime_id, reportingyear)
                    attainment_id = self.id_generator.attainment_id_from_regime(
                        assessment_regime_id, reportingyear)
                except IdentifierError as e:
                    # A regime that predates ARZ_02 validation cannot yield a conformant
                    # AttainmentId. Surface it rather than emitting a bad one.
                    logger.warning('No AttainmentId for sampling point %s: %s',
                                   method_id, e)

            # CAM_16 links to a spatial representativeness area an operator created on
            # Management -> Spatial Representativeness. It is never invented: setting it
            # to the sampling point id once pointed all 214 distinct SRSIds in the
            # 2026-09-09 export at an empty SpatialRepresentativeness.csv. But an area
            # whose (mandatory-format) SRSId was built from exactly this row's parts --
            # SRS_<AssessmentMethodId>_<metric>_<year>_<n> for a sampling point,
            # SRS_<ZoneId>_<PollutantId>_<metric>_<year>_<n> for a model -- is this
            # row's area, so it is linked. persist_compliance keeps a typed SRSId over it.
            srs_id = self._existing_srs_id(row, method_id, pollutant_id, reportingyear)

            # Get EEA pollutant code
            air_pollutant_code = get_pollutant_eea_code(pollutant)
            
            # Map assessment type
            assessment_type = map_assessment_type(row.get('assessment_type_notation', ''))

            # AQR3 CAM_04. The regime's ReportingMetric says what is measured; the
            # aggregation process says what is measured and against which level, and
            # the level moved between directives. Unresolved means this row is skipped
            # by persist_compliance and counted, rather than filed under a statistic
            # that was never calculated.
            aggregation_process = resolve_aggregation_process(
                pollutant, row.get('objective_type'), row.get('reporting_metric'),
                directive)
            
            # CAM_08 IsExceedance, CAM_09 DataCoverage and CAM_10 PollutionLevel, from
            # this sampling point's own statistic. Empty for a model and wherever
            # there is no threshold or no data; persist_compliance then keeps what an
            # operator typed.
            evaluated = self._evaluate(
                row, row.get('pollutant') or pollutant, pollutant_id,
                row.get('objective_type'), aggregation_process, directive, reportingyear)

            return {
                # EEA Compliance Structure
                "countrycode": countrycode,
                "assessmentregimeid": assessment_regime_id,
                "dataaggregationprocessid": aggregation_process,
                "assessmentmethodid": assessment_method_id,
                # The assessmentdata row this came from. Additive, for the Dataflow feedback.
                "assessmentdataid": row.get('assessment_data_id'),
                # AQR3 v5.02 renamed these two. The pre-v5.02 keys `complianceid`
                # and `airpollutantcode` are gone: compliance keys on AttainmentId,
                # and PollutantId is the numeric code.
                "reportingyear": reportingyear,
                # The regime's, not the sampling point's -- see the mismatch check above.
                "pollutantid": pollutant_id,
                "assessmenttype": assessment_type,
                "hotspot": False,
                # 'unknown' where nothing could be computed; over HTTP the stored CAM
                # row replaces all three (_overlay_stored_compliance).
                "isexceedance": evaluated['isexceedance'],
                "airpollutionlevel": evaluated['level'],
                "datacoverage": evaluated['coverage'],
                "airpollutionleveladjusted": None,
                # Always None: `processes` lost its uncertainty_estimate column in v4 and
                # the query has not selected it since. Kept as a key because the HTTP
                # payload is a contract.
                "absoluteuncertaintylimit": None,
                "relativeuncertaintylimit": None,
                "maxratiouncertainty": None,
                # None, not False: CAM_14 is entered by hand until the evaluation
                # computes it, and persist_compliance keeps a stored value only while
                # the computed one is NULL. A placeholder False would win every time.
                # X for a model row: CAM_14 certifies that measured values from an
                # equivalent method were corrected, and a model measures nothing.
                # X also for a sampling point whose processes in the year are all the
                # reference method or have none (correction_not_applicable in the
                # query). Y/N is the operator's: Raven does not know whether a
                # correction factor was applied.
                "correctionfactor": ('not applicable'
                                     if row.get('method_kind') == 'model'
                                     or row.get('correction_not_applicable') else None),
                "attainmentid": attainment_id,
                # The identifier without its ordering index; persist_compliance appends
                # the index stored on the row. Additive -- no HTTP consumer reads it.
                "attainmentbase": attainment_base,
                # NOT `assessmentmqi`. That key feeds EXCLUDED.assessment_mqi, which
                # wins over a stored value on every recalculation -- exactly the trap
                # the `correctionfactor` placeholder was fixed for. This is a seed:
                # persist_compliance uses it only when nothing else has a value.
                "modelgenericmqi": row.get('model_generic_mqi'),
                "srsid": srs_id,
                "preliminaryreason": None,
                
                # Nested context for UI display (expected by raven-plan-program import)
                "zone": {
                    "id": row.get('zone_id'),
                    "code": zone_code,
                    "name": zone_name,
                    "category": row.get('zone_category'),
                    "inspireId": f"{countrycode}.AQ.ZONE.{zone_code}" if zone_code else None
                },
                "station": {
                    "name": row['station_name'],
                    "code": row['station_code'],
                    "station_eoi_code": row['station_code'],
                    "inspireId": f"{countrycode}.AQ.STATION.{row['station_code']}" if row.get('station_code') else None,
                    "longitude": float(row['longitude']) if row.get('longitude') else None,
                    "latitude": float(row['latitude']) if row.get('latitude') else None
                },
                "pollutant": {
                    "notation": pollutant,
                    "label": row.get('regime_pollutant_label') or row['pollutant_label'],
                    "eea_code": air_pollutant_code
                },
                "threshold": {
                    "objective": evaluated['objective'],
                    "objectivetype": row.get('objective_type'),
                    "value": evaluated['threshold'],
                    "unit": evaluated['unit'] or "µg/m³",
                    "operator": evaluated['operator'] or ">",
                    "directive": directive
                },
                "measurement": {
                    "value": evaluated['level'],
                    "coverage": evaluated['coverage'],
                    "exceeded_by": evaluated['exceeded_by'],
                    "exceeded_by_percent": evaluated['exceeded_by_percent']
                },
                "network": {
                    "name": row['network_name'],
                    "id": row['network_id']
                }
            }
        
        except Exception:
            # Log and continue: one malformed row must not cost the whole recalculation.
            # logger, not print -- in a container print goes nowhere anybody reads.
            logger.exception('Error formatting exceedance for sampling point %s',
                             row.get('sampling_point_id'))
            return None
    
    def _generate_metadata(
        self,
        countrycode: str,
        reportingyear: int,
        directive: str,
        exceedances: List[Dict]
    ) -> Dict:
        """Generate response metadata."""
        pollutants_exceeded = list(set([
            exc['pollutant']['notation']
            for exc in exceedances
            if exc.get('isexceedance') == 'yes'
        ]))
        
        zones_affected = len(set([
            exc['zone']['code']
            for exc in exceedances
            if exc.get('isexceedance') == 'yes' and exc.get('zone', {}).get('code')
        ]))
        
        return {
            "countrycode": countrycode,
            "reportingyear": reportingyear,
            "directive": directive,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "total_exceedances": len([e for e in exceedances if e.get('isexceedance') == 'yes']),
            "total_evaluated": len(exceedances),
            "zones_affected": zones_affected,
            "pollutants_exceeded": sorted(pollutants_exceeded)
        }
    
    def _generate_zone_summaries(self, exceedances: List[Dict]) -> List[Dict]:
        """Generate zone-level summaries."""
        zones = {}
        
        for exc in exceedances:
            if exc.get('isexceedance') != 'yes':
                continue
            
            zone_code = exc.get('zone', {}).get('code')
            if not zone_code or zone_code == 'UNKNOWN':
                continue
            
            if zone_code not in zones:
                zones[zone_code] = {
                    "zoneid": exc.get('zone', {}).get('id'),
                    "zonename": exc.get('zone', {}).get('name'),
                    "exceedances_count": 0,
                    "pollutants": set(),
                    "worst_exceedance": None
                }
            
            zone = zones[zone_code]
            zone['exceedances_count'] += 1
            zone['pollutants'].add(exc.get('pollutant', {}).get('notation'))
            
            # Track worst exceedance
            exceeded_by_pct = exc.get('measurement', {}).get('exceeded_by_percent')
            if exceeded_by_pct and (zone['worst_exceedance'] is None or 
                                    exceeded_by_pct > zone['worst_exceedance'].get('exceeded_by_percent', 0)):
                zone['worst_exceedance'] = {
                    "pollutant": exc.get('pollutant', {}).get('notation'),
                    "value": exc.get('airpollutionlevel'),
                    "threshold": exc.get('threshold', {}).get('value'),
                    "exceeded_by_percent": exceeded_by_pct
                }
        
        # Convert sets to sorted lists
        for zone in zones.values():
            zone['pollutants'] = sorted(list(zone['pollutants']))
        
        return list(zones.values())
