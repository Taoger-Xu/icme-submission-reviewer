# Double-blind anonymization & camera-ready author blocks in ICME 2027

ICME 2027 Regular and Special Session submissions undergo **strict double-blind review** (`https://2027.ieeeicme.org/authors/initial-author-instructions`), whereas Demonstration papers are single-blind. Violations of double-blind rules risk **desk rejection without review**.

At the same time, careless anonymization creates a second trap: a paper condensed to exactly `6.00 pages` in review mode overflows onto **page 7** in May when real authors, affiliations, funding footnotes, and acknowledgments are restored for the camera-ready PDF.

## 1. Double-blind requirements and `ieeeconf.cls` v1.1 modes

### How `ieeeconf.cls` handles review vs. camera-ready
In `ieeeconf.cls` v1.1 (`2026/11/02`):
- **Review submission (Regular / Special Session)**:
  ```latex
  \documentclass[10pt,doubleanonymous]{ieeeconf}
  ```
  This automatically hides `\addauthor{...}`, `\addaffiliation{...}`, first-page `\thanks{...}` inside `\addauthor`, and `\begin{acknowledgments}...\end{acknowledgments}`, while enabling margin line numbers for reviewers.
- **Note on `"Anonymous ICME Submission"`**:
  The ICME 2027 web instructions state: *"the author names, affiliations, and contact information in the submitted PDF must be replaced by the phrase 'Anonymous ICME Submission.' Authors must follow the anonymization guidelines provided in the paper template."*
  - When using `ieeeconf.cls` v1.1 with `[doubleanonymous]`, follow the template's built-in anonymization (do not hack `\maketitle` if the class handles it cleanly).
  - If your track or workshop uses a legacy `spconf.sty` wrapper without `[doubleanonymous]`, replace `\name{...}` with `\name{Anonymous ICME Submission}` and `\address{}` with an empty brace group `{}`.
  - In **both** cases, run `scripts/check_anonymity.py main.pdf --main main.tex` to verify zero author names, emails, or institutions appear anywhere in the rendered PDF text or PDF metadata.

### Six silent anonymity leaks caught by `check_anonymity.py`

1. **First-person self-citations in prose**:
   - Leak: *"In our previous work [7], we proposed..."* or *"Following our earlier framework FooNet [7]..."*
   - Fix (propose to author): cite in the third person — *"As shown by Zhang et al. [7]..."* or *"Following FooNet [7]..."*. Never blank out `[7]` in `References` as `[7] Anonymous` unless essential; third-person citation of published work is standard IEEE practice.
2. **Un-anonymized code, project, or HuggingFace/GitHub URLs**:
   - Leak: `\url{https://github.com/real-author/Project}` or `https://lab.univ.edu/demo`.
   - Safe alternatives: `https://anonymous.4open.science/...` or stating *"Code and models will be released upon acceptance"* (or bundling code inside the ≤ 20 MB anonymized supplemental `.zip`).
3. **Sponsor / grant acknowledgments outside `\begin{acknowledgments}`**:
   - Leak: writing `\section*{Acknowledgments}` manually instead of `\begin{acknowledgments}...\end{acknowledgments}`, or placing `\footnote{Supported by NSFC Grant 624...}` in the body text where `[doubleanonymous]` does **not** suppress it!
   - Fix: keep funding notes inside `\addauthor{...\thanks{...}}` and `\begin{acknowledgments}...\end{acknowledgments}` so `[doubleanonymous]` suppresses them automatically.
4. **PDF document metadata (`/Author`, `/Title`, `/Subject`, `/Keywords`, `/Creator`)**:
   - Leak: `\hypersetup{pdfauthor={Real Name}}` or exported Illustrator/PowerPoint figure PDFs carrying the author's OS username.
   - Check: `check_anonymity.py` inspects the compiled PDF's metadata dictionary.
5. ** TeX directory/macro leaks and supplemental `.zip` metadata**:
   - Supplemental `.zip` (≤ 20 MB): check `__MACOSX/`, video metadata (`ffprobe`), slide author footers, and Python script headers before zipping.
6. **Private hospital / institutional dataset names**:
   - Leak: *"collected from 120 patients at Xiamen University Affiliated Hospital with IRB #XMU-2026-09"*.
   - Fix (propose to author): *"collected at an institutional medical center under IRB approval (anonymized for double-blind review)"*.

## 2. Camera-ready headroom & compact author blocks in `ieeeconf.cls`

### Always run a `[cameraready]` dry-run during Phase 0 and Phase B
Keep your real `\addauthor`, `\addaffiliation`, `\thanks`, and `\begin{acknowledgments}` in `main.tex` throughout drafting (since `[doubleanonymous]` hides them automatically!). Before declaring a 6-page condensation finished:
1. Temporarily compile with `\documentclass[10pt,cameraready]{ieeeconf}` (or let `check_anonymity.py --author-names ...` / a scratch build test it).
2. Confirm the **camera-ready** build ALSO fits within **≤ 6 pages**!
3. Switch back to `[doubleanonymous]` and run `verify_all.sh` + `check_anonymity.py` for the submission PDF.

### Compact multi-affiliation recipe in `ieeeconf.cls` v1.1

In `ieeeconf.cls` v1.1 (`10pt` mode), the title is `20 pt` regular and authors/affiliations are `12 pt`. Because the header spans both columns (`181.4 mm` wide), every unnecessary `\authorbreak` or `\affiliationbreak` pushes **both** columns of page 1 down by `~5 mm` (`> 2` body lines total).

**Loose setup (wastes 2 full-width rows ≈ 4.5 body lines):**
```latex
\addauthor{Author A}{1}
\authorbreak
\addauthor{Author B}{2}
\addauthor{Author C\thanks{Supported by Grant XYZ.}}{3}

\addaffiliation{1}{School of Informatics, University U, City, Country}
\affiliationbreak
\addaffiliation{2}{Department of ECE, Institute V, City, Country}
\affiliationbreak
\addaffiliation{3}{AI Lab, Company W, City, Country}
```

**Compact compliant setup (saves 2 full-width rows with zero font-size violation):**
```latex
\addauthor{Author A}{1}
\addauthor{Author B}{2}
\addauthor{Author C\thanks{Supported by Grant XYZ. Corresponding author: Author C (email@domain).}}{3}

% Keep two concise affiliations side-by-side on one row; break only where width > 181 mm:
\addaffiliation{1}{School of Informatics, Univ.\ U, Country}
\addaffiliation{2}{Dept.\ of ECE, Inst.\ V, Country}
\affiliationbreak
\addaffiliation{3}{AI Lab, Company W, Country}
```

Rules for `ieeeconf.cls` author blocks:
- Do **not** inject `\small` or `\footnotesize` into `\addaffiliation` unless verified against class formatting rules (`ieeeconf.cls` specifies `12 pt` in `10pt` mode).
- Put sponsor funding and corresponding-author email into the unnumbered first-page `\thanks{...}` attached to an `\addauthor` rather than adding a dedicated email row across the top AND a long `Acknowledgments` section at the end.
- Remember: the author list and order entered in **Microsoft CMT** at initial submission must match the final PDF.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu); adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo)
