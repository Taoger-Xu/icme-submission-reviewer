---
name: icme-submission-reviewer
description: "ICME 2027 lab submission workflow on ieeeconf.cls v1.1 across three stages: (1) Student Self-Check & Lossless 6-Page Condensation (quick / condense), (2) Advisory Multimedia Reviewer Simulation with Defense Board (reviewer), and (3) Read-Only G0-G7 Release Gatekeeper with Crossref/arXiv citation verification and SHA-256 Advisor Approval (release)."
---

# ICME 2027 Submission Reviewer, Condenser & Lab Gatekeeper

Select the exact workflow requested by the user. Keep read/write boundaries strict: **`quick`, `reviewer`, and `release` are 100% read-only** (never modify manuscript files or upload to CMT). **Only `condense` may edit LaTeX files**, and by default it applies **layout-only** changes without altering a single word of prose, figure panel, table metric, or scientific claim.

| Stage & Workflow | Trigger | Output | Read/Write Authority |
|---|---|---|---|
| **1a. `quick`** (Student fast check) | quick check, daily iterate, what to fix next | `QUICK_REPORT.md` (<= 5 priority actions) + `FINDINGS.json` | **Read-only**; creates no Gate or approval files |
| **1b. `condense`** (Student lossless condensing) | over 6 pages, condense, fit page budget, camera-ready fit | Phase 0 Gap Ledger -> Phase A Floats/Tables -> Phase B Micro-typesetting + `verify_all.sh` | **Layout-only edits** after Phase 0 snapshot; zero prose/data deletion |
| **2. `reviewer`** (Academic stress test) | score paper, mock review, weaknesses, defense board | One advisory `REVIEW_REPORT.md` (1-10 score, `READY`, Defense Board) | **Read-only**; never changes Gate state or approves submission |
| **3. `release`** (Final G0-G7 + Advisor lock) | release audit, G0-G7 gates, advisor approval, ready to upload | `AUDIT_REPORT.md`, `GATE_DASHBOARD.png`, `screenshots/`, `APPROVAL_PACKET.md` -> `FINAL_APPROVED.png` | **Read-only** + isolated build + online Crossref/arXiv check + SHA-256 hash lock |

## Workflow instructions

### Stage 1a: `quick` (Daily self-check)
Run `python3 <skill-root>/scripts/audit.py --mode quick --track <regular|demo|rebuttal> --input <paper-dir-or-pdf>`. Focus the user on at most the top 5 actions. If page count exceeds the track ceiling (6p `regular`, 2p `demo`, 1p `rebuttal`), recommend Stage 1b (`condense`).

### Stage 1b: `condense` (Lossless page condensation & compliance)
1. **Phase 0 (Backup & Measure Only, then STOP)**: Ensure git commit or directory backup + baseline PDF exist. Run `measure_layout.py`, `check_anonymity.py`, `find_runts.py`, and `check_citations.py`. Account for `[cameraready]` author/acknowledgment headroom on page 6. Report the measured **Gap Ledger** and stop for confirmation.
2. **Phase A (Floats & Tables)**: Crop external figure bbox whitespace, pack multi-panel figures, tighten `booktabs`/`siunitx` tables (figure captions below, table captions above), enforce `[t]` placement and monotonic citation order.
3. **Phase B (Micro-typesetting & Bibliography)**: Enable `microtype`, clear `<= 2`-word runts via `\-` hyphenation or verified `\looseness=-1`, trim `IEEEtran.bst` URL bloat via `@IEEEtranBSTCTL` and balance page-6 columns with `\IEEEtriggeratref{XX}`, and pass `scripts/verify_all.sh --backup <baseline.pdf>`. Never hack `ieeeconf.cls` margins/skips or delete prose/evidence; propose 2-3 word trims to the author if layout levers run out.

### Stage 2: `reviewer` (Multimedia senior reviewer simulation)
Read [reviewer-mode](references/reviewer-mode.md) and follow [REVIEW_REPORT.template.md](assets/REVIEW_REPORT.template.md). Evaluate all 5 multimedia lenses and 12 rejection attack patterns. Anchor every critique in an exact paper location or missing comparison. Never invent fake flaws, never call an unverified citation hallucinated, and never alter `GATE_STATE.json`.

### Stage 3: `release` & Advisor Approval (`G0-G7`)
Read [gates-and-approval](references/gates-and-approval.md). Ask the user for `--identity-term` values (author names, university, lab, grant IDs) rather than guessing.
1. Run `python3 <skill-root>/scripts/audit.py --mode release --track <track> --input <dir> [--supplement supp.zip] --identity-term '...' --output <audit-dir>`.
2. Guide manual verification of `screenshots/` (`manual/G5_VISUAL_REVIEW.json`) and claims + `UNVERIFIED` citations (`manual/G6_CLAIM_EVIDENCE.json`) via `scripts/gate_tool.py set-gate`. Deterministic `FAIL` gates are locked until the manuscript is fixed and `release` is rerun.
3. When `G0-G7` all pass, present `GATE_DASHBOARD.png`, `APPROVAL_PACKET.md`, and `screenshots/` and state: `AWAITING ADVISOR APPROVAL. NOT YET APPROVED FOR CMT SUBMISSION.`
4. Run `scripts/gate_tool.py approve` **only** after explicit oral advisor confirmation, and run `scripts/gate_tool.py verify` right before CMT upload.

## Load references by operation

- ICME 2027 track rules, deadlines & `ieeeconf.cls` v1.1 internals: [rules](references/rules.md)
- Official `ieeeconf.cls` v1.1 measured geometry & camera-ready space budget: [measurements](references/measurements.md)
- 6-page gap ledger & compliant layout levers: [compression](references/compression.md)
- Double-blind leak audit & compact `cameraready` author blocks: [anonymity and authors](references/anonymity-and-authors.md)
- Five-lens ICME reviewer simulation & 12 attack patterns: [reviewer mode](references/reviewer-mode.md)
- `G0-G7` release gates & SHA-256 advisor approval protocol: [gates and approval](references/gates-and-approval.md)
- Auditing non-numeric claims without over-correcting: [fact checking](references/fact-check.md)
- Diagnosing silent `ieeeconf.cls`, review line-number, float & BibTeX traps: [pitfalls](references/pitfalls.md)

## License and attribution

MIT — see `LICENSE` and `NOTICE`. Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu).
Source: https://github.com/Taoger-Xu/icme-submission-reviewer
