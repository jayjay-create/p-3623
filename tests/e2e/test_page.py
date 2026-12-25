"""The page in a real browser."""

from datetime import date

import pytest
from playwright.sync_api import expect

FILE_NAME = "holiday-cashbox.json"
PEOPLE = ["Person A", "Person B", "Person C", "Person D", "Person E", "Person F"]


def fill_in(page, name="Example trip", people=PEOPLE):
    page.get_by_label("Name des Urlaubs").fill(name)
    for number, person in enumerate(people, 1):
        page.get_by_label(f"Person {number}", exact=True).fill(person)


def submit(page):
    page.get_by_role("button", name="Urlaub anlegen").click()


def tiles(page):
    return page.locator("#tiles").get_by_role("listitem")


@pytest.fixture
def program(launch, page):
    program = launch()
    page.goto(program.url)
    return program


def test_filling_in_the_form_shows_six_tiles_with_the_names(program, page):
    expect(page.get_by_role("heading", level=1)).to_have_text("Neuer Urlaub")

    fill_in(page)
    submit(page)

    expect(tiles(page)).to_have_count(6)
    expect(page.get_by_role("heading", level=1)).to_have_text("Example trip")
    for tile, person in zip(tiles(page).all(), PEOPLE, strict=True):
        expect(tile.locator(".name")).to_have_text(person)
        expect(tile.locator(".amount")).to_have_text("0,00 €")
        expect(tile.locator(".words")).to_have_text("ausgeglichen")
    expect(page.get_by_label("Name des Urlaubs")).to_be_hidden()


def test_the_holiday_is_there_again_after_closing(program, page, launch):
    fill_in(page)
    submit(page)
    expect(tiles(page)).to_have_count(6)
    program.stop()

    page.goto(launch().url)

    expect(page.get_by_role("heading", level=1)).to_have_text("Example trip")
    expect(tiles(page).locator(".name")).to_have_text(PEOPLE)


def test_the_newest_holiday_is_the_one_shown(launch, page):
    program = launch()
    for name, people in (("Old trip", PEOPLE), ("New trip", PEOPLE[::-1])):
        program.send({"do": "start", "name": name, "people": people})

    page.goto(program.url)

    expect(page.get_by_role("heading", level=1)).to_have_text("New trip")
    expect(tiles(page).locator(".name")).to_have_text(PEOPLE[::-1])


def test_a_long_name_stays_inside_its_tile(program, page):
    page.set_viewport_size({"width": 1400, "height": 900})
    fill_in(page, people=["W" * 40, *PEOPLE[1:]])
    submit(page)
    expect(tiles(page)).to_have_count(6)

    # The text of an unbroken name runs out of its box without the box growing.
    assert tiles(page).first.evaluate("tile => tile.scrollWidth <= tile.clientWidth")


def test_a_refused_holiday_keeps_what_was_typed_and_says_why(program, page, data):
    page.set_viewport_size({"width": 1280, "height": 700})  # a small laptop window
    fill_in(page, people=[*PEOPLE[:5], "Person A"])
    submit(page)

    expect(page.get_by_role("alert")).to_have_text(
        "Zwei Namen sind gleich. Jeder Name darf nur einmal vorkommen."
    )
    expect(page.get_by_role("alert")).to_be_in_viewport()
    expect(page.get_by_label("Person 6", exact=True)).to_have_value("Person A")
    expect(page.get_by_label("Name des Urlaubs")).to_have_value("Example trip")
    assert not (data / FILE_NAME).exists()

    page.get_by_label("Person 6", exact=True).fill("Person F")
    submit(page)

    expect(tiles(page)).to_have_count(6)
    expect(page.get_by_role("alert")).to_be_hidden()


def test_the_button_is_off_while_the_holiday_is_being_saved(program, page):
    waiting = []
    fill_in(page)
    page.route("**/api", waiting.append)
    submit(page)

    expect(page.get_by_role("button", name="Urlaub anlegen")).to_be_disabled()
    for _ in range(100):
        if waiting:
            break
        page.wait_for_timeout(50)

    waiting.pop().continue_()
    expect(tiles(page)).to_have_count(6)


