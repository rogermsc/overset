# overset

[![CI](https://github.com/rogermsc/overset/actions/workflows/ci.yml/badge.svg)](https://github.com/rogermsc/overset/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.14-blue)](https://github.com/rogermsc/overset)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Your deck generator is silently dropping your content.**

Renderers truncate to a layout's capacity. Seven bullets go into a four-slot
layout and three vanish — no error, no warning, no log line. The deck just
quietly says less than you wrote, and nobody finds out until a reader notices
the argument doesn't follow.

Then the parts that *do* render land in the wrong place. Text overflows its box,
slides into the footer, collides with the next element, or runs clean off the
page. Nothing throws about that either.

`overset` — the typographer's word for text that won't fit its frame — finds
both, before anyone reads the deck.

```python
from overset import Layout, assert_fits

LAYOUTS = {"cards": Layout(items="cards", min_items=4, max_items=4)}
assert_fits(slides, LAYOUTS)
```
```
[major] slide s1: layout 'cards' renders 4 cards but the content has 7 --
the last 3 will be dropped at render time with no error. Split the slide or cut 3
```

---

## Baseline-free, and that's the whole point

Every visual regression tool — Percy, Chromatic, BackstopJS, Applitools — diffs
your render against a **known-good snapshot**. That model cannot work for
generated decks: every deck is new, so there is no baseline and never will be.

`overset` judges an artifact on its own terms. *Does this content fit the layout
it was assigned? Did the text land inside the slide?* Those questions have
answers without a "before" to compare against.

## Quickstart

```bash
pip install git+https://github.com/rogermsc/overset   # PyPI release pending
overset check deck.pptx --report report.html
```

```
  [major] slide 2: 'TextBox 1' extends 2.50in past the slide edge -- whatever
          is out there will not be visible or printed
  [minor] slide 1: 'Title 1' is an empty placeholder -- it renders as blank
          space where content was expected

1 major, 2 minor, 0 not checked
```

Exit code is 1 if anything major was found, so it drops straight into CI.
`--json` gives the same report to pipelines in any language. `--report` writes a
standalone page that draws each finding on a scale outline of its slide.

## Three tiers, separated by how certain they can be

**Capacity — no dependencies at all.** Reads the content your generator produced
and tells you what the renderer will do to it. Catches the silent drop *before*
you spend a render, and catches the opposite too:

```python
Layout(items="cards", min_items=4, max_items=4)
```
Over `max_items`, items are dropped. Under `min_items`, the slide renders with
visible holes — **the direction almost nobody checks**, and the reason generated
decks so often look unfinished.

**`.pptx` — exact arithmetic, plus a real render.** `pip install "overset[pptx]"`

Shape positions are precise EMU coordinates, so *off-slide* is arithmetic — no
estimation, no font metrics. Whether **text** fits its box is not computable from
the file, so we don't guess: LibreOffice renders the deck and we read the real
glyph positions. Without LibreOffice that check **skips loudly** instead of
approximating.

**HTML — browser geometry.** `pip install "overset[html]"`

Walks every element in a headless browser: off-canvas, clipped-by-its-own-box,
crossing a reserved band, and text-on-text collision.

## Two rules everything obeys

**Measured-and-wrong fails closed; cannot-measure fails open.** If we looked and
it's broken, it raises. If we couldn't look — no browser, no LibreOffice, an
unreadable file — it warns and passes. A gate that blocks your pipeline over its
own missing dependency gets deleted, and then it guards nothing. (A file you
named that doesn't exist is your typo, and still raises.)

**A check that didn't run says so.** Undeclared layouts, missing renderers, and
unreadable files are all reported. A quiet run never gets mistaken for a clean
one.

## What it doesn't do

- **It doesn't generate decks.** [presenton](https://github.com/presenton/presenton),
  python-pptx, marp and slidev do that; this checks their output.
- **It doesn't diff against a baseline.** That's Percy and Chromatic's job, and
  it's exactly what generated content can't use.
- **It doesn't auto-fix.** Silently rewriting a deck to make it fit is how you
  lose a user's content — the failure mode this exists to expose.
- **It doesn't judge design.** Whether a slide is *good* is not measurable here.
  Whether its content survived the render is.

### Known limits

The pptx render check measures **the LibreOffice render**. That's what almost
every automated PDF and thumbnail export runs on, so it's the render most decks
are consumed through — but PowerPoint's own engine can differ for unusual type
sizes. Across 212 slides of human-approved generated decks it flagged 1.9%, all
of them one template's oversized decorative numeral. The finding says which
renderer it measured, so you can judge.

## More

- [Reference and tuning](docs/README.md)
- [Contributing](CONTRIBUTING.md) — the bar for a new check
- [Changelog](CHANGELOG.md)

MIT.
