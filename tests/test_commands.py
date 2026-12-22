import json

import pytest

from credit_guard.__main__ import main
from credit_guard.budget import BudgetGuard


def answer(monkeypatch, *answers):
    replies = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt: next(replies))


def test_plan_with_defaults(monkeypatch, capsys):
    answer(monkeypatch, "", "", "", "", "")
    assert main(["plan"]) == 0
    out = capsys.readouterr().out
    assert "claude-haiku-5-5" in out
    # 30 users x 5 questions x (75 input + 225 output tokens) x 30 days
    assert "Monthly cost: $0.5400" in out
    assert "max_tokens=300" in out


def test_plan_asks_again_after_a_bad_answer(monkeypatch, capsys):
    answer(monkeypatch, "9", "2", "lots", "-1", "10", "1", "10", "10")
    assert main(["plan"]) == 0
    out = capsys.readouterr().out
    assert "claude-sonnet-5-6" in out
    assert "Please type 1, 2 or 3." in out
    assert out.count("Please type a whole number") == 2


def test_plan_can_be_stopped(monkeypatch, capsys):
    def stop(prompt):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", stop)
    assert main(["plan"]) == 1
    assert "Stopped." in capsys.readouterr().out


def test_report_reads_the_default_file(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    BudgetGuard(1.00, 10.00, path="credit_guard_spending.json").record(0.25, "user-1")
    before = (tmp_path / "credit_guard_spending.json").read_text(encoding="utf-8")

    assert main(["report"]) == 0
    out = capsys.readouterr().out
    assert "Today: $0.250000 of $1.000000 (25%)" in out
    assert "user-1: $0.250000" in out
    after = (tmp_path / "credit_guard_spending.json").read_text(encoding="utf-8")
    assert after == before


def test_report_on_a_file_without_limits(capsys, tmp_path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps({"daily": {}, "monthly": {}}), encoding="utf-8")
    assert main(["report", "--file", str(path)]) == 0
    assert "(no limit saved)" in capsys.readouterr().out


def test_report_without_a_file(capsys, tmp_path):
    path = tmp_path / "nothing.json"
    assert main(["report", "--file", str(path)]) == 1
    assert "No spending file found" in capsys.readouterr().out
    assert not path.exists()


@pytest.mark.parametrize(
    "content", ["oops", '{"daily": {}, "monthly": {}, "limits": {"daily": "x"}}']
)
def test_report_on_a_broken_file(capsys, tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    assert main(["report", "--file", str(path)]) == 1
    assert "is broken" in capsys.readouterr().out