def test_the_page_says_that_the_program_has_ended(program, page):
    fill_in(page)
    program.stop()

    submit(page)

    expect(page.get_by_role("alert")).to_have_text(
        "Das Programm ist beendet. Bitte neu doppelklicken."
    )
    expect(page.get_by_label("Person 1", exact=True)).to_have_value("Person A")


def test_names_are_shown_as_text(program, page):
    fill_in(page, name="<b>Trip</b>", people=["<img src=x>", *PEOPLE[1:]])
    submit(page)

    expect(page.get_by_role("heading", level=1)).to_have_text("<b>Trip</b>")
    expect(tiles(page).first.locator(".name")).to_have_text("<img src=x>")


def test_the_page_loads_nothing_from_outside(launch, page):
    requested = []
    page.on("request", lambda request: requested.append(request.url))
    program = launch()

    page.goto(program.url)
    fill_in(page)
    submit(page)
    expect(tiles(page)).to_have_count(6)
    page.wait_for_load_state("networkidle")

    assert [
        url for url in requested if not url.startswith((program.url, "data:"))
    ] == []


TILE_COLOURS = [
    "rgb(255, 214, 224)",
    "rgb(205, 236, 203)",
    "rgb(255, 227, 179)",
    "rgb(217, 212, 255)",
    "rgb(191, 232, 242)",
    "rgb(255, 240, 168)",
]


def test_the_holiday_has_the_chosen_look(program, page):
    page.set_viewport_size({"width": 1400, "height": 900})
    fill_in(page)
    submit(page)
    expect(tiles(page)).to_have_count(6)

    body = page.locator("body")
    expect(body).to_have_css("background-color", "rgb(233, 247, 255)")
    expect(body).to_have_css("color", "rgb(18, 52, 77)")
    expect(body).to_have_css(
        "font-family",
        'ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", system-ui',
    )
    expect(page.get_by_role("heading", level=1)).to_have_css("font-size", "40px")
    for tile, colour in zip(tiles(page).all(), TILE_COLOURS, strict=True):
        expect(tile).to_have_css("background-color", colour)
        expect(tile).to_have_css("border-radius", "34px")
        expect(tile.locator(".name")).to_have_css("font-size", "22px")
        expect(tile.locator(".amount")).to_have_css("font-size", "52px")
        expect(tile.locator(".amount")).to_have_css("font-weight", "800")

    boxes = [tile.bounding_box() for tile in tiles(page).all()]
    assert len({box["y"] for box in boxes[:3]}) == 1  # three in a row
    assert boxes[3]["y"] > boxes[0]["y"]
    assert min(box["width"] for box in boxes) >= 300
    assert boxes[2]["x"] + boxes[2]["width"] - boxes[0]["x"] <= 1100

    page.set_viewport_size({"width": 700, "height": 900})
    boxes = [tile.bounding_box() for tile in tiles(page).all()]
    assert boxes[1]["y"] == boxes[0]["y"] < boxes[2]["y"]  # they wrap
    assert min(box["width"] for box in boxes) >= 300

    # One pixel short of two 300px tiles side by side: a lower minimum fits two.
    page.set_viewport_size({"width": 663, "height": 900})
    boxes = [tile.bounding_box() for tile in tiles(page).all()]
    assert min(box["width"] for box in boxes) >= 300


def test_the_form_has_the_chosen_look(program, page):
    button = page.get_by_role("button", name="Urlaub anlegen")

    expect(button).to_have_css("background-color", "rgb(255, 90, 95)")
    expect(button).to_have_css("color", "rgb(255, 255, 255)")
    expect(button).to_have_css("border-radius", "999px")


@pytest.fixture
def holiday(program, page):
    fill_in(page)
    submit(page)
    expect(tiles(page)).to_have_count(6)
    return program


def open_dialog(page):
    page.get_by_role("button", name="+ Ausgabe eintragen").click()
    return page.get_by_role("dialog")


def type_expense(dialog, amount="100", purpose="Groceries", payer="Person A"):
    dialog.get_by_label("Betrag").fill(amount)
    dialog.get_by_label("Wofür").fill(purpose)
    dialog.get_by_label("Bezahlt von").select_option(payer)


