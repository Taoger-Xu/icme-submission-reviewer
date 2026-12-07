# Venue measurements: `ieeeconf.cls` v1.1 reference baseline and corpus method

Every layout edit in `icme-submission-reviewer` is checked against physical PDF coordinates (`mm` and `pt`) measured by `scripts/measure_layout.py` and `scripts/corpus_baseline.py`.

Because IEEE SPS transitioned to **`ieeeconf.cls` v1.1 (2026/11/02)** (mandated via `bit.ly/SPSpapertemplate`), historical ICME papers typeset in legacy 9 pt `spconf.sty` or standard `IEEEtran.cls` have different font ladders and margins. Never compare a 10 pt `ieeeconf.cls` manuscript directly against 9 pt `spconf.sty` heading or font numbers. Measure papers built on the **same class**, starting from the official `ieeeconf.cls` v1.1 reference build below.

## Official `ieeeconf.cls` v1.1 reference geometry (`10pt` default)

Measured directly with PyMuPDF on the official IEEE SPS template PDF (`ieeeconf.cls` v1.1):

| quantity | official spec (`ieeeconf.tex`) | PyMuPDF measured value | notes |
|---|---|---|---|
| Paper size | US Letter `8.5 × 11 in` | `612.0 × 792.0 pt` (`215.9 × 279.4 mm`) | Hard requirement |
| Print area | `7.14 × 9.31 in` (`181.4 × 236.5 mm`) | `x: 17.3 → 198.6 mm` (`181.3 mm` wide); `y: 17.0 → 253.6 mm` (`236.6 mm` high) | Wider (`181.4 mm` vs `178.0 mm`) and slightly shorter bottom (`253.6 mm` vs `255.2 mm`) than old `spconf.sty` |
| Columns & gutter | `3.49 in` (`88.6 mm`) cols, `0.166 in` (`4.2 mm`) gutter | Left col `17.3 → 105.8 mm`; Right col `110.1 → 198.6 mm` | Midline at `107.95 mm` |
| Body font & leading (`10pt` mode) | `10 pt` Times Roman | `10.0 pt` `NimbusRomNo9L-Regu`, line pitch `4.22 mm` (`12.0 pt`) | **≈ 55–56 body lines per full column** (`1 line ≈ 4.22 mm`, ~9–10 words/line) |
| Body font & leading (`9pt` option, only if permitted) | `9 pt` Times Roman, `3.9 mm` (`0.153 in`) baselineskip | `9.0 pt`, line pitch `3.90 mm` (`11.0 pt`, `≤ 2.58 lines/cm`) | **≈ 60 body lines per full column**; do not enable `[9pt]` unless ICME track rules explicitly allow it |
| Title block (`10pt` mode) | Title `20 pt` regular at `25.0 mm` (`0.98 in`); authors/affils `12 pt` | Title top bbox `y = 20.2 mm`, `19.9 pt` regular; authors/affils `12.0 pt` | Title is **non-bold** Times regular in Title Case; authors italicized, affiliations upright |
| Abstract | `~100–150 words` | Heading `Abstract` centered in `13.9 pt` bold; body `10.0 pt` | `100–150 words` occupies ~11–16 lines (`~46–68 mm` ink height) |
| Major headings (`\section`) | `14 pt` bold (`12 pt` in 9pt mode), `0.062–0.187 in` (`4.5–13.5 pt`) before, `0.044–0.106 in` (`3.2–7.6 pt`) after | `13.9 pt` bold, median extra white `10.43 pt` above, `3.63 pt` below (net of body line gap) | Below-skip (`3.63 pt`) is already near the `3.2 pt` class floor — **do not override `\section` skips** |
| Subheadings (`\subsection`) | `10 pt` bold (`9 pt` in 9pt mode), `0.047–0.156 in` (`3.4–11.2 pt`) before | `10.0 pt` bold on separate line (`~6.0 pt` above / `~4.1 pt` below) | Must appear in pairs (`X.1` + `X.2`), never alone |
| Captions, tables, footnotes, references | `8 pt` in both `10pt` and `9pt` modes | `8.0 pt` `NimbusRomNo9L-Regu`; reference line pitch `≈ 3.15 mm` (`~9.0 pt`) | **≈ 73–75 reference lines per full column** (`4 ref lines ≈ 3 body lines`) |

## Camera-ready vs. double-anonymous vertical budget

In ICME 2027 Regular and Special Sessions, everything — title, authors, body, figures, tables, acknowledgments, and references — must fit within **6 pages**.

Switching `\documentclass[doubleanonymous]{ieeeconf}` to `\documentclass[cameraready]{ieeeconf}` reveals two blocks that consume vertical space on acceptance day:
1. **Author & affiliation rows** under the title (`12 pt`, full page width — each extra header row pushes **both** columns of page 1 down, costing `~2.2–2.6` single-column body lines across the two columns, plus any first-page `\thanks` footnote at the bottom of column 1).
2. **`\begin{acknowledgments}...\end{acknowledgments}`** before `References` (`14 pt` heading + `10 pt` paragraph: typically `4–7 lines` ≈ `18–30 mm` in one column).

**Rule of thumb**: A `[doubleanonymous]` submission whose page-6 columns are both 100% full (`last_column_gap_mm < 5 mm`) will spill onto **page 7** in `[cameraready]` mode as soon as 2 affiliation rows and a 4-line acknowledgment are restored. Always test a temporary `[cameraready]` build (or reserve **≥ 35–45 mm** of single-column headroom on page 6) before submitting the double-blind PDF.

## Measuring your own ICME corpus

When building a local baseline from accepted ICME papers (e.g. `papers/ICME/`):

```bash
python3 scripts/corpus_baseline.py papers/ICME/ --also main.pdf
```

Check `body_pt` in the output table first:
- Group `10.0 pt` (`ieeeconf.cls` / `IEEEtran.cls`) papers separately from legacy `9.0 pt` (`spconf.sty`) papers.
- Compare `last_gap_mm` (target `< 12 mm` in `cameraready`, or `35–50 mm` in `doubleanonymous` if reserving space for authors + acknowledgments), `ref_gap_mm`, `semi_per_k` (body semicolon density — high values signal `clause; clause` "AI prose" texture), and `float_inv` / `ref_inv`.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu); adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo)
