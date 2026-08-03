"""Geometry checks against rendered HTML.

Ported from a validator that ran over roughly 2,600 generated slides in
production. The idea -- walk every element and compare bounding boxes -- is
obvious. What is not obvious, and what that mileage bought, is the list of
things you must *not* flag:

* Wait for `document.fonts.ready`. Measure before the webfont lands and every
  text box is the wrong size, so every slide looks broken.
* Skip design chrome. A rotated side-tag or a branded footer is *meant* to sit
  in the margin.
* Skip rotated elements. Their axis-aligned bounding box does not describe
  where they visually are, so the arithmetic is meaningless.
* Allow a few pixels of tolerance. Sub-pixel layout and antialiasing produce
  overlaps of half a pixel constantly.
* Skip ancestor/descendant pairs. A container always "overlaps" its own text.
* Only compare leaf text nodes. A wrapper's box covers all its children.

Miss any one of those and the tool reports dozens of findings per deck, the
user stops reading them, and it may as well not exist.

    pip install "overset[html]"
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .report import MAJOR, MINOR, Finding, Report, existing, skip

DEFAULT_CHROME = (
    ".chrome, [data-chrome], [data-region='chrome'], "
    "[data-region='header'], [data-region='footer'], "
    "header, footer, .slide__footer, .slide__head"
)

# The scan runs inside the page: one pass to collect boxes, one to compare them.
_SCAN = """
({ tolerance, chrome, slideSelector, bands }) => {
  const out = [];
  const roots = slideSelector ? [...document.querySelectorAll(slideSelector)] : [];
  const slides = roots.length ? roots : [document.body];

  const isLeafText = (el) => {
    const t = el.textContent?.trim();
    if (!t) return false;
    // Only count a node when it owns text directly; a wrapper's box spans all
    // of its children and would collide with every one of them.
    return [...el.childNodes].some(n => n.nodeType === Node.TEXT_NODE && n.textContent?.trim());
  };
  const describe = (el) => {
    const id = el.id ? `#${el.id}` : '';
    const cls = typeof el.className === 'string' && el.className
      ? '.' + el.className.split(/\\s+/).filter(Boolean).slice(0, 2).join('.') : '';
    return `${el.tagName.toLowerCase()}${id}${cls} "${(el.textContent || '').trim().slice(0, 48)}"`;
  };

  slides.forEach((slide, index) => {
    const frame = slide.getBoundingClientRect();
    const findings = [];
    const texts = [];

    for (const el of slide.querySelectorAll('*')) {
      if (chrome && (el.matches(chrome) || el.closest(chrome))) continue;
      const style = getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden') continue;
      if (parseFloat(style.opacity) === 0) continue;
      // A rotated box's axis-aligned rect does not describe where it looks.
      if (style.transform && style.transform !== 'none' && /rotate|matrix/.test(style.transform)) continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;

      if (r.right > frame.right + tolerance || r.bottom > frame.bottom + tolerance ||
          r.left < frame.left - tolerance || r.top < frame.top - tolerance) {
        const over = Math.max(r.right - frame.right, r.bottom - frame.bottom,
                              frame.left - r.left, frame.top - r.top);
        findings.push({ kind: 'off-canvas', severity: 'major', over: Math.round(over),
          what: describe(el),
          box: [r.left - frame.left, r.top - frame.top, r.right - frame.left, r.bottom - frame.top] });
      }

      // Clipped by its own container: the content is taller than the box that
      // holds it, so the tail is simply not drawn.
      if (isLeafText(el) && el.scrollHeight > el.clientHeight + tolerance && style.overflow !== 'visible') {
        findings.push({ kind: 'clipped', severity: 'major',
          over: el.scrollHeight - el.clientHeight, what: describe(el),
          box: [r.left - frame.left, r.top - frame.top, r.right - frame.left, r.bottom - frame.top] });
      }

      for (const band of bands) {
        const y = band.from === 'bottom' ? frame.bottom - band.size : frame.top + band.size;
        const crosses = band.from === 'bottom'
          ? (r.bottom > y + tolerance && r.top < y - tolerance)
          : (r.top < y - tolerance && r.bottom > y + tolerance);
        if (isLeafText(el) && crosses) {
          findings.push({ kind: 'band-overlap', severity: 'major', band: band.name,
            over: 0, what: describe(el),
            box: [r.left - frame.left, r.top - frame.top, r.right - frame.left, r.bottom - frame.top] });
        }
      }

      if (isLeafText(el)) texts.push({ el, r });
    }

    for (let i = 0; i < texts.length; i++) {
      for (let j = i + 1; j < texts.length; j++) {
        const a = texts[i], b = texts[j];
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
        const ox = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
        const oy = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
        if (ox <= tolerance || oy <= tolerance) continue;
        const smaller = Math.min(a.r.width * a.r.height, b.r.width * b.r.height);
        if (!smaller) continue;
        const frac = (ox * oy) / smaller;
        if (frac > 0.2) {
          findings.push({ kind: 'text-overlap', severity: 'minor', over: Math.round(frac * 100),
            what: `${describe(a.el)} over ${describe(b.el)}`,
            box: [Math.min(a.r.left, b.r.left) - frame.left, Math.min(a.r.top, b.r.top) - frame.top,
                  Math.max(a.r.right, b.r.right) - frame.left, Math.max(a.r.bottom, b.r.bottom) - frame.top] });
        }
      }
    }
    out.push({ index: index + 1, findings, frame: [frame.width, frame.height] });
  });
  return out;
}
"""

_MESSAGES = {
    "off-canvas": "{what} extends {over}px past the slide edge -- it is cut off",
    "clipped": (
        "{what} is {over}px taller than the box holding it -- the overflow is "
        "not drawn, so that text is silently missing"
    ),
    "band-overlap": "{what} crosses into the {band} band -- it collides with the chrome",
    "text-overlap": "{what} -- they overlap by {over}% and the text collides",
}


def check_html(
    source: str | Path,
    *,
    width: int = 1920,
    height: int = 1080,
    slide_selector: str | None = ".slide",
    chrome_selector: str | None = DEFAULT_CHROME,
    tolerance: int = 8,
    bands: Sequence[dict[str, object]] = (),
) -> Report:
    """Render `source` and measure where everything landed.

    `source` is a path to an HTML file or a URL. `slide_selector` picks the
    slide frames within it; if nothing matches, the whole body is treated as one
    slide. `bands` declares reserved strips, e.g.
    `[{"name": "footer", "from": "bottom", "size": 80}]`.
    """
    report = Report()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        skip('html checks need the extra -- pip install "overset[html]"')
        report.skipped.append("playwright not installed")
        return report

    url = str(source)
    if not url.startswith(("http://", "https://", "file://")):
        url = existing(source).resolve().as_uri()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": width, "height": height})
            try:
                page.goto(url, wait_until="load")
                # Measuring before the webfont lands makes every text box the
                # wrong size. This one line is the difference between a useful
                # report and a hundred phantom findings.
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(200)
                slides = page.evaluate(
                    _SCAN,
                    {
                        "tolerance": tolerance,
                        "chrome": chrome_selector,
                        "slideSelector": slide_selector,
                        "bands": list(bands),
                    },
                )
            finally:
                browser.close()
    except Exception as exc:
        skip(f"html: could not render {source} ({exc})")
        report.skipped.append(str(exc))
        return report

    if slides:
        report.canvas = tuple(slides[0]["frame"])
    for slide in slides:
        for raw in slide["findings"]:
            template = _MESSAGES[raw["kind"]]
            report.add(
                Finding(
                    MAJOR if raw["severity"] == "major" else MINOR,
                    raw["kind"],
                    template.format(**raw),
                    str(slide["index"]),
                    tuple(raw["box"]),
                )
            )
    return report


__all__ = ["DEFAULT_CHROME", "check_html"]
