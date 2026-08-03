"""CLI behaviour, including the `--json` shape other pipelines parse."""

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from overset.cli import main

LAYOUTS = {"cards": {"items": "cards", "min_items": 4, "max_items": 4}}
DECK = {
    "slides": [
        {"id": "s1", "layout": "cards", "cards": [1, 2, 3, 4, 5, 6, 7]},
        {"id": "s2", "layout": "cards", "cards": [1, 2, 3, 4]},
    ]
}


def run(*argv: str) -> tuple[int, str]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = main(["check", *argv])
    return code, buffer.getvalue()


@pytest.fixture
def json_deck(tmp_path: Path) -> tuple[Path, Path]:
    deck = tmp_path / "deck.json"
    layouts = tmp_path / "layouts.json"
    deck.write_text(json.dumps(DECK), encoding="utf-8")
    layouts.write_text(json.dumps(LAYOUTS), encoding="utf-8")
    return deck, layouts


def test_a_deck_that_will_lose_content_exits_one(json_deck):
    deck, layouts = json_deck
    code, out = run(str(deck), "--layouts", str(layouts))
    assert code == 1, out
    assert "dropped at render time" in out


def test_json_shape_is_stable(json_deck):
    # These keys are a contract: other pipelines parse them.
    deck, layouts = json_deck
    _, out = run(str(deck), "--layouts", str(layouts), "--json")
    report = json.loads(out)
    assert set(report) == {"findings", "skipped", "major", "minor"}
    for finding in report["findings"]:
        assert set(finding) == {"severity", "kind", "message", "slide", "box"}
        assert finding["severity"] in {"major", "minor"}


def test_a_clean_deck_exits_zero(tmp_path):
    deck = tmp_path / "ok.json"
    layouts = tmp_path / "l.json"
    deck.write_text(json.dumps([{"layout": "cards", "cards": [1, 2, 3, 4]}]))
    layouts.write_text(json.dumps(LAYOUTS))
    code, out = run(str(deck), "--layouts", str(layouts))
    assert code == 0
    assert "no layout problems found" in out


def test_a_minor_finding_alone_does_not_fail_the_build(tmp_path):
    deck = tmp_path / "sparse.json"
    layouts = tmp_path / "l.json"
    deck.write_text(json.dumps([{"layout": "cards", "cards": [1, 2]}]))
    layouts.write_text(json.dumps(LAYOUTS))
    code, out = run(str(deck), "--layouts", str(layouts))
    assert code == 0, "a sparse slide is worth saying, not worth blocking on"
    assert "1 minor" in out


def test_a_json_deck_without_layouts_explains_itself(tmp_path):
    deck = tmp_path / "deck.json"
    deck.write_text("[]")
    with pytest.raises(SystemExit) as caught:
        run(str(deck))
    assert "--layouts" in str(caught.value)


def test_an_unknown_file_type_is_refused(tmp_path):
    odd = tmp_path / "deck.txt"
    odd.write_text("hello")
    with pytest.raises(SystemExit) as caught:
        run(str(odd))
    assert "don't know how to check" in str(caught.value)


def test_report_flag_writes_a_page(json_deck, tmp_path):
    deck, layouts = json_deck
    out_page = tmp_path / "report.html"
    _, out = run(str(deck), "--layouts", str(layouts), "--report", str(out_page))
    assert out_page.is_file()
    assert "report written to" in out
