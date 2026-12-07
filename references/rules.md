# ICME 2027 rules: official submission requirements and `ieeeconf.cls` behavior

Sources verified for ICME 2027 (Xiamen, China, July 13–17, 2027):
- Official event & author guidelines: `https://2027.ieeeicme.org/events/icme-2027` and `https://2027.ieeeicme.org/authors/initial-author-instructions`
- Official LaTeX template (`bit.ly/SPSpapertemplate`): IEEE Signal Processing Society Conference & Workshop Template (`ieeeconf.cls` v1.1, `2026/11/02`)
- Submission portal: `https://cmt3.research.microsoft.com/IEEEICME2027`

Keep **hard rules** (violation risks desk rejection or IEEE PDF eXpress failure) separate from **guidance** and **legacy `spconf.sty` habits** that no longer apply to `ieeeconf.cls`.

## Track budgets and review modes

| track | max pages (all-inclusive) | review mode | supplemental limit | notes |
|---|---|---|---|---|
| **Regular & Special Sessions** | **6 pages** (text + figures + tables + references) | **Double-blind** (`doubleanonymous`) | ≤ 20 MB single `.zip` (must be anonymized) | Core technical program; **no extra reference-only 7th page** |
| **Demonstrations** | **2 pages** (text + figures + tables + references) | Single-blind / non-anonymized | ≤ 100 MB multimedia attachment | Abstract ~100–150 words; track `IEEEICMEW2027-Demonstrations` |
| **Author Rebuttal** | **1 page** | Double-blind | None | Must use official ICME 2027 rebuttal template; no substantial new results |
| **Workshops & Grand Challenges** | Track-specific (commonly ≤ 6 pages) | Check specific workshop CFP | Track-specific | Verify each workshop's webpage before condensing |

Key ICME 2027 dates (Regular & Special Sessions):
- Paper submission: **Dec 30, 2026 (AoE)**
- Author rebuttal window: **Feb 26 – Mar 4, 2027**
- Acceptance notification: **Mar 24, 2027**
- Camera-ready & author registration: **May 10, 2027**

## Hard rules (violate → desk rejection or IEEE Xplore / PDF eXpress rejection)

| rule | exact requirement | how to check |
|---|---|---|
| Page count | Regular/Special Session: **≤ 6 pages total**, including all text, figures, tables, and references (Demo: ≤ 2 pages) | `measure_layout.py --target-pages 6 --body-pages 6` |
| Page size | US Letter, `8.5 × 11 in` (`612 × 792 pt` / `215.9 × 279.4 mm`) | `measure_layout.py` / `pdfinfo` |
| Print area & margins | `7.14 × 9.31 in` (`181.4 × 236.5 mm`); two `88.6 mm` columns + `4.2 mm` gutter; top `16.5 mm`, bottom `26.5 mm`, left/right `17.3 mm` | `measure_layout.py` column bounds; never modify class geometry |
| Template | `ieeeconf.cls` v1.1 (`\documentclass[doubleanonymous]{ieeeconf}` for review; `\documentclass[cameraready]{ieeeconf}` for final) | `check_anonymity.py` / `.tex` preamble check |
| Body font size | **10 pt** Times Roman by default (`8 pt` for figure/table captions, tables, footnotes, and references). Do **not** switch to `9pt` unless the track explicitly permits it | `measure_layout.py` body-font mode & histogram |
| Double-blind review | Remove all author names, affiliations, acknowledgments, grant numbers, personal/institutional URLs, and PDF metadata identifiers in Regular/Special Session submissions | `check_anonymity.py main.pdf --main main.tex` |
| Fonts | All fonts and subsets embedded, **no Type 3** bitmap fonts, no PDF security restrictions | `measure_layout.py` (`pdffonts` check) |
| Page numbers | Forbidden — added by the proceedings publisher (margin review line numbers from `doubleanonymous` are allowed in review mode) | `measure_layout.py` |
| CMT consistency | Online author list order must be final; CMT plain-text abstract (~100–150 words) must match the PDF abstract | manual / pre-submission check |

## Guidance and structural rules in `ieeeconf.cls` v1.1

