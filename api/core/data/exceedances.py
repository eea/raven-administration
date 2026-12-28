"""
Air Quality Exceedances Evaluation

This module evaluates whether air quality statistics exceed regulatory thresholds
defined in EU Air Quality Directives (2008/50/EC, 2024/2881) and WHO guidelines.

Key Concepts:
- Aggregations (Statistics): Calculate statistical values from observations
- Thresholds: Regulatory limits defined in directives
- Exceedances: When aggregation values breach thresholds

Architecture:
- Reuses existing Statistics class for all aggregation calculations
- Stores directive thresholds as Python constants (not in database)
- Evaluates per assessment regime (zone + pollutant + objective type)
"""

import logging
import operator as operators
import re
from typing import Dict, List, Optional, Any
from core.data.statistics import Statistics
from core.eea.assessment_threshold import min_coverage, unit_factor

logger = logging.getLogger(__name__)


# ============================================================================
# DIRECTIVE THRESHOLDS
#
# The source is docs-nilu/aggregations and statistics/DIRECTIVE_COMPLIANCE_MATRIX.md,
# and tests/unit/test_directive_thresholds.py asserts the two agree in both directions.
#
# NOT Exceedances_Raven.csv beside it, which this table was originally parsed from. That
# CSV is the earlier export and the two have since diverged: it types As, Cd, Ni and BaP
# as Limit Values where they are Target Values (2004/107/EC -- only Pb and C6H6 are limit
# values), and it lacks SO2 CL P1Y 20 µg/m³, the vegetation-protection value the EEA
# review asked for. It also carries Norwegian decimal commas.
# ============================================================================

