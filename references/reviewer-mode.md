# ICME 2027 Reviewer Simulation Mode

## Purpose and strict read-only boundary

`reviewer` mode is an advisory pre-submission stress test simulating a skeptical **IEEE ICME 2027 Senior Area Chair / Reviewer**.

- **Read-only**: It must **never** edit the manuscript, run condensation edits, modify `GATE_STATE.json`, run `gate_tool.py`, or issue submission permission.
- **Evidence-anchored**: Do not invent vague criticisms just to sound harsh. Every concern must cite a concrete section, equation, figure, table, missing baseline/ablation, or claim-result mismatch. If raw logs or supplemental files were not supplied, state the uncertainty explicitly.

## Five multimedia reviewer lenses

Evaluate all five lenses before synthesizing `REVIEW_REPORT.md` (following `assets/REVIEW_REPORT.template.md`):

### 1. Novelty & Multimedia Positioning
- Is the multimedia problem (cross-modal alignment, video/audio/3D representation, compression, streaming, generation, quality assessment, multimedia system) clearly formulated?
- Are the closest prior works (from ICME, ACM MM, CVPR/ICCV/ECCV, ICASSP, TMM, TCSVT) cited and differentiated accurately?
- Does the core contribution go beyond a straightforward A + B module stacking? Are sweeping words (`"first"`, `"modality-agnostic"`, `"universal"`) earned?

### 2. Technical Soundness & Cross-Modal Formulation
- Are all equations, loss weights, fusion mechanisms, and training/inference stages reproducible from the text alone?
- Do mathematical symbols in Method match the architecture figure and caption legends?
- Is the claimed mechanism (e.g., *"reduces modality gap"*, *"suppresses temporal flicker"*) directly measured rather than merely asserted from a loss definition?

### 3. Experiments, Fairness & Efficiency Accounting
- Are strong, recent, directly comparable baselines included under matched backbones, input resolutions, frame counts/audio sampling rates, and training data?
- **Efficiency honesty**: When claiming real-time, lightweight, or fast inference, are FLOPs, parameter counts (full model vs. backbone), memory, and FPS/latency measured on the **same hardware, batch size, and precision**?
- **Component & modality ablations**: Does the ablation table isolate each proposed module *and* verify individual modality contributions (e.g., does a video-audio model still use audio rather than collapsing to visual shortcuts)?

### 4. Visual Presentation, Qualitative Honesty & 6-Page Density
- Within ICME's tight 6-page budget, does page 1 establish the problem, failure of prior art, core idea, and headline result?
- Are qualitative multi-panel comparisons (video frames, spectrograms, 3D renders, attention maps) legible at 100% print scale without tiny unreadable labels, and do they include challenging/failure cases rather than cherry-picked easy wins?
- Does every comparison table caption carry its exact scope qualifier (`zero-shot`, `comparable backbone`, `without extra data`)?

### 5. Reproducibility, Scope & Limitations
- Are dataset splits, frame sampling protocols, hyperparameters, and random-seed/variance sensitivity stated (or documented in the ≤ 20 MB anonymized supplemental `.zip`)?
- Are limitations and boundary conditions stated honestly rather than hidden?

## Twelve high-frequency rejection attack patterns

| Pattern | Skeptical ICME reviewer question | Minimum evidence that resolves it |
|---|---|---|
| **A + B incrementalism** | Is this more than plugging an existing adapter/attention block into a frozen backbone? | Direct comparison against naive fusion baselines + isolated interaction ablation. |
| **Modality shortcut** | Does the multi-modal gain survive when one modality is noisy, missing, or permuted? | Single-modality vs. multi-modal ablation or robustness check. |
| **Mismatched backbone/input** | Did you beat a ResNet/ViT-B baseline at 224 px using ViT-L or 384 px / 2× more frames? | Matched-backbone, matched-resolution row or explicit column annotations. |
| **Unfair efficiency claim** | Are FPS/latency numbers copied from other papers' older GPUs while yours ran FP16 on A100? | Same-GPU re-measurement or explicit hardware/precision footnote + FLOPs/Params. |
| **Unisolated loss/module** | With 4 loss terms (`L_1..L_4`), which term actually drives the gain and how sensitive are weights? | Leave-one-out / cumulative ablation + hyperparameter sensitivity curve/table. |
| **Cherry-picked visuals** | Qualitative Fig. 4 shows 2 easy scenes; where does the method fail? | Challenging edge cases + honest failure-mode discussion. |
| **Table/prose overclaim** | Abstract claims *"consistently outperforms SOTA across all benchmarks"*, yet Table 2 trails on 2 metrics. | Accurate scoping (*"achieves best overall R@1 and leads on 5 of 7 metrics"*). |
| **Main/supplement drift** | Does the supplemental PDF/code use a different architecture or trick than Section 3 describes? | Reconciled specification and exact hyperparameter table. |
| **Data/split leakage** | Were pretraining checkpoints exposed to the downstream evaluation benchmark? | Explicit pretraining-to-eval overlap check and zero-shot/fine-tuned split separation. |
| **Unreliable proxy/LLM metric** | If evaluated by GPT/VLM judge or perceptual proxy, does it agree with human/ground-truth scores? | Human correlation check, standard objective metrics alongside judge scores, or prompt disclosure. |
| **Opaque notation & figures** | Figure 2 has 15 unmarked arrows and symbols never defined in Section 3. | Clean legend aligned 1-to-1 with equations. |
| **Dubious citation record** | Cited paper `[14]` does not support the claim made in prose, or has wrong venue/year. | Verified Crossref/arXiv record + accurate prose characterization. |

## Advisory rating scale (1–10) & readiness verdict

| Score | Advisory interpretation |
|---|---|
| `1–3` | Clear reject risk (flawed core validation, broken fairness, or missing key evidence) |
| `4–5` | Weak reject / borderline-low (incremental or under-evidenced claims) |
| `6` | Borderline (sound engineering, survivable if framed accurately and gaps closed) |
| `7` | Weak accept potential (solid contribution and clean evidence; minor fixes needed) |
| `8` | Clear accept potential (well-positioned, thorough multi-modal validation, crisp 6-page presentation) |
| `9–10` | Oral / Best Paper contender |

Verdict rules:
- `READY: NO` — Central claim lacks essential evidence or has an unresolved fatal flaw.
- `READY: ALMOST` — Specific, bounded weaknesses that can be fixed (via fast ablation, analysis, or claim reframing) before the ICME deadline.
- `READY: YES` — No `CRITICAL` or `HIGH` acceptance risk remains. (Still requires `release` G0–G7 audit and advisor approval before CMT upload!)

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu)
