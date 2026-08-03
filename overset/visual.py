"""A single self-contained HTML page showing where each finding is.

A layout problem described in prose is hard to act on; the reader still has to
open the deck and hunt. Drawing the offending box on a scale outline of the
slide turns "slide 25 has 2 words off the page" into something you understand at
a glance -- and into something worth screenshotting.

No dependencies, no assets, no network: one file you can email.
"""

from __future__ import annotations

import html as _html
from pathlib import Path

from .report import MAJOR, Report

_PAGE = """<!doctype html>
<meta charset="utf-8">
<title>overset — {title}</title>
<style>
 :root {{ color-scheme: light dark; --major:#c0392b; --minor:#b7791f; --line:#8883; }}
 body {{ font:15px/1.55 ui-sans-serif,system-ui,sans-serif; margin:0; padding:2.5rem 1.5rem;
        max-width:64rem; margin-inline:auto; }}
 h1 {{ font-size:1.4rem; margin:0 0 .25rem; }}
 .sub {{ opacity:.65; margin:0 0 2rem; }}
 .tally b {{ font-size:1.6rem; }}
 .tally span {{ margin-right:2rem; }}
 .f {{ display:grid; grid-template-columns:200px 1fr; gap:1.25rem; align-items:start;
       padding:1.1rem 0; border-top:1px solid var(--line); }}
 .kind {{ font-weight:650; }}
 .major .kind {{ color:var(--major); }} .minor .kind {{ color:var(--minor); }}
 .where {{ opacity:.6; font-size:.85rem; }}
 svg {{ width:200px; height:auto; border:1px solid var(--line); border-radius:3px; display:block; }}
 .clean {{ padding:3rem 0; opacity:.7; }}
 .skips {{ margin-top:2.5rem; padding-top:1rem; border-top:1px solid var(--line);
           opacity:.7; font-size:.9rem; }}
</style>
<h1>{title}</h1>
<p class="sub">{subtitle}</p>
<p class="tally">{tally}</p>
{body}
{skips}
"""


def _diagram(
    box: tuple[float, float, float, float] | None,
    canvas: tuple[float, float] | None,
    severity: str,
) -> str:
    """A scale outline of the slide with the finding drawn on it."""
    width, height = canvas or (1920.0, 1080.0)
    if not box:
        return f'<svg viewBox="0 0 {width:.0f} {height:.0f}"></svg>'
    left, top, right, bottom = box
    colour = "#c0392b" if severity == MAJOR else "#b7791f"
    # Findings routinely sit outside the slide -- that is the whole point -- so
    # the viewBox is widened to keep them visible rather than clipping them.
    pad_x = max(0.0, right - width, -left)
    pad_y = max(0.0, bottom - height, -top)
    view = (
        f"{-pad_y - 4:.0f} {-pad_y - 4:.0f} "
        f"{width + 2 * pad_x + 8:.0f} {height + 2 * pad_y + 8:.0f}"
    )
    return (
        f'<svg viewBox="{view}">'
        f'<rect x="0" y="0" width="{width:.0f}" height="{height:.0f}" '
        f'fill="none" stroke="#8886" stroke-width="4"/>'
        f'<rect x="{left:.0f}" y="{top:.0f}" width="{max(right - left, 6):.0f}" '
        f'height="{max(bottom - top, 6):.0f}" fill="{colour}22" '
        f'stroke="{colour}" stroke-width="5"/></svg>'
    )


def write_report(
    report: Report, path: str | Path, *, title: str = "layout report"
) -> Path:
    """Write the findings to a standalone HTML page. Returns the path."""
    majors = sum(1 for f in report.findings if f.severity == MAJOR)
    minors = len(report.findings) - majors

    if report.findings:
        rows = "\n".join(
            f'<div class="f {f.severity}">{_diagram(f.box, report.canvas, f.severity)}'
            f'<div><div class="kind">{_html.escape(f.kind)}</div>'
            f'<div class="where">slide {_html.escape(f.slide or "?")}</div>'
            f"<p>{_html.escape(f.message)}</p></div></div>"
            for f in sorted(
                report.findings,
                key=lambda f: (
                    f.severity != MAJOR,
                    int(f.slide) if f.slide.isdigit() else 0,
                ),
            )
        )
    else:
        rows = '<p class="clean">No layout problems found.</p>'

    skips = ""
    if report.skipped:
        items = "".join(f"<li>{_html.escape(s)}</li>" for s in report.skipped)
        skips = f'<div class="skips"><b>Not checked</b><ul>{items}</ul></div>'

    out = Path(path)
    out.write_text(
        _PAGE.format(
            title=_html.escape(title),
            subtitle="Layout problems found without a baseline — each judged on its own terms.",
            tally=(
                f"<span><b>{majors}</b> major</span><span><b>{minors}</b> minor</span>"
            ),
            body=rows,
            skips=skips,
        ),
        encoding="utf-8",
    )
    return out


__all__ = ["write_report"]