DIRECTIVE_THRESHOLDS = {
    # PM10 Thresholds
    "PM10": {
        "LV": {  # Limit Value
            "Annual LV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 40, "operator": ">"},
                "2024/2881": {"value": 20, "operator": ">"},
                "WHO": {"value": 15, "operator": ">"}
            },
            "Daily LV (50)": {
                "statistic": "P1Y-daysAbove50",
                "unit": "days",
                "2008/50": {"value": 35, "operator": ">"},
                "comment": "LV: 50 µg/m³. Not to be exceeded on more than 35 days per year"
            },
            "Daily LV (45)": {
                "statistic": "P1Y-daysAbove45",
                "unit": "days",
                "2024/2881": {"value": 18, "operator": ">"}
            },
            "Daily LV (percentile)": {
                "statistic": "P1Y-P1D-per99",
                "unit": "µg/m³",
                "WHO": {"value": 45, "operator": ">"}
            }
        },
        "INT": {  # Information Threshold
            "Information threshold": {
                "statistic": "P1Y-daysAbove90",
                "unit": "days",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },
        "ALT": {  # Alert Threshold
            "Alert threshold": {
                "statistic": "P1Y-3daysAbove90",
                "unit": "events",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        }
    },
    
    # PM2.5 Thresholds
    "PM2.5": {
        "LV": {
            "Annual LV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 25, "operator": ">"},
                "2024/2881": {"value": 10, "operator": ">"},
                "WHO": {"value": 5, "operator": ">"}
            },
            "Daily LV (25)": {
                "statistic": "P1Y-daysAbove25",
                "unit": "days",
                "2024/2881": {"value": 18, "operator": ">"}
            },
            "Daily LV (percentile)": {
                "statistic": "P1Y-P1D-per99",
                "unit": "µg/m³",
                "WHO": {"value": 15, "operator": ">"}
            }
        },
        "INT": {
            "Information threshold": {
                "statistic": "P1Y-daysAbove50",
                "unit": "days",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },
        "ALT": {
            "Alert threshold": {
                "statistic": "P1Y-3daysAbove50",
                "unit": "events",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },

        # The three objective types below are the only entries here that
        # DIRECTIVE_COMPLIANCE_MATRIX.md does not describe -- it covers exceedance
        # thresholds, and these are exposure objectives whose statistic is a
        # three-year running mean. Sourced from
        # generate_attainment/directives/limitvalues.py, where they have always
        # lived; tests/unit/test_directive_thresholds.py names them in
        # NOT_IN_THE_MATRIX so the two-way check still holds everywhere else.
        "TV": {  # Target Value (2008/50 Annex XIV, superseded by the recast)
            "Annual TV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 25, "operator": ">"},
                "comment": "2008/50 Annex XIV target value; the recast replaced it "
                           "with the average exposure reduction obligation"
            }
        },
        "ECO": {  # Exposure Concentration Obligation
            "AEI obligation": {
                "statistic": "P3Y",
                "unit": "µg/m³",
                "2008/50": {"value": 20, "operator": ">"},
                "comment": "Average Exposure Indicator ceiling, a 3-calendar-year "
                           "running mean over urban background points"
            }
        },
        "ERT": {  # Exposure Reduction Target
            "AEI target": {
                "statistic": "P3Y",
                "unit": "µg/m³",
                "2008/50": {"value": 9.3, "operator": ">"},
                "comment": "Average exposure reduction target. 9.3, not 9 -- the "
                           "int() cast in get_limitvalue used to make it 9"
            }
        }
    },
    # NO2 Thresholds
    "NO2": {
        "LV": {
            "Annual LV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 40, "operator": ">"},
                "2024/2881": {"value": 20, "operator": ">"},
                "WHO": {"value": 10, "operator": ">"}
            },
            "Hourly LV": {
                "statistic": "P1Y-hrsAbove200",
                "unit": "hours",
                "2008/50": {"value": 18, "operator": ">"},
                "2024/2881": {"value": 3, "operator": ">"},
                "WHO": {"value": 0, "operator": ">"},
                "comment": "LV: 200 µg/m³. Not to be exceeded on more than 18/3 hours per year"
            },
            "Daily LV (50)": {
                "statistic": "P1Y-daysAbove50",
                "unit": "days",
                "2024/2881": {"value": 18, "operator": ">"}
            },
            "Daily LV (percentile)": {
                "statistic": "P1Y-P1D-per99",
                "unit": "µg/m³",
                "WHO": {"value": 25, "operator": ">"}
            }
        },
        "INT": {
            "Information threshold": {
                "statistic": "P1Y-hrsAbove150",
                "unit": "hours",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },
        "ALT": {
            "Alert threshold (400)": {
                "statistic": "P1Y-3hAbove400",
                "unit": "events",
                "2008/50": {"value": 0, "operator": ">"}
            },
            "Alert threshold (200)": {
                "statistic": "P1Y-3hAbove200",
                "unit": "events",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        }
    },
    
    # SO2 Thresholds
    "SO2": {
        "LV": {
            "Annual LV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2024/2881": {"value": 20, "operator": ">"}
            },
            "Hourly LV": {
                "statistic": "P1Y-hrsAbove350",
                "unit": "hours",
                "2008/50": {"value": 24, "operator": ">"},
                "2024/2881": {"value": 3, "operator": ">"},
                "comment": "LV: 350 µg/m³. Not to be exceeded on more than 24/3 hours per year"
            },
            "Daily LV (125)": {
                "statistic": "P1Y-daysAbove125",
                "unit": "days",
                "2008/50": {"value": 3, "operator": ">"}
            },
            "Daily LV (50)": {
                "statistic": "P1Y-daysAbove50",
                "unit": "days",
                "2024/2881": {"value": 18, "operator": ">"}
            },
            "Daily LV (percentile)": {
                "statistic": "P1Y-P1D-per99",
                "unit": "µg/m³",
                "WHO": {"value": 40, "operator": ">"}
            }
        },
        "ALT": {
            "Alert threshold (350)": {
                "statistic": "P1Y-3hAbove350",
                "unit": "events",
                "2024/2881": {"value": 0, "operator": ">"}
            },
            "Alert threshold (500)": {
                "statistic": "P1Y-3hAbove500",
                "unit": "events",
                "2008/50": {"value": 0, "operator": ">"}
            }
        },
        "INT": {
            "Information threshold": {
                "statistic": "P1Y-hrsAbove275",
                "unit": "hours",
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },
        "CL": {  # Critical Level
            "Critical level (annual)": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 20, "operator": ">"},
                "2024/2881": {"value": 20, "operator": ">"},
                "comment": "Vegetation protection: Annual mean"
            },
            "Critical level (winter)": {
                "statistic": "winter-avg",
                "unit": "µg/m³",
                "2008/50": {"value": 20, "operator": ">"},
                "2024/2881": {"value": 20, "operator": ">"},
                "comment": "Vegetation protection: Winter (Oct-Mar) mean"
            }
        }
    },
    
    # CO Thresholds
    "CO": {
        "LV": {
            "Maximum daily 8-hour mean": {
                "statistic": "P1Y-8hdmxAbove10",
                "unit": "days",
                "2008/50": {"value": 0, "operator": ">"},
                "2024/2881": {"value": 0, "operator": ">"},
                "WHO": {"value": 0, "operator": ">"}
            },
            "Daily LV (percentile)": {
                "statistic": "P1Y-P1D-per99",
                "unit": "mg/m³",
                "WHO": {"value": 4, "operator": ">"}
            },
            "Daily LV (4)": {
                "statistic": "P1Y-daysAbove4",
                "unit": "days",
                "2024/2881": {"value": 18, "operator": ">"}
            }
        }
    },
    
    # O3 Thresholds
    "O3": {
        "INT": {
            "Information threshold": {
                "statistic": "P1Y-hrsAbove180",
                "unit": "hours",
                "2008/50": {"value": 0, "operator": ">"},
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },
        "ALT": {
            "Alert threshold": {
                "statistic": "P1Y-hrsAbove240",
                "unit": "hours",
                "2008/50": {"value": 0, "operator": ">"},
                "2024/2881": {"value": 0, "operator": ">"}
            }
        },
        "TV": {  # Target Value
            "TV Protection of vegetation": {
                "statistic": "AOT40c-P5Y",
                "unit": "µg/m³.h",
                "2008/50": {"value": 18000, "operator": ">"},
                "2024/2881": {"value": 18000, "operator": ">"}
            },
            "TV Protection of human health": {
                "statistic": "P3Y-dmaxAbove120",
                "unit": "days",
                "2008/50": {"value": 25, "operator": ">"},
                "2024/2881": {"value": 18, "operator": ">"}
            },
            "TV (percentile)": {
                "statistic": "P1Y-dmax-per99",
                "unit": "µg/m³",
                "WHO": {"value": 100, "operator": ">"}
            }
        },
        "LTO": {  # Long Term Objective
            "LTO Protection of human health (120)": {
                "statistic": "P1Y-dmaxAbove120",
                "unit": "days",
                "2008/50": {"value": 0, "operator": ">"}
            },
            "LTO Protection of human health (100)": {
                "statistic": "P1Y-dmaxAbove100",
                "unit": "days",
                "2024/2881": {"value": 3, "operator": ">"}
            },
            "LTO Protection of vegetation": {
                "statistic": "AOT40c",
                "unit": "µg/m³.h",
                "2008/50": {"value": 6000, "operator": ">"},
                "2024/2881": {"value": 6000, "operator": ">"}
            }
        }
    },
    
    # C6H6 (Benzene) Thresholds - Directive 2008/50/EC Annex II
    "C6H6": {
        "LV": {  # Limit Value
            "Annual LV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 5, "operator": ">"},
                "2024/2881": {"value": 3.4, "operator": ">"},
                "WHO": {"value": 1.7, "operator": ">"},
                "comment": "Annual mean limit value: 5 µg/m³"
            }
        }
    },
    
    # Pb (Lead) Thresholds - Directive 2008/50/EC Annex II
    "Pb": {
        "LV": {  # Limit Value
            "Annual LV": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 0.5, "operator": ">"},
                "2024/2881": {"value": 0.5, "operator": ">"},
                "WHO": {"value": 0.5, "operator": ">"},
                "comment": "Annual mean limit value: 0.5 µg/m³"
            }
        }
    },
    
    # As (Arsenic) Thresholds - Directive 2008/50/EC Annex II
    "As": {
        "TV": {  # Target Value
            "Annual TV": {
                "statistic": "P1Y",
                "unit": "ng/m³",
                "2008/50": {"value": 6, "operator": ">"},
                "2024/2881": {"value": 6, "operator": ">"},
                "WHO": {"value": 6.6, "operator": ">"},
                "comment": "Annual mean target value: 6 ng/m³ (PM10 fraction)"
            }
        }
    },
    
    # Cd (Cadmium) Thresholds - Directive 2008/50/EC Annex II
    "Cd": {
        "TV": {  # Target Value
            "Annual TV": {
                "statistic": "P1Y",
                "unit": "ng/m³",
                "2008/50": {"value": 5, "operator": ">"},
                "2024/2881": {"value": 5, "operator": ">"},
                "WHO": {"value": 5, "operator": ">"},
                "comment": "Annual mean target value: 5 ng/m³ (PM10 fraction)"
            }
        }
    },
    
    # Ni (Nickel) Thresholds - Directive 2008/50/EC Annex II
    "Ni": {
        "TV": {  # Target Value
            "Annual TV": {
                "statistic": "P1Y",
                "unit": "ng/m³",
                "2008/50": {"value": 20, "operator": ">"},
                "2024/2881": {"value": 20, "operator": ">"},
                "WHO": {"value": 25, "operator": ">"},
                "comment": "Annual mean target value: 20 ng/m³ (PM10 fraction)"
            }
        }
    },
    
    # BaP (Benzo[a]pyrene) Thresholds - Directive 2008/50/EC Annex II
    "BaP": {
        "TV": {  # Target Value
            "Annual TV": {
                "statistic": "P1Y",
                "unit": "ng/m³",
                "2008/50": {"value": 1.0, "operator": ">"},
                "2024/2881": {"value": 1.0, "operator": ">"},
                "WHO": {"value": 0.12, "operator": ">"},
                "comment": "Annual mean target value: 1 ng/m³ (PM10 fraction)"
            }
        }
    },

    # NOx critical level for the protection of vegetation. The only entry here that
    # limitvalues.py had and this table did not -- and the last item on EEA's list.
    # The vocabulary spells the pollutant "NOX as NO2", which _threshold_pollutant
    # resolves to this key.
    "NOx": {
        "CL": {  # Critical Level (vegetation)
            "Annual CL": {
                "statistic": "P1Y",
                "unit": "µg/m³",
                "2008/50": {"value": 30, "operator": ">"},
                "2024/2881": {"value": 30, "operator": ">"},
                "comment": "Critical level for the protection of vegetation: 30 µg/m³ "
                           "annual mean, unchanged between the two directives"
            }
        }
    }
}


