from datetime import date

import pytest

from credit_guard.budget import BudgetExceededError, BudgetGuard
from credit_guard.client import GuardedClient
from credit_guard.report import spending_report
from credit_guard.saver import AnswerCache, CacheFileError, clean_prompt


def test_clean_prompt_removes_extra_space():
    assert clean_prompt("  What   is\n\n\n  Python?   \n") == "What is\nPython?"


def test_clean_prompt_keeps_code_indentation():
    code = "def f():\n\n    return   1\n"
    assert clean_prompt(code) == "def f():\n    return 1"


def test_cache_matches_model_prompt_and_max_tokens():
    cache = AnswerCache()
    cache.put("m", "hi", 300, "hello", 0.5)
    assert cache.get("m", "hi", 300) == ("hello", 0.5)
    assert cache.get("other", "hi", 300) is None
    assert cache.get("m", "bye", 300) is None
    assert cache.get("m", "hi", 100) is None
    assert cache.get("m", "hi", 300, test_mode=True) is None


def test_cache_expires():
    day = [date(2026, 1, 1)]
    cache = AnswerCache(expiry_days=2, today=lambda: day[0])
    cache.put("m", "hi", 300, "hello", 0.5)
    day[0] = date(2026, 1, 2)
    assert cache.get("m", "hi", 300) is not None
    day[0] = date(2026, 1, 3)
    assert cache.get("m", "hi", 300) is None


def test_cache_file_survives_restart_without_storing_the_question(tmp_path):
    path = tmp_path / "cache.json"
    AnswerCache(path).put("m", "my secret question", 300, "hello", 0.5)
    assert AnswerCache(path).get("m", "my secret question", 300) == ("hello", 0.5)
    assert "secret" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("content", ["not json", "[]", '{"a": {}}', '{"a": 1}'])
def test_broken_cache_file_gives_clear_error(tmp_path, content):
    path = tmp_path / "cache.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(CacheFileError, match="is broken"):
        AnswerCache(path)


def test_cached_answer_is_free_and_counted_as_saved():
    budget = BudgetGuard(1.00, 10.00)
    client = GuardedClient(budget, cache=AnswerCache())
    first = client.ask("What is Python?", user="asha")
    cost = budget.spent_today()
    second = client.ask("  What   is Python?\n\n", user="ben")  # same once cleaned

    assert first == second
    assert budget.spent_today() == cost
    assert budget.spent_by_user("ben") == 0
    assert budget.total_saved() == pytest.approx(cost)
    assert f"Saved by Credit Guard: ${cost:.6f}" in spending_report(budget)


def test_cached_answer_works_even_when_budget_is_used_up():
    budget = BudgetGuard(0.0002, 10.00)
    client = GuardedClient(budget, cache=AnswerCache())
    client.ask("Hello")
    with pytest.raises(BudgetExceededError):
        client.ask("Something new")
    assert client.ask("Hello")


def test_savings_survive_restart(tmp_path):
    path = tmp_path / "spending.json"
    BudgetGuard(1, 10, path=path).record_saving(0.25)
    assert BudgetGuard(1, 10, path=path).total_saved() == 0.25


def test_short_replies_adds_instruction_and_caps_tokens(monkeypatch):
    client = GuardedClient(BudgetGuard(1, 10), test_mode=True, short_replies=True)
    seen = []

    def fake(input_tokens, max_tokens):
        seen.append(max_tokens)
        return "ok", input_tokens, max_tokens

    monkeypatch.setattr(client, "_fake_reply", fake)
    client.ask("Hi", max_tokens=1000)
    client.ask("Hi", max_tokens=50)
    assert seen == [150, 50]


def test_empty_prompt_is_rejected():
    with pytest.raises(ValueError):
        GuardedClient(BudgetGuard(1, 10)).ask("  \n\n ")
