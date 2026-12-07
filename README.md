# icme-submission-reviewer

**English** · [简体中文](README.zh-CN.md)

A LaTeX condensation, double-blind audit, and format-check toolkit for **IEEE ICME 2027 authors** (aligned with the [official guidelines](https://2027.ieeeicme.org/authors/initial-author-instructions) and [IEEE SPS template](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj)). Works directly as an AI skill in **Claude Code** and **OpenAI Codex**, or standalone from the command line.

Built for the four problems authors care about most before the deadline:
- **Over the page limit**: Fit your paper into **≤ 6 pages (including references)** *without* letting AI rewrite your prose or cut your figures and tables;
- **Double-blind desk-rejection risks**: Catch forgotten acknowledgments/grants, `"our previous work"` self-citations, non-anonymous GitHub links, and author names hidden in PDF metadata;
- **The camera-ready page-7 trap**: Avoid packing a blind draft to `6.00` pages only to spill onto page 7 once real authors, affiliations, and acknowledgments are restored upon acceptance;
- **Format & silent build bugs**: Catch unembedded or Type 3 fonts, out-of-order floats, silently dropped BibTeX entries, and accidentally deleted experimental numbers.

---

## Core Features

1. **Lossless Page Condensation (Zero Text Edits, Zero Cut Figures/Tables)**
   - Runs in three controlled steps: **measure the gap → tighten figures & tables → fine-tune body typesetting & bibliography**.
   - **Strict red lines**: Never rewrites your sentences, never drops table columns or figure panels, and never hacks template margins. If layout alone cannot close the gap, it stops and lists exact 2–3 word trim suggestions for *you* to decide.
2. **ICME 2027 Format Compliance Check**
   - Verifies page limits (Regular/Special Session ≤ 6 pages / Demo ≤ 2 pages / Rebuttal ≤ 1 page), US Letter size, font rules, abstract word count (100–150 words), no page numbers, 100% embedded fonts, and zero Type 3 fonts.
3. **Double-Blind Leak Audit & Camera-Ready Space Forecast**
   - Scans both `.tex` and the compiled PDF (including PDF metadata) for leaked author names, affiliations, emails, visible grant notes, first-person self-citations, and non-anonymous links.
   - Estimates the extra space needed when switching back to `cameraready` mode so your accepted paper still fits in 6 pages.
4. **Bibliography Audit & Experimental Number Safeguard**
   - Verifies every citation matches `.bib` and `.bbl`, catching missing years/pages and `.bib` syntax traps that silently drop references.
   - Compares all numbers before and after every edit to guarantee zero experimental results are lost.

---

## Usage Guide

### 1. Install

Requires a TeX distribution with `latexmk` and Python 3.8+ (plus `poppler-utils` / `brew install poppler` recommended for font embedding checks):

```bash
pip install pymupdf
```

Clone into your AI agent's skills folder (or anywhere locally to run the scripts):

```bash
# Claude Code
git clone https://github.com/Taoger-Xu/icme-submission-reviewer.git ~/.claude/skills/icme-submission-reviewer

# OpenAI Codex
git clone https://github.com/Taoger-Xu/icme-submission-reviewer.git ~/.codex/skills/icme-submission-reviewer
```

### 2. Back Up Your Paper First

Always snapshot your full LaTeX folder and keep a baseline PDF before condensing:

```bash
git add -A && git commit -m "backup before condense"
mkdir -p backup && cp main.pdf backup/baseline.pdf
```

### 3. Run

#### Option A: With Claude Code / Codex (Recommended)

Open your agent in the paper's folder and ask:

- **Double-blind submission (condense to ≤ 6 pages + compliance check)**:
  > Use `icme-submission-reviewer` to fit this paper within ICME 2027's 6-page limit (double-blind) while keeping room for camera-ready authors and acknowledgments. Measure first, show me the gap report, and wait for my confirmation. Do not edit my text or cut any figure/table content.

- **Accepted Camera-Ready paper**:
  > Use `icme-submission-reviewer` in `camera-ready` mode to restore authors, affiliations, and acknowledgments while keeping the full paper within 6 pages with balanced final columns.

- **Demo paper (≤ 2 pages, single-blind)**:
  > Use `icme-submission-reviewer` for the ICME 2027 `demo` track (2-page limit, single-blind) to check compliance and condense layout.

#### Option B: Command-Line Scripts

Run from your paper directory (replace `$SKILL_DIR` with your clone path, e.g. `~/.claude/skills/icme-submission-reviewer`):

```bash
# Rebuild and run all checks at once (layout + double-blind + runts + citations + number diff)
bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf
```

Or run individual checks as needed:

| Script | What it checks |
|---|---|
| `scripts/measure_layout.py main.pdf` | Page limit, overflow lines, fonts, abstract word count, and build warnings (add `--track demo` for demos) |
| `scripts/check_anonymity.py main.pdf --main main.tex` | Double-blind leaks (text + metadata + links) and page-6 camera-ready space forecast (add `--mode camera-ready` for final) |
| `scripts/find_runts.py main.pdf --main main.tex` | Paragraphs and captions ending with a 1–2 word last line that wastes vertical space |
| `scripts/check_citations.py --main main.tex` | Uncited/missing references, duplicates, and `.bib` errors |
| `scripts/diff_numbers.py backup/baseline.pdf main.pdf` | Confirms no experimental numbers disappeared between builds |
| `scripts/corpus_baseline.py papers/ --also main.pdf` | Compares your layout metrics against a folder of accepted papers |

---

## License

MIT License — see [LICENSE](LICENSE). Copyright (c) 2026 Jintao Xu ([Taoger-Xu](https://github.com/Taoger-Xu)); adapted from [WaIdo/icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo). Always check the [official ICME 2027 website](https://2027.ieeeicme.org/) for final submission announcements.
