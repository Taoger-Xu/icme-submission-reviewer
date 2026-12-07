# icme-submission-reviewer

**English** · [简体中文](README.zh-CN.md)

An end-to-end **IEEE ICME 2027 submission skill and CLI gatekeeper** built for research groups preparing submissions around a three-step workflow: **Self-Check & Lossless Condensation → Reviewer Stress-Test → Sign-Off Lock** (aligned with the [official ICME 2027 instructions](https://2027.ieeeicme.org/authors/initial-author-instructions) and [`ieeeconf.cls` v1.1 template](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj)). Works in **Claude Code** and **OpenAI Codex**, or directly from the terminal.

![ICME 2027 Submission Reviewer Architecture Poster](assets/poster-usagi.png)

Solves the five problems that derail ICME submissions before the deadline:
- **Over the 6-page limit**: Fit into **≤ 6 pages (including references)** *without* letting AI rewrite your prose, drop figure panels/table rows, or lose experimental numbers;
- **The camera-ready page-7 trap**: Avoid packing a blind draft to `6.00` pages only to spill onto page 7 once authors, affiliations, and acknowledgments return upon acceptance;
- **Double-blind & format desk-rejections**: Catch unhidden acknowledgments/grants, `"our previous work"` self-citations, author leaks inside `supp.zip`, unembedded/Type 3 fonts, and wrong caption positions;
- **Hallucinated `.bib` citations**: Catch fabricated or mismatched DOIs/arXiv entries generated during AI-assisted literature drafting;
- **Post-approval drift**: Prevent last-minute unreviewed edits after advisor/lead sign-off.

---

## Core Features (Three-Step Research Group Workflow)

### Step 1: Self-Check & Lossless Condensation (`quick` + `condense`)
- **Daily Fast Check (`quick`, read-only)**: Scans forbidden layout hacks (`\resizebox`, negative `\vspace`, swapped figure/table caption placement), anonymity leaks, and overclaims in seconds, returning **at most the top 5 priority fixes**.
- **Lossless 6-Page Condensation (`condense`, zero prose edits)**: Condenses papers into ≤ 6 pages (or ≤ 2 pages for Demos) via *measure gap → tighten figures/tables → fine-tune body typesetting & bibliography*. **Never edits your words, never cuts panels/metrics, verifies zero lost numbers**, and reserves page-6 room for camera-ready authors.

### Step 2: Senior Reviewer Stress-Test (`reviewer`, read-only)
- Simulates a skeptical ICME senior reviewer across **5 multimedia lenses** (novelty, cross-modal soundness, matched-budget baselines & ablations, visual/qualitative honesty, reproducibility) and **12 rejection attack patterns**, producing a `1–10` score, `READY: YES / ALMOST / NO`, minimum safe fixes, and a **Rebuttal Defense Board**.

### Step 3: Final `G0–G7` Gatekeeper & Sign-Off Hash Lock (`release`, read-only)
- **Eight Release Gates (`G0–G7`)**: Runs an isolated `latexmk` build (verifying source matches the PDF), **verifies cited papers online via Crossref & arXiv**, inspects inside supplemental `.zip` (≤ 20 MB) for hidden identity/OS leaks, and renders page screenshots + `GATE_DASHBOARD.png`.
- **SHA-256 Sign-Off Lock**: Once all gates pass and the advisor/lead approves, `gate_tool.py approve` issues `FINAL_APPROVED.png` bound to every tracked file's SHA-256 hash. **Any 1-byte post-approval edit immediately invalidates pre-upload verification.**

---

## Usage Guide

### 1. Install

Requires TeX (`latexmk`), Python 3.8+, and `poppler-utils` (`brew install poppler` / `sudo apt install poppler-utils`):

```bash
pip install pymupdf
git clone https://github.com/Taoger-Xu/icme-submission-reviewer.git ~/.claude/skills/icme-submission-reviewer
# For Codex: ~/.codex/skills/icme-submission-reviewer
```

### 2. Three-Step Workflow (AI Agent or CLI)

Before condensing, always snapshot your paper folder (`git add -A && git commit -m "backup"`) and copy `main.pdf` to `backup/baseline.pdf`.

#### Step 1: Self-Check & Lossless Condensation
- **Ask Claude Code / Codex**:
  > Use `icme-submission-reviewer` to run a `quick` self-check on this paper. If it exceeds 6 pages, run `condense` (double-blind, reserving camera-ready author space): measure and show me the gap report first, then wait for confirmation. Do not edit my prose or cut figure/table content.
- **Or via CLI**:
  ```bash
  # Fast top-5 action check
  python3 $SKILL_DIR/scripts/audit.py --mode quick --input .
  # Rebuild + verify layout, anonymity, runts, citations & zero lost numbers during condensation
  bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf
  ```

#### Step 2: Reviewer Simulation
- **Ask Claude Code / Codex**:
  > Use `icme-submission-reviewer` in `reviewer` mode. Score this ICME paper 1-10, rank the top acceptance risks with minimum fixes, give `READY: YES/ALMOST/NO`, and generate the Defense Board.

#### Step 3: Final `G0–G7` Audit & Sign-Off (Before CMT Upload)
```bash
# 1. Run full G0-G7 release audit (isolated build + Crossref/arXiv check + supp.zip scan + dashboard)
python3 $SKILL_DIR/scripts/audit.py --mode release --track regular \
  --input . --supplement supp.zip \
  --identity-term "YourInstituteOrCompany" --identity-term "YourGroupName" \
  --output ./icme27-audit

# 2. Complete manual/G5_VISUAL_REVIEW.json & G6_CLAIM_EVIDENCE.json, unlock G5/G6 via gate_tool.py set-gate,
#    and present GATE_DASHBOARD.png + screenshots/ for review.

# 3. After explicit approval from your advisor / group lead, record sign-off & lock file hashes
python3 $SKILL_DIR/scripts/gate_tool.py approve --audit-dir ./icme27-audit \
  --approver "Lead / Advisor Name" --confirmation "Reviewed dashboard, screenshots, and PDF and approved CMT upload."

# 4. Verify zero post-approval file changes immediately before CMT upload
python3 $SKILL_DIR/scripts/gate_tool.py verify --audit-dir ./icme27-audit
```
*(For Demo track, pass `--track demo`; for accepted final papers, pass `--mode camera-ready` to `verify_all.sh`.)*

---

## Script Reference

| Script | Purpose |
|---|---|
| `scripts/audit.py` | `quick` daily check (top-5 fixes) and `release` `G0–G7` Gatekeeper |
| `scripts/gate_tool.py` | Manual gate sign-off (`set-gate`), approval recording (`approve`), and hash check (`verify`) |
| `scripts/online_citations.py` | Offline `.bib` check + online Crossref / arXiv reference verification |
| `scripts/verify_all.sh` | One-shot rebuild + layout, double-blind, runt, citation & number-preservation gates |
| `scripts/measure_layout.py` / `check_anonymity.py` / `find_runts.py` / `diff_numbers.py` | Granular layout measurement, anonymity & page-6 headroom forecast, runt finder, and numeric diff |

---

## License & Attribution

MIT License — see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright (c) 2026 Jintao Xu ([Taoger-Xu](https://github.com/Taoger-Xu)). Condensation measurements adapted from [WaIdo/icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense); gatekeeper workflow inspired by [SuDIS-ZJU/sudis-aaai-submission-reviewer](https://github.com/SuDIS-ZJU/sudis-aaai-submission-reviewer). Always check the [official ICME 2027 website](https://2027.ieeeicme.org/) before submitting.
