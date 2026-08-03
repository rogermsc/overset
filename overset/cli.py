"""`overset check <deck>` -- run the checks that apply to one deck.

Dispatches on what you handed it. Anything that could not be checked is said
out loud, so a quiet run never gets mistaken for a clean one.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path

from .report import MAJOR, Report, Skipped
from .visual import write_report


def _contract_report(deck: Path, layouts_path: Path) -> Report:
    """Capacity checks, driven by a JSON deck and a JSON layout declaration.

    The library API takes real objects; this is the file-based door into the
    same checks so the capacity tier is usable without writing Python.
    """
    from .contract import Layout, check_deck

    spec = json.loads(layouts_path.read_text(encoding="utf-8"))
    layouts = {
        name: Layout(
            items=cfg.get("items"),
            max_items=cfg.get("max_items"),
            min_items=cfg.get("min_items"),
            sides=tuple(cfg.get("sides", ())),
            requires=tuple(cfg.get("requires", ())),
            max_chars=cfg.get("max_chars", {}),
        )
        for name, cfg in spec.items()
    }
    content = json.loads(deck.read_text(encoding="utf-8"))
    slides = content["slides"] if isinstance(content, dict) else content
    return check_deck(slides, layouts, id_key="id")


def _run(args: argparse.Namespace) -> Report:
    deck = Path(args.deck)
    suffix = deck.suffix.lower()

    if suffix == ".pptx":
        from .pptx import check_pptx

        return check_pptx(deck, rendered=not args.no_render)

    if suffix in {".html", ".htm"} or str(deck).startswith(("http://", "https://")):
        from .html import check_html

        bands = json.loads(args.bands) if args.bands else []
        return check_html(deck, slide_selector=args.slide_selector, bands=bands)

    if suffix == ".json":
        if not args.layouts:
            raise SystemExit(
                "a JSON deck needs --layouts pointing at your layout declaration "
                "(there is no way to know a layout's capacity without being told)"
            )
        return _contract_report(deck, Path(args.layouts))

    raise SystemExit(
        f"don't know how to check {suffix or deck.name!r}; expected .pptx, .html, "
        f"or a .json deck with --layouts"
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="overset",
        description="Find layout problems in a generated deck, without a baseline.",
    )
    parser.add_argument("command", choices=["check"])
    parser.add_argument("deck", help=".pptx, .html, a URL, or a .json deck")
    parser.add_argument(
        "--layouts", help="JSON layout declaration, for checking a .json deck"
    )
    parser.add_argument(
        "--report",
        metavar="OUT.html",
        help="write a visual report showing each finding",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="pptx only: skip the LibreOffice pass and run just the exact checks",
    )
    parser.add_argument("--slide-selector", default=".slide", help="html only")
    parser.add_argument(
        "--bands",
        help="html only: reserved strips as JSON, e.g. "
        '[{"name":"footer","from":"bottom","size":80}]',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", Skipped)
        report = _run(args)
    for warning in caught:
        if issubclass(warning.category, Skipped):
            report.skipped.append(str(warning.message))

    if args.report:
        write_report(report, args.report, title=Path(args.deck).name)

    majors = sum(1 for f in report.findings if f.severity == MAJOR)
    minors = len(report.findings) - majors

    if args.json:
        print(json.dumps(report.as_dict()))
    else:
        for finding in report.findings:
            print(f"  {finding}")
        for reason in report.skipped:
            print(f"  SKIP  {reason}")
        if not report.findings:
            print("  no layout problems found")
        print(f"\n{majors} major, {minors} minor, {len(report.skipped)} not checked")
        if args.report:
            print(f"report written to {args.report}")

    return 1 if majors else 0


if __name__ == "__main__":
    sys.exit(main())
