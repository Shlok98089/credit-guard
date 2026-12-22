from datetime import date

import pytest

from credit_guard.budget import BudgetExceededError, BudgetGuard, SpendingFileError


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


def make_saved_guard(calendar, path):
    return BudgetGuard(1.00, 10.00, path=path, today=calendar.today)


def test_totals_survive_a_new_guard(calendar, tmp_path):
    path = tmp_path / "spending.json"
    make_saved_guard(calendar, path).record(0.25)
    make_saved_guard(calendar, path).record(0.50)

    guard = make_saved_guard(calendar, path)
    assert guard.spent_today() == 0.75
    assert guard.spent_this_month() == 0.75


def test_missing_file_starts_at_zero(calendar, tmp_path):
    path = tmp_path / "spending.json"
    guard = make_saved_guard(calendar, path)
    assert guard.spent_today() == 0
    assert guard.spent_this_month() == 0
    assert not path.exists()  # nothing is written until something is recorded


@pytest.mark.parametrize(
    "content",
    [
        "",
        "not json",
        "[]",
        "{}",
        '{"daily": {"2026-01-15": "a lot"}, "monthly": {}}',
        '{"daily": {"2026-01-15": -5}, "monthly": {}}',
        '{"daily": {"2026-01-15": NaN}, "monthly": {}}',
    ],
)
def test_broken_file_gives_clear_error(calendar, tmp_path, content):
    path = tmp_path / "spending.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(SpendingFileError, match="is broken"):
        make_saved_guard(calendar, path)
    assert path.read_text(encoding="utf-8") == content  # left untouched
