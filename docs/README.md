# Reference

One page. For *why* each check exists, see the [README](../README.md).

## Declaring a layout

Write the contract from what your renderer **actually does** — the `.slice()` or
`[:n]` in your own template code, not the design intent. A layout that draws four
cards but was meant to draw six should be declared as four; four is what your
readers will get.

```python
from overset import Layout, assert_fits, check_deck

LAYOUTS = {
    "num-cards": Layout(items="cards", min_items=4, max_items=4),
    "compare": Layout(items="points", sides=("left", "right"), min_items=3),
    "quote": Layout(requires=("quote", "attribution"), max_chars={"quote": 180}),
}

assert_fits(slides, LAYOUTS, id_key="id")  # raises on major
report = check_deck(slides, LAYOUTS)  # or collect and decide yourself
```

| Field | Meaning |
|---|---|
| `items` | Field holding the repeated items, e.g. `"cards"` |
| `max_items` | How many the renderer draws. More than this is **silently dropped** |
| `min_items` | Fewer than this renders visibly sparse |
| `sides` | Two-column layouts: limits apply per side, e.g. `("left", "right")` |
| `requires` | Fields the renderer needs; absent or empty is a hole |
| `max_chars` | Per-field character budgets, e.g. `{"title": 60}` |

`min_items` and `max_items` are independent. Setting only `max_items` catches
dropped content; setting only `min_items` catches half-empty slides. Setting both
equal — as above — says "this layout draws exactly four, always".

An undeclared layout produces an `unknown-layout` finding rather than silence,
because silence would look exactly like a clean slide.

## Severity

`major` raises from `assert_fits` and exits the CLI non-zero. `minor` is
reported but does not block: a sparse slide is ugly, a dropped paragraph is
broken, and conflating them trains people to ignore both.

| Kind | Severity | Tier |
|---|---|---|
| `silent-drop` | major | capacity |
| `missing-items`, `missing-field`, `no-layout` | major | capacity |
| `sparse`, `over-budget`, `unknown-layout` | minor | capacity |
| `off-slide`, `placeholder-text` | major | pptx (exact) |
| `empty-placeholder` | minor | pptx (exact) |
| `rendered-off-page`, `render-slide-count` | major | pptx (rendered) |
| `off-canvas`, `clipped`, `band-overlap` | major | html |
| `text-overlap` | minor | html |

## `.pptx`

```python
from overset import check_pptx

check_pptx("deck.pptx")  # exact checks + LibreOffice render
check_pptx("deck.pptx", rendered=False)  # instant: arithmetic only
```

`rendered=False` is the fast path — no subprocess, milliseconds per deck. The
rendered pass costs roughly ten seconds per deck and needs `soffice` on `PATH`.

**What it measures.** Shape geometry is exact. Text placement comes from the
LibreOffice render, and the finding says so — PowerPoint's own layout engine can
differ for very large or unusual type. There is deliberately no shape-box overlap
check; see the README's *Known limits* and the note in `overset/pptx.py`.

## HTML

```python
from overset import check_html

check_html(
    "deck.html",
    width=1920,
    height=1080,
    slide_selector=".slide",
    bands=[{"name": "footer", "from": "bottom", "size": 80}],
)
```

| Argument | Notes |
|---|---|
| `slide_selector` | Picks slide frames. If nothing matches, the body is one slide |
| `chrome_selector` | Elements exempt from checks — headers, footers, side tags |
| `bands` | Reserved strips text must not cross; `from` is `"top"` or `"bottom"` |
| `tolerance` | Pixels of slack, default 8. Raise it if sub-pixel layout is noisy |

**Chrome matters.** A branded footer is *meant* to sit in the margin. If your
deck's furniture isn't matched by the default selector, pass your own — otherwise
every slide reports its own footer.

## Turning skips into failures

Skips are warnings, so you can escalate them where you want to be strict:

```python
import warnings
from overset import Skipped

warnings.simplefilter("error", Skipped)
```

## Visual report

```bash
overset check deck.pptx --report report.html
```

A standalone page — no assets, no network — with every finding drawn on a scale
outline of its slide. The viewBox widens to keep off-slide findings visible
rather than clipping the thing you are trying to see.
