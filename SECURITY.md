# Security

## Reporting

Use [GitHub's private advisory form](https://github.com/rogermsc/overset/security/advisories/new).
Please don't open a public issue for anything exploitable.

## What this does with your deck

- **Everything runs locally.** No network calls, no telemetry, no analytics, no
  API keys. The capacity tier is pure computation; the other two shell out to a
  headless browser and to LibreOffice on your machine.
- **The HTML tier opens your deck in a browser.** It loads whatever the page
  loads, including any remote fonts, images or scripts that page references. If
  you are checking untrusted HTML, treat it as you would any untrusted page.
- **The pptx tier writes a temporary PDF** into a `tempfile.TemporaryDirectory`
  that is removed when the check finishes.
- **Findings quote your content.** Slide text appears in messages, in `--json`,
  and in `--report` pages, which end up in CI logs. If your decks are sensitive,
  treat that output accordingly.

## Subprocess handling

Paths are passed to LibreOffice as argument-vector elements, never through a
shell, so a filename containing shell metacharacters is not interpreted. The
binary is resolved from `PATH` via `shutil.which`.
