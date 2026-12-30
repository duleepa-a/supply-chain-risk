"""List prices, used to report what requests would cost on a paid tier.

USD per million input and output tokens, read from Google's pricing page on
2026-12-30. The large model's price is the one that applies from 2027.
"""

PRICES = {
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3.8-flash": (1.50, 7.50),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Return the list price of the tokens. Unknown models count as free."""
    input_price, output_price = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000
