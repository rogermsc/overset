"""Findings, and the two rules every check obeys.

Carried over deliberately from silentfail, because they are what makes a QA tool
worth trusting:

1. **The message is a bug report.** Every finding names the measured value, the
   threshold it broke, and what a viewer would actually see. The text is the
   deliverable -- someone should be able to paste it into an issue unedited.

2. **Measured-and-wrong fails closed; cannot-measure fails open.** If we looked
   and it is broken, raise. If we could not look -- no Playwright, no
   LibreOffice, an unreadable file -- warn and pass. A gate that blocks a
   pipeline over its own missing dependency gets deleted, and then it guards
   nothing. A file you named that does not exist is your typo, and still raises.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from pathlib import Path

MAJOR = "major"
MINOR = "minor"


class Overset(AssertionError):
    """A layout defect that would not otherwise have thrown.

    Subclasses ``AssertionError`` so pytest reports it like any other failed
    assertion, while callers who want to catch only these still can.
    """


class Skipped(UserWarning):
    """A check could not run. Warned, never raised -- see rule 2."""


def skip(reason: str) -> None:
    """Fail open: this check could not run, so it does not get a vote."""
    warnings.warn(reason, Skipped, stacklevel=3)


def existing(path: str | Path) -> Path:
    """Resolve `path`, raising if it is missing."""
    resolved = Path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"no such file: {resolved}")
    return resolved


@dataclass(frozen=True)
class Finding:
    """One defect, on one slide.

    `kind` is a stable machine-readable slug so pipelines can filter (a CI job
    might block on `silent-drop` but only warn on `text-overlap`). `message` is
    the human half and carries the numbers.
    """

    severity: str
    kind: str
    message: str
    slide: str = ""
    box: tuple[float, float, float, float] | None = None
    """`(left, top, right, bottom)` in render pixels, when the check measured
    geometry. Drives the boxes in `--report`; None for contract findings, which
    are detected before anything has a position."""

    def __str__(self) -> str:
        where = f"slide {self.slide}: " if self.slide else ""
        return f"[{self.severity}] {where}{self.message}"

    @property
    def blocking(self) -> bool:
        return self.severity == MAJOR

    def as_dict(self) -> dict[str, object]:
        """Stable wire shape. These keys are a contract -- pipelines parse them."""
        return {
            "severity": self.severity,
            "kind": self.kind,
            "message": self.message,
            "slide": self.slide,
            "box": list(self.box) if self.box else None,
        }


@dataclass
class Report:
    """Every finding across a deck, plus what could not be checked."""

    findings: list[Finding] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    canvas: tuple[float, float] | None = None
    """Slide dimensions the `box` coordinates are expressed in, so a report can
    place a finding without guessing the units (px for HTML, points for pptx)."""

    def add(self, *findings: Finding) -> None:
        self.findings.extend(findings)

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.blocking]

    def __bool__(self) -> bool:
        """Truthy when something was found. `if report:` reads correctly."""
        return bool(self.findings)

    def raise_if_blocking(self) -> None:
        """Turn the report into an assertion, for use inside a test."""
        blocking = self.blocking
        if not blocking:
            return
        head = str(blocking[0])
        more = f" (+{len(blocking) - 1} more)" if len(blocking) > 1 else ""
        raise Overset(f"{head}{more}")

    def as_dict(self) -> dict[str, object]:
        return {
            "findings": [f.as_dict() for f in self.findings],
            "skipped": self.skipped,
            "major": sum(1 for f in self.findings if f.severity == MAJOR),
            "minor": sum(1 for f in self.findings if f.severity == MINOR),
        }
