"""Euro amounts as integer cents."""

import re

from holiday_cashbox import messages
from holiday_cashbox.ledger import Refused

# `[0-9]`, not `\d`: that takes the digits of every script.
AMOUNT = re.compile(r"(0|[1-9][0-9]{0,5})(?:[,.]([0-9]{1,2}))?")


def format_amount(cents: int) -> str:
    """The German text of an amount that is not negative."""
    euros, rest = divmod(cents, 100)
    return f"{euros},{rest:02d} €"


def parse_amount(text: object) -> int:
    """The cents of a typed amount.

    A dot is only ever a decimal sign, so `0.500` can never become 500 euros.
    """
    match = AMOUNT.fullmatch(text.strip(" ")) if isinstance(text, str) else None
    if match:
        cents = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
        if cents > 0:
            return cents
    raise Refused(messages.AMOUNT)
