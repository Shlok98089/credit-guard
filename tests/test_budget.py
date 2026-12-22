from datetime import date

import pytest

from credit_guard.budget import BudgetExceededError, BudgetGuard


class FakeCalendar:
    """A pretend calendar. Tests can change the date whenever they like."""

    def __init__(self):
        self.day = date(2026, 1, 15)

    def today(self):
        return self.day


@pytest.fixture
def calendar():
    return FakeCalendar()


def make_guard(calendar, daily_limit=1.00, monthly_limit=10.00):
    return BudgetGuard(daily_limit, monthly_limit, today=calendar.today)


def test_under_the_limit(calendar):
    guard = make_guard(calendar)
    guard.record(0.25)
    guard.check(0.25)  # no error
    assert guard.spent_today() == 0.25  # check() recorded nothing
    assert guard.spent_this_month() == 0.25


def test_exactly_at_the_limit(calendar):
    guard = make_guard(calendar, daily_limit=0.30, monthly_limit=0.30)
    guard.record(0.10)
    guard.check(0.20)  # reaching the limit is allowed


def test_over_daily_limit(calendar):
    guard = make_guard(calendar)
    guard.record(0.90)
    with pytest.raises(BudgetExceededError, match="Daily"):
        guard.check(0.20)
    assert guard.spent_today() == 0.90


def test_over_monthly_limit(calendar):
    guard = make_guard(calendar, daily_limit=1.00, monthly_limit=1.50)
    guard.record(1.00)
    calendar.day = date(2026, 1, 16)
    with pytest.raises(BudgetExceededError, match="Monthly"):
        guard.check(0.60)


def test_new_day_resets_daily(calendar):
    guard = make_guard(calendar)
    guard.record(1.00)
    calendar.day = date(2026, 1, 16)
    assert guard.spent_today() == 0
    assert guard.spent_this_month() == 1.00
    guard.check(1.00)


def test_new_month_resets_monthly(calendar):
    guard = make_guard(calendar, monthly_limit=1.00)
    guard.record(1.00)
    calendar.day = date(2026, 2, 1)
    assert guard.spent_today() == 0
    assert guard.spent_this_month() == 0
    guard.check(1.00)


def test_negative_cost_is_rejected(calendar):
    guard = make_guard(calendar)
    with pytest.raises(ValueError):
        guard.check(-1)
    with pytest.raises(ValueError):
        guard.record(-1)
    assert guard.spent_today() == 0
