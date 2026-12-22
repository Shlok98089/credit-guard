"""Show where the money went, and plan how much you will need."""

import math

from credit_guard.client import CHARS_PER_TOKEN
from credit_guard.pricing import calculate_cost

DAYS_PER_MONTH = 30
TOP_USERS = 5
DAILY_SAFETY = 1.5  # room for a busier than usual day
USER_SAFETY = 2  # room for a keener than usual user


def spending_report(budget):
    """Return a short text report about a BudgetGuard."""
    lines = [
        "SPENDING REPORT",
        _usage_line("Today", budget.spent_today(), budget.limit_today()),
        _usage_line("This month", budget.spent_this_month(), budget.monthly_limit),
        f"Saved by Credit Guard: ${budget.total_saved():.6f}",
        "",
        "Top users today:",
    ]

    users = sorted(budget.users_today().items(), key=lambda item: item[1], reverse=True)
    for name, spent in users[:TOP_USERS]:
        lines.append(f"  {name}: ${spent:.6f}")
    if not users:
        lines.append("  none")

    lines += ["", "Emergency extras:"]
    extras = budget.extra_log()
    for entry in extras:
        lines.append(f"  {entry['date']}: +${entry['amount']:.6f} ({entry['reason']})")
    if not extras:
        lines.append("  none")

    return "\n".join(lines)


def _usage_line(label, spent, limit):
    if not math.isfinite(limit):
        return f"{label}: ${spent:.6f} (no limit saved)"
    percent = f"{spent / limit:.0%}" if limit > 0 else "n/a"
    return f"{label}: ${spent:.6f} of ${limit:.6f} ({percent})"


def plan_monthly_cost(
    model,
    users_per_day,
    questions_per_user,
    avg_prompt_chars,
    avg_reply_tokens,
    max_tokens=300,
):
    """Estimate a month's cost and suggest limits, all in US dollars.

    max_tokens is what you will pass to ask(). It matters because the guard
    needs room for the longest possible reply before it allows a call.
    """
    if users_per_day < 0 or questions_per_user < 0:
        raise ValueError("Users and questions cannot be negative.")

    input_tokens = math.ceil(avg_prompt_chars / CHARS_PER_TOKEN)
    per_question = calculate_cost(model, input_tokens, avg_reply_tokens)
    per_user_day = per_question * questions_per_user
    per_day = per_user_day * users_per_day

    # Without this spare room, the last question of the day would be blocked.
    longest_call = calculate_cost(model, input_tokens, max_tokens)

    return {
        "monthly_cost": per_day * DAYS_PER_MONTH,
        "suggested_daily_limit": per_day * DAILY_SAFETY + longest_call,
        "suggested_per_user_daily_limit": per_user_day * USER_SAFETY + longest_call,
    }
