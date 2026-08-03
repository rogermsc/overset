"""The capacity tier: what the renderer will do to your content.

Pure data in, findings out -- no browser, no files, no network.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from overset import Layout, Overset, assert_fits, check_deck, check_slide

CARDS = Layout(items="cards", min_items=4, max_items=4)
COMPARE = Layout(items="points", sides=("left", "right"), min_items=3, max_items=5)
QUOTE = Layout(requires=("quote", "attribution"), max_chars={"quote": 120})
LAYOUTS = {"cards": CARDS, "compare": COMPARE, "quote": QUOTE}


def kinds(findings):
    return [f.kind for f in findings]


# --- the defect the library is named for ------------------------------------


def test_over_capacity_is_reported_as_a_silent_drop():
    found = check_slide({"layout": "cards", "cards": [1, 2, 3, 4, 5, 6, 7]}, LAYOUTS)
    assert kinds(found) == ["silent-drop"]
    message = found[0].message
    # The number of lost items is the actionable part -- it must be in the text.
    assert "the last 3" in message, message
    assert found[0].severity == "major"


def test_exactly_at_capacity_is_clean():
    assert check_slide({"layout": "cards", "cards": [1, 2, 3, 4]}, LAYOUTS) == []


def test_under_capacity_is_reported_as_sparse():
    # The direction nobody else checks: too few items leaves visible holes.
    found = check_slide({"layout": "cards", "cards": [1, 2]}, LAYOUTS)
    assert kinds(found) == ["sparse"]
    assert found[0].severity == "minor", "a sparse slide is ugly, not broken"


def test_missing_items_field_is_major():
    found = check_slide({"layout": "cards"}, LAYOUTS)
    assert kinds(found) == ["missing-items"]


def test_a_string_is_not_a_list_of_items():
    # "cards": "four" must not count as four items.
    found = check_slide({"layout": "cards", "cards": "four"}, LAYOUTS)
    assert kinds(found) == ["missing-items"]


# --- two-column layouts -----------------------------------------------------


def test_each_side_is_counted_separately():
    slide = {
        "layout": "compare",
        "left": {"points": [1, 2, 3]},
        "right": {"points": [1]},
    }
    found = check_slide(slide, LAYOUTS)
    assert kinds(found) == ["sparse"]
    assert "on the right" in found[0].message


def test_a_missing_side_is_reported():
    found = check_slide({"layout": "compare", "left": {"points": [1, 2, 3]}}, LAYOUTS)
    assert kinds(found) == ["missing-items"]


# --- required fields and budgets --------------------------------------------


def test_a_blank_required_field_is_a_hole_in_the_slide():
    found = check_slide(
        {"layout": "quote", "quote": "Words", "attribution": ""}, LAYOUTS
    )
    assert kinds(found) == ["missing-field"]
    assert "attribution" in found[0].message


def test_over_budget_text_is_minor():
    found = check_slide(
        {"layout": "quote", "quote": "x" * 200, "attribution": "Someone"}, LAYOUTS
    )
    assert kinds(found) == ["over-budget"]
    assert "200 characters" in found[0].message


# --- saying so when we cannot check -----------------------------------------


def test_an_undeclared_layout_is_reported_not_silently_passed():
    # Silence here would look exactly like a clean slide, which is the failure
    # mode the whole library exists to prevent.
    found = check_slide({"layout": "mystery"}, LAYOUTS)
    assert kinds(found) == ["unknown-layout"]


def test_a_slide_with_no_layout_field_is_reported():
    assert kinds(check_slide({"cards": [1]}, LAYOUTS)) == ["no-layout"]


# --- deck level -------------------------------------------------------------


def test_findings_carry_the_slide_position_when_no_id_is_given():
    report = check_deck([{"layout": "cards", "cards": [1]}], LAYOUTS)
    assert report.findings[0].slide == "1"


def test_an_id_field_is_used_when_offered():
    report = check_deck(
        [{"id": "intro", "layout": "cards", "cards": [1]}], LAYOUTS, id_key="id"
    )
    assert report.findings[0].slide == "intro"


def test_assert_fits_raises_on_major_only():
    sparse = [{"layout": "cards", "cards": [1, 2]}]
    assert_fits(sparse, LAYOUTS)  # minor: returns, does not raise

    with pytest.raises(Overset) as caught:
        assert_fits([{"layout": "cards", "cards": [1, 2, 3, 4, 5]}], LAYOUTS)
    assert "silent" in str(caught.value) or "dropped" in str(caught.value)


def test_report_counts_and_truthiness():
    report = check_deck(
        [
            {"layout": "cards", "cards": [1] * 9},
            {"layout": "cards", "cards": [1, 2]},
            {"layout": "cards", "cards": [1, 2, 3, 4]},
        ],
        LAYOUTS,
    )
    assert bool(report) is True
    assert report.as_dict()["major"] == 1
    assert report.as_dict()["minor"] == 1


# --- the contract itself has to be coherent ---------------------------------


def test_an_impossible_layout_is_rejected_at_declaration():
    with pytest.raises(ValueError, match="no content could ever satisfy"):
        Layout(items="cards", min_items=5, max_items=3)


def test_sides_without_items_is_rejected():
    with pytest.raises(ValueError, match="what is being counted"):
        Layout(sides=("left", "right"))
