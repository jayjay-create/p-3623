"""The page in a real browser."""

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
