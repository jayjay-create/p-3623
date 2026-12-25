import pytest

from holiday_cashbox.ledger import Entry, Holiday, Refused, balances, shares

SIX = ("Person A", "Person B", "Person C", "Person D", "Person E", "Person F")


def expense(entry_id=2, cents=10000, payer="Person A", takers=SIX, purpose="Bread"):
    return Entry(entry_id, "expense", cents, purpose, payer, takers, "2026-07-01")


def test_a_holiday_keeps_its_six_people():
    assert Holiday(1, "Example trip", SIX).people == SIX


def test_a_holiday_needs_six_people():
    with pytest.raises(Refused):
        Holiday(1, "Example trip", SIX[:5])


@pytest.mark.parametrize("cents", [1, 5, 6, 100, 10000, 10001, 99999999])
@pytest.mark.parametrize("takers", [SIX, SIX[1:4], SIX[5:]])
@pytest.mark.parametrize("entry_id", [2, 7, 12])
def test_shares_sum_to_the_amount_and_only_takers_pay(cents, takers, entry_id):
    paid = shares(expense(entry_id, cents, takers=takers))

    assert tuple(paid) == takers
    assert sum(paid.values()) == cents
    base = cents // len(takers)
    assert sorted(paid.values()) == sorted(
        [base + 1] * (cents % len(takers))
        + [base] * (len(takers) - cents % len(takers))
    )


@pytest.mark.parametrize(
    ("entry_id", "extra"),
    [
        (2, ("Person B", "Person D")),
        (6, ("Person B", "Person C")),
        (7, ("Person C", "Person D")),
    ],
)
def test_the_extra_cents_start_at_the_entry_id_and_wrap(entry_id, extra):
    paid = shares(expense(entry_id, 302, takers=SIX[1:4]))

    assert tuple(name for name, share in paid.items() if share == 101) == extra


def test_the_payer_is_owed_what_the_others_take():
    holiday = Holiday(1, "Example trip", SIX, (expense(),))

    # Entry 2: the four extra cents go to the takers at positions 2 to 5.
    assert balances(holiday) == [8334, -1666, -1667, -1667, -1667, -1667]


def test_a_payer_who_does_not_take_part_gets_the_full_amount_back():
    holiday = Holiday(1, "Example trip", SIX, (expense(takers=SIX[1:4]),))

    assert balances(holiday)[0] == 10000
    assert balances(holiday)[4:] == [0, 0]
    assert sum(balances(holiday)) == 0


def test_balances_add_up_over_all_entries():
    holiday = Holiday(
        1,
        "Example trip",
        SIX,
        (expense(2, 600), expense(3, 300, payer="Person B", takers=SIX[:3])),
    )

    assert balances(holiday) == [400, 100, -200, -100, -100, -100]


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"takers": ()}, id="nobody takes part"),
        pytest.param({"takers": ("Person A", "Person A")}, id="taker twice"),
        pytest.param({"takers": ("Person G",)}, id="unknown taker"),
        pytest.param({"takers": ("Person B", "Person A")}, id="takers out of order"),
        pytest.param({"takers": ({},)}, id="taker not a name"),
        pytest.param({"payer": ""}, id="no payer"),
        pytest.param({"payer": "Person G"}, id="unknown payer"),
        pytest.param({"purpose": ""}, id="no purpose"),
        pytest.param({"purpose": "x" * 201}, id="purpose too long"),
        pytest.param({"purpose": "a\nb"}, id="control character"),
        pytest.param({"purpose": "a\ud800"}, id="lone surrogate"),
        pytest.param({"purpose": 7}, id="purpose not a text"),
        pytest.param({"cents": 0}, id="no money"),
        pytest.param({"cents": 100000000}, id="too much money"),
    ],
)
def test_an_expense_that_makes_no_sense_is_refused(changes):
    with pytest.raises(Refused) as refusal:
        Holiday(1, "Example trip", SIX, (expense(**changes),))

    assert refusal.value.message