# Pollutant URI mapping (for database queries)
POLLUTANT_URIS = {
    "NO2": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/8",
    "SO2": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/1",
    "O3": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/7",
    "PM10": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/5",
    "PM2.5": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/6001",
    "CO": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/10",
    # Missing pollutants from P3 (Directive 2008/50/EC Annex II)
    "C6H6": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/20",  # Benzene
    "Pb": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/12",  # Lead (aerosol) - CORRECTED
    "As": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/18",  # Arsenic (aerosol) - CORRECTED
    "Cd": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/14",  # Cadmium (aerosol)
    "Ni": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/15",  # Nickel (aerosol) - CORRECTED
    "BaP": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/6015",  # Benzo(a)pyrene (air+aerosol) - CORRECTED
    "NOx": "http://dd.eionet.europa.eu/vocabulary/aq/pollutant/9"  # Nitrogen oxides
}

# Reverse mapping (URI to notation)
URI_TO_POLLUTANT = {v: k for k, v in POLLUTANT_URIS.items()}


# ============================================================================
# EEA POLLUTANT CODE MAPPING (for Plans & Programs H-K integration)
# Maps RAVEN pollutant notations to EEA air pollutant codes
# Reference: EEA Data Dictionary - Air Quality Pollutant Codes
# ============================================================================

POLLUTANT_EEA_CODES = {
    'NO2': 7,       # Nitrogen dioxide
    'PM10': 5,      # Particulate matter < 10µm
    'PM2.5': 6001,  # Particulate matter < 2.5µm
    'PM25': 6001,   # Alias for PM2.5
    'SO2': 1,       # Sulphur dioxide
    'O3': 7029,     # Ozone
    'CO': 10,       # Carbon monoxide
    'C6H6': 20,     # Benzene
    'Benzene': 20,  # Alias for C6H6
    'NOx': 8,       # Nitrogen oxides
    'Pb': 7012,     # Lead
    'BaP': 5012,    # Benzo(a)pyrene
    'As': 20,       # Arsenic
    'Cd': 21,       # Cadmium
    'Ni': 22        # Nickel
}


