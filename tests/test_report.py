from datetime import date

import pytest

from credit_guard.budget import BudgetGuard
from credit_guard.report import plan_monthly_cost, spending_report


def test_report_shows_totals_users_and_extras():
    budget = BudgetGuard(1.00, 10.00, today=lambda: date(2026, 1, 15))
    budget.record(0.10, user="ben")
    budget.record(0.40, user="asha")
    budget.allow_extra(1.00, "demo tonight")
    report = spending_report(budget)

    assert "Today: $0.500000 of $2.000000 (25%)" in report
    assert "This month: $0.500000 of $10.000000 (5%)" in report
    assert report.index("asha") < report.index("ben")  # biggest spender first
    assert "2026-01-15: +$1.000000 (demo tonight)" in report


def test_empty_report_with_zero_limit():
    report = spending_report(BudgetGuard(0, 0))
    assert "(n/a)" in report
    assert "none" in report


def test_plan_numbers():
    plan = plan_monthly_cost("claude-haiku-5-5", 50, 5, 400, 200)
    # One question: 100 input + 200 output tokens = $0.00011
    assert plan["monthly_cost"] == pytest.approx(0.00011 * 5 * 50 * 30)
    # Longest possible call: 100 input + 300 output tokens = $0.00016
    assert plan["suggested_daily_limit"] == pytest.approx(0.0275 * 1.5 + 0.00016)
    assert plan["suggested_per_user_daily_limit"] == pytest.approx(0.00055 * 2 + 0.00016)


def test_suggested_user_limit_allows_a_single_short_question():
    plan = plan_monthly_cost("claude-haiku-5-5", 1, 1, 400, 10, max_tokens=300)
    budget = BudgetGuard(
        1.00, 10.00, per_user_daily_limit=plan["suggested_per_user_daily_limit"]
    )
    budget.check((100 * 0.10 + 300 * 0.50) / 1_000_000, user="asha")


def test_plan_rejects_bad_input():
    with pytest.raises(ValueError):
        plan_monthly_cost("claude-haiku-5-5", -1, 5, 400, 200)
    with pytest.raises(ValueError):
        plan_monthly_cost("claude-banana", 1, 5, 400, 200)
