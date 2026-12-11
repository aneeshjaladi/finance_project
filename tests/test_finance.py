import pytest

from app.core.finance import (
    monthly_rate, months_from_years, inflate, lumpsum_fv, sip_fv,
    required_sip, stepup_sip_fv, required_stepup_sip, required_sip_for_goal,
)


# ---------- monthly_rate ----------
def test_monthly_rate_known_values():
    assert monthly_rate(0.12) == pytest.approx(0.01)
    assert monthly_rate(0.125) == pytest.approx(0.0104166667)
    assert monthly_rate(0) == 0


def test_monthly_rate_negative_raises():
    with pytest.raises(ValueError):
        monthly_rate(-0.05)


# ---------- months_from_years ----------
def test_months_from_years_known_values():
    assert months_from_years(2) == 24
    assert months_from_years(2.5) == 30
    assert months_from_years(2.2) == 26      # 26.4 rounds to 26
    assert months_from_years(1 / 12) == 1    # smallest valid period


def test_months_from_years_returns_int():
    assert isinstance(months_from_years(2.5), int)


@pytest.mark.parametrize("years", [0, -1, 0.01])
def test_months_from_years_invalid(years):
    with pytest.raises(ValueError):
        months_from_years(years)


# ---------- inflate ----------
def test_inflate_zero_inflation_returns_same_amount():
    assert inflate(100, 0, 10) == 100


def test_inflate_zero_amount():
    assert inflate(0, 0.06, 10) == 0


def test_inflate_known_values():
    assert inflate(100, 0.125, 5) == pytest.approx(180.2032, rel=1e-5)
    assert inflate(5_000_000, 0.06, 10) == pytest.approx(8_954_238, rel=1e-5)


@pytest.mark.parametrize("amount, rate, years", [
    (-100, 0.06, 10),   # negative amount
    (100, -0.06, 10),   # negative inflation
    (100, 0.06, 0),     # zero years
])
def test_inflate_invalid(amount, rate, years):
    with pytest.raises(ValueError):
        inflate(amount, rate, years)


# ---------- lumpsum_fv ----------
def test_lumpsum_fv_zero_principal():
    assert lumpsum_fv(0, 0.12, 10) == 0


def test_lumpsum_fv_zero_rate_returns_principal():
    assert lumpsum_fv(100, 0, 5) == 100


def test_lumpsum_fv_known_values():
    assert lumpsum_fv(100_000, 0.12, 10) == pytest.approx(330_039, rel=1e-4)
    assert lumpsum_fv(100, 0.15, 5) == pytest.approx(210.72, rel=1e-3)


def test_lumpsum_fv_compounds_monthly():
    # monthly compounding at 12% gives 12.68% in a year, not 12%
    assert lumpsum_fv(100, 0.12, 1) == pytest.approx(112.6825, rel=1e-5)


def test_lumpsum_fv_negative_principal_raises():
    with pytest.raises(ValueError):
        lumpsum_fv(-100, 0.12, 10)


# ---------- sip_fv ----------
def test_sip_fv_known_value():
    assert sip_fv(10_000, 0.12, 10) == pytest.approx(2_323_391, rel=1e-5)


def test_sip_fv_zero_rate_is_amount_times_months():
    assert sip_fv(5000, 0, 3) == 5000 * 36


def test_sip_fv_zero_amount():
    assert sip_fv(0, 0.12, 10) == 0


def test_sip_fv_one_month():
    # one payment at start of month grows for one month
    assert sip_fv(1000, 0.12, 1 / 12) == pytest.approx(1010)


def test_sip_fv_grows_with_time_and_rate():
    assert sip_fv(1000, 0.12, 5) < sip_fv(1000, 0.12, 6)
    assert sip_fv(1000, 0.10, 5) < sip_fv(1000, 0.12, 5)


@pytest.mark.parametrize("amount, rate, years", [
    (-1000, 0.12, 5),
    (1000, -0.12, 5),
    (1000, 0.12, 0),
])
def test_sip_fv_invalid(amount, rate, years):
    with pytest.raises(ValueError):
        sip_fv(amount, rate, years)


# ---------- required_sip ----------
def test_required_sip_round_trip():
    target = 2_323_390.764
    sip = required_sip(target, 0.12, 10)
    assert sip == pytest.approx(10_000, rel=1e-6)
    assert sip_fv(sip, 0.12, 10) == pytest.approx(target, rel=1e-9)