def get_pollutant_eea_code(pollutant: str) -> Optional[int]:
    """
    Get EEA air pollutant code for a pollutant notation.
    
    Args:
        pollutant: RAVEN pollutant notation (e.g., 'NO2', 'PM10', 'PM2.5')
        
    Returns:
        EEA code integer, or None if not found
        
    Example:
        >>> get_pollutant_eea_code('NO2')
        7
        >>> get_pollutant_eea_code('PM2.5')
        6001
        >>> get_pollutant_eea_code('UNKNOWN')
        None
    """
    return POLLUTANT_EEA_CODES.get(pollutant.upper())


# ============================================================================
# ASSESSMENT TYPE MAPPING (for Plans & Programs H-K integration)
# Maps RAVEN assessment type notations to EEA simplified format
# Reference: EEA assessment type vocabulary
# ============================================================================

# The published aq/assessmenttype concepts, which are what eea_assessmenttypes.id
# holds. CAM_07 and compliance_assessment_method.assessment_type_id both reference
# them, so anything outside this set is either a NULL or a foreign key violation.
ASSESSMENT_TYPE_IDS = frozenset(
    ('fixed', 'fixedrandom', 'indicative', 'model', 'objective', 'other'))

# Labels to ids, for the v3 path where the label was stored rather than the code.
# Every value here must be in ASSESSMENT_TYPE_IDS: 'modelling' is not a term EEA
# issues (it is 'model'), and mapping objective estimation onto modelling reported
# one assessment type as another.
ASSESSMENT_TYPE_MAPPING = {
    'Fixed measurement': 'fixed',
    'Fixed random measurements': 'fixedrandom',
    'Indicative measurement': 'indicative',
    'Modelling': 'model',
    'Objective estimation': 'objective',
    'Other measurement': 'other',
}


# ============================================================================
# REPORTING METRIC -> AGGREGATION PROCESS (AQR3 CAM_04)
# ============================================================================

# AQR3 ARZ_12 ReportingMetric names *what* is measured -- an annual mean, a count of
# days above the limit. AQR3 CAM_04 DataAggregationProcessId names what is measured
# *and the level it is measured against*: P1Y-daysAbove45, not daysAbove. That level is
# directive-specific -- PM10's daily limit is 50 under 2008/50 and 45 under 2024/2881,
# NO2's alert threshold 400 then 200 -- so it is read from DIRECTIVE_THRESHOLDS and
# never written here.
#
# Each entry is (which aggregation terms can report this metric, a term to fall back on
# when the pollutant has no threshold of this kind). The counting metrics have no
# fallback on purpose: the number in the term *is* the threshold, and inventing one
# would report a count against a limit nobody set.
_METRIC_AGGREGATION = {
    'aMean':         (re.compile(r'^P1Y$'),                     'P1Y'),
    'wMean':         (re.compile(r'^winter-avg$'),              'winter-avg'),
    # The Average Exposure Indicator is a three-calendar-year running mean, and the
    # critical levels and monitoring objectives Norway reports are annual means, so
    # these three resolve from the metric alone -- DIRECTIVE_THRESHOLDS holds only
    # exceedance thresholds and has no CL, MO, ECO or ERT entry to consult.
    'AEI':           (re.compile(r'^P3Y$'),                     'P3Y'),
    'NA':            (re.compile(r'^P1Y$'),                     'P1Y'),
    'AOT40c':        (re.compile(r'^AOT40c$'),                  'AOT40c'),
    'AOT40c-5yr':    (re.compile(r'^AOT40c-P5Y$'),              'AOT40c-P5Y'),
    # dmaxAbove as well as daysAbove: ozone counts days by their maximum 8-hour mean,
    # so its daily-count terms are spelled P1Y-dmaxAbove120 rather than P1Y-daysAbove120.
    'daysAbove':     (re.compile(r'^P1Y-(?:days|dmax)Above\d'), None),
    'daysAbove-3yr': (re.compile(r'^P3Y-(?:days|dmax)Above\d'), None),
    'hrsAbove':      (re.compile(r'^P1Y-hrsAbove\d'),           None),
    '3hAbove':       (re.compile(r'^P1Y-3hAbove\d'),            None),
    '3dAbove':       (re.compile(r'^P1Y-3(?:days|dmax)Above\d'), None),
    # CO is counted by its maximum daily 8-hour mean, which is why the vocabulary
    # spells its term P1Y-8hdmxAbove10 and why the reporting metric for it is separate
    # from plain daysAbove (days above a daily value, CO's 2024/2881 addition).
    'daysAboveCO':   (re.compile(r'^P1Y-8hdmxAbove\d'),         None),
    'AOT40f':        (re.compile(r'^AOT40f$'),                  'AOT40f'),
    # No fallback: the vocabulary carries both P1Y-P1D-per90.4 and -per90.41 and
    # nothing in DIRECTIVE_THRESHOLDS says which the 90.4th percentile means, so this
    # resolves only once a threshold declares one.
    '90.4th':        (re.compile(r'^P1Y-P1D-per90\.4'),         None),
}


# The threshold table keys pollutants by their short EEA notation. Three other
# spellings reach it, and each needs stripping down to that key:
#
#   'As in PM10'                the fraction the metal was measured in -- the target
#   'Lead in PM10 (aerosol)'    value applies to the element however it is sampled
#   'NOX as NO2'                a mass-equivalence statement, not a different pollutant
#
# `Pb`/`Lead` and `BaP`/`Benzo(a)pyrene` also differ between the vocabulary's notation
# and its label, so the name aliases are needed as well as the qualifier stripping.
# Built once at import; the test asserts the lowercased key set stays collision-free.
_QUALIFIER = re.compile(r'\s+(?:in|as)\s+.*$|\s*\([^)]*\)\s*$', re.IGNORECASE)

_POLLUTANT_ALIASES = {
    'lead': 'Pb',
    'arsenic': 'As',
    'cadmium': 'Cd',
    'nickel': 'Ni',
    'benzo(a)pyrene': 'BaP',
    'benzoapyrene': 'BaP',
    'benzene': 'C6H6',
    'nox as no2': 'NOx',
    'nitrogen oxides': 'NOx',
    'nitrogen dioxide': 'NO2',
    'sulphur dioxide': 'SO2',
    'carbon monoxide': 'CO',
    'ozone': 'O3',
}


def _threshold_pollutant(notation: str) -> Optional[str]:
    """The DIRECTIVE_THRESHOLDS key for a pollutant notation, or None.

    Resolves in order: the notation as given, then with a trailing parenthetical and any
    ' in ' / ' as ' qualifier stripped, then through the alias table, case-insensitively
    throughout. Returns None rather than guessing -- resolve_aggregation_process treats
    that as "no threshold to consult", which is a visible skip.

    >>> _threshold_pollutant('PM10')
    'PM10'
    >>> _threshold_pollutant('As in PM10')
    'As'
    >>> _threshold_pollutant('Lead in PM10 (aerosol)')
    'Pb'
    >>> _threshold_pollutant('NOX as NO2')
    'NOx'
    >>> _threshold_pollutant('Benzo(a)pyrene in PM10 (air+aerosol)')
    'BaP'
    >>> _threshold_pollutant('Radon in air') is None
    True
    """
    if not notation:
        return None
    lower = {key.lower(): key for key in DIRECTIVE_THRESHOLDS}

    text = str(notation).strip()
    for candidate in (text, _QUALIFIER.sub('', text).strip(),
                      _QUALIFIER.sub('', _QUALIFIER.sub('', text)).strip()):
        if not candidate:
            continue
        if candidate in DIRECTIVE_THRESHOLDS:
            return candidate
        hit = lower.get(candidate.lower()) or _POLLUTANT_ALIASES.get(candidate.lower())
        if hit in DIRECTIVE_THRESHOLDS:
            return hit
    return None


# The limits for metals and BaP are for the content of the PM10 fraction in air. A series in
# another fraction, or in deposition (whose notation is the bare 'Pb'), is not compared.
_OTHER_FRACTION = re.compile(r'\bin (?!PM10\b)', re.IGNORECASE)
_DEPOSITION = re.compile(r'precip|dry_dep|deposition', re.IGNORECASE)


def is_assessed_as(key: str, notation: str, label: Optional[str]) -> bool:
    """Whether a pollutant's series are compared with DIRECTIVE_THRESHOLDS[key].

    >>> is_assessed_as('Pb', 'Pb in PM10', 'Lead in PM10 (aerosol)')
    True
    >>> is_assessed_as('Pb', 'Pb', 'Lead (precip+dry_dep)')
    False
    >>> is_assessed_as('As', 'As in PM2.5', 'Arsenic in PM2.5 (aerosol)')
    False
    """
    return (_threshold_pollutant(notation) == key
            and not _OTHER_FRACTION.search(notation)
            and not _DEPOSITION.search(label or ''))


# Counts (days, hours, events) are counted by Statistics in its own fixed level.
_CONCENTRATION_UNITS = frozenset({'µg/m³', 'mg/m³', 'ng/m³'})


def judge(stat: Optional[Dict[str, Any]], threshold: Optional[Dict[str, Any]], unit: Optional[str],
          point_unit: Optional[str], pollutant_id) -> Dict[str, Any]:
    """One sampling point's statistic against a threshold: {verdict, level, coverage}.

    The one rule for the compliance table (CAM), the Exceedances page and a single regime.
    `level` is in the threshold's unit. 'yes' when it is over the threshold, whatever the
    coverage: an exceedance measured is an exceedance. 'no' only with the coverage the
    directive asks for; with less it is 'unknown', because too little data cannot show
    compliance. No value, or no threshold, is 'unknown' too.
    """
    out = {'verdict': 'unknown', 'level': None, 'coverage': None}
    if stat is None or stat.get('value') is None:
        return out
    # The count statistics report 0 days at 0 % coverage for a point with no data at all;
    # that is no measurement, not a pollution level of zero.
    if stat.get('coverage') is not None and float(stat['coverage']) == 0:
        return out

    value = float(stat['value'])
    if unit in _CONCENTRATION_UNITS:
        value *= unit_factor(point_unit, unit)
    out['level'] = round(value, 3)
    if stat.get('coverage') is not None:
        out['coverage'] = round(float(stat['coverage']), 2)

    if threshold:
        if check_threshold(value, threshold['value'], threshold['operator']):
            out['verdict'] = 'yes'
        elif out['coverage'] is not None and out['coverage'] >= min_coverage(pollutant_id):
            out['verdict'] = 'no'
    return out


def check_threshold(value: float, threshold_value: float, operator: str) -> bool:
    """Whether `value` is over the threshold, i.e. `value operator threshold_value`."""
    if operator not in _OPERATORS:
        raise ValueError(f"Unknown operator: {operator}")
    return _OPERATORS[operator](value, threshold_value)


_OPERATORS = {'>': operators.gt, '>=': operators.ge, '<': operators.lt, '<=': operators.le,
              '==': operators.eq}

# True / False / None for the JSON the pages read.
EXCEEDED = {'yes': True, 'no': False, 'unknown': None}


