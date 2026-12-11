# Figure legends

Manuscript: Endpoint-specific transport failure of histology-based recurrence prediction in breast cancer

Main figures are Figure 1-5. Supplementary Figure S1 and Extended Data Figures 1-5 are combined into the single Supplementary Information PDF, as the journal requires.

(summary)

**Fig 1 | Study design.** Internal development cohort, frozen pipeline (tiling → Phikon-v2 → NMIL → risk heads), internal evaluation, frozen L1 external validation, and the four-quadrant closure with the headline verdict.

**Fig 2 | Internal model development.** (a) Single-variable ablation waterfall; (b) aggregation/capacity/modality comparison; (c) internal test ROC curves with per-seed traces.

**Fig 3 | External validation.** (a) Internal vs external AUC forest plot with DeLong tests; (b) image-score density collapse (internal solid / external dashed, by outcome); (c) external ROC; (d) group-mean separation by cohort.

**Fig 4 | Signal attribution.** Four-quadrant classification/survival facet bars; C-index forest across paradigms and cohorts; univariate Cox HR forest with stage-adjustment annotation.

**Fig 5 | Cross-institution (institution-held-out) validation.** (a) AUC across the three validation layers (internal test, random holdout, pooled leave-one-institution-out) with 95% CI; (b) ensemble AUC on each held-out institution (5–21 events each), showing the image arm collapsing at five of six institutions and failing only at BH, where the seed spread was 0.435–0.821; (c) pooled cross-institution ROC over 507 patients and 87 events, one score per patient, each produced by a model blind to that patient's institution. Dashed lines mark chance.

**Extended Data Fig 1 | Cohort assembly and exclusions.** 

**Extended Data Fig 2 | Per-seed test AUC for all configurations.** 

**Extended Data Fig 3 | External Kaplan–Meier curves (DFI) by model score.** 

**Extended Data Fig 4 | Sensitivity analysis: recovering the corrupted slide (A1NF) and the disappearance of the fragile image KM significance.** 

**Extended Data Fig 5 | Calibration note: mean predicted probability vs observed recurrence rate.** 

**Fig S1 | Cross-consortium label-free replication (CPTAC-BRCA).** (a) Frozen-head score distribution across the four validation cohorts, with SD annotated above each box; the 20x CPTAC subgroup is split out from the 40x majority because the extractor was trained at 20x. (b) The variance ladder: SD contracts monotonically from internal test (0.0584) through random holdout (0.0251) and cross-institution (0.0172) to CPTAC (0.0165, and 0.0072 in the scale-matched 20x subgroup), while the mean stays within 0.478–0.493. (c) Tissue-sparsity control computed within each magnification stratum: score SD for slides below versus above the stratum-specific median tile count. The better-populated half was slightly more dispersed (20x: 0.0080 vs 0.0063; 40x: 0.0126 vs 0.0121), while tile count correlated negatively with score (pooled ρ = −0.43). (d) Score by pathological stage in CPTAC (Spearman ρ = −0.10, p = 0.34): no gradient, reproducing the TCGA result in a cohort where stage is recorded. This cohort has no public recurrence endpoint, so no AUC is computed and the panel tests mechanism only.

---