def save(dialog):
    dialog.get_by_role("button", name="Speichern").click()


def rows(page):
    return page.locator("#expenses").get_by_role("listitem")


def test_the_dialog_opens_empty_with_no_payer_and_all_six_ticked(holiday, page):
    dialog = open_dialog(page)

    expect(dialog.get_by_label("Betrag")).to_have_value("")
    expect(dialog.get_by_label("Wofür")).to_have_value("")
    expect(dialog.get_by_label("Bezahlt von")).to_have_value("")
    boxes = dialog.get_by_role("checkbox")
    expect(boxes).to_have_count(6)
    for box, person in zip(boxes.all(), PEOPLE, strict=True):
        expect(box).to_be_checked()
        expect(box).to_have_accessible_name(person)

    type_expense(dialog)
    dialog.get_by_role("checkbox", name="Person C").uncheck()
    dialog.get_by_role("button", name="Abbrechen").click()
    expect(dialog).to_be_hidden()
    dialog = open_dialog(page)

    expect(dialog.get_by_label("Betrag")).to_have_value("")
    expect(dialog.get_by_label("Wofür")).to_have_value("")
    expect(dialog.get_by_label("Bezahlt von")).to_have_value("")
    expect(dialog.get_by_role("checkbox", name="Person C")).to_be_checked()
    expect(rows(page)).to_have_count(0)


def test_saving_an_expense_changes_the_tiles_and_lists_it(holiday, page):
    expect(page.get_by_role("heading", name="Zuletzt bezahlt")).to_be_hidden()
    before = date.today()
    dialog = open_dialog(page)
    type_expense(dialog)
    dialog.get_by_role("checkbox", name="Person F").uncheck()
    save(dialog)

    expect(dialog).to_be_hidden()
    expect(tiles(page).locator(".amount")).to_have_text(
        ["80,00 €", *["20,00 €"] * 4, "0,00 €"]
    )
    expect(tiles(page).locator(".words")).to_have_text(
        ["bekommt zurück", *["muss noch zahlen"] * 4, "ausgeglichen"]
    )
    expect(page.get_by_role("heading", name="Zuletzt bezahlt")).to_be_visible()
    expect(rows(page)).to_have_count(1)
    row = rows(page).first
    days = [day.strftime("%d.%m.%Y") for day in (before, date.today())]
    assert row.locator(".date").inner_text() in days
    expect(row.locator(".purpose")).to_have_text("Groceries")
    expect(row.locator(".payer")).to_have_text("Person A")
    expect(row.locator(".takers")).to_have_text("(für 5)")
    expect(row.locator(".sum")).to_have_text("100,00 €")


def test_expenses_are_listed_newest_first(holiday, page):
    for purpose in ("<b>Bread</b>", "Boat"):
        dialog = open_dialog(page)
        type_expense(dialog, "12,5", purpose, "Person B")
        save(dialog)
        expect(dialog).to_be_hidden()

    expect(rows(page).locator(".purpose")).to_have_text(["Boat", "<b>Bread</b>"])
    expect(rows(page).locator(".sum")).to_have_text(["12,50 €"] * 2)
    # All six take part, so nothing says for how many.
    expect(rows(page).locator(".takers")).to_have_text(["", ""])


@pytest.mark.parametrize(
    ("amount", "ticked", "message"),
    [
        pytest.param("100", 0, "mindestens eine Person", id="nobody takes part"),
        pytest.param("0.500", 6, "Bitte gib einen Betrag", id="senseless amount"),
    ],
)
def test_a_refused_expense_keeps_what_was_typed_and_says_why(
    holiday, page, data, amount, ticked, message
):
    before = (data / FILE_NAME).read_bytes()
    page.set_viewport_size({"width": 1280, "height": 450})  # the dialog scrolls
    dialog = open_dialog(page)
    type_expense(dialog, amount)
    for box in dialog.get_by_role("checkbox").all()[ticked:]:
        box.uncheck()
    save(dialog)

    expect(dialog.get_by_role("alert")).to_contain_text(message)
    expect(dialog.get_by_role("alert")).to_be_in_viewport()
    expect(dialog.get_by_label("Betrag")).to_have_value(amount)
    expect(dialog.get_by_label("Wofür")).to_have_value("Groceries")
    expect(dialog.get_by_label("Bezahlt von")).to_have_value("Person A")
    expect(dialog.get_by_role("checkbox", checked=True)).to_have_count(ticked)
    assert (data / FILE_NAME).read_bytes() == before
    expect(dialog.get_by_role("button", name="Speichern")).to_be_enabled()

    # A new attempt starts without the old message.
    dialog.get_by_role("button", name="Abbrechen").click()
    expect(open_dialog(page).get_by_role("alert")).to_be_hidden()