def resolve_aggregation_process(pollutant: str, objective_type: str,
                                reporting_metric: str, directive: str) -> Optional[str]:
    """The aq/aggregationprocess term a compliance row is about (AQR3 CAM_04).

    Returns None when the statistic cannot be determined, rather than guessing.
    CAM_04 is part of the CAM primary key, so a wrong value does not merely mislabel a
    row -- it files the row under a statistic that was never calculated, and two
    regimes reporting different metrics collapse into one key. persist_compliance skips
    a row with no aggregation process and counts it, which is visible; a silent 'P1Y'
    on all of them was not.

    The result is also what `Exceedances.get_threshold` takes as its `reportingmetric`
    argument, so resolving it here is what makes a real threshold lookup possible.
    """
    metric = (reporting_metric or '').strip()
    objective = (objective_type or '').strip()

    if not metric and not objective:
        # No assessment regime on this row at all -- a sampling point nothing reports.
        # persist_compliance already counts those as skipped, so saying so again once
        # per row would bury the cases that are worth reading.
        return None

    rule = _METRIC_AGGREGATION.get(metric)
    if rule is None:
        logger.warning('No aggregation process shape known for reporting metric %r '
                       '(pollutant %r, objective %r); DataAggregationProcessId (CAM_04) '
                       'left unresolved', reporting_metric, pollutant, objective_type)
        return None
    pattern, fallback = rule

    key = _threshold_pollutant(pollutant)
    thresholds = DIRECTIVE_THRESHOLDS.get(key, {}).get(objective, {}) if key else {}
    matches = sorted({
        data['statistic'] for data in thresholds.values()
        if data.get('statistic') and directive in data
        and pattern.match(data['statistic'])
    })

    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        # Two thresholds of the same shape for one pollutant, objective and directive.
        # The metric cannot separate them, and choosing would be arbitrary.
        logger.warning('%s %s %s under %s matches %s; DataAggregationProcessId (CAM_04) '
                       'is ambiguous and left unresolved',
                       pollutant, objective_type, metric, directive, ', '.join(matches))
        return None
    if fallback:
        return fallback

    logger.warning('%s has no %s threshold for %s under %s, so the aggregation process '
                   'reporting %r cannot be identified. CAM_04 needs the threshold level, '
                   'which only the directive supplies.',
                   pollutant, objective_type, metric, directive, metric)
    return None


def map_assessment_type(notation: str):
    """Resolve an assessment type to its aq/assessmenttype id.

    In v4 the value handed in is already the id -- the exceedance query reads
    `eea_assessmenttypes.notation`, and on a normalised database that is the id -- so
    the common case is identity. The label map is the v3 path, where the label was
    stored instead.

    Returns None for anything unrecognised, rather than defaulting. This used to
    default to 'fixed', and because the label map was keyed on labels while v4 hands
    over codes, *every* value fell through: 103 of 543 CAM rows reported AssessmentType
    'fixed' where assessmentdata said 'objective'. A blank is incomplete, but a wrong
    assessment type is a false statement about how the air was assessed.

    Example:
        >>> map_assessment_type('objective')
        'objective'
        >>> map_assessment_type('Objective estimation')
        'objective'
        >>> map_assessment_type('nonsense') is None
        True
    """
    if not notation:
        return None
    text = str(notation).strip()
    if text in ASSESSMENT_TYPE_IDS:
        return text
    mapped = ASSESSMENT_TYPE_MAPPING.get(text)
    if mapped is None:
        logger.warning('No aq/assessmenttype term for %r; AssessmentType (CAM_07) is '
                       'left blank rather than guessed', notation)
    return mapped



# ============================================================================
# EXCEEDANCES CLASS
# ============================================================================

