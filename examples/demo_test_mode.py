"""Watch the budget guard block calls. Free: test mode, no API key needed.

Run it from the project folder:  python -m examples.demo_test_mode
"""

from credit_guard.budget import BudgetExceededError, BudgetGuard
from credit_guard.client import GuardedClient


def main():
    budget = BudgetGuard(daily_limit=0.01, monthly_limit=1.00)
    client = GuardedClient(budget)  # test mode is on by default

    for number in range(1, 21):
        try:
            # A large max_tokens makes the small budget run out quickly.
            reply = client.ask(f"Question {number}: what is Python?", max_tokens=4000)
        except BudgetExceededError as error:
            print(f"Question {number}: BLOCKED. {error}")
            break
        print(f"Question {number}: {reply} Spent today: ${budget.spent_today():.6f}")


if __name__ == "__main__":
    main()
