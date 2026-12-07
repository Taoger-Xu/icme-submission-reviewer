# Fact-checking a condensed ICME paper: what breaks and how not to over-correct

Numeric errors are caught mechanically (`scripts/diff_numbers.py` between PDF snapshots, plus re-running table/figure scripts against experiment logs). In real audits of condensed multimedia and vision/audio papers, **the claims that break most often contain no numbers at all** — or arise when prose qualifiers get separated from comparison tables during layout changes.

## High-frequency claim failures in multimedia & multi-modal papers

| pattern | why it breaks | example & safe fix (propose to author) |
|---|---|---|
| **Superlative without its scope in the table caption** | Prose says *"among real-time / Comparable-backbone / zero-shot methods"*; the table caption says *"Comparison with state-of-the-art on MSR-VTT"* with no qualifier. Reviewers inspect tables first | Repeat the scope qualifier (`zero-shot`, `single-scale`, `≤100M params`, `without extra training data`) in **every** comparison table caption, and verify your own row satisfies that exact quantity (whole model vs. visual encoder backbone!) |
| **Modality / split generalization ("Both / Across all benchmarks")** | Reads as one smooth sentence, actually asserts `K` independent claims; if one dataset or modality transfers differently, the sentence contradicts Table 2 | Check every dataset/modality column before keeping *"consistently outperforms across all metrics"* — qualify *"on 5 of 6 metrics"* if one metric ties or trails |
| **FPS / latency / FLOPs across mismatched hardware or resolution** | Reporting your `FP16 TensorRT 256×256` FPS next to a baseline's `PyTorch FP32 384×384` FPS copied from their paper without marking the difference | Check resolution, precision, batch size, and GPU model; mark externally copied speeds (`†: as reported in [n]`) vs. re-measured on the same GPU |
| **Instruction / loss term written as guaranteed behavior** | *"The alignment loss eliminates modality hallucination"* — the loss penalizes misalignment, whereas eliminating hallucination is an empirical claim | Report what was measured (*"reduces hallucination rate by X% on..."*), not what the objective was designed to encourage |
| **Universal over cited works** | *"Existing video-language methods all rely on frame-level object detectors"* — falsified by one end-to-end paper already cited in Related Work | Restrict the domain accurately (*"detector-based methods [1–4]"*) instead of sweeping universals |
| **Ratio carried across a definition boundary** | *"4× fewer tokens, hence 4× faster training"* — attention is quadratic in sequence length while FFN/I/O is linear, so actual wall-clock speedup differs | Check actual training log wall-clock or FLOPs rather than extrapolating linearly |
| **Figure legend vs. algorithm discrepancy** | A schematic diagram's simplified formula or arrow direction contradicts Equation (3) in Method | Align the diagram notation with the exact equation symbol (`\bm{z}_t` vs `z_i`) |
| **Competitor modality / pretraining markers (`✓` / `–`)** | Third-party summary tables often use `–` to mean *"not reported OR not used"* and frequently mislist workshop papers as main-track venues | Evidence hierarchy below; transcribe comparison tables **by column name, not column position** |

## Evidence hierarchy

| rank | source | caveat |
|---|---|---|
| 1 | Local experiment logs, checkpoints, and evaluation JSON/CSV files | Re-run the table generator if present; bit-exact reproduction validates the pipeline |
| 2 | The cited paper's own tables and implementation section | Read the table legend carefully: an ambiguous `–` in one paper does not outrank explicit training details in the text |
| 3 | Third-party benchmark leaderboards / survey tables | Verify column order (`R@1 / R@5 / MedR` vs `mAP / R@1`) and venue (main conference vs. workshop page ranges) |
| 4 | Draft notes or post-hoc READMEs | Lowest rank; never override rank 1–2 evidence using notes |

## Guardrail against over-correction

Verifiers naturally ask *"Could a reviewer attack this?"* and rarely ask *"Did my edit undersell a true result?"*.

> **Principle**: Weakening a true scientific claim is the same class of error as leaving an inaccurate one.

Before proposing any factual wording change to the author, answer four questions:
1. **Which exact quantity is wrong?** (Backbone vs. full model? Frame FPS vs. clip latency? Training-time mechanism vs. inference-time cost?) If you can only say *"it sounds slightly strong"*, leave it untouched.
2. **Is the contradicting evidence unambiguous?**
3. **Does the contradicting evidence outrank the manuscript's source?**
4. **Does the proposed wording make the statement strictly more accurate, or merely weaker?** If merely weaker, discard it.

## "Cannot verify locally" ≠ "Wrong"

When a competitor PDF, per-seed log, or external checkpoint is not in the workspace, list the item in the report under **Could not verify locally** (stating *what to check*, *where*, and *what would change if mismatched*). Never edit the manuscript based on unverified guesses.

---

<!-- SPDX-License-Identifier: MIT -->
Part of [icme-submission-reviewer](https://github.com/Taoger-Xu/icme-submission-reviewer) · MIT © 2026 Jintao Xu (github.com/Taoger-Xu); adapted from [icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense) (MIT © 2026 WaIdo)
