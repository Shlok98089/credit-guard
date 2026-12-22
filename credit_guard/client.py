"""Ask Claude questions, but only when the budget allows it."""

import math
import os

from credit_guard.pricing import calculate_cost
from credit_guard.saver import clean_prompt

CHARS_PER_TOKEN = 4  # a rough rule of thumb, not an exact count
SHORT_MAX_TOKENS = 150
REFUSAL_REPLY = "[Claude declined to answer this request.]"


class GuardedClient:
    """A Claude client that checks a BudgetGuard before every call."""

    def __init__(
        self,
        budget,
        model="claude-haiku-5-5",
        test_mode=True,
        cache=None,
        short_replies=False,
    ):
        self.budget = budget
        self.model = model
        self.test_mode = test_mode
        self.cache = cache  # an AnswerCache, or None
        self.short_replies = short_replies
        self._claude = None  # the real connection, made only when needed

    def ask(self, prompt, max_tokens=300, user=None):
        """Return Claude's reply as text. Raises BudgetExceededError if too costly."""
        # Tidy the prompt: fewer characters means fewer tokens to pay for.
        prompt = clean_prompt(prompt)
        if not prompt:
            raise ValueError("The prompt is empty.")
        if self.short_replies:
            prompt += "\nAnswer briefly."
            max_tokens = min(max_tokens, SHORT_MAX_TOKENS)

        # Already paid for this exact question? Then it is free.
        if self.cache is not None:
            found = self.cache.get(self.model, prompt, max_tokens, self.test_mode)
            if found is not None:
                reply, saved_cost = found
                self.budget.record_saving(saved_cost)
                return reply

        # 1. Guess the cost, assuming the reply uses every token allowed.
        estimated_input = math.ceil(len(prompt) / CHARS_PER_TOKEN)
        estimate = calculate_cost(self.model, estimated_input, max_tokens)

        # 2. Stop here if it does not fit in the budget.
        self.budget.check(estimate, user=user)

        # 3. Get a reply, fake or real.
        if self.test_mode:
            text, input_tokens, output_tokens = self._fake_reply(
                estimated_input, max_tokens
            )
        else:
            text, input_tokens, output_tokens = self._real_reply(prompt, max_tokens)

        # 4. Write down what it actually cost.
        cost = calculate_cost(self.model, input_tokens, output_tokens)
        self.budget.record(cost, user=user)

        if self.cache is not None and text and text != REFUSAL_REPLY:
            self.cache.put(
                self.model, prompt, max_tokens, text, cost, self.test_mode
            )
        return text

    def _fake_reply(self, input_tokens, max_tokens):
        # Pretend the reply used all of max_tokens: the most it could cost.
        return "[test mode] This is a fake reply.", input_tokens, max_tokens

    def _real_reply(self, prompt, max_tokens):
        if self._claude is None:
            self._claude = self._connect()

        options = {}
        if self.model == "claude-haiku-5-5":
            # Thinking uses up max_tokens and costs money, so turn it off.
            options["thinking"] = {"type": "disabled"}

        response = self._claude.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
            **options,
        )

        # A reply is a list of blocks. Keep only the text ones.
        text = "".join(block.text for block in response.content if block.type == "text")
        if response.stop_reason == "refusal":
            text = REFUSAL_REPLY
        return text, response.usage.input_tokens, response.usage.output_tokens

    def _connect(self):
        # Imported here so that test mode works without these libraries.
        import anthropic
        from dotenv import find_dotenv, load_dotenv

        # Look for .env in the folder you run your program from (or above it).
        load_dotenv(find_dotenv(usecwd=True))
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is missing. Copy .env.example to .env "
                "and put your key in it."
            )
        return anthropic.Anthropic(api_key=api_key)
