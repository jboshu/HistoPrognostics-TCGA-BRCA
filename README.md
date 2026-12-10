# HistoPrognostics — frozen external and cross-site validation of WSI-based recurrence prediction

Code, frozen model weights, and per-patient predictions for:

> **Histology-based prognostic signals fail to generalize beyond clinical variables in breast
> cancer recurrence prediction: systematic model development and frozen external validation on
> TCGA-BRCA** *(manuscript under review)*

The study asks whether the prognostic increment reported for H&E whole-slide images survives
transport to unseen patients. It does not: the image model collapses to chance both on a random
patient holdout (AUC 0.516) and when entire contributing institutions are held out (0.506), while
clinical-pathological variables retain the more transportable signal.

## What is in this release

| Component | Path | Notes |
|---|---|---|
| Tissue tiling / ROI | `preprocess_wsi.py` | Otsu foreground, 20x, 512 px, 4 spatial regions |
| Contrastive feature extraction | `contrastive/` | Inherited framework (see *Provenance*) |
| NMIL training & ablations | `mil/` | Single-variable ablation chain, 5 seeds per configuration |
| External holdout evaluation | `L1_holdout/` | 262 frozen-pipeline patients, DeLong, score-collapse diagnostics |
| Cross-site experiment | `_workspace/tss_experiment.py` | Leave-one-institution-out, pooled OOF predictions |
| Cross-site survival | `_workspace/tss_survival.py` | DFI/PFI, Cox, stage adjustment |
| Figure scripts | `_workspace/scripts_paper_figures_v2.py`, `_workspace/scripts_fig_ed6.py` | Fig 1–5, Extended Data 1–5 |
| Reference verification | `_workspace/ref_verify.py` | OpenAlex-based field-level check |
| Offline inference package | `L2_multicenter/inference_package/` | Frozen weights + SHA-256 manifests, CPU/GPU |
| Released predictions | `_workspace/tss_experiment/tss_oof_predictions.csv`, `L1_holdout/holdout_predictions.csv` | One row per patient |

## Requirements

Python 3.12. The reference environment is a virtualenv at `.venv_rocm`; the packages needed for
the analysis and figure code are listed in `requirements.txt`, plus PyTorch for training.

```bash
python -m venv .venv && . .venv/bin/activate      # or use .venv_rocm on Windows
pip install -r requirements.txt
pip install torch torchvision lifelines
```

## Reproducing the results

**1. Data.** Diagnostic H&E WSIs and clinical records come from the
[Genomic Data Commons](https://portal.gdc.cancer.gov/) (TCGA-BRCA). DFI/PFI endpoints come from
the Liu et al. 2018 Pan-Cancer Atlas clinical resource. Neither is redistributed here.

**2. Third-party weights.** Phikon-v2 is **not** included (1.2 GB, upstream redistribution terms).
Download it once:

```python
from transformers import AutoModel
AutoModel.from_pretrained("owkin/phikon-v2")   # then place under
                                              # L2_multicenter/inference_package/weights/phikon-v2/
```

Our own linear heads (15.9 MB) **are** included, with `WEIGHTS_MANIFEST.json` for integrity checks.

**3. Pipeline.**

```bash
python preprocess_wsi.py --config <tiling config>          # tiles + ROI
python contrastive/extract_embeddings.py                   # frozen Phikon-v2 features
python mil/run_800patient_experiments.py                   # 5-seed CV + ablation chain
python L1_holdout/l1_stage3_evaluate.py                    # frozen external validation
```

**4. Cross-site analysis** (needs only the cached embeddings; no re-extraction):

```bash
python _workspace/tss_experiment.py pool                   # 37 GB -> 800 x 1024, ~40 s on SSD
python _workspace/tss_experiment.py train --tss BH A2 A8
python _workspace/tss_experiment.py loo                    # 6 sites x 3 arms x 5 seeds
python _workspace/tss_survival.py                          # DFI/PFI C-index, Cox
```

**5. Figures.**

```bash
python _workspace/scripts_paper_figures_v2.py              # Fig 1-4
python _workspace/scripts_fig_ed6.py                       # Fig 5 (cross-site)
```

Figures are written to `_workspace/figures/` as 300 dpi PNG plus vector PDF.

## Deployment / third-party scoring

`L2_multicenter/inference_package/` contains a self-contained offline scorer that reproduces the
frozen pipeline exactly (verified: 10 cases, 121,409 tiles, maximum score deviation 1.19e-08
against tolerance 1e-4 — Supplementary Note S7). Raw slides never leave the host institution; only
a de-identified one-row-per-patient score table is returned.

```bash
python L2_multicenter/inference_package/l2_run.py \
  --slides_dir /path/to/svs --clinical_csv clinical.csv --work_dir out/
```

## Three implementation notes worth knowing

These cost us real time and are documented so they do not cost anyone else's:

1. **`lifelines.utils.concordance_index` expects predicted *survival times*.** Passing a risk
   score without negating it mirrors the C-index around 0.5 (our fusion arm reported 0.300
   instead of 0.700). We verify against `CoxPHFitter.concordance_index_`.
2. **`CoxPHFitter.params_` is the log-HR**, so `exp()` is required to obtain the HR. Printing the
   raw parameter yields impossible negative hazard ratios.
3. When holding out institutions by size, two sites tied at 78 patients after dropping unlabelled
   cases but had recurrence rates of 6.4% and 16.7%, so a rank-based rule silently selected the
   pathological one. Holdout sites are named explicitly.

## Provenance

The contrastive-learning and NMIL components build on the framework released with
*Fuster S, Khoraminia F, Silva-Rodríguez J, et al. Self-contrastive weakly supervised learning
framework for prognostic prediction using whole slide images* (see
`README_original_framework.md`). Our additions are the ablation protocol, the frozen external
validation, the cross-site experiment, the survival analyses, and the deployment package. The
upstream code is GPL-3.0; this release keeps that licence.

## Licence

GPL-3.0. See `LICENSE`.

## Citation

Archived at Zenodo: [10.5281/zenodo.25028706](https://doi.org/10.5281/zenodo.25028706) (concept DOI [10.5281/zenodo.25028705](https://doi.org/10.5281/zenodo.25028705)).

See `CITATION.cff`. Please cite both the software archive (Zenodo DOI) and the article.
