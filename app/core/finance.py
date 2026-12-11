"""
Core finance math for the goal planner.

Conventions used by every function in this file:
- Rates are decimals: 12% is 0.12.
- Time is passed in years and converted to months internally.
- Monthly rate = annual rate / 12.
- SIP instalments are paid at the START of each month.
- Step-up SIPs rise once a year; year 1 uses the starting amount.
"""


def _check_non_negative(value, name):
    if value < 0:
        raise ValueError(f"{name} must not be negative")


def _check_years(years):
    if years <= 0:
        raise ValueError("years must be greater than 0")


def monthly_rate(annual_rate):
    _check_non_negative(annual_rate, "annual_rate")
    return annual_rate / 12


def months_from_years(years):
    _check_years(years)
    months = int(round(years * 12))
    if months < 1:
        raise ValueError("period is shorter than one month")
    return months


def inflate(amount_today, inflation_rate, years):
    _check_non_negative(amount_today, "amount_today")
    _check_non_negative(inflation_rate, "inflation_rate")
    _check_years(years)
    return amount_today * (1 + inflation_rate) ** years


def lumpsum_fv(principal, annual_rate, years):
    _check_non_negative(principal, "principal")
    i = monthly_rate(annual_rate)
    n = months_from_years(years)
    return principal * (1 + i) ** n


def sip_fv(monthly_amount, annual_rate, years):
    _check_non_negative(monthly_amount, "monthly_amount")
    i = monthly_rate(annual_rate)
    n = months_from_years(years)
    if i == 0:
        return monthly_amount * n
    return monthly_amount * (((1 + i) ** n - 1) / i) * (1 + i)


def required_sip(target_fv, annual_rate, years):
    _check_non_negative(target_fv, "target_fv")
    # FV is proportional to the monthly amount, so scale from a Rs 1 SIP.
    return target_fv / sip_fv(1, annual_rate, years)


def stepup_sip_fv(monthly_amount, annual_rate, years, annual_stepup):
    _check_non_negative(monthly_amount, "monthly_amount")
    _check_non_negative(annual_stepup, "annual_stepup")
    i = monthly_rate(annual_rate)
    n = months_from_years(years)

    total = 0.0
    sip = monthly_amount
    for month in range(n):
        if month > 0 and month % 12 == 0:
            sip *= 1 + annual_stepup          # raise the SIP every 12 months
        total += sip * (1 + i) ** (n - month)  # this instalment grows until the end
    return total


def required_stepup_sip(target_fv, annual_rate, years, annual_stepup):
    _check_non_negative(target_fv, "target_fv")
    return target_fv / stepup_sip_fv(1, annual_rate, years, annual_stepup)


def required_sip_for_goal(target_today, inflation_rate, annual_rate, years,
                          existing_savings=0.0, annual_stepup=0.0):
    future_target = inflate(target_today, inflation_rate, years)
    savings_fv = lumpsum_fv(existing_savings, annual_rate, years)
    gap = max(future_target - savings_fv, 0.0)

    if annual_stepup > 0:
        monthly_sip = required_stepup_sip(gap, annual_rate, years, annual_stepup)
    else:
        monthly_sip = required_sip(gap, annual_rate, years)

    return {
        "future_target": future_target,
        "savings_fv": savings_fv,
        "gap": gap,
        "monthly_sip": monthly_sip,
    }