"""The rendered tiers: pptx geometry and browser geometry.

Fixtures are generated rather than committed, so the tests exercise the real
measurement path instead of a stored approximation of it.
"""

import shutil
import sys
import warnings
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from overset.report import Skipped
from overset.visual import write_report

pptx_lib = pytest.importorskip("pptx")


# --- fixtures ---------------------------------------------------------------


@pytest.fixture(scope="module")
def broken_deck(tmp_path_factory: Any) -> Path:
    from pptx.util import Inches

    path: Path = tmp_path_factory.mktemp("decks") / "broken.pptx"
    pres = pptx_lib.Presentation()
    pres.slides.add_slide(pres.slide_layouts[0])  # title layout, left untouched
    off = pres.slides.add_slide(pres.slide_layouts[6])
    box = off.shapes.add_textbox(Inches(8.5), Inches(1), Inches(4), Inches(1))
    box.text_frame.text = "This sentence runs off the right-hand edge entirely"
    pres.save(path)
    return path


@pytest.fixture(scope="module")
def clean_deck(tmp_path_factory: Any) -> Path:
    from pptx.util import Inches

    path: Path = tmp_path_factory.mktemp("decks") / "clean.pptx"
    pres = pptx_lib.Presentation()
    slide = pres.slides.add_slide(pres.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1))
    box.text_frame.text = "An ordinary slide that should produce no findings"
    pres.save(path)
    return path


BROKEN_HTML = """
<style>
 body{margin:0} .slide{position:relative;width:1200px;height:675px;font:24px sans-serif}
 .clip{position:absolute;left:60px;top:60px;width:300px;height:40px;overflow:hidden}
 .a{position:absolute;left:120px;top:250px;width:400px}
 .b{position:absolute;left:150px;top:258px;width:400px}
 .wide{position:absolute;left:1100px;top:400px;width:400px}
 /* must straddle the 635px band line by more than the 8px tolerance on
    both sides, so its span is set explicitly rather than left to line-height */
 .foot{position:absolute;left:60px;top:610px;height:50px;width:500px}
 .fine{position:absolute;left:60px;top:160px}
 footer{position:absolute;bottom:0;left:0;right:0;height:40px}
</style>
<div class="slide">
  <div class="clip">This paragraph is very much taller than the forty pixel box holding it so its tail is clipped away entirely.</div>
  <div class="a">Overlapping text one</div>
  <div class="b">Overlapping text two</div>
  <div class="wide">Runs off the right edge</div>
  <div class="foot">Sits in the footer band</div>
  <div class="fine">A perfectly fine line</div>
  <footer>chrome to ignore</footer>
</div>
"""


@pytest.fixture(scope="module")
def broken_html(tmp_path_factory: Any) -> Path:
    path: Path = tmp_path_factory.mktemp("html") / "broken.html"
    path.write_text(BROKEN_HTML, encoding="utf-8")
    return path


# --- pptx: exact checks -----------------------------------------------------


def test_a_shape_off_the_slide_is_caught_exactly(broken_deck):
    from overset.pptx import check_pptx

    report = check_pptx(broken_deck, rendered=False)
    off = [f for f in report.findings if f.kind == "off-slide"]
    assert len(off) == 1
    # The overshoot is arithmetic, so it should be reported precisely.
    assert "2.50in" in off[0].message


def test_an_untouched_placeholder_is_caught(broken_deck):
    from overset.pptx import check_pptx

    report = check_pptx(broken_deck, rendered=False)
    assert [f for f in report.findings if f.kind == "empty-placeholder"]


def test_an_ordinary_deck_produces_nothing(clean_deck):
    from overset.pptx import check_pptx

    assert check_pptx(clean_deck, rendered=False).findings == []


def test_overlapping_shape_boxes_are_not_reported(tmp_path):
    """The false positive that had to be removed.

    A title box is authored far taller than the single line inside it, so its
    box overlaps the subtitle beneath while looking perfect on screen. Checking
    shape-box overlap flagged every title slide in a real deck and was wrong
    every time. Only rendered glyph positions can answer this.
    """
    from pptx.util import Inches

    from overset.pptx import check_pptx

    path = tmp_path / "tall-title.pptx"
    pres = pptx_lib.Presentation()
    slide = pres.slides.add_slide(pres.slide_layouts[6])
    tall = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(2.5))
    tall.text_frame.text = "A short title in a generously tall box"
    under = slide.shapes.add_textbox(Inches(1), Inches(3.0), Inches(8), Inches(0.4))
    under.text_frame.text = "The subtitle that sits underneath it"
    pres.save(path)

    assert check_pptx(path, rendered=False).findings == []


