import pytest

from credit_guard.pricing import calculate_cost


def test_normal_case():
    # 1,000 input and 500 output tokens on Sonnet:
    # (1000 * 2.00 + 500 * 10.00) / 1,000,000 = 0.007
    cost = calculate_cost("claude-sonnet-5-6", 1000, 500)
    assert cost == pytest.approx(0.007)


def test_zero_tokens():
    assert calculate_cost("claude-haiku-5-5", 0, 0) == 0


def test_unknown_model():
    with pytest.raises(ValueError, match="Unknown model"):
        calculate_cost("claude-banana", 100, 100)


@pytest.mark.parametrize("input_tokens, output_tokens", [(-1, 0), (0, -1)])
def test_negative_tokens(input_tokens, output_tokens):
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_cost("claude-haiku-5-5", input_tokens, output_tokens)


def test_haiku_long_prompt_costs_more():
    # Exactly 100,000 input tokens is still the cheap price.
    assert calculate_cost("claude-haiku-5-5", 100_000, 0) == pytest.approx(0.01)
    # One token more and the higher price applies.
    assert calculate_cost("claude-haiku-5-5", 100_001, 0) == pytest.approx(0.0500005)
