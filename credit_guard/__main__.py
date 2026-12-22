"""Simple commands:  python -m credit_guard plan  |  python -m credit_guard report"""

import argparse
import math
import os

from credit_guard.budget import BudgetGuard, SpendingFileError
from credit_guard.report import plan_monthly_cost, spending_report

DEFAULT_FILE = "credit_guard_spending.json"
MODELS = {"1": "claude-haiku-5-5", "2": "claude-sonnet-5-6", "3": "claude-opus-5-6"}
CHARS_PER_WORD = 6  # including the space
TOKENS_PER_WORD = 1.5  # a slightly generous guess
BIGGEST_NUMBER = 1_000_000


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m credit_guard")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan", help="estimate your monthly cost")
    report = commands.add_parser("report", help="show what you have spent")
    report.add_argument("--file", default=DEFAULT_FILE, help="spending file to read")
    args = parser.parse_args(argv)

    try:
        if args.command == "plan":
            return _plan()
        return _report(args.file)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        return 1


def _plan():
    print("Answer a few questions. Press Enter to use the number in [brackets].\n")
    model = _ask_model()
    users = _ask_number("How many people use your app each day?", 30)
    questions = _ask_number("How many questions does each person ask a day?", 5)
    question_words = _ask_number("About how many words is a typical question?", 50)
    answer_words = _ask_number("About how many words is a typical answer?", 150)

    reply_tokens = math.ceil(answer_words * TOKENS_PER_WORD)
    max_tokens = max(300, reply_tokens)
    plan = plan_monthly_cost(
        model,
        users,
        questions,
        question_words * CHARS_PER_WORD,
        reply_tokens,
        max_tokens=max_tokens,
    )

    print(f"\nEstimate for {model}:")
    print(f"  Monthly cost: ${plan['monthly_cost']:.4f}")
    print(f"  Suggested daily limit: ${plan['suggested_daily_limit']:.4f}")
    print(
        "  Suggested per-user daily limit: "
        f"${plan['suggested_per_user_daily_limit']:.4f}"
    )
    print(f"\nThese limits assume you call ask() with max_tokens={max_tokens}.")
    return 0


def _ask_model():
    print("Which model?  1 = Haiku (cheapest)  2 = Sonnet  3 = Opus")
    while True:
        answer = input("Model [1]: ").strip() or "1"
        if answer in MODELS:
            return MODELS[answer]
        print("Please type 1, 2 or 3.")


def _ask_number(question, default):
    while True:
        answer = input(f"{question} [{default}]: ").strip().replace(",", "")
        if not answer:
            return default
        if answer.isascii() and answer.isdigit() and int(answer) <= BIGGEST_NUMBER:
            return int(answer)
        print(f"Please type a whole number from 0 to {BIGGEST_NUMBER:,}.")


def _report(path):
    if not os.path.exists(path):
        print(f"No spending file found at '{path}'.")
        print("Run this in your app's folder, or use: report --file PATH")
        print(f"Your app saves one with BudgetGuard(..., path='{DEFAULT_FILE}').")
        return 1
    try:
        # This only reads the file. It never changes it.
        budget = BudgetGuard(math.inf, math.inf, path=path)
    except SpendingFileError as error:
        print(error)
        return 1
    budget.daily_limit = budget.saved_limits.get("daily", math.inf)
    budget.monthly_limit = budget.saved_limits.get("monthly", math.inf)
    print(spending_report(budget))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
