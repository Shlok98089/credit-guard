# Credit Guard

[![tests passing](https://github.com/Shlok98089/credit-guard/actions/workflows/tests.yml/badge.svg)](https://github.com/Shlok98089/credit-guard/actions/workflows/tests.yml)

Credit Guard is a Python library that protects student builders' Claude API credits.

## The problem

Every call to Claude costs a little money. One bug in a loop, or a few keen users, can use up a student's credits before the project is even finished. Credit Guard checks the price **before** each call, and blocks the call if it would go over your budget.

## Who is it for

Students and small builders using Claude API credits, for example from Claude Builder Clubs or hackathons. Big companies already have gateways like LiteLLM. Credit Guard is deliberately lightweight, for beginners.

## Features

- Works out the cost of each call (Haiku, Sonnet and Opus)
- Daily and monthly budgets
- A daily limit for each user
- Test mode with fake replies: no internet, no API key, no cost
- Saves spending to a file, so it survives restarts
- Emergency override, with a written reason
- The Saver: remembers answers, tidies prompts and can ask for short replies
- A spending report and a monthly cost planner

## Install

You need Python 3.10 or newer and [Git](https://git-scm.com/).

```powershell
pip install git+https://github.com/Shlok98089/credit-guard
```

To keep it separate from your other projects, first create a virtual environment with `python -m venv .venv`, then switch it on with `.venv\Scripts\Activate.ps1` (Windows) or `source .venv/bin/activate` (Mac or Linux).

To run the demos and tests, download the whole project too:

```powershell
git clone https://github.com/Shlok98089/credit-guard.git
```

```powershell
cd credit-guard
```

```powershell
pip install -e ".[dev]"
```

## Quick start (test mode, free)

Save this as `quickstart.py`:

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

You will see a fake reply and a pretend cost. Want to see blocking? Run this demo from the downloaded project folder:

```powershell
python -m examples.demo_test_mode
```

## Going live safely

Live mode calls the real Claude and **spends real money**.

1. Get an API key from the [Claude Console](https://platform.claude.com/).
2. In your project folder, create a file named `.env` with this line (see `.env.example`):

   ```
   ANTHROPIC_API_KEY=your-key-here
   ```

3. Replace `your-key-here` with your key. Add `.env` to your `.gitignore` **before** your first commit.
4. Turn test mode off, and save your spending to a file:

```python
from credit_guard.budget import BudgetGuard
from credit_guard.client import GuardedClient

budget = BudgetGuard(0.10, 1.00, path="credit_guard_spending.json")
client = GuardedClient(budget, test_mode=False)
print(client.ask("What is Python?", max_tokens=300))
```

> **Note:** live mode has been tested against a mock (pretend) server, not yet the real Claude API.

Start with small limits. The default model is Haiku (`claude-haiku-5-5`), the cheapest one.

## Saving money (the Saver)

```python
from credit_guard.budget import BudgetGuard
from credit_guard.client import GuardedClient
from credit_guard.saver import AnswerCache

budget = BudgetGuard(1.00, 10.00)
cache = AnswerCache("credit_guard_cache.json", expiry_days=7)
client = GuardedClient(budget, cache=cache, short_replies=True)

client.ask("What is Python?")
client.ask("What is Python?")  # answered from the cache, free
print(f"Saved: ${budget.total_saved():.6f}")
```

- **Answer cache:** the same model, prompt and `max_tokens` gives the saved reply, at no cost. Answers expire after `expiry_days`. Without a file name, the cache is kept in memory.
- **Clean prompts (always on):** blank lines and extra spaces are removed. Indentation in code is kept, but repeated spaces inside a line become one.
- **Short replies (off by default):** adds "Answer briefly." and limits replies to 150 tokens, so a long answer can be cut off.
- **Savings:** the report shows "Saved by Credit Guard", a running total of what the cached calls would have cost.

Do not use the cache when you want a new answer each time, or when answers depend on who is asking: everyone who sends the same prompt gets the same reply.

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

It shows today and this month (spent, limit and %), your total savings, the top users today, and the emergency extras.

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

It gives the monthly cost, a suggested daily limit and a suggested per-user limit. For a report and a plan together, run `python -m examples.demo_report` in the downloaded project folder.

## Commands (no code needed)

Plan your costs by answering a few simple questions:

```powershell
python -m credit_guard plan
```

```
How many people use your app each day? [30]: 50
How many questions does each person ask a day? [5]:
```

It shows the monthly cost and suggested daily and per-user limits. Word counts are turned into rough token counts, so treat the result as an estimate.

See what you have spent. Run this in the folder that holds `credit_guard_spending.json`:

```powershell
python -m credit_guard report
```

For a file somewhere else, add `--file path/to/file.json`. The report only reads the file.

## Claude Code skill: safe-builder

This project includes a skill that teaches Claude Code to build apps the safe way: Credit Guard for every call, test mode first, keys in `.env`, Haiku, spending limits, and asking you before going live.

Install it by copying the folder into `~/.claude/skills/`. Run these from the downloaded Credit Guard folder.

Windows (PowerShell):

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills"
```

```powershell
Copy-Item -Recurse -Force skills\safe-builder "$HOME\.claude\skills\"
```

Mac or Linux:

```bash
mkdir -p ~/.claude/skills && cp -r skills/safe-builder ~/.claude/skills/
```

Start a new Claude Code session, open your app's folder, and ask for example:

> Build me a study helper that answers students' Python questions using Claude. Expect 30 students a day.

You can also type `/safe-builder` to use the skill directly. If you update the skill, copy it again.

## Safety

- **Keys are never written in code.** They go in `.env` only.
- **Keep `.env` out of git.** This project's `.gitignore` already lists it; add it to yours too. `.env.example` holds no real key.
- **Never share your key** in chats, screenshots or GitHub issues. If it leaks, delete it in the Claude Console and make a new one.
- **Keep `credit_guard_spending.json` and `credit_guard_cache.json` out of git too.** The cache holds replies to your users' questions.

## Limits of Credit Guard

It is a helpful guard, not a bank lock. Also keep an eye on your usage in the Claude Console.

- The price before a call is a guess (about 4 characters per token), so a call can end slightly over a limit.
- Without `path=`, spending is forgotten when your program stops.
- Run one program at a time on a spending or cache file. Two can overwrite each other's totals.
- It only counts calls made through Credit Guard.
- Claude's own prompt caching (not the same as the answer cache), batch requests and paid tools are not counted.
- Prices were checked on 2026-12-22. Check the [pricing page](https://platform.claude.com/docs/en/about-claude/pricing) and update `credit_guard/pricing.py` if they change.

## Run the tests

```powershell
python -m pytest
```

## Folders

- `credit_guard/` - the library
- `tests/` - tests (they never call the real API)
- `examples/` - small demo scripts
- `skills/` - the safe-builder skill for Claude Code

## Built with Claude Code

I designed the features, directed the build and tested it; Claude wrote most of the code.

## Roadmap

- A test against the real Claude API
- Chat history and system prompt support
- A release on PyPI
- Version 2, "Credit Guard for Clubs": one shared key, a budget per member, and a report for the club organiser

## License

[MIT](LICENSE)