def test_the_save_button_is_off_while_the_expense_is_being_saved(holiday, page):
    dialog = open_dialog(page)
    type_expense(dialog)
    waiting = []
    page.route("**/api", waiting.append)
    save(dialog)

    expect(dialog.get_by_role("button", name="Speichern")).to_be_disabled()
    for _ in range(100):
        if waiting:
            break
        page.wait_for_timeout(50)

    waiting.pop().continue_()
    expect(rows(page)).to_have_count(1)


def test_an_expense_has_the_chosen_look(holiday, page):
    page.set_viewport_size({"width": 1400, "height": 900})
    button = page.get_by_role("button", name="+ Ausgabe eintragen")
    expect(button).to_have_css("background-color", "rgb(255, 90, 95)")
    expect(button).to_have_css("border-radius", "999px")
    title = page.get_by_role("heading", level=1).bounding_box()
    box = button.bounding_box()
    tile = tiles(page).nth(2).bounding_box()
    assert title["x"] < box["x"]
    assert title["y"] < box["y"] + box["height"] and box["y"] < title["y"] + 56
    assert box["x"] + box["width"] == pytest.approx(tile["x"] + tile["width"], abs=1)

    dialog = open_dialog(page)
    type_expense(dialog)
    save(dialog)

    expect(rows(page).first).to_have_css("background-color", "rgb(255, 255, 255)")
    expect(rows(page).first).to_have_css("border-radius", "20px")
    expect(rows(page).first).to_have_css("font-size", "19px")
    row = rows(page).first.bounding_box()
    amount = rows(page).first.locator(".sum").bounding_box()
    assert row["x"] + row["width"] - (amount["x"] + amount["width"]) < 30


def test_the_dialog_says_that_the_program_has_ended(holiday, page):
    page.set_viewport_size({"width": 1280, "height": 450})
    dialog = open_dialog(page)
    type_expense(dialog)
    holiday.stop()

    save(dialog)

    expect(dialog.get_by_role("alert")).to_have_text(
        "Das Programm ist beendet. Bitte neu doppelklicken."
    )
    expect(dialog.get_by_role("alert")).to_be_in_viewport()
    expect(dialog.get_by_label("Betrag")).to_have_value("100")


def test_the_wrapped_button_keeps_its_distance_from_the_tiles(holiday, page):
    page.set_viewport_size({"width": 390, "height": 800})  # the button wraps here
    title = page.get_by_role("heading", level=1).bounding_box()
    button = page.get_by_role("button", name="+ Ausgabe eintragen").bounding_box()
    tile = tiles(page).first.bounding_box()

    assert button["y"] >= title["y"] + title["height"]
    assert tile["y"] - (button["y"] + button["height"]) >= 16


def test_there_is_no_expense_button_before_a_holiday(program, page):
    expect(page.get_by_role("button", name="Urlaub anlegen")).to_be_visible()
    expect(page.get_by_role("button", name="+ Ausgabe eintragen")).to_be_hidden()


def test_the_wrapped_dialog_buttons_keep_their_distance(holiday, page):
    page.set_viewport_size({"width": 390, "height": 800})  # the buttons wrap here
    dialog = open_dialog(page)
    first = dialog.get_by_role("button", name="Speichern").bounding_box()
    second = dialog.get_by_role("button", name="Abbrechen").bounding_box()

    assert second["y"] - (first["y"] + first["height"]) >= 12
