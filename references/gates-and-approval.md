# ICME 2027 Release Gates (`G0–G7`) and Advisor Approval Workflow

## Gate statuses and locking rules

Every finding emitted by `scripts/audit.py` declares an explicit `gate_effect`:

| Student label | `gate_effect` | Gate outcome | Rule |
|---|---|---|---|
| **MUST FIX** | `FAIL` | `FAIL` (**locked**) | Verified official ICME / `ieeeconf.cls` / integrity violation. Cannot be overridden by `gate_tool.py`; fix the paper and rerun `audit.py --mode release`. |
| **CONFIRM** | `BLOCK` | `BLOCKED` | Missing manual inspection, unresolved online citation lookup, or tight camera-ready headroom requiring explicit sign-off via `gate_tool.py set-gate`. |
| **IMPROVE** | `NONE` | Advisory warning | Non-blocking polish suggestion; can coexist with `PASS`. |

All eight gates (`G0` through `G7`) must reach **`PASS`** before `gate_tool.py approve` will issue `FINAL_APPROVED.png`.

## The eight ICME 2027 gates

| Gate | Scope | What passes it |
|---|---|---|
| **G0** | Track profile & input inventory | Valid ICME 2027 track (`regular`=6p double-blind, `demo`=2p single-blind, `rebuttal`=1p), active `.tex` and `.pdf` located, `RULES_SNAPSHOT.md` recorded. |
| **G1** | Isolated build & source hygiene | Clean isolated `latexmk` compilation succeeds, zero `.blg` BibTeX errors, compiled PDF text fingerprint matches submitted `main.pdf`, and zero forbidden layout-breaking macros (`geometry`, `savetrees`, `titlesec`, negative `\vspace`, `\resizebox` on tables). *(Note: `hyperref` and `cleveref` are native to `ieeeconf.cls` v1.1 and permitted.)* |
| **G2** | ICME format, page budget & captions | Total pages ≤ track ceiling (6p / 2p / 1p **including references**), US Letter (`612 × 792 pt`), PDF size ≤ limit, `10 pt` body (`8 pt` captions/tables/footnotes/refs), no page numbers, no orphan `\subsection` (`X.1` without `X.2`), **figure captions below figures**, **table captions above tables**, abstract within word guidance. |
| **G3** | Double-blind anonymity & external links | *(Auto-PASS for single-blind `demo` track.)* For `regular`/`rebuttal`: `[doubleanonymous]` active, no manual unhidden `Acknowledgments` or body grant footnotes, clean PDF header & `/Author` metadata, zero leaks of `--identity-term` or `\addauthor` co-author names in PDF body/metadata, no first-person self-citations, no non-anonymous GitHub/HuggingFace/institutional URLs. |
| **G4** | Supplemental `.zip` & camera-ready headroom | Optional `--supplement` is a single `.zip` ≤ 20 MB (`100 MB` for demo) with **zero internal filename, metadata, or text leaks** (`__MACOSX`, `.git`, author/institution strings); page-6 slack is sufficient for `[cameraready]` author/acknowledgment expansion (or manually verified via a `[cameraready]` dry-run). |
| **G5** | Fonts, visuals & page renders | `pdffonts` confirms 100% embedded fonts and **zero Type 3** bitmap fonts; rendered PNG screenshots (`screenshots/page-*.png`) inspected for clipped figures, tiny in-figure text, and `Identity-H` warnings, then recorded in `manual/G5_VISUAL_REVIEW.json`. |
| **G6** | Citation authenticity & claim discipline | Active `.bib` keys pass offline checks (no `%` inside `@entry`, no missing keys/years/pages) AND online **Crossref / arXiv** verification (`MISMATCH` fails G6; `UNVERIFIED` must be resolved with DOI/publisher/arXiv evidence in `manual/G6_CLAIM_EVIDENCE.json`), plus major Abstract/Intro claims mapped to supporting tables/figures. |
| **G7** | Submission manifest & hash lock | SHA-256 hashes recorded for every active `.tex`, `.bib`, `main.pdf`, and `--supplement` archive; `gate_tool.py verify` confirms zero post-audit file modifications. |

## Lab student → advisor approval workflow

1. **Run the release audit** (supplying real lab/author/university identity terms for G3/G4 leak scanning):
   ```bash
   python3 scripts/audit.py --mode release --track regular \
     --input /path/to/paper \
     --supplement /path/to/supp.zip \
     --identity-term "Xiamen University" --identity-term "MediaLab" \
     --output /path/to/icme27-release-audit
   ```
2. **Complete manual visual & claim-citation verification (`G5` and `G6`)**:
   - Inspect `screenshots/` and fill `manual/G5_VISUAL_REVIEW.json`, then unlock `G5`:
     ```bash
     python3 scripts/gate_tool.py set-gate --audit-dir /path/to/icme27-release-audit \
       --gate G5 --status PASS --evidence "Inspected page renders and figure legibility." \
       --evidence-file /path/to/icme27-release-audit/manual/G5_VISUAL_REVIEW.json
     ```
   - Reconcile any `UNVERIFIED` citations and map main claims in `manual/G6_CLAIM_EVIDENCE.json`, then unlock `G6`:
     ```bash
     python3 scripts/gate_tool.py set-gate --audit-dir /path/to/icme27-release-audit \
       --gate G6 --status PASS --evidence "Verified claims and manual citation URLs." \
       --evidence-file /path/to/icme27-release-audit/manual/G6_CLAIM_EVIDENCE.json
     ```
3. **Present to advisor**:
   Send `GATE_DASHBOARD.png`, `APPROVAL_PACKET.md`, `screenshots/`, and `main.pdf` (plus `REVIEW_REPORT.md` if `reviewer` mode was run) to the advisor. Until the advisor confirms, state:
   `AWAITING ADVISOR APPROVAL. NOT YET APPROVED FOR CMT SUBMISSION.`
4. **Record oral advisor approval**:
   ```bash
   python3 scripts/gate_tool.py approve --audit-dir /path/to/icme27-release-audit \
     --approver "Prof. Advisor Name" \
     --confirmation "Advisor reviewed the gate dashboard, screenshots, and PDF and approved CMT upload."
   ```
5. **Final pre-upload hash check** (immediately before uploading to `cmt3.research.microsoft.com/IEEEICME2027`):
   ```bash
   python3 scripts/gate_tool.py verify --audit-dir /path/to/icme27-release-audit
   ```
   If any `.tex`, `.bib`, `.pdf`, or `.zip` file changed by even 1 byte after approval, `verify` exits non-zero and invalidates `FINAL_APPROVED.png`.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu)
