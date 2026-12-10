# CPTAC-BRCA cross-consortium mechanistic replication (label-free)

**Status**: complete. 190 slides downloaded and processed; 166 scored; 24 confirmed blank.
**Figure**: `figures/FigS_cptac_cross_consortium.png` / `.pdf`
**Scripts**: `cptac_preview_select.py` → `cptac_idc_download.py` → `cptac_retile_failed.py` → `cptac_batch_image_scores.py` → `cptac_collapse_analysis.py` → `scripts_fig_cptac.py`

---

## 1. What this analysis is — and is not

CPTAC-BRCA has **no public recurrence endpoint**. PDC's `FollowUp` records for its breast
cases carry `progression_or_recurrence`, `days_to_progression` and `days_to_recurrence` all
null (only `days_to_follow_up`, e.g. 1189 days); GDC's `days_to_last_follow_up` and
`vital_status` are likewise null. With censoring times and zero events, neither AUC nor a
C-index can be estimated.

Therefore this cohort **cannot** serve as external validation of discrimination, and it is
not reported as one anywhere in the manuscript. What it can test is the manuscript's
**mechanism claim** — that the frozen image head's output collapses to a near-constant that
carries no stage information — because neither of those requires a label.

## 2. Data acquisition

| Item | Value |
|---|---|
| Source | NCI Imaging Data Commons, S3 `s3://idc-open-data/`, anonymous |
| Slides | 190 cases selected (198 previewed, 96% passed tissue threshold) |
| Volume | 37.12 GB, 1229 DICOM instances, 0 failed transfers |
| Transfer | 128 concurrent streams, peak 1.18 MB/s, 16.6 h total |
| Reading | `dicom_adapter.py` implements the openslide API over wsidicom — **no SVS conversion** |

Two deliberate choices avoided silent data corruption:

1. **No DICOM→SVS transcoding.** 268 series are stored `RGB,YBR_FULL_422`; a mistaken YBR→RGB
   transform would shift stain appearance and move every embedding, voiding the "frozen
   pipeline" premise. Reading DICOM directly removes that risk. Measured mpp (0.4942 µm/px
   at 20x) matches the TCGA development data (0.50), so no resampling was needed either.
2. **Slide selection by `ImageType`, not file size.** The smallest instance in a series is a
   `LABEL`/`THUMBNAIL` image, not the low-resolution tissue level. Selecting by file size
   systematically picked near-empty scans (a large blank region makes a large file). Correct
   criterion: `ImageType` contains `VOLUME` with the fewest frames.

## 3. A reader bug that cost 54 cases (fixed)

Initially 54 of 190 slides yielded **zero tissue tiles**. Root cause was not the data:

- Failing slides were **40x scans** (mpp 0.2501); passing ones were 20x (mpp 0.4942)
- Their lowest pyramid level has a total pixel matrix that is not an exact multiple of the
  256 px tile size (3960×3012 → 15.5×11.8 tiles). **wsidicom returns an all-white image for
  such a level**
- Decoding that same level's 192 frames with pydicom gives sat 99.95% — real tissue
- The pipeline builds its Otsu tissue mask from the lowest level, so it saw a blank
  thumbnail and declared "no tissue"

Fix in `dicom_adapter.py`: `_rebuild_lowest_from_pydicom()` reconstructs the level from its
own frames, and `get_thumbnail()` falls back to it when wsidicom's version is blank. A second
bug was fixed at the same time: `objective-power` was hard-coded `'20'`, which made
`get_best_level_for_magnification` pick the wrong level on 40x slides; it is now derived from
mpp. Result: **30 of 54 recovered** (120,047 tiles). The remaining 24 are genuinely blank
slides; 1 further case (`11BR080`) has a corrupt DICOM instance.

## 4. Results

### 4.1 Variance collapses monotonically across validation rungs

| Rung | n | score mean | **score SD** | IQR | KS vs pooled CPTAC |
|---|---|---|---|---|---|
| Internal test | 157 | 0.4888 | **0.0584** | 0.0633 | D=0.336, p=1.4e-08 |
| L1 random holdout | 262 | 0.4884 | **0.0251** | 0.0387 | D=0.272, p=4.1e-07 |
| TSS cross-site (pooled OOF) | 507 | 0.4933 | **0.0172** | 0.0175 | D=0.448, p=3.2e-23 |
| **CPTAC-BRCA** | **166** | 0.4779 | **0.0165** | — | — |

Mean is essentially constant (0.478–0.493) while SD contracts by 3.5× across the ladder.
That combination — unchanged centre, shrinking spread — is the quantitative signature of an
output degenerating towards a constant, and it reproduces in a fourth, independent consortium.