class Exceedances:
    """
    Evaluate air quality exceedances against directive thresholds.
    
    This class:
    1. Fetches assessment regimes from database (zone + pollutant + objective)
    2. Uses Statistics class to calculate aggregation values
    3. Compares values to directive thresholds
    4. Returns exceedance status and details
    """
    
    def __init__(self, cursor):
        """
        Initialize Exceedances evaluator.
        
        Args:
            cursor: Database cursor (psycopg2)
        """
        self.cursor = cursor
        self.statistics = Statistics(cursor)
    
    # The regime columns every caller gets, under their v4 names. The notations are
    # COALESCEd to the id for the same reason plans_programs_export does it: data.sql
    # seeds these vocabularies as (id, label, uri), so notation is NULL on a fresh
    # install, and under the v4 convention the id is the short EEA code anyway.
    _REGIME_SELECT = """
        SELECT ar.id,
               ar.zone_id,
               z.name AS zone_name,
               ar.pollutant_id,
               COALESCE(NULLIF(p.notation, ''), p.label) AS pollutant_notation,
               COALESCE(NULLIF(ot.notation, ''), ot.id) AS objective_type,
               COALESCE(NULLIF(pt.notation, ''), pt.id) AS protection_target,
               COALESCE(NULLIF(rm.notation, ''), rm.id) AS reporting_metric,
               ar.assessment_threshold_exceedance_id AS assessment_threshold_exceedance,
               ar.classification_year
          FROM assessment_regimes ar
          JOIN eea_pollutants p ON p.id = ar.pollutant_id
          LEFT JOIN zones z ON z.id = ar.zone_id
          LEFT JOIN eea_objectivetypes ot ON ot.id = ar.objective_type_id
          LEFT JOIN eea_protectiontargets pt ON pt.id = ar.protection_target_id
          LEFT JOIN eea_reportingmetrics rm ON rm.id = ar.reporting_metric_id
    """

    def get_assessment_regimes(self, zone_id: str, pollutant_notation: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get assessment regimes for a zone, optionally filtered by pollutant.

        v4 keeps one regime per zone, pollutant, objective type, protection target and
        reporting metric (AQR3 ARZ). There is no `include` flag any more: a regime that
        should not be reported is deleted, or left without assessment methods, which
        the EEA flags for deletion itself.

        Args:
            zone_id: Zone identifier
            pollutant_notation: Optional pollutant notation (e.g., 'NO2', 'PM10')

        Returns:
            List of assessment regime dictionaries
        """
        params = {'zone_id': zone_id}
        pollutant_sql = ''
        if pollutant_notation:
            pollutant_sql = 'AND LOWER(p.notation) = LOWER(%(pollutant)s)'
            params['pollutant'] = pollutant_notation

        self.cursor.execute(f"""
            {self._REGIME_SELECT}
             WHERE ar.zone_id = %(zone_id)s
               {pollutant_sql}
             ORDER BY LOWER(p.notation), objective_type, reporting_metric, ar.id
        """, params)

        return self.cursor.fetchall()

    def get_regime_sampling_points(self, regime_id: str, year: Optional[int] = None) -> List[str]:
        """
        Get the sampling point IDs that assess a regime.

        A regime is assessed by any number of sampling points and models, one
        `assessmentdata` row each. Only sampling points are returned: a model has no
        observations for Statistics to aggregate. With `year`, a link whose validity
        period does not touch that year is left out, the same rule CAM applies.

        Args:
            regime_id: Assessment regime ID
            year: Optional year the link must be valid in

        Returns:
            List of sampling point IDs
        """
        params = {'regime_id': regime_id}
        period_sql = ''
        if year is not None:
            period_sql = """
               AND (from_time IS NULL OR from_time < make_date(%(year)s + 1, 1, 1))
               AND (to_time IS NULL OR to_time >= make_date(%(year)s, 1, 1))"""
            params['year'] = int(year)

        self.cursor.execute(f"""
            SELECT DISTINCT sampling_point_id
              FROM assessmentdata
             WHERE assessment_regime_id = %(regime_id)s
               AND sampling_point_id IS NOT NULL
               {period_sql}
             ORDER BY sampling_point_id
        """, params)

        return [row['sampling_point_id'] for row in self.cursor.fetchall()]

    def get_threshold(self, pollutant_notation: str, objecttype: str, 
                     reportingmetric: str, directive: str) -> Optional[Dict[str, Any]]:
        """
        Get threshold value for a specific pollutant/objective/metric/directive.
        
        Args:
            pollutant_notation: Pollutant notation (e.g., 'NO2', 'PM10')
            objecttype: Objective type (e.g., 'LV', 'ALT', 'INT')
            reportingmetric: Reporting metric/statistic (e.g., 'P1Y', 'P1Y-hrsAbove200')
            directive: Directive identifier ('2008/50', '2024/2881', 'WHO')
            
        Returns:
            Threshold dict with 'value' and 'operator', or None if not found
        """
        pollutant_thresholds = DIRECTIVE_THRESHOLDS.get(pollutant_notation)
        if not pollutant_thresholds:
            return None
        
        objective_thresholds = pollutant_thresholds.get(objecttype)
        if not objective_thresholds:
            return None
        
        # Find threshold entry matching reportingmetric
        for threshold_name, threshold_data in objective_thresholds.items():
            if threshold_data.get("statistic") == reportingmetric:
                return threshold_data.get(directive)
        
        return None
    
    def check_threshold(self, value: float, threshold_value: float, operator: str) -> bool:
        """
        Check if a value exceeds a threshold using the specified operator.
        
        Args:
            value: Calculated aggregation value
            threshold_value: Threshold limit
            operator: Comparison operator ('>', '>=', '<', '<=', '==')
            
        Returns:
            True if threshold is exceeded (condition is met)
        """
        return check_threshold(value, threshold_value, operator)

    def sampling_point_units(self, ids) -> Dict[str, Dict[str, Any]]:
        """{sampling point id: {unit_id, pollutant_id, notation, label}}."""
        self.cursor.execute("""
            SELECT sp.id, sp.unit_id, sp.pollutant_id, p.notation, p.label
              FROM sampling_points sp LEFT JOIN eea_pollutants p ON p.id = sp.pollutant_id
             WHERE sp.id = ANY(%(ids)s)
        """, {'ids': list(ids)})
        return {row['id']: row for row in self.cursor.fetchall()}

    def evaluate_points(self, key: str, directive: str, year: int,
                        aggregation_process: Optional[str] = None) -> List[Dict[str, Any]]:
        """Every sampling point of a DIRECTIVE_THRESHOLDS pollutant against each objective.

        The thresholds say 'NOx' and 'Pb' where the vocabulary says 'NOX as NO2' and
        'Pb in PM10', so the key is resolved to the notations in use first.
        """
        self.cursor.execute("""
            SELECT DISTINCT p.notation, p.label FROM eea_pollutants p
             WHERE p.notation IS NOT NULL
               AND EXISTS (SELECT 1 FROM sampling_points sp WHERE sp.pollutant_id = p.id)
             ORDER BY p.notation
        """)
        notations = sorted({r['notation'].lower() for r in self.cursor.fetchall()
                            if is_assessed_as(key, r['notation'], r['label'])})

        results = []
        for objecttype, objectives in DIRECTIVE_THRESHOLDS.get(key, {}).items():
            for name, data in objectives.items():
                stat = data['statistic']
                if directive not in data or (aggregation_process and stat != aggregation_process):
                    continue
                threshold = data[directive]
                rows = [r for n in notations for r in self.statistics.generate(stat, n, year)]
                points = self.sampling_point_units({r['spo'] for r in rows})
                for row in rows:
                    point = points[row['spo']]
                    if not is_assessed_as(key, point['notation'], point['label']):
                        continue
                    judged = judge(row, threshold, data.get('unit'), point['unit_id'],
                                   point['pollutant_id'])
                    results.append({
                        'sampling_point_id': row['spo'],
                        'sampling_point_code': row.get('code', row['spo']),
                        'station': row.get('station', ''),
                        'eoi': row.get('eoi', ''),
                        'network': row.get('network', ''),
                        'pollutant': point['notation'],
                        'protection_target': ('Vegetation' if objecttype == 'CL' or stat.startswith('AOT40')
                                              else 'Health'),
                        'objecttype': objecttype,
                        'objective': name,
                        'statistic': stat,
                        'year': year,
                        'directive': directive,
                        'threshold_value': threshold['value'],
                        'threshold_operator': threshold['operator'],
                        'threshold_unit': data.get('unit'),
                        'measured_value': judged['level'],
                        'coverage': judged['coverage'],
                        'exceeded': EXCEEDED[judged['verdict']]
                    })
        return results
    
    def evaluate_regime(self, regime_id: str, year: int, directive: str,
                        visible=None) -> Dict[str, Any]:
        """
        Evaluate exceedances for a specific assessment regime.

        The regime's reporting metric (aMean, hrsAbove, ...) says what kind of statistic
        is assessed but not against which level; the aggregation process
        (P1Y-hrsAbove200) says both, and the level is directive-specific. It is resolved
        with resolve_aggregation_process, the same rule CAM_04 uses, so this endpoint
        and the compliance table cannot disagree about which statistic a regime means.

        Args:
            regime_id: Assessment regime ID
            year: Year to evaluate
            directive: Directive identifier ('2008/50', '2024/2881', 'WHO')
            visible: Optional filter, given the statistics rows and returning those the
                user may see. The regime's other points are only counted.

        Returns:
            Dict with exceedance evaluation results. has_exceedance is None (unknown) when
            nothing exceeds but some point has too little data, or is not visible.
        """
        self.cursor.execute(f"""
            {self._REGIME_SELECT}
             WHERE ar.id = %(regime_id)s
        """, {'regime_id': regime_id})

        regime = self.cursor.fetchone()
        if not regime:
            raise ValueError(f"Assessment regime not found: {regime_id}")

        pollutant = regime['pollutant_notation']
        aggregation_process = resolve_aggregation_process(
            pollutant, regime['objective_type'], regime['reporting_metric'], directive)
        threshold_key = _threshold_pollutant(pollutant)

        result = {
            'regime_id': regime_id,
            'zone_id': regime['zone_id'],
            'zone_name': regime['zone_name'],
            'pollutant': pollutant,
            'objective_type': regime['objective_type'],
            'protection_target': regime['protection_target'],
            'reporting_metric': regime['reporting_metric'],
            'aggregation_process': aggregation_process,
            'year': year,
            'directive': directive,
        }

        threshold_data = threshold_unit = None
        if aggregation_process and threshold_key:
            threshold_data = self.get_threshold(
                threshold_key, regime['objective_type'], aggregation_process, directive)
            threshold_unit = next(
                (d.get('unit') for d in
                 DIRECTIVE_THRESHOLDS[threshold_key].get(regime['objective_type'], {}).values()
                 if d['statistic'] == aggregation_process), None)

        if not threshold_data:
            return {
                **result,
                'threshold_applicable': False,
                'message': f"No threshold defined for {directive}"
            }

        result.update({
            'threshold_applicable': True,
            'threshold_value': threshold_data['value'],
            'threshold_operator': threshold_data['operator'],
        })

        # Calculate aggregation using Statistics class
        aggregation_results = self.statistics.generate(aggregation_process, pollutant, year)

        # Only the sampling points linked to this regime for this year
        linked = set(self.get_regime_sampling_points(regime_id, year))
        rows = [r for r in aggregation_results if r['spo'] in linked]
        shown = visible(rows) if visible else rows
        hidden = len(rows) - len(shown)
        points = self.sampling_point_units({r['spo'] for r in shown})
        judged = []
        for r in shown:
            point = points[r['spo']]
            j = judge(r, threshold_data, threshold_unit, point['unit_id'], point['pollutant_id'])
            judged.append({'spo': r['spo'], 'code': r.get('code', r['spo']), 'value': j['level'],
                           'coverage': j['coverage'], 'verdict': j['verdict']})
        with_data = [r for r in judged if r['value'] is not None]
        if hidden:
            result['hidden_sampling_points_count'] = hidden

        if not with_data:
            return {
                **result,
                'has_data': False,
                'sampling_points_count': 0,
                'message': "No data available for assessment"
            }

        highest = max(with_data, key=lambda r: r['value'])
        exceeding = [{k: r[k] for k in ('spo', 'code', 'value', 'coverage')}
                     for r in with_data if r['verdict'] == 'yes']
        if exceeding:
            has_exceedance = True
        elif hidden or any(r['verdict'] == 'unknown' for r in judged):
            has_exceedance = None
        else:
            has_exceedance = False

        return {
            **result,
            'has_data': True,
            'has_exceedance': has_exceedance,
            'max_value': highest['value'],
            'max_value_coverage': highest['coverage'],
            'sampling_points_count': len(with_data),
            'exceeding_sampling_points_count': len(exceeding),
            'exceeding_sampling_points': exceeding
        }

    def evaluate_zone(self, zone_id: str, year: int, directive: str, 
                     pollutant_notation: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Evaluate all exceedances for a zone.
        
        Args:
            zone_id: Zone identifier
            year: Year to evaluate
            directive: Directive identifier ('2008/50', '2024/2881', 'WHO')
            pollutant_notation: Optional pollutant filter (e.g., 'NO2')
            
        Returns:
            List of exceedance evaluation results for each regime
        """
        regimes = self.get_assessment_regimes(zone_id, pollutant_notation)
        
        results = []
        for regime in regimes:
            try:
                result = self.evaluate_regime(regime['id'], year, directive)
                results.append(result)
            except Exception as e:
                results.append({
                    'regime_id': regime['id'],
                    'error': str(e)
                })
        
        return results
