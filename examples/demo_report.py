"""Three fake users, then a report and a plan. Free: test mode only.

Run it from the project folder:  python -m examples.demo_report
"""

from credit_guard.budget import BudgetExceededError, BudgetGuard
from credit_guard.client import GuardedClient
from credit_guard.report import plan_monthly_cost, spending_report
from credit_guard.saver import AnswerCache


def main():
    # No file path, so every run starts from zero.
    budget = BudgetGuard(
        daily_limit=0.02, monthly_limit=1.00, per_user_daily_limit=0.005
    )
    client = GuardedClient(budget, cache=AnswerCache())  # test mode is on

    def ask(user, topics):
        for topic in topics:
            try:
                client.ask(f"What is {topic}?", max_tokens=2000, user=user)
            except BudgetExceededError as error:
                print(f"BLOCKED: {error}")
                return

    # asha asks many different things and hits the per-user limit.
    ask("asha", ["Python", "Git", "JSON", "a class", "a function", "a list"])
    # ben and chen repeat some of those, so the cache answers for free.
    ask("ben", ["Python", "Git", "a loop"])
    ask("chen", ["Python", "JSON"])
    budget.allow_extra(0.01, "project demo tonight")

    print()
    print(spending_report(budget))

    plan = plan_monthly_cost(
        "claude-haiku-5-5",
        users_per_day=50,
        questions_per_user=5,
        avg_prompt_chars=400,
        avg_reply_tokens=200,
    )
    print()
    print("PLAN: 50 users a day, 5 questions each, on Haiku")
    print(f"Estimated monthly cost: ${plan['monthly_cost']:.4f}")
    print(f"Suggested daily limit: ${plan['suggested_daily_limit']:.4f}")
    print(f"Suggested per-user daily limit: ${plan['suggested_per_user_daily_limit']:.4f}")


if __name__ == "__main__":
    main()
