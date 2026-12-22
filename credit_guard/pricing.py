"""Work out what a Claude API call costs, in US dollars."""

# Official prices, checked on 2026-12-22. They can change, so check again here:
# https://platform.claude.com/docs/en/about-claude/pricing
# All prices are US dollars per 1 million tokens.
PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "claude-sonnet-5-6": {"input": 2.00, "output": 10.00},
    "claude-opus-5-6": {"input": 4.00, "output": 20.00},
}

# Haiku 5.5 charges more when the prompt (the input) is very long.
LONG_PROMPT_LIMIT = 100_000
LONG_PROMPT_PRICES = {
    "claude-haiku-5-5": {"input": 0.50, "output": 2.50},
}


def calculate_cost(model, input_tokens, output_tokens):
    """Return the cost of one API call in US dollars."""
    if model not in PRICES:
        known = ", ".join(PRICES)
        raise ValueError(f"Unknown model '{model}'. Known models: {known}")

    # A negative count would give a negative cost and hide real spending.
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts cannot be negative.")

    price = PRICES[model]
    if model in LONG_PROMPT_PRICES and input_tokens > LONG_PROMPT_LIMIT:
        price = LONG_PROMPT_PRICES[model]

    input_cost = input_tokens * price["input"]
    output_cost = output_tokens * price["output"]
    return (input_cost + output_cost) / 1_000_000