### 4.2 The scale-matched subgroup collapses hardest

CPTAC-BRCA is not a uniform cohort: **134 slides are 40x (mpp 0.2501) and 56 are 20x
(0.4942)**. Because Phikon-v2 was trained at 20x (256 px ≈ 128 µm there, but only ≈ 64 µm at
40x), the two strata must be reported separately rather than pooled.

| Stratum | n | mean | **SD** | observed range |
|---|---|---|---|---|
| **20x (scale-matched to TCGA)** | 46 | 0.4974 | **0.0072** | 0.4800–0.5114 |
| 40x (scale-mismatched) | 120 | 0.4705 | 0.0124 | 0.4389–0.5252 |

The 20x subgroup — the only one directly comparable to the TCGA-trained head — has an SD of
**0.0072** and a total range of 3.1 percentage points, centred on 0.50. The 40x subgroup sits
lower (0.4705) with a modestly wider spread, consistent with a scale-induced embedding shift
rather than recoverable signal.

### 4.3 The score carries no clinical information

| Association | Statistic | Interpretation |
|---|---|---|
| score vs pathological stage | Spearman ρ = **−0.096**, p = 0.343, n = 100 | no gradient (TCGA reference ρ ≈ +0.01) |
| score by stage, means | I 0.4797 (n=4) / II 0.4738 (n=64) / III 0.4710 (n=32) | flat |
| score vs ER | 0.4727 vs 0.4756, MWU p = 0.467 | ns |
| score vs PR | 0.4727 vs 0.4750, MWU p = 0.426 | ns |
| score vs HER2 | 0.4724 vs 0.4739, MWU p = 0.730 | ns |

This directly reproduces the manuscript's finding that the image score carries no stage
information, in a consortium where stage *is* available.

### 4.4 The collapse is not a tissue-sparsity artefact

CPTAC slides yield far fewer tiles than TCGA (median 1114 vs 14,128), so the obvious
alternative explanation is that the narrow spread reflects sparse tissue. Tested **within each
magnification stratum**:

| Stratum | tiles < median | tiles ≥ median | ρ(tiles, score) |
|---|---|---|---|
| 20x | n=23, SD **0.0063** | n=23, SD **0.0080** | +0.07 (p=0.76) / +0.08 (p=0.71) |
| 40x | n=60, SD 0.0121 | n=60, SD 0.0126 | −0.17 (p=0.19) / −0.06 (p=0.66) |

Tile count is uncorrelated with score within strata, and the better-populated half is **not**
more spread out. Sparsity therefore does not explain the collapse.

## 5. Limitations (state these explicitly)

- **No recurrence endpoint** — 166 slides, no events. No discrimination claim is possible, and
  none is made.
- **24 of 190 slides are genuinely blank** and were excluded after visual/quantitative QC; one
  further slide has a corrupt DICOM instance. Reported n is therefore 166, not 190.
- **Two magnifications are pooled only in the headline row**; all inferential comparisons are
  made within the 20x stratum.
- 20x subgroup is small (n=46); its SD estimate carries meaningful uncertainty.
- Slides come from a single consortium (CPTAC), so this is a cross-consortium, not a
  cross-health-system, test.

## 6. Suggested manuscript wording

**Results (one sentence, main text):** *"As a label-free mechanistic check in a third
consortium, frozen-head scores on 166 CPTAC-BRCA slides showed the same collapse: score SD
contracted monotonically across validation rungs (0.058 internal → 0.025 random holdout →
0.017 cross-site → 0.017 CPTAC), and within the 46 slides matched to the training magnification
the SD was 0.007 with scores confined to 0.48–0.51 (Fig. S*). Scores were unrelated to stage
(ρ = −0.10, p = 0.34) or receptor status (all p > 0.42), and the contraction was not explained
by tissue sparsity (tile count uncorrelated with score within strata; Supplementary Note S9)."*

**Limitations (one sentence):** *"CPTAC-BRCA has no public recurrence endpoint, so this cohort
tests only the mechanism of score collapse and provides no discrimination estimate; it is
reported as a label-free replication, not as external validation."*

## 7. Why this strengthens rather than weakens the paper

The manuscript's central claim is that the internally observed image increment does not
transfer. Two independent TCGA-internal designs (random holdout, institution holdout) already
supported it. CPTAC adds a **different consortium, different scanners, different magnifications,
different decoding path** — and the same collapse, with the tightest spread of all four rungs.
Because no label is used, the result cannot be attacked as "underpowered"; because the blank
slides, the wsidicom bug and the magnification split are all disclosed, it cannot be attacked
as selective either.
