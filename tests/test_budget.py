import json
from datetime import date

import pytest

from credit_guard.budget import (
    BudgetExceededError,
    BudgetGuard,
    SpendingFileError,
    UserLimitExceededError,
)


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


def test_extra_allows_a_blocked_call(calendar):
    guard = make_guard(calendar)
    guard.record(1.00)
    with pytest.raises(BudgetExceededError):
        guard.check(0.50)
    guard.allow_extra(0.50, "demo tonight")
    guard.check(0.50)  # allowed now
    with pytest.raises(BudgetExceededError):
        guard.check(0.51)  # but no more than the extra


def test_extra_is_gone_the_next_day(calendar, tmp_path):
    path = tmp_path / "spending.json"
    make_saved_guard(calendar, path).allow_extra(0.50, "demo tonight")
    calendar.day = date(2026, 1, 16)
    with pytest.raises(BudgetExceededError, match="Daily"):
        make_saved_guard(calendar, path).check(1.01)


def test_reason_is_saved_and_extra_survives_restart(calendar, tmp_path):
    path = tmp_path / "spending.json"
    make_saved_guard(calendar, path).allow_extra(0.50, "demo tonight")

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["extras"] == [
        {"date": "2026-01-15", "amount": 0.50, "reason": "demo tonight"}
    ]
    make_saved_guard(calendar, path).check(1.50)


def test_extra_does_not_raise_monthly_limit(calendar):
    guard = make_guard(calendar, daily_limit=1.00, monthly_limit=1.00)
    guard.allow_extra(5.00, "demo tonight")
    with pytest.raises(BudgetExceededError, match="Monthly"):
        guard.check(1.50)


@pytest.mark.parametrize(
    "amount, reason",
    [(0, "why"), (-1, "why"), (float("inf"), "why"), (1, ""), (1, "   ")],
)
def test_bad_extra_is_rejected(calendar, amount, reason):
    guard = make_guard(calendar)
    with pytest.raises(ValueError):
        guard.allow_extra(amount, reason)
    with pytest.raises(BudgetExceededError):
        guard.check(1.01)


def make_user_guard(calendar, path=None):
    return BudgetGuard(
        10.00, 100.00, path=path, today=calendar.today, per_user_daily_limit=1.00
    )


def test_one_user_blocked_while_another_works(calendar):
    guard = make_user_guard(calendar)
    guard.record(1.00, user="asha")
    with pytest.raises(UserLimitExceededError, match="asha"):
        guard.check(0.10, user="asha")
    guard.check(0.10, user="ben")  # no error
    assert guard.spent_today() == 1.00  # users count towards the total


def test_user_error_is_a_budget_error():
    assert issubclass(UserLimitExceededError, BudgetExceededError)


def test_user_limit_resets_next_day(calendar):
    guard = make_user_guard(calendar)
    guard.record(1.00, user="asha")
    calendar.day = date(2026, 1, 16)
    assert guard.spent_by_user("asha") == 0
    guard.check(1.00, user="asha")


def test_user_totals_survive_restart(calendar, tmp_path):
    path = tmp_path / "spending.json"
    make_user_guard(calendar, path).record(1.00, user="asha")
    guard = make_user_guard(calendar, path)
    assert guard.spent_by_user("asha") == 1.00
    with pytest.raises(UserLimitExceededError):
        guard.check(0.10, user="asha")


def test_file_saved_before_users_existed_still_loads(calendar, tmp_path):
    path = tmp_path / "spending.json"
    path.write_text('{"daily": {}, "monthly": {}}', encoding="utf-8")
    assert make_user_guard(calendar, path).spent_by_user("asha") == 0


@pytest.mark.parametrize("user", ["", 7])
def test_bad_user_is_rejected(calendar, user):
    with pytest.raises(ValueError):
        make_user_guard(calendar).record(0.10, user=user)
