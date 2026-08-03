# Contributing

## Setup

```bash
git clone https://github.com/rogermsc/overset
cd overset
pip install -e ".[dev]"
python -m playwright install chromium   # for the HTML tier
```

LibreOffice is optional. Without it the pptx render tests skip rather than fail —
the library's own fail-open rule, applied to its test suite.

## The gate

```bash
ruff check . && ruff format --check .
mypy
pytest -q --cov --cov-fail-under=80
```

## What a good change looks like

**A new check must be demonstrated in both directions.** Show it firing on a
deliberately broken fixture *and* staying silent on a real, human-approved deck.
A check that only ever passes is indistinguishable from no check; one that fires
on good decks is worse than none, because people learn to ignore the output.

**Never report an inference as a measurement.** The rule that shaped this
codebase: pptx shape boxes are exact, so box overlap is exact arithmetic — but
the *conclusion* "the text will collide" does not follow, because a text box is
routinely far larger than its text. That check was written, tested against real
decks, found wrong on every title slide, and deleted. If the honest version needs
a renderer, put it in the rendered tier or leave it out.

**Respect the fail-open line.** Measured and wrong → raise. Could not measure —
no browser, no LibreOffice, an unreadable file → `skip()` and pass. A missing
file is the caller's typo and still raises.

**The message is the product.** Name the measured value, the threshold, and the
consequence a reader would see. `"layout 'cards' renders 4 cards but the content
has 7 — the last 3 will be dropped at render time with no error"` is the bar.
`"capacity exceeded"` is not.

**Say which renderer you measured.** Findings from the pptx tier come from a
LibreOffice render, and the message says so. Any future renderer gets the same
treatment.

## Platforms

CI runs Linux on Python 3.10–3.14. macOS is the primary development platform.
Windows is untested — reports welcome.
