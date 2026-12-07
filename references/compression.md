# Compression playbook for ICME 2027 (`ieeeconf.cls` v1.1, 6-page all-inclusive)

**The author's text is not a lever.** Nothing in this playbook authorizes deleting or rewording a sentence, clause, or word of the manuscript without explicit user authorization. By default, body prose and captions are only **re-set**, never **re-written**, and no figure panels, table rows/columns, or experimental claims are removed.

## The ICME 6-page gap ledger (do this in Phase 0 before editing)

Because ICME 2027 Regular/Special Session papers have a **strict 6-page ceiling including references** (and Demo papers a **2-page ceiling including references**), body text, floats, and references share **one continuous space pool**:

- **1 body line (`10 pt`)** ≈ `4.22 mm` (`12.0 pt` leading; ~55–56 lines/column, ~9.5 words/line).
- **1 caption or reference line (`8 pt`)** ≈ `3.15 mm` (`9.0 pt` leading; ~74 lines/column).
- **Exchange rate**: freeing **4 reference or caption lines** (`~12.6 mm`) buys **3 full body lines** (`~12.7 mm`).

Compute the ledger in four steps:
1. **Measure current overflow (in `mm` and body-line equivalents)** using `scripts/measure_layout.py main.pdf --target-pages 6 --body-pages 6`. On a 7-page draft, sum the column ink heights on page 7 (`left_ink + right_ink`, where each column's top is `~17.0 mm`).
2. **Account for camera-ready headroom** if currently in `[doubleanonymous]` mode: temporarily compile with `[cameraready]` (or run `check_anonymity.py --check-headroom`) to measure how many millimeters the real `\addauthor`, `\addaffiliation`, `\thanks`, and `acknowledgments` blocks add (`Δ_camera_mm`, typically `30–55 mm` of single-column space).
3. **Sum available compliant layout levers** from the table below that the manuscript has not yet applied.
4. **Compare budget vs. total gap (`overflow_mm + Δ_camera_mm`)**:
   - If layout levers cover the gap, proceed through Phase A (floats/tables) and Phase B (typesetting/bibliography).
   - If layout levers fall short, report the exact shortfall in `mm` and lines **before** editing, and list candidate prose/reference cuts as **proposals** for the author to approve.

## Compliant layout levers, ordered by `yield ÷ risk`

`ieeeconf.cls` v1.1 is already tuned tight around headings and captions and forbids altering page geometry, margins, font sizes, or class spacing parameters. Use **only** levers that respect `ieeeconf.cls`:

| lever | typical yield (6-page paper) | rule / constraint |
|---|---|---|
| **1. `microtype` (`\usepackage{microtype}`)** | **12–28 body lines** (`50–115 mm`, often 0.5–1.0 column) with zero words changed | Enables subtle character protrusion and font expansion; re-breaks almost every tight paragraph cleanly. Drop to `\usepackage[protrusion=false]{microtype}` if margin punctuation protrusion is unwanted |
| **2. Crop internal whitespace inside figure PDFs/PNGs** | **5–25 mm per multi-panel visual grid** | Multimedia qualitative comparisons (video frames, attention maps, spectrograms) routinely carry empty outer padding in exported PDFs. Crop at the figure source or via `pdfcrop`, never by guessing `trim=` values that clip axis labels; re-verify bbox |
| **3. Multi-panel figure packing (`subcaption` / grid tightening)** | **3–10 mm per `figure*` / `figure`** | Reduce vertical dead space *between* sub-rows inside a composite figure (`\\[2pt]` instead of default paragraph skips) while keeping every panel and keeping in-figure labels legible |
| **4. Table horizontal & rule hygiene (`booktabs` + `siunitx`)** | **2–6 mm per table** | `ieeeconf.cls` already sets tables in `8 pt`. Use `siunitx` `tight-spacing=true` (recommended by the official template), tune `\tabcolsep` (`3.5pt–4.5pt`) so wide headers do not wrap onto a 2nd/3rd row, remove redundant interior `\midrule`s, and use `\scriptsize` (`7 pt`) **only** on dense wide tables if `8 pt` wraps or overflows `\columnwidth` |
| **5. Fix ≤2-word paragraph & caption runts (`find_runts.py`)** | **1 full line (`4.22 mm` body / `3.15 mm` caption) per runt** | Apply in order: (a) explicit hyphenation `\-` or `\hyphenation{...}` on the long word at the end of the penultimate line; (b) `\looseness=-1` on that paragraph (measure and **revert immediately** if line count does not drop). Never reword without permission |
| **6. Top-of-column float placement & declaration grouping** | **Eliminates partial-column dead zones & float drift** | Official template recommends `[t]` placement. Declare `figure*` one column before its target page so it lands on top of the right page instead of pushing references onto page 7; ensure first-citation order (`Fig. 1, 2, ...`, `Table 1, 2, ...`) stays monotonic |
| **7. Display-equation layout hygiene** | **1–3 lines per multi-line derivation** | Remove accidental blank lines immediately before/after `\begin{equation}` (which create spurious paragraph breaks and extra skip); fold a narrow 2-line `align` into 1 line if it fits comfortably within `88.6 mm` without `Overfull \hbox`; use `\smash{...}` only on tall subscripts that artificially spread one line |
| **8. `IEEEtran.bst` bibliography control (`@IEEEtranBSTCTL` + standard IEEE abbreviations)** | **8–25 reference lines (`25–80 mm`, up to 0.35 page)** | Touches zero author prose. Strip redundant `url`/`doi`/`month` fields emitted by messy `.bib` exports via `@IEEEtranBSTCTL` (`CTLuse_url = "no"` for non-web entries) and replace verbose conference strings (`Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition`) with standard IEEE abbreviations (`Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit.` or `Proc. CVPR`, matching the official template's own `in Proc. ICASSP` example!) |
| **9. Balance page-6 columns with `\IEEEtriggeratref{XX}`** | **Eliminates uneven tail overflow on page 6** | Built into the official template preamble comments: place `\IEEEtriggeratref{XX}` right before `\bibliography{...}` so the two reference columns end level at the bottom of page 6 |
| **10. Compact author & affiliation grouping (`cameraready`)** | **2–6 body lines across page 1** | Combine authors sharing institutions via superscript IDs (`\addauthor{Name}{1,2}`) and place two short affiliations on one line before `\affiliationbreak` rather than breaking every affiliation onto its own full-width row (see `anonymity-and-authors.md`) |

## Strictly forbidden tactics in `ieeeconf.cls` v1.1

Do **not** apply any of the following:
- Modifying `\textwidth`, `\columnwidth`, `\textheight`, `\columnsep`, or `geometry` margins (`181.4 × 236.5 mm` print area is enforced by IEEE PDF eXpress).
- Overriding `\@startsection`, `\@makecaption`, or `\baselinestretch`, or sprinkling negative `\vspace{-...}` around floats and headings (`ieeeconf.cls` v1.1 explicitly warns against this).
- Switching `\documentclass[10pt]{ieeeconf}` to `[9pt]` without explicit confirmation that the target ICME 2027 track permits 9 pt body text.
- Converting footnotes or captions below `8 pt`, or shrinking figures until internal annotations become unreadable (`< 5–6 pt` effective print height).
- Deleting prose words, table baselines/metrics, figure panels, or cited references on your own initiative.

## Proposing prose or reference cuts when layout levers are exhausted

When all compliant layout levers have been applied and `verify_all.sh` still reports overflow (or insufficient camera-ready headroom), **stop editing** and present an itemized menu of author decisions:

1. **Runt-paragraph micro-trims (`2–3 words` = `1 body line / 4.22 mm` each)**:
   With `W` words on a short last line (`W ≤ 2`) and `N ≈ 9–10` words per full 10 pt line, cutting `k = 2–3` redundant words leaves a full `N + W - k` last line and saves 1 full line (cutting `≥ 5` words merely creates a new short tail). Quote the exact sentence, highlight the 2–3 candidate words (e.g. a restating clause after a colon or a doubled modifier), and verify no causal link or metric disappears.
2. **Caption/body 5-gram duplication**:
   If a figure caption repeats a full sentence verbatim from the body prose, propose trimming the duplicate sentence in one place (keeping scope qualifiers in comparison table captions!).
3. **Single-use peripheral citations**:
   In `8 pt` `IEEEtran`, each reference entry averages `2.5–3.5 lines` (`8–11 mm`). Never drop a citation yourself; list entries cited only once inside a multi-citation bracket (`\cite{a,b,c,d}`) along with the exact `mm` saved if the author chooses to prune them.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu); adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo)
