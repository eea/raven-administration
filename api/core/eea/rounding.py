"""The rounding rule for every comparison with a limit, target or threshold.

Commission Implementing Decision 2011/850/EU, Annex I, "Number of digits and rounding":

    "Rounding has to be the very last step of any calculation, i.e. immediately before
     comparing the result with the environmental objective and has to be done only once.
     By default the system will perform rounding of the data made available where
     appropriate following the commercial rounding rules."

Commercial rounding is half up. The value is rounded to the decimals the directive prints
the limit with: 20 has none, 0,5 and 1,0 have one.
"""
from decimal import ROUND_HALF_UP, Decimal


def exceeds(value, limitvalue, fraction=0):
    """Whether `value` exceeds `limitvalue` under the EEA rounding rule.

    From the Reportnet3 contractor's review of Raven (4sfera, 18 Mar 2026):

        "To determine whether an exceedance occurs, rounding needs to be applied. As a
         general rule, an exceedance is only considered when the value is >= 120.5.
         Values below 120.5 are rounded down to 120 and therefore do not count as
         exceedances."

    So the rule belongs at the comparison, not in the threshold. NILU's own answer in
    the same thread -- "All decimals are used; values are not rounded until the final
    statistic" -- says the same thing from the other side: full precision through the
    aggregation, rounding once, here.

    `fraction` is the same `comparingFraction` the count comparison uses, so a sub-unit
    threshold keeps the decimals it needs (Lead's 0.5 rounds to 1 decimal, not to 0).

    ROUND_HALF_UP is explicit and load-bearing. Three rounding modes were in play here:

        postgres round(120.5::numeric, 0) -> 121   half-up
        python   round(Decimal('120.5'))  -> 120   half-even   (the default!)
        pandas   Series([120.5]).round(0) -> 120   half-even

    EEA's rule is that 120.5 *is* an exceedance, so half-even gets the one value the
    review was actually about wrong. The SQL path is right only because it casts to
    `numeric` -- `round(120.5::float8)` is half-even too.

    >>> exceeds(120.0625, 120)
    False
    >>> exceeds(120.5, 120)
    True
    >>> exceeds(120.6125, 120)
    True
    >>> exceeds(119.5, 120)
    False
    >>> exceeds(0.44, Decimal('0.5'), 1)
    False
    >>> exceeds(0.55, Decimal('0.5'), 1)
    True
    >>> exceeds(None, 120)
    False

    A sub-unit threshold keeps its own precision even when the caller asks for none:

    >>> exceeds(9.4, Decimal('9.3'))
    True
    >>> exceeds(9.2, Decimal('9.3'))
    False
    >>> exceeds(0.55, Decimal('0.5'))
    True
    """
    if value is None or limitvalue is None:
        return False
    limit = Decimal(str(limitvalue))
    return round_half_up(value, max(int(fraction), decimals(limit))) > limit


def decimals(limitvalue):
    """How many decimal places a threshold carries.

    The rounding must never be coarser than the threshold itself, or the comparison
    throws away the digits that distinguish it. With a flat `fraction=0`, PM2.5's 9.3
    ERT reduction target would be compared against a value rounded to whole numbers, so
    a measured 9.4 would read as *not* exceeding 9.3 -- effectively moving the target to
    9.5. Lead's 0.5 has the same shape, which is why lv.py and tv.py carry a hardcoded
    `comparingFraction = 1 if pollutant == "Lead in PM10 (aerosol)"`: that constant is a
    manual approximation of this, for the one threshold anybody noticed.

    Taking the maximum of the caller's `fraction` and this means nothing is ever rounded
    more coarsely than its own threshold, and an explicit `comparingFraction` can still
    ask for more precision than the threshold needs.

    >>> decimals(Decimal('120'))
    0
    >>> decimals(Decimal('0.5'))
    1
    >>> decimals(Decimal('9.3'))
    1
    >>> decimals(Decimal('0.12'))
    2
    """
    exponent = Decimal(str(limitvalue)).normalize().as_tuple().exponent
    return max(0, -int(exponent))


def round_half_up(value, fraction=0):
    """Round like Postgres `round(numeric)` does, not like Python and pandas do."""
    quantum = Decimal(1).scaleb(-int(fraction))
    return Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)
