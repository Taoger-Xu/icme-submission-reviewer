# icme-paper-condense

**English** · [简体中文](README.zh-CN.md)

An agent skill and deterministic CLI verification toolkit for fitting, typesetting, anonymizing, and fact-checking LaTeX manuscripts for **IEEE ICME 2027** ([official author instructions](https://2027.ieeeicme.org/authors/initial-author-instructions)) on the mandatory **IEEE Signal Processing Society template (`ieeeconf.cls` v1.1)** ([Overleaf template](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj)).

Use it interactively as a `SKILL.md`-compliant skill in **Claude Code**, **OpenAI Codex**, and **Google Antigravity**, or run its standalone Python/Bash verification scripts directly in your terminal and CI pipelines.

- **Supported Tracks**: Regular & Special Sessions (**≤ 6 pages all-inclusive + Double-Blind**), Demonstrations (**≤ 2 pages all-inclusive + Single-Blind**), Author Rebuttals (**≤ 1 page**).
- **Core Philosophy**: **Typesetting only by default — never deleting or rewording your prose, figures, tables, or scientific claims without permission**, with every edit validated by physical PDF measurements (`mm` / `pt`) rather than guesswork.

---

## 1. Core Features

### 1.1 Physical Layout Measurement & `ieeeconf.cls` Compliance (`measure_layout.py`)
- **Millimeter-accurate overflow & column accounting**: Measures page count, US Letter dimensions (`612 × 792 pt`), per-page left/right column bottoms (`mm`), last-page column imbalance, and exact overflow in `mm` and body-line equivalents (`1 body line ≈ 4.22 mm` at `10 pt`; `1 reference/caption line ≈ 3.15 mm` at `8 pt`).
- **Native `ieeeconf.cls` v1.1 validation**: Checks the `10 pt` body + `14 pt` bold sentence-case major heading + `8 pt` caption/table/footnote/reference font ladder, verifies heading spacing against class floors, and **automatically flags illegal orphan subsections** (e.g., `4.1` without `4.2`).
- **Submission-portal hard gates**: Audits abstract word count (`~100–150` words guidance), forbidden page numbers, PDF file size (`MB`), `.log` `Overfull \hbox` / undefined references, and runs `pdffonts` to ensure **100% embedded fonts and zero Type 3 bitmap fonts**.
- **Review line-number immunity**: Automatically strips margin line numbers injected by `[doubleanonymous]` and `[singleanonymous]` using physical column X-bounds (`17.3–105.8 mm` and `110.1–198.6 mm`), preventing line numbers from corrupting word, runt, or number counts.

### 1.2 Double-Blind Leak Audit & Camera-Ready Page-7 Headroom Forecast (`check_anonymity.py`)
- **Six-layer double-blind leak detection**:
  1. Verifies `\documentclass[...,doubleanonymous]{ieeeconf}` in `.tex`;
  2. Catches manual `\section*{Acknowledgments}` (which bypasses `[doubleanonymous]` suppression and prints directly in the review PDF!) and body-level funding `\footnote`s;
  3. Inspects rendered text between the Title and `Abstract` on page 1 for stray emails, institutions, or author lines;
  4. Audits PDF document metadata (`/Author`, `/Subject`, `/Keywords`, `/Creator`);
  5. **Automated co-author watchlist scan**: Extracts all real author names from `\addauthor{...}` in `.tex` and scans the entire compiled PDF body and metadata to guarantee zero accidental leaks;
  6. Flags first-person self-citations (`"in our previous work [3]"`, `"we previously proposed"`) and non-anonymous repo URLs (`github.com/<user>`, `huggingface.co/<user>`, while permitting `anonymous.4open.science`).
- **Camera-Ready headroom forecast**: A `[doubleanonymous]` manuscript packed to `6.00` pages will spill onto **page 7** upon acceptance when `[cameraready]` restores multi-row author/affiliation blocks, first-page `\thanks`, and `Acknowledgments` (`~35–55 mm` of vertical expansion). `check_anonymity.py` estimates your manuscript's camera-ready expansion from `.tex` and warns early if page 6 lacks sufficient slack.

### 1.3 Three-Phase Non-Destructive Condensation & Three Red Lines (`SKILL.md` + `references/compression.md`)
- **Three Non-Negotiable Red Lines**:
  - **Zero unauthorized prose edits**: Words are *re-set*, never *re-written*. If layout levers cannot close the full gap, exact 2–3 word runt trims or peripheral single-use citations are reported as proposals for the author to decide.
  - **Zero deleted evidence & zero geometry hacks**: Never drop table rows/columns or figure panels, and never hack `\textwidth`, margins, or negative `\vspace{-...}` against `ieeeconf.cls` rules.
  - **Zero over-correction**: Never weaken a valid scientific claim; report ambiguous or unverified claims (e.g., missing scope qualifiers in SOTA table captions or cross-hardware FPS comparisons) with evidence and suggested wording.
- **10 compliant layout levers**: Includes `microtype` expansion/protrusion, figure PDF internal whitespace cropping, multi-panel grid packing, `booktabs` + `siunitx` tight table formatting, hyphenation/`\looseness=-1` runt elimination, `IEEEtran.bst` `@IEEEtranBSTCTL` URL stripping, and `\IEEEtriggeratref{XX}` page-6 column balancing.

### 1.4 Paragraph & Caption Runt Finder (`find_runts.py`)
- Recursively follows `\input` and `\include`, aligning every LaTeX paragraph (including paragraphs immediately following `\section`) and `\caption` to its final typeset line in the PDF to flag `≤ 2`-word tails ("runts") and horizontal fill percentages.

### 1.5 Citation Hygiene, Numeric Preservation & One-Command Gatekeeper (`check_citations.py` / `diff_numbers.py` / `verify_all.sh`)
- **Silent BibTeX bug catcher**: Verifies `\cite` ↔ `.bib` ↔ `.bbl` parity, catches `%` comments inside `@entry{...}` braces (which silently drop bibliography entries while `pdflatex` exits `0`!), checks missing years/pages, duplicate titles, `IEEEtran.bst` `et al.` behavior, and prints ~80-character pre-citation contexts.
- **Experimental metric safeguard**: Computes the multiset difference of all decimals and integers across all 6 pages between two PDF builds so zero experimental numbers disappear silently.
- **All-in-one CI gatekeeper**: `verify_all.sh` rebuilds via `latexmk`, checks `.blg` warnings directly, and runs all 5 verification gates — exiting non-zero if any gate fails.

---

## 2. Usage Guide

### 2.1 Prerequisites & Installation

#### System Dependencies
Install Python 3.8+, a TeX distribution with `latexmk` (TeX Live / MacTeX), and (recommended) `poppler-utils` for `pdffonts` verification:

```bash
# 1. Python dependency (PyMuPDF)
pip install pymupdf>=1.24

# 2. Recommended: Poppler (provides pdffonts for embedded & Type-3 font checks)
# Ubuntu / Debian:
sudo apt-get install poppler-utils
# macOS:
brew install poppler
```

#### Install as an AI Agent Skill (Recommended)
Clone into your agent's global skills directory (or place inside `.claude/skills/icme-paper-condense` in your paper repo):

```bash
# Claude Code
git clone https://github.com/Taoger-Xu/icme-paper-condense.git ~/.claude/skills/icme-paper-condense

# OpenAI Codex
git clone https://github.com/Taoger-Xu/icme-paper-condense.git ~/.codex/skills/icme-paper-condense

# Standalone CLI clone
git clone https://github.com/Taoger-Xu/icme-paper-condense.git
cd icme-paper-condense && pip install -r requirements.txt
```

---

### 2.2 Back Up Your Manuscript First (Required)

Multi-step layout condensation is only safe when reversible. Snapshot your entire LaTeX source tree and save a baseline PDF before making edits:

```bash
cd /path/to/your-icme2027-paper
git add -A && git commit -m "chore: snapshot before ICME 2027 condensation"
mkdir -p backup && cp main.pdf backup/baseline.pdf
```

---

### 2.3 Option A: Interactive Workflow with an AI Agent (Claude Code / Codex / Antigravity)

Open your agent inside your manuscript folder and paste one of the ready-to-use prompts below:

#### Prompt 1: Regular / Special Session Double-Blind Submission (Condense to ≤ 6 Pages + Reserve Camera-Ready Space)
> Use `icme-paper-condense` to fit `main.tex` within ICME 2027's 6-page all-inclusive double-blind limit while reserving headroom for `[cameraready]` authors and acknowledgments. Start with Phase 0 (snapshot, run layout/anonymity/runt/citation measurements, write the Gap Ledger, and stop for my confirmation). Never edit my prose, never cut figure panels or table rows/columns, never modify `ieeeconf.cls` geometry, and run `scripts/verify_all.sh` after edits.

#### Prompt 2: Accepted Paper Camera-Ready De-Anonymization & Page-6 Balancing
> Our paper was accepted to ICME 2027. Use `icme-paper-condense` in `camera-ready` mode: switch to `\documentclass[10pt,cameraready]{ieeeconf}`, format the author/affiliation block compactly, ensure the full paper including acknowledgments and references stays within 6 pages with balanced final columns, and verify with `verify_all.sh --mode camera-ready`.

#### Prompt 3: Demo Track Submission (≤ 2 Pages, Single-Blind)
> Use `icme-paper-condense` for the ICME 2027 `demo` track (2-page all-inclusive limit, single-blind). Run Phase 0 measurements first, apply safe layout-only levers, and verify all gates with `verify_all.sh --track demo --mode single-blind`.

**What to expect during the 3 phases**:
1. **Phase 0 (Measure Only)** → Builds baseline PDF, measures overflow (`mm` & lines), checks double-blind leaks & camera-ready headroom, outputs the **Gap Ledger**, and **stops**.
2. **Phase A (Floats & Tables)** → Crops internal figure whitespace, packs subfigures & `booktabs`/`siunitx` tables, fixes `[t]` placement and citation order, and reports measured `mm` saved.
3. **Phase B (Micro-typesetting, Bibliography & Final Audit)** → Enables `microtype`, clears runts via `\-` / `\looseness=-1`, trims `IEEEtran.bst` URL bloat and balances page 6 via `\IEEEtriggeratref{XX}`, audits high-risk factual claims, and runs `verify_all.sh`.

---

### 2.4 Option B: Standalone CLI Usage

Run individual tools directly from your paper directory (assuming `SKILL_DIR=~/.claude/skills/icme-paper-condense`):

#### 1. Rebuild & run all 5 compliance gates (`verify_all.sh`)
```bash
# Regular / Special Session double-blind review build (6 pages + anonymity + numeric diff)
bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf --track regular --mode double-blind

# Accepted Camera-Ready build (6 pages + real author block check)
bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf --track regular --mode camera-ready

# Demo track build (2 pages + single-blind)
bash $SKILL_DIR/scripts/verify_all.sh main.tex --track demo --mode single-blind
```

#### 2. Layout & format compliance report (`measure_layout.py`)
```bash
python3 $SKILL_DIR/scripts/measure_layout.py main.pdf --track regular
# Machine-readable JSON output:
python3 $SKILL_DIR/scripts/measure_layout.py main.pdf --track regular --json
# Only if a specific workshop explicitly allows the 9pt option:
python3 $SKILL_DIR/scripts/measure_layout.py main.pdf --track regular --allow-9pt
```

#### 3. Double-blind leak audit & camera-ready headroom check (`check_anonymity.py`)
```bash
# Auto-extracts \addauthor names from main.tex, scans PDF + metadata, and checks page-6 headroom:
python3 $SKILL_DIR/scripts/check_anonymity.py main.pdf --main main.tex --mode double-blind

# Add custom forbidden institution/lab/project strings:
python3 $SKILL_DIR/scripts/check_anonymity.py main.pdf --main main.tex --forbid "Xiamen Univ" "MediaLab"
```

#### 4. Locate ≤ 2-word paragraph & caption runts (`find_runts.py`)
```bash
python3 $SKILL_DIR/scripts/find_runts.py main.pdf --main main.tex
# Inspect all blocks with fill percentages:
python3 $SKILL_DIR/scripts/find_runts.py main.pdf --main main.tex --show-all
```

#### 5. Audit citations & `.bib` hygiene (`check_citations.py`)
```bash
python3 $SKILL_DIR/scripts/check_citations.py --main main.tex
```

#### 6. Verify zero lost experimental numbers between builds (`diff_numbers.py`)
```bash
python3 $SKILL_DIR/scripts/diff_numbers.py backup/baseline.pdf main.pdf --pages 6
```

#### 7. Compare against a local corpus of accepted papers (`corpus_baseline.py`)
```bash
python3 $SKILL_DIR/scripts/corpus_baseline.py /path/to/accepted_icme_pdfs/ --also main.pdf
```

---

## 3. Repository Structure

```text
icme-paper-condense/
├── SKILL.md                            # Phased workflow, red lines, gates & on-demand reference routing
├── agents/
│   └── openai.yaml                     # Agent UI metadata & default starter prompt
├── references/                         # Domain knowledge loaded progressively by operation
│   ├── rules.md                        # ICME 2027 track budgets, deadlines & ieeeconf.cls v1.1 internals
│   ├── measurements.md                 # Measured ieeeconf.cls v1.1 geometry & camera-ready space budget
│   ├── compression.md                  # 6-page gap ledger, 10 compliant layout levers & runt accounting
│   ├── anonymity-and-authors.md        # Double-blind leak checklist & compact cameraready author recipe
│   ├── fact-check.md                   # Multimedia non-numeric claim bugs & anti-over-correction gate
│   └── pitfalls.md                     # Silent ieeeconf.cls, margin line-number, float & BibTeX traps
├── scripts/                            # Deterministic Python & Bash verification tools
│   ├── measure_layout.py               # Geometry, font ladder, pdffonts, orphan subsections & overflow
│   ├── check_anonymity.py              # 6-layer double-blind audit & camera-ready page-6 headroom
│   ├── find_runts.py                   # Paragraph & caption <=2-word last-line mapper
│   ├── check_citations.py              # Cite <-> bib <-> bbl audit, %-comment trap & contexts
│   ├── diff_numbers.py                 # Multiset numeric diff across PDF snapshots
│   ├── corpus_baseline.py              # Empirical corpus geometry & punctuation density profiler
│   └── verify_all.sh                   # One-shot latexmk rebuild + 5-gate compliance runner
├── requirements.txt                    # Python dependencies (pymupdf>=1.24)
└── LICENSE                             # MIT License
```

---

## 4. License & Attribution

Released under the **MIT License** — see [LICENSE](LICENSE).

- Copyright (c) 2026 Jintao Xu ([github.com/Taoger-Xu](https://github.com/Taoger-Xu))
- Measurement-driven workflow and base tooling adapted from [WaIdo/icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (Copyright (c) 2026 WaIdo, MIT License). Please preserve copyright notices and `SPDX-License-Identifier: MIT` headers when copying or modifying files.

**Scope Note**: This repository distributes skill documentation and measurement scripts only. The official IEEE SPS template (`ieeeconf.cls`, `IEEEtran.bst`) belongs to IEEE / IEEE Signal Processing Society (LPPL 1.3c / IEEE terms). Always verify final track announcements on the [official ICME 2027 website](https://2027.ieeeicme.org/).
