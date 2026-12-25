import pytest

from holiday_cashbox.ledger import Holiday, Refused

SIX = ("Person A", "Person B", "Person C", "Person D", "Person E", "Person F")


def test_a_holiday_keeps_its_six_people():
    assert Holiday(1, "Example trip", SIX).people == SIX


def test_a_holiday_needs_six_people():
    with pytest.raises(Refused):
        Holiday(1, "Example trip", SIX[:5])
