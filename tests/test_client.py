"""Every test here uses test mode, so the real API is never called."""

import pytest

from credit_guard.budget import BudgetExceededError, BudgetGuard, UserLimitExceededError
from credit_guard.client import GuardedClient


def test_defaults_are_safe():
    client = GuardedClient(BudgetGuard(1.00, 10.00))
    assert client.test_mode is True
    assert client.model == "claude-haiku-5-5"


def test_fake_reply_needs_no_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    client = GuardedClient(BudgetGuard(1.00, 10.00))
    assert "test mode" in client.ask("Hello")


def test_cost_is_recorded():
    budget = BudgetGuard(1.00, 10.00)
    GuardedClient(budget).ask("a" * 400, max_tokens=300)
    # 400 characters is about 100 input tokens, plus 300 output tokens.
    expected = (100 * 0.10 + 300 * 0.50) / 1_000_000
    assert budget.spent_today() == pytest.approx(expected)


def test_records_real_usage_not_the_estimate(monkeypatch):
    budget = BudgetGuard(1.00, 10.00)
    client = GuardedClient(budget)
    monkeypatch.setattr(client, "_fake_reply", lambda *args: ("short", 10, 20))
    client.ask("Hello", max_tokens=300)
    assert budget.spent_today() == pytest.approx((10 * 0.10 + 20 * 0.50) / 1_000_000)


def test_blocked_call_gets_no_reply_and_costs_nothing(monkeypatch):
    budget = BudgetGuard(0.000001, 10.00)
    client = GuardedClient(budget)

    def must_not_run(*args):
        raise AssertionError("asked for a reply although over budget")

    monkeypatch.setattr(client, "_fake_reply", must_not_run)
    with pytest.raises(BudgetExceededError):
        client.ask("Hello")
    assert budget.spent_today() == 0


def test_ask_passes_the_user_to_the_budget():
    budget = BudgetGuard(1.00, 10.00, per_user_daily_limit=0.0002)
    client = GuardedClient(budget)
    client.ask("Hello", user="asha")
    assert budget.spent_by_user("asha") > 0
    with pytest.raises(UserLimitExceededError):
        client.ask("Hello", user="asha")
    client.ask("Hello", user="ben")
