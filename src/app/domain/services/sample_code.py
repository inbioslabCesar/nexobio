"""Sample code printed for an order: "9" + 8-digit order number + Luhn check digit."""


def order_number(sample_id: str) -> int | None:
    """Order number inside a well formed code, or None for any other sample ID."""
    code = sample_id.strip()
    if len(code) != 10 or not code.isascii() or not code.isdigit() or code[0] != "9":
        return None

    total = 0
    for position, char in enumerate(reversed(code)):
        digit = int(char) * (2 if position % 2 else 1)
        total += digit - 9 if digit > 9 else digit

    number = int(code[1:9])
    return number if total % 10 == 0 and number > 0 else None
