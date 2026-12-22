# Credit Guard

Credit Guard is a Python library that protects student builders' Claude API credits.

## The problem

Every call to Claude costs a little money. One bug in a loop, or a few keen users, can use up a student's credits before the project is even finished. Credit Guard checks the price **before** each call, and blocks the call if it would go over your budget.

## Features

- Works out the cost of each call (Haiku, Sonnet and Opus)
- Daily and monthly budgets
- A daily limit for each user
- Test mode with fake replies: no internet, no API key, no cost
- Saves spending to a file, so it survives restarts
- Emergency override, with a written reason
- A spending report and a monthly cost planner

## Install

You need Python 3.10 or newer. Get this project folder, open a terminal inside it, and run these one at a time.

Windows (PowerShell):

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements.txt
```

On Mac or Linux, use `source .venv/bin/activate` for the second step. If Windows refuses to run `Activate.ps1`, skip it and type `.venv\Scripts\python` wherever this page says `python`. In that case, install with `.venv\Scripts\python -m pip install -r requirements.txt`.

## Quick start (test mode, free)

Save this as `quickstart.py` in the project folder:

```python
from credit_guard.budget import BudgetExceededError, BudgetGuard
from credit_guard.client import GuardedClient

budget = BudgetGuard(daily_limit=0.01, monthly_limit=1.00)
client = GuardedClient(budget)  # test mode is on by default
try:
    print(client.ask("What is Python?"))
    print(f"Spent today: ${budget.spent_today():.6f}")
except BudgetExceededError as error:
    print(f"Blocked: {error}")
```

```powershell
python quickstart.py
```

You will see a fake reply and a pretend cost. Want to see blocking? Run the demo:

```powershell
python -m examples.demo_test_mode
```

## Going live safely

Live mode calls the real Claude and **spends real money**.

1. Get an API key from the [Claude Console](https://platform.claude.com/).
2. Copy the example file:

   ```powershell
   Copy-Item .env.example .env
   ```

   (Mac or Linux: `cp .env.example .env`)
3. Open `.env` and replace `your-key-here` with your key.
4. Turn test mode off, and save your spending to a file:

```python
from credit_guard.budget import BudgetGuard
from credit_guard.client import GuardedClient

budget = BudgetGuard(0.10, 1.00, path="credit_guard_spending.json")
client = GuardedClient(budget, test_mode=False)
print(client.ask("What is Python?", max_tokens=300))
```

Start with small limits. The default model is Haiku (`claude-haiku-5-5`), the cheapest one.

## Per-user limits

Give each user their own daily limit, so one person cannot use up everything.

```python
from credit_guard.budget import BudgetGuard, UserLimitExceededError
from credit_guard.client import GuardedClient

budget = BudgetGuard(1.00, 10.00, per_user_daily_limit=0.0003)
client = GuardedClient(budget)

try:
    client.ask("Hello", user="user-1")
    client.ask("Hello again", user="user-1")
except UserLimitExceededError as error:
    print(error)  # user-1 is blocked for today

print(client.ask("Hello", user="user-2"))  # other users still work
```

- Always pass `user=`. Calls without it skip the per-user limit.
- User names are saved in your spending file, so use IDs, not real names or emails.
- `UserLimitExceededError` is a kind of `BudgetExceededError`.

## Emergency override

Out of budget right before a demo? Raise **today's** limit, and write down why.

```python
from credit_guard.budget import BudgetGuard

budget = BudgetGuard(0.10, 1.00, path="credit_guard_spending.json")
budget.allow_extra(0.05, "project demo tonight")
```

The extra ends when the day ends, and the reason stays in the spending file. It does not raise the monthly limit or per-user limits.

## Report

```python
from credit_guard.budget import BudgetGuard
from credit_guard.client import GuardedClient
from credit_guard.report import spending_report

budget = BudgetGuard(1.00, 10.00)
GuardedClient(budget).ask("What is Python?", user="user-1")
print(spending_report(budget))
```

It shows today and this month (spent, limit and %), the top users today, and the emergency extras.

## Planner

Estimate your monthly cost before you launch.

```python
from credit_guard.report import plan_monthly_cost

plan = plan_monthly_cost(
    "claude-haiku-5-5",
    users_per_day=50,
    questions_per_user=5,
    avg_prompt_chars=400,
    avg_reply_tokens=200,
)
for name, dollars in plan.items():
    print(f"{name}: ${dollars:.4f}")
```

It gives the monthly cost, a suggested daily limit and a suggested per-user limit. For a report and a plan together, run `python -m examples.demo_report`.

## Safety

- **Keys are never written in code.** They go in `.env` only.
- **Git ignores `.env`**, so your key is not uploaded. `.env.example` holds no real key.
- **Never share your key** in chats, screenshots or GitHub issues. If it leaks, delete it in the Claude Console and make a new one.
- **Git also ignores `credit_guard_spending.json`.** If you choose another file name, add it to `.gitignore`.

## Limits of Credit Guard

It is a helpful guard, not a bank lock. Also keep an eye on your usage in the Claude Console.

- The price before a call is a guess (about 4 characters per token), so a call can end slightly over a limit.
- Without `path=`, spending is forgotten when your program stops.
- Run one program at a time on a spending file. Two can overwrite each other's totals.
- It only counts calls made through Credit Guard.
- Prompt caching, batch requests and paid tools are not counted.
- Prices were checked on 2026-12-22. Check the [pricing page](https://platform.claude.com/docs/en/about-claude/pricing) and update `credit_guard/pricing.py` if they change.

## Run the tests

```powershell
python -m pytest
```

## Folders

- `credit_guard/` - the library
- `tests/` - tests (they never call the real API)
- `examples/` - small demo scripts
