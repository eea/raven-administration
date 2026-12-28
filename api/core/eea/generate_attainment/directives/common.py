import pandas as pd
from core.data.mean import Mean, MeanType
from core.eea.rounding import decimals, exceeds, round_half_up  # noqa: F401 - used by the directive modules


def get_annual_coverage(cursor, spos, year):
    fromtime = str(year) + "-01-01"
    totime = str(year + 1) + "-01-01"
    meanvalues = Mean.Aggregate(cursor, MeanType.Year, spos, fromtime, totime, 0,  3, 3, False)

    if len(meanvalues) == 0:
        return pd.DataFrame(columns=["sampling_point_id", "coverage", "year"])

    df = pd.DataFrame(meanvalues)
    df["year"] = year
    return df[["sampling_point_id", "coverage", "year"]]


def get_summer_winter_o3_coverage(df_meanvalues):
    df_meanvalues["year"] = df_meanvalues.datetime.str[:4].astype(int)

    g = df_meanvalues.groupby(["sampling_point_id", "year"])
    cov = map(lambda x:
              {
                  "sampling_point_id": x[0][0],
                  "coverage": get_summer_winter_coverage(x[1], int(x[0][1])),
                  "year": int(x[0][1])

              }, list(g))
    return pd.DataFrame(list(cov))


def get_pre_coverage(df_meanvalues):
    return df_meanvalues[["sampling_point_id", "coverage", "year"]]


def get_summer_winter_coverage(df, year):
    winterMonths = ["01", "02", "03", "10", "11", "12"]
    summerMonths = ["04", "05", "06", "07", "08", "09"]

    days_in_winter = 183 if is_leap_year(year) else 182
    days_in_summer = 183

    new_cov = 0

    df = df[df.value != None]

    no_of_days_winter = len(df[df.datetime.str[5:7].isin(winterMonths)])
    no_of_days_summer = len(df[df.datetime.str[5:7].isin(summerMonths)])

    if no_of_days_winter > 0 and no_of_days_summer > 0:
        winter_coverage = no_of_days_winter / days_in_winter * 100
        summer_coverage = no_of_days_summer / days_in_summer * 100
        new_cov = 100 if round(winter_coverage) >= 70 and round(summer_coverage) >= 85 else 0

    return new_cov


def is_leap_year(year):
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def get_limitvalue(directive):
    """The threshold a measurement is compared against, at full precision.

    Returns the Decimal as stored. It used to `return int(val)`, which silently
    destroyed every threshold below 1 and every half-unit:

        int(Decimal('0.5'))   == 0     Lead in PM10, LV annual mean -> everything exceeds
        int(Decimal('9.3'))   == 9     PM2.5 AEI, the ERT reduction target
        int(Decimal('120.5')) == 120   the value the EEA review asked for

    The cast also contradicted the code beside it: lv.py and tv.py set
    `comparingFraction = 1` for `Lead in PM10 (aerosol)` precisely so the count
    comparison rounds to one decimal against 0.5 -- and then this threw the 0.5 away.

    The `value` -> `vegetation_value` -> `eco_value` chain stays: four limitvalues
    entries (O3 TV AOT40c-5yr, NOx CL aMean, SO2 CL wMean and aMean) carry no `value`
    at all and depend on it.
    """
    val = directive["value"]
    if val == None:
        val = directive["vegetation_value"]

    if val == None:
        val = directive["eco_value"]

    if val == None:
        val = 0
    return val


def count_exceedances(series, limitvalue, fraction=0):
    """How many values in `series` exceed `limitvalue`, under the same rule.

    The eight `get_coverages_and_count_and_max` helpers each spelled this inline as
    `x.round(fraction) > limitvalue`, which is pandas' half-even rounding -- so the
    count and the SQL statistics disagreed on any value sitting exactly on the half
    unit. One rule, one place.
    """
    return sum(1 for value in series
               if value is not None and value == value  # NaN excludes itself
               and exceeds(value, limitvalue, fraction))