def test_an_unreadable_file_fails_open(tmp_path):
    from overset.pptx import check_pptx

    fake = tmp_path / "not-really.pptx"
    fake.write_text("this is not a presentation")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        report = check_pptx(fake, rendered=False)
    assert report.findings == []
    assert any(issubclass(w.category, Skipped) for w in caught)


def test_a_missing_file_still_raises():
    from overset.pptx import check_pptx

    with pytest.raises(FileNotFoundError):
        check_pptx("does-not-exist.pptx", rendered=False)


# --- pptx: the rendered check, only where LibreOffice exists ----------------


@pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="LibreOffice not installed",
)
def test_text_that_overflows_its_box_lands_off_the_page(tmp_path):
    from pptx.enum.text import MSO_AUTO_SIZE
    from pptx.util import Inches, Pt

    from overset.pptx import check_pptx

    path = tmp_path / "overflowing.pptx"
    pres = pptx_lib.Presentation()
    slide = pres.slides.add_slide(pres.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(0.6))
    frame = box.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.text = "A sentence that keeps going well past the box that holds it. " * 8
    for para in frame.paragraphs:
        for run in para.runs:
            run.font.size = Pt(18)
    pres.save(path)

    report = check_pptx(path, rendered=True)
    off_page = [f for f in report.findings if f.kind == "rendered-off-page"]
    assert off_page, "text spilling past the page bottom must be reported"
    assert "outside the page" in off_page[0].message


# --- html -------------------------------------------------------------------


def _html_report(path: Path) -> Any:
    from overset.html import check_html

    return check_html(
        path,
        width=1200,
        height=675,
        bands=[{"name": "footer", "from": "bottom", "size": 40}],
    )


def test_html_catches_each_kind_of_breakage(broken_html):
    pytest.importorskip("playwright")
    report = _html_report(broken_html)
    if report.skipped:
        pytest.skip(f"browser unavailable: {report.skipped[0]}")
    found = {f.kind for f in report.findings}
    assert found == {"clipped", "off-canvas", "band-overlap", "text-overlap"}


def test_html_ignores_chrome_and_clean_elements(broken_html):
    pytest.importorskip("playwright")
    report = _html_report(broken_html)
    if report.skipped:
        pytest.skip("browser unavailable")
    described = " ".join(f.message for f in report.findings)
    assert "chrome to ignore" not in described, "declared chrome must be exempt"
    assert "perfectly fine line" not in described


def test_html_reports_a_canvas_so_findings_can_be_placed(broken_html):
    pytest.importorskip("playwright")
    report = _html_report(broken_html)
    if report.skipped:
        pytest.skip("browser unavailable")
    assert report.canvas == (1200, 675)


def test_html_fails_open_on_a_missing_browser(monkeypatch, broken_html):
    import overset.html as html_mod

    def explode(*_args, **_kwargs):
        raise RuntimeError("Executable doesn't exist")

    monkeypatch.setattr(html_mod, "check_html", html_mod.check_html)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        report = html_mod.check_html(broken_html)
    assert report.findings == []
    assert caught, "an unavailable browser must warn, not raise"


# --- the visual report ------------------------------------------------------


def test_the_report_page_is_standalone_and_shows_each_finding(broken_deck, tmp_path):
    from overset.pptx import check_pptx

    report = check_pptx(broken_deck, rendered=False)
    out = write_report(report, tmp_path / "r.html", title="broken.pptx")
    page = out.read_text(encoding="utf-8")
    assert "<svg" in page, "each finding should be placed on a slide outline"
    assert "off-slide" in page
    assert "http://" not in page and "https://" not in page, "must be self-contained"


def test_the_report_page_says_when_nothing_was_found(tmp_path):
    from overset.report import Report

    out = write_report(Report(), tmp_path / "clean.html")
    assert "No layout problems found" in out.read_text(encoding="utf-8")
