"""overset -- baseline-free layout validation for generated decks.

*Overset* is the typography term for text that will not fit its frame.

Your deck generator is silently dropping your content. Renderers truncate to a
layout's capacity: seven bullets go into a four-slot layout and three vanish.
Nothing throws. The deck just quietly says less than you wrote. Then the parts
that do render land in the wrong place -- off the edge, under the footer, on top
of each other -- and nothing throws about that either.

    from overset import Layout, assert_fits

    LAYOUTS = {"cards": Layout(items="cards", min_items=4, max_items=4)}
    assert_fits(slides, LAYOUTS)          # before you render: what will break
    check_pptx("deck.pptx")               # after: what actually did

**Baseline-free, and that is the point.** Every visual regression tool -- Percy,
Chromatic, BackstopJS -- diffs your render against a known-good snapshot. A
generated deck has no known-good snapshot; it has never existed before. These
checks judge an artifact on its own terms instead of against its own past.

Three tiers, deliberately separated by how certain they can be:

* `overset.contract` -- capacity, before rendering. No dependencies at all.
* `overset.pptx` -- exact shape arithmetic, plus real glyph positions from a
  LibreOffice render. `pip install "overset[pptx]"`
* `overset.html` -- browser geometry over a rendered deck.
  `pip install "overset[html]"`

Everything fails **closed** on a measured defect and **open** on its own missing
dependency, and always says which of the two happened.
"""

from .contract import Layout, assert_fits, check_deck, check_slide
from .report import Finding, Overset, Report, Skipped

__version__ = "0.1.0"

__all__ = [
    "Finding",
    "Layout",
    "Overset",
    "Report",
    "Skipped",
    "assert_fits",
    "check_deck",
    "check_html",
    "check_pptx",
    "check_slide",
]


def __getattr__(name: str) -> object:
    """Expose the optional tiers lazily.

    `check_pptx` and `check_html` need extras. Importing them eagerly would make
    `import overset` fail for someone who only wants the dependency-free
    capacity checks -- so they are resolved on first use instead.
    """
    if name == "check_pptx":
        from .pptx import check_pptx

        return check_pptx
    if name == "check_html":
        from .html import check_html

        return check_html
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