| item | official template wording | practical consequence |
|---|---|---|
| Abstract length | "approximately 100–150 words" | Keep tight (~10–15 lines at 10 pt); saves first-page column space directly |
| Heading hierarchy | "There should never be a unique subsection within a section" and "never be a unique sub-subsection within a subsection" | `4.1` without `4.2` is flagged by `measure_layout.py`; either add a second subsection or promote prose into the parent section |
| Sub-subheadings | "Sub-subheadings … are discouraged" (`10 pt` italic, indented, run-in with `;`) | Prefer bold paragraph leads or two-level hierarchy unless needed |
| Float placement | "If possible, position illustrations at the top of columns, rather than in the middle or at the bottom." Figure captions **below** (`8 pt`), table captions **above** (`8 pt`) | Use `[t]` / `[!t]` for figures and tables; check caption position |
| Footnotes | "Use footnotes sparingly … avoid using footnotes altogether and include necessary peripheral observations in the text" (`8 pt`) | Converting a footnote into parenthetical text saves the footnote rule overhead |
| Appendices | Permitted **only** if allowed by the conference; ICME 2027's 6-page ceiling includes **all** content in the main PDF | Move extended proofs, extra ablations, and videos to the ≤ 20 MB anonymized supplemental `.zip` instead of an in-PDF appendix |

## What `ieeeconf.cls` v1.1 actually does (and why old `spconf.sty` tricks break)

Many authors migrating from ICASSP/ICIP or older ICME templates carry over `spconf.sty` preamble overrides. **Do not copy them into `ieeeconf.cls` v1.1:**

1. **Spacing is already tuned tight by the class.**
   `ieeeconf.tex` Section 4.1 explicitly states: *"Users should not modify page geometry, margins, column widths, font sizes, or spacing parameters; these are enforced by the class. This new LaTeX template is by default very tight … we thus highly discourage the use of `\vspace` and similar space-altering commands."*
   Measured on the official template PDF, major headings (`14 pt` bold) leave `~10.4 pt` extra white above and only `~3.6 pt` below (and subheadings `~6.0 / 4.1 pt`) — already near the class floor (`4.5 / 3.2 pt`). Overriding `\@startsection` or `\@makecaption` violates class rules and makes headings collide with text.
2. **Font-size hierarchy differs completely from `spconf.sty`.**
   - Body text is **10 pt** (leading `12.0 pt` ≈ `4.22 mm`/line), not `9 pt`.
   - Major headings (`\section`) are **14 pt** bold in sentence case (`1. Introduction`), not `9 pt` ALL CAPS.
   - Subheadings (`\subsection`) are **10 pt** bold in sentence case (`4.1. Mandatory use of the template`).
   - Captions, table bodies, footnotes, and references are **8 pt** by default. You do not need `\footnotesize` overrides on captions or references.
3. **Review modes inject margin line numbers automatically.**
   `\documentclass[doubleanonymous]{ieeeconf}` hides `\addauthor`, `\addaffiliation`, and `\begin{acknowledgments}...\end{acknowledgments}`, and prints line numbers in the margins. Notice the ICME 2027 web instruction also mentions replacing author details with `"Anonymous ICME Submission"` — check your compiled review PDF: if `[doubleanonymous]` omits the author block cleanly, follow the official template's built-in mode (or if using a wrapper that prints an author line, verify only `"Anonymous ICME Submission"` appears and zero real names/affiliations survive).
4. **Bibliography uses `IEEEtran.bst`, not `IEEEbib.bst`.**
   - `\bibliographystyle{IEEEtran}` automatically truncates author lists longer than 6 names to `First Author et al.` — unlike `IEEEbib.bst`, you do **not** rewrite `.bib` entries to `and others` by hand.
   - `\IEEEtriggeratref{XX}` is built in to break the reference list onto the right column before entry `XX` so page 6's two columns end flush.
   - `IEEEtran.bst` supports `@IEEEtranBSTCTL` entries (`\bstctlcite{...}`) to strip noisy URLs or repeated-author dashes cleanly via bibliographic style controls.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu); adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo)
