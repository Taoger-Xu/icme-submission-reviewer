# Silent failures: ICME 2027, `ieeeconf.cls`, and BibTeX traps that raise no error

Every item below compiles cleanly (`pdflatex` exit code 0) while producing a non-compliant, broken, or desk-rejected ICME submission.

## 1. Double-blind & ICME submission traps

**`[doubleanonymous]` passes review at 6.00 pages, then `[cameraready]` hits 6.4 pages.**
`[doubleanonymous]` hides `\addauthor`, `\addaffiliation`, first-page `\thanks`, and `\begin{acknowledgments}`. Restoring 5 authors across 3 institutions plus a 5-line funding acknowledgment adds `35–55 mm` of vertical content and overflows page 6. Always dry-run `[cameraready]` before finalizing your 6-page layout.

**Manual `\section*{Acknowledgments}` ignores `[doubleanonymous]`.**
`ieeeconf.cls` suppresses the `\begin{acknowledgments}...\end{acknowledgments}` *environment* in review mode. If an author writes `\section*{Acknowledgments} This work was supported by NSFC Grant...`, `[doubleanonymous]` prints every word of it in the review PDF — instant double-blind desk rejection. `check_anonymity.py` scans for this explicitly.

**Review margin line numbers fool naive word/number counters.**
Both `[doubleanonymous]` and `[singleanonymous]` in `ieeeconf.cls` print line numbers (`1..55`) in the page margins. Naive `pdftotext` scripts merge those margin digits into adjacent body lines, turning a 2-word runt into a "3-word line" and polluting numeric diffs. All bundled scripts in `icme-submission-reviewer` filter margin line numbers by column X-bounds (`17.3–105.8 mm` and `110.1–198.6 mm`).

**PDF metadata or embedded Illustrator/Acrobat figure XMP leaks the author's name.**
Even when `\addauthor` is hidden, `\hypersetup{pdfauthor={...}}` or embedded sub-PDF metadata can carry personal names. Run `check_anonymity.py` on the final PDF.

**High-resolution multimedia qualitative figures blow past CMT upload limits.**
Uncompressed 4K PNG video frames or dense qualitative grids easily push a 6-page PDF over 20–50 MB (causing CMT timeouts or IEEE PDF eXpress failures). Downsample raster panels to `300–600 DPI` at printed column size (`88.6 mm` single column ≈ `1050–2100 px` wide) while keeping plots, text, and architecture diagrams as vector PDFs.

## 2. `ieeeconf.cls` v1.1 & LaTeX layout traps

**Copying `spconf.sty` preamble hacks (`\@startsection`, `\@makecaption`, `\ninept`).**
`ieeeconf.cls` v1.1 uses `14 pt` bold headings (already tight at `~10.4 pt` above / `~3.6 pt` below, with subheadings at `~6.0 / 4.1 pt`), `10 pt` body text, and `8 pt` captions/tables/references. Pasting old `spconf.sty` macros breaks heading fonts, violates IEEE SPS Policy 7.6.6 template rules, or triggers `[9pt]` when 9 pt was not authorized.

**Orphan `\subsection` (`4.1` with no `4.2`).**
`ieeeconf.tex` Sections 5.1.2 and 5.2 explicitly forbid a single `\subsection` inside a `\section` (or a single `\subsubsection` inside a `\subsection`). `measure_layout.py` audits section numbering trees automatically.

**Float numbering follows declaration order, not printed placement.**
LaTeX assigns `Fig. N` / `Table N` when `\caption` is parsed. Moving a `figure*` earlier in `.tex` so it lands on page 3 can flip `Fig. 2` and `Fig. 3` relative to their first `\cref` / `\ref` in prose. Always re-check `float first-citation order` in `measure_layout.py` after moving any float.

**`\cite` inside a float caption fires where the float is declared.**
With `IEEEtran.bst` (`unsrt`-style appearance numbering), a citation inside a `figure*` declared two columns early receives an earlier `[n]` than prose printed above the figure. One minor float-induced inversion is normal; do not fight it with fragile `\nocite` ordering.

**A `figure*` or `table*` caption spans `181.4 mm`.**
Adding six words that wrap a `table*` caption onto a new line pushes **both** columns down by `~3.2 mm` (`≈ 1.5` single-column body lines). Free space on that page first.

**Blank lines around `\begin{equation}`.**
An empty line before `\begin{equation}` starts a new TeX paragraph right above the display math (adding extra vertical glue), and an empty line after `\end{equation}` indents the `where $x$ denotes...` continuation line! Eliminate stray blank lines around display equations before trying risky compression levers.

## 3. BibTeX & `IEEEtran.bst` build traps

**BibTeX silently drops an `@entry{...}` containing a `%` comment line.**
BibTeX has no in-entry comment syntax. A `%` line inside `@inproceedings{...}` emits `"You're missing a field name"` in `.blg` and drops or truncates the entry while `pdflatex` exits `0` — magically making the paper "shorter" by deleting a reference! `check_citations.py` and `verify_all.sh` inspect `.blg` and raw `.bib` braces directly.

**Chaining `bibtex main && pdflatex main` hides BibTeX failures.**
Shell pipelines/chains often check only the final `pdflatex` return code. Always inspect `.blg` warnings and verify `.bbl` `\bibitem` count equals distinct cited keys.

**Mixing manual `and others` with `IEEEtran.bst`.**
Unlike old `IEEEbib.bst`, `IEEEtran.bst` **automatically** formats >6 authors as `First Author et al.`. If someone manually truncated a 4-author `.bib` entry to `Author A and others`, `IEEEtran.bst` prints `Author A et al.` in violation of IEEE's ≤6-author rule, and `.bib` loses the true author count forever. Keep full author lists in `.bib` and let `IEEEtran.bst` (or `@IEEEtranBSTCTL`) handle truncation consistently.

**Transcribing baseline numbers by column position instead of column name.**
Multimedia benchmarks report metrics in varying orders (`R@1 / R@5 / R@10 / MnR` vs `R@1 / MedR / MnR`). Always match column headers explicitly and run `diff_numbers.py` against the pre-condensation baseline PDF after every edit.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu); adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo)
