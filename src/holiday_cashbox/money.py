"""Euro amounts as integer cents."""


def format_amount(cents: int) -> str:
    """The German text of an amount that is not negative."""
    euros, rest = divmod(cents, 100)
    return f"{euros},{rest:02d} €"
