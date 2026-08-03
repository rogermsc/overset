"""Capacity checks that run before anything is rendered.

No dependencies, no browser, no file I/O -- this reads the content your
generator produced and tells you what the renderer is going to do to it.

The defect this exists for: **renderers truncate silently.** A layout that draws
four cards, handed seven, draws four. It does not warn, it does not error, the
deck simply says less than you wrote. Nobody finds out until a reader notices the
argument doesn't follow.

The inverse is just as real and almost nobody checks it: four slots given two
items renders a half-empty slide. That is the "why does this deck look
unfinished" complaint, and it is detectable from the content alone.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from .report import MAJOR, MINOR, Finding, Overset, Report


@dataclass(frozen=True)
class Layout:
    """What one of your layouts can actually draw.

    You declare this once per layout, from what your renderer really does --
    read the `.slice()` / `[:n]` in your own template code, not the design intent.

        LAYOUTS = {
            "num-cards": Layout(items="cards", min_items=4, max_items=4),
            "compare":   Layout(items="points", sides=("left", "right"), min_items=3),
            "quote":     Layout(requires=("quote", "attribution")),
        }
    """

    items: str | None = None
    """Field holding the repeated items, e.g. `"cards"`."""

    max_items: int | None = None
    """How many the renderer draws. More than this is silently dropped."""

    min_items: int | None = None
    """Fewer than this renders visibly sparse."""

    sides: tuple[str, ...] = ()
    """Two-column layouts: item limits apply per side, e.g. `("left", "right")`."""

    requires: tuple[str, ...] = ()
    """Fields the renderer needs. Absent or empty is a hole in the slide."""

    max_chars: Mapping[str, int] = field(default_factory=dict)
    """Per-field character budgets, e.g. `{"title": 60}`."""

    def __post_init__(self) -> None:
        if (
            self.max_items is not None
            and self.min_items is not None
            and self.min_items > self.max_items
        ):
            raise ValueError(
                f"min_items ({self.min_items}) exceeds max_items "
                f"({self.max_items}) -- no content could ever satisfy this layout"
            )
        if self.sides and not self.items:
            raise ValueError("sides= needs items= to say what is being counted")


def _count(container: object) -> int | None:
    """Number of items, or None when the field is absent or not a sequence."""
    if container is None:
        return None
    if isinstance(container, str) or not isinstance(container, Sequence):
        return None
    return len(container)


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str | list | dict | tuple) and not value)


def _check_count(
    n: int, layout: Layout, name: str, where: str, slide_id: str
) -> list[Finding]:
    findings = []
    if layout.max_items is not None and n > layout.max_items:
        dropped = n - layout.max_items
        findings.append(
            Finding(
                MAJOR,
                "silent-drop",
                f"layout {name!r} renders {layout.max_items} {where} but the "
                f"content has {n} -- the last {dropped} will be dropped at render "
                f"time with no error. Split the slide or cut {dropped}",
                slide_id,
            )
        )
    if layout.min_items is not None and n < layout.min_items:
        findings.append(
            Finding(
                MINOR,
                "sparse",
                f"layout {name!r} is built for {layout.min_items} {where} but the "
                f"content has {n} -- it will render with visible empty space where "
                f"the missing {layout.min_items - n} would go",
                slide_id,
            )
        )
    return findings


def check_slide(
    slide: Mapping[str, object],
    layouts: Mapping[str, Layout],
    *,
    layout_key: str = "layout",
    id_key: str | None = None,
) -> list[Finding]:
    """Check one slide's content against its declared layout.

    `slide` is whatever dict your generator produced. `layout_key` names the
    field holding the layout name; `id_key` names a field to use in messages.
    """
    slide_id = str(slide.get(id_key, "")) if id_key else ""
    name = slide.get(layout_key)
    if not isinstance(name, str):
        return [
            Finding(
                MAJOR,
                "no-layout",
                f"slide has no {layout_key!r} field, so there is no contract to "
                f"check it against",
                slide_id,
            )
        ]
    layout = layouts.get(name)
    if layout is None:
        # Not a defect in the deck -- a gap in the declared contract. Say so
        # rather than passing silently, which would look like a clean slide.
        return [
            Finding(
                MINOR,
                "unknown-layout",
                f"layout {name!r} is not declared, so this slide was not checked",
                slide_id,
            )
        ]

    findings: list[Finding] = []

    if layout.items:
        if layout.sides:
            for side in layout.sides:
                container = slide.get(side)
                nested = (
                    container.get(layout.items)
                    if isinstance(container, Mapping)
                    else None
                )
                n = _count(nested)
                if n is None:
                    findings.append(
                        Finding(
                            MAJOR,
                            "missing-items",
                            f"layout {name!r} expects {layout.items!r} under "
                            f"{side!r} and found none -- that side renders empty",
                            slide_id,
                        )
                    )
                else:
                    findings += _check_count(
                        n, layout, name, f"{layout.items} on the {side}", slide_id
                    )
        else:
            n = _count(slide.get(layout.items))
            if n is None:
                findings.append(
                    Finding(
                        MAJOR,
                        "missing-items",
                        f"layout {name!r} renders a list of {layout.items!r} and "
                        f"the content has none -- the slide body renders empty",
                        slide_id,
                    )
                )
            else:
                findings += _check_count(n, layout, name, layout.items, slide_id)

    for required in layout.requires:
        if _blank(slide.get(required)):
            findings.append(
                Finding(
                    MAJOR,
                    "missing-field",
                    f"layout {name!r} renders {required!r} and the content has "
                    f"none -- that region of the slide renders blank",
                    slide_id,
                )
            )

    for field_name, budget in layout.max_chars.items():
        value = slide.get(field_name)
        if isinstance(value, str) and len(value) > budget:
            findings.append(
                Finding(
                    MINOR,
                    "over-budget",
                    f"{field_name!r} is {len(value)} characters against a budget of "
                    f"{budget} -- expect it to wrap or be clipped",
                    slide_id,
                )
            )

    return findings


def check_deck(
    slides: Iterable[Mapping[str, object]],
    layouts: Mapping[str, Layout],
    *,
    layout_key: str = "layout",
    id_key: str | None = None,
) -> Report:
    """Check every slide. Returns a `Report` rather than raising."""
    report = Report()
    for position, slide in enumerate(slides, 1):
        found = check_slide(slide, layouts, layout_key=layout_key, id_key=id_key)
        # Fall back to the ordinal when the caller gave us no id field, so a
        # finding can always be traced to a slide.
        report.add(
            *(
                f if f.slide else Finding(f.severity, f.kind, f.message, str(position))
                for f in found
            )
        )
    return report


def assert_fits(
    slides: Iterable[Mapping[str, object]],
    layouts: Mapping[str, Layout],
    *,
    layout_key: str = "layout",
    id_key: str | None = None,
) -> Report:
    """Raise `Overset` if any slide's content will not survive the render.

    The assertion form, for use in a test. Minor findings (sparse slides, over
    budget titles) do not raise -- read the returned `Report` for those.
    """
    report = check_deck(slides, layouts, layout_key=layout_key, id_key=id_key)
    report.raise_if_blocking()
    return report


__all__ = ["Layout", "Overset", "assert_fits", "check_deck", "check_slide"]
