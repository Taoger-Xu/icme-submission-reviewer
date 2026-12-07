---
name: icme-submission-reviewer
description: "Fit, typeset, anonymize, and fact-check a LaTeX manuscript for IEEE ICME 2027 (6-page all-inclusive regular/special-session limit or 2-page demo limit on ieeeconf.cls v1.1) through measured layout changes."
---

# ICME 2027 paper condensation & compliance

Use the user's target track (`regular` / `special-session` = 6 pages all-inclusive, double-blind; `demo` = 2 pages all-inclusive, single-blind; `rebuttal` = 1 page) and the official IEEE SPS template (`ieeeconf.cls` v1.1) to establish page limits, typography (`10pt` body, `8pt` captions/tables/footnotes/references), and double-blind requirements.

Default strictly to layout changes that preserve the author's prose, numerical results, citations, and figure/table content. A request to condense or format a manuscript does **not** authorize deleting words, cutting metrics/panels, weakening scientific claims, or overriding `ieeeconf.cls` geometry/spacing parameters. If the user explicitly authorizes prose editing, preserve meaning and verify every affected number and claim.

## Phased workflow and completion gates

1. **Snapshot & Phase 0 (Measure only, then stop)** — Commit or back up the entire source directory and retain a baseline PDF. Run `measure_layout.py`, `check_anonymity.py`, `find_runts.py`, and `check_citations.py`. Account for **camera-ready headroom** (a `doubleanonymous` draft at 6.00 pages will overflow onto page 7 once real authors, affiliations, `\thanks`, and `acknowledgments` are restored in `cameraready` mode). Deliver the measured **gap ledger** and stop for confirmation if prose/reference cuts will be needed.
2. **Phase A (Floats, tables, and visual packing)** — Crop external whitespace inside figure bounding boxes, pack multi-panel figures cleanly, tighten `booktabs`/`siunitx` tables without dropping rows/columns, place floats at `[t]` in first-citation order, rebuild, and report measured `mm` saved.
3. **Phase B (Body micro-typesetting, bibliography, anonymity, and fact-check)** — Enable `microtype`, clear `<= 2`-word runts via `\-` hyphenation or targeted `\looseness=-1` (revert any `\looseness` that saves 0 lines), clean `IEEEtran.bst` bibliography bloat (`@IEEEtranBSTCTL` / IEEE abbreviations / `\IEEEtriggeratref{XX}` column balancing), audit double-blind leaks and high-risk non-numeric claims, and run `scripts/verify_all.sh` against the baseline PDF.

Ask the user only for prose/reference deletion approval, double-blind self-citation rewrites, ambiguous factual discrepancies, or whether a workshop track explicitly permits `[9pt]`. Never fabricate data, silently delete evidence, hack `\textwidth` / `\vspace{-...}`, or shrink figures until labels become unreadable.

## Load references by operation

- ICME 2027 track budgets, double-blind rules, and `ieeeconf.cls` v1.1 behavior: [rules](references/rules.md).
- Official `ieeeconf.cls` v1.1 measured geometry and corpus comparison: [measurements](references/measurements.md).
- Gap ledger, camera-ready headroom, and compliant layout levers: [compression](references/compression.md).
- Double-blind leak audit and compact `cameraready` author/affiliation blocks: [anonymity and authors](references/anonymity-and-authors.md).
- Auditing non-numeric and comparative claims without over-correcting: [fact checking](references/fact-check.md).
- Diagnosing silent `ieeeconf.cls`, review line-number, float, and BibTeX traps: [pitfalls](references/pitfalls.md).

## License and attribution

MIT — see `LICENSE`. Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu).
Source: https://github.com/Taoger-Xu/icme-submission-reviewer
Adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense), Copyright (c) 2026 WaIdo (MIT License).

Preserve copyright notices and SPDX headers when copying or modifying this skill. The IEEE/ICME templates (`ieeeconf.cls`, `IEEEtran.bst`) retain their own licenses (LPPL 1.3c / IEEE).
