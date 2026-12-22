---
name: safe-builder
description: Use when building, extending or reviewing a Python app that calls the Claude API (Anthropic SDK, a chatbot, a study helper, any feature that sends prompts to Claude), and before making such an app live or committing it. Protects the user's API credits and keys with the Credit Guard library - test mode by default, Haiku, spending limits, caching.
---

# Safe Builder

Help the user build a Claude app that cannot quietly use up their credits or leak their key.

Explain what you do in simple English. The user may be a beginner.

## First: get Credit Guard

Check whether `credit_guard` can already be imported. If it cannot, install it in the project's virtual environment:

```bash
pip install git+https://github.com/Shlok98089/credit-guard
```

Add `credit-guard @ git+https://github.com/Shlok98089/credit-guard` to `requirements.txt`. If the install fails, tell the user. Do not write your own imitation of it.

## Rules

### 1. Every Claude call goes through GuardedClient

Test mode stays on by default.

```python
from credit_guard.budget import BudgetExceededError, BudgetGuard
from credit_guard.client import GuardedClient
from credit_guard.saver import AnswerCache

budget = BudgetGuard(
    daily_limit=0.50,
    monthly_limit=5.00,
    per_user_daily_limit=0.05,
    path="credit_guard_spending.json",
)
client = GuardedClient(
    budget,
    test_mode=True,
    cache=AnswerCache("credit_guard_cache.json"),
    short_replies=True,
)

try:
    reply = client.ask("What is Python?", max_tokens=300, user="user-1")
except BudgetExceededError as error:
    reply = "The budget for now is used up. Please try again later."
    print(error)
```

Do not call `anthropic.Anthropic()` anywhere else in the app.

`ask` takes one text prompt and returns text. It has no system prompt, chat history, tools, images or streaming. If the app needs one of these, tell the user that Credit Guard cannot guard it yet and ask what they want to do. Never call the API directly without telling them.

### 2. Keys live only in `.env`

- Never put a key in code, comments, tests, examples or chat. Do not ask the user to paste it to you.
- Provide `.env.example` with `ANTHROPIC_API_KEY=your-key-here`. The user writes the real key into `.env` themselves.
- **Before every commit**, check that `.gitignore` lists `.env`, `credit_guard_spending.json` and `credit_guard_cache.json`. Add any that are missing, then run `git status` and make sure none of them would be committed.
- If a key is already in code or in git history, say so clearly and tell the user to delete that key in the Claude Console and make a new one.

### 3. Use Haiku by default

`GuardedClient` already uses `claude-haiku-5-5`. Use a bigger model only if the user asks, and say that it costs more.

### 4. Set limits and show the expected cost

Set a daily, monthly and per-user daily limit. Pass `user=` on every call, using an ID, not a name or email. Without `user=`, the per-user limit does nothing.

Before going live, ask the user how many people will use the app each day, how many questions each will ask, and how long questions and answers will be. Then run the planner and show the result:

```python
from credit_guard.report import plan_monthly_cost

plan = plan_monthly_cost(
    "claude-haiku-5-5",
    users_per_day=50,
    questions_per_user=5,
    avg_prompt_chars=400,
    avg_reply_tokens=150,
    max_tokens=150,  # the same number the app sends
)
for name, dollars in plan.items():
    print(f"{name}: ${dollars:.4f}")
```

Use the suggested daily and per-user limits as a starting point. For the monthly limit, start from the estimated monthly cost plus some room, and agree the number with the user.

### 5. Turn on the Saver where it is safe

- **Answer cache:** only when the same prompt should get the same answer for everyone. Leave it off (`cache=None`) if answers depend on who is asking, include private information, change with time, or should differ on each try (such as quiz questions).
- **Short replies:** on, unless the app needs long answers. It limits replies to 150 tokens, so long answers get cut off.

### 6. Never switch test mode off without asking

Live mode spends real money. Before you set `test_mode=False`, or run anything that uses it, show the user the limits and the monthly estimate and ask for a clear yes. A yes for one run or change is not a yes for later ones. Tests always use test mode.