def test_required_sip_zero_target():
    assert required_sip(0, 0.12, 10) == 0


def test_required_sip_zero_rate():
    assert required_sip(120_000, 0, 10) == pytest.approx(1000)


def test_required_sip_negative_target_raises():
    with pytest.raises(ValueError):
        required_sip(-1, 0.12, 10)


# ---------- stepup_sip_fv ----------
def _stepup_by_year(monthly_amount, annual_rate, years, annual_stepup):
    """Your original yearly formula, kept as a cross-check (whole years, rate > 0)."""
    i = annual_rate / 12
    total = 0
    for y in range(years):
        total += (monthly_amount * (1 + annual_stepup) ** y
                  * (((1 + i) ** 12 - 1) / i) * (1 + i)
                  * (1 + i) ** (12 * (years - 1 - y)))
    return total


def test_stepup_zero_stepup_equals_plain_sip():
    assert stepup_sip_fv(1000, 0.12, 10, 0) == pytest.approx(sip_fv(1000, 0.12, 10))


def test_stepup_one_year_or_less_has_no_stepup_applied():
    assert stepup_sip_fv(1000, 0.12, 1, 0.10) == pytest.approx(sip_fv(1000, 0.12, 1))
    assert stepup_sip_fv(1000, 0.12, 0.5, 0.10) == pytest.approx(sip_fv(1000, 0.12, 0.5))


def test_stepup_zero_rate_known_value():
    # year 1: 12 x 1000, year 2: 12 x 1100
    assert stepup_sip_fv(1000, 0, 2, 0.10) == pytest.approx(25_200)


def test_stepup_matches_yearly_formula():
    assert stepup_sip_fv(5000, 0.12, 10, 0.10) == pytest.approx(
        _stepup_by_year(5000, 0.12, 10, 0.10), rel=1e-9)


def test_stepup_higher_stepup_gives_higher_value():
    assert stepup_sip_fv(1000, 0.12, 10, 0.05) < stepup_sip_fv(1000, 0.12, 10, 0.10)


def test_stepup_negative_stepup_raises():
    with pytest.raises(ValueError):
        stepup_sip_fv(1000, 0.12, 10, -0.05)


# ---------- required_stepup_sip ----------
def test_required_stepup_round_trip():
    start = required_stepup_sip(1_000_000, 0.12, 10, 0.10)
    assert stepup_sip_fv(start, 0.12, 10, 0.10) == pytest.approx(1_000_000, rel=1e-9)


def test_required_stepup_starts_lower_than_plain_sip():
    assert required_stepup_sip(1_000_000, 0.12, 10, 0.10) < required_sip(1_000_000, 0.12, 10)


def test_required_stepup_zero_target():
    assert required_stepup_sip(0, 0.12, 10, 0.10) == 0


# ---------- required_sip_for_goal ----------
def test_goal_without_savings_or_stepup_matches_required_sip():
    result = required_sip_for_goal(1_000_000, 0.06, 0.12, 10)
    expected = required_sip(inflate(1_000_000, 0.06, 10), 0.12, 10)
    assert result["monthly_sip"] == pytest.approx(expected)


def test_goal_already_covered_by_savings():
    result = required_sip_for_goal(100_000, 0.06, 0.12, 5, existing_savings=10_000_000)
    assert result["gap"] == 0
    assert result["monthly_sip"] == 0


def test_goal_result_has_all_keys_and_consistent_gap():
    result = required_sip_for_goal(1_000_000, 0.06, 0.12, 10, existing_savings=50_000)
    assert set(result) == {"future_target", "savings_fv", "gap", "monthly_sip"}
    assert result["gap"] == pytest.approx(
        max(result["future_target"] - result["savings_fv"], 0))


def test_goal_zero_inflation_keeps_target():
    result = required_sip_for_goal(1_000_000, 0, 0.12, 10)
    assert result["future_target"] == 1_000_000


def test_goal_stepup_lowers_starting_sip():
    plain = required_sip_for_goal(1_000_000, 0.06, 0.12, 10)
    stepped = required_sip_for_goal(1_000_000, 0.06, 0.12, 10, annual_stepup=0.10)
    assert stepped["monthly_sip"] < plain["monthly_sip"]


def test_goal_invalid_inputs_raise():
    with pytest.raises(ValueError):
        required_sip_for_goal(-1, 0.06, 0.12, 10)
    with pytest.raises(ValueError):
        required_sip_for_goal(1_000_000, 0.06, 0.12, 10, existing_savings=-5)