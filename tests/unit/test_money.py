import pytest

from holiday_cashbox.ledger import Refused
from holiday_cashbox.money import parse_amount


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("12", 1200),
        ("12,5", 1250),
        ("12.50", 1250),
        ("0,05", 5),
        ("0.5", 50),
        ("0,29", 29),
        ("  12  ", 1200),
        ("999999,99", 99999999),
    ],
)
def test_an_amount_is_read_as_cents(text, cents):
    assert parse_amount(text) == cents


@pytest.mark.parametrize(
    "text",
    [
        *("0.005", "0,005", "0.500", "1.500", "1.234,50"),
        *("0", "0,00", "-5", "+5", "1e3", "12 €", "1 000", ",5", "5,", "007"),
        *("", "1000000", "12\n", "\t12", "１２", "١٢", 12, 12.5, None),
    ],
)
def test_a_senseless_amount_is_refused(text):
    with pytest.raises(Refused) as refusal:
        parse_amount(text)

    assert refusal.value.message.startswith("Bitte gib einen Betrag")
