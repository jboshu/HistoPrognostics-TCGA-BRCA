# Supplementary Note S7 — Frozen deployment and consistency verification

## Table S7.1 Stage B full-pipeline consistency acceptance (10 cases, raw SVS re-run)

Each acceptance case was re-processed from the original whole-slide image through the
complete frozen pipeline (tissue detection, tiling at 20x/512 px, Phikon-v2 CLS embedding,
L2-normalized mean-pool, 15-checkpoint 5-fold ensemble scoring) and compared against the
internal reference (tile counts, stored embeddings, and published test-set probabilities).
Acceptance tolerance: 1e-4.

| Case | Tiles (rerun / reference) | Embedding max abs diff | Δ image | Δ fusion | Δ clinical | Verdict |
|---|---|---|---|---|---|---|
| TCGA-AC-A2B8 | 5085 / 5085 | 0 | 0 | 5.55e-17 | 0 | PASS |
| TCGA-A7-A26H | 4154 / 4154 | 0 | 0 | 0 | 0 | PASS |
| TCGA-BH-A18J | 17741 / 17741 | 0 | 0 | 0 | 0 | PASS |
| TCGA-B6-A0WZ | 14664 / 14664 | 0 | 0 | 0 | 0 | PASS |
| TCGA-B6-A0RP | 17065 / 17065 | 0 | 0 | 0 | 0 | PASS |
| TCGA-BH-A0AY | 14797 / 14797 | 0 | 0 | 5.55e-17 | 5.55e-17 | PASS |
| TCGA-C8-A26Z | 14100 / 14100 | 0 | 0 | 0 | 5.55e-17 | PASS |
| TCGA-A2-A0T3 | 11002 / 11002 | 1.04e-05 | 1.19e-08 | 1.19e-08 | 5.55e-17 | PASS |
| TCGA-AC-A3EH | 3135 / 3135 | 0 | 5.55e-17 | 0 | 0 | PASS |
| TCGA-B6-A0IQ | 19666 / 19666 | 0 | 0 | 0 | 0 | PASS |

**Summary.** 10/10 cases passed. Tile counts were identical for all 10 cases (121,409 tiles in total; per-case range 3,135-19,666). Embeddings were bit-identical in 9/10 cases; the single remaining case (TCGA-A2-A0T3) showed a maximum element-wise embedding deviation of 1.04e-05 (GPU floating-point non-determinism in large-batch inference), which propagated to score deviations of 1.19e-08 — still four orders of magnitude below the 1e-4 acceptance tolerance. Across all 30 ensemble-score comparisons, 22 were bit-exact, 28 were within one double-precision unit (<=1e-16), and the maximum deviation was 1.19e-08. There were zero tolerance violations. Total GPU runtime: 138.4 min (2026-08-20 18:28:56 to 2026-08-20 20:46:38).

The acceptance cases span the full dynamic range of internal test-set scores: fusion scores cover both internal extremes (0.3277-0.8502), clinical scores cover 0.2411-0.9665 (internal maximum 0.9665), and the image score covers the internal minimum (0.3297). Combined with Stage A acceptance (re-scoring from stored embeddings: 180/180 fold/ensemble probabilities reproduced, maximum deviation ~1.1e-16) and startup SHA-256 verification of all 17 weight files, these results establish that the deployable inference package reproduces the internal scoring pipeline within numerical noise, and that any deviation observed during hospital-site external validation reflects data distribution shift rather than software drift.
