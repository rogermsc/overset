# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [SemVer](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-08-03

First release. Baseline-free layout validation for generated decks.

### Added

- **Capacity tier** (`overset.contract`, no dependencies) — `Layout` declares
  what a layout can draw; `check_deck` / `assert_fits` report what the renderer
  will do to your content. Catches over-capacity **silent drops**, under-capacity
  **sparse** slides, missing required fields, and per-field character budgets.
- **`.pptx` tier** (`overset[pptx]`) — exact off-slide arithmetic, untouched
  placeholders, and leftover template prompt text; plus rendered glyph positions
  via LibreOffice to catch text that lands outside the page.
- **HTML tier** (`overset[html]`) — browser geometry for off-canvas, clipped,
  band-crossing and text-on-text findings.
- `overset check <deck>` with `--json` and `--report out.html`, the latter
  drawing every finding on a scale outline of its slide.

### Notes

- Deliberately **no shape-box overlap check for pptx**. A pptx text box is
  authored at whatever size it was dragged to and is routinely far taller than
  its text, so box overlap flagged every title slide in a real deck and was
  wrong every time. Only rendered glyph positions can answer that question.
- Every check fails **closed** on a measured defect and **open** on its own
  missing dependency, and always says which happened.

[Unreleased]: https://github.com/rogermsc/overset/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/rogermsc/overset/releases/tag/v0.1.0
