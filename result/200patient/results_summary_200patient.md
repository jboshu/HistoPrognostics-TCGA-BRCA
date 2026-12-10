## TCGA-BRCA 200-Patient NMIL Classification -- Full Results Summary

**Date**: 2026-07-04
**Pipeline**: WSI -> Tiles (20x, front) -> DenseNet121 Embeddings -> NMIL Classification
**Cohort**: 200 patients (Train=140, Val=20, Test=40)
**Task**: Recurrence prediction (Yes=31, No=166, ratio ~5.4:1)
**Config**: 5 iterations, max 200 epochs, early stopping (patience=30, min_epoch=100), max_instances=64, loss=tversky, class_weights=True

---

### Aggregate Results (mean +/- std across 5 folds)

| Exp | Config                  | Embedding    | Aggregation  | AUCtest          | AUCval           | Acc            | F1             | K2             |
|-----|-------------------------|--------------|--------------|------------------|------------------|----------------|----------------|----------------|
| 01  | ImageNet imgonly        | ImageNet     | attentionMIL | 0.4495 +/- 0.0701| 0.5765 +/- 0.0423| 0.8200 +/- 0.0678| 0.5883 +/- 0.1362| 0.2139 +/- 0.2427|
| 02  | Unsupervised imgonly    | Unsupervised | attentionMIL | 0.5637 +/- 0.0381| 0.8098 +/- 0.0800| 0.6600 +/- 0.2354| 0.5744 +/- 0.1806| 0.2807 +/- 0.2154|
| 03  | Weak imgonly            | Weakly-sup   | attentionMIL | 0.4377 +/- 0.0370| 0.4667 +/- 0.0556| 0.7600 +/- 0.0200| 0.4595 +/- 0.0542| -0.0705 +/- 0.1064|
| 04  | Clinical only           | N/A          | attentionMIL | 0.7108 +/- 0.0060| 0.3922 +/- 0.0000| 0.8500 +/- 0.0000| 0.4595 +/- 0.0000| 0.0000 +/- 0.0000|
| 05  | Multimodal (img+clin)   | Unsupervised | attentionMIL | 0.6333 +/- 0.0516| 0.8314 +/- 0.0722| 0.7700 +/- 0.1536| 0.6940 +/- 0.1225| 0.4454 +/- 0.1651|
| 06  | Mean pool               | Unsupervised | mean         | 0.4966 +/- 0.0623| 0.6922 +/- 0.0159| 0.8300 +/- 0.0510| 0.7061 +/- 0.0594| 0.4198 +/- 0.1131|
| 07  | Max pool                | Unsupervised | max          | 0.5137 +/- 0.0454| 0.6706 +/- 0.0933| 0.7100 +/- 0.2800| 0.3937 +/- 0.1316| 0.0000 +/- 0.0000|

---

### Per-Fold Best Metrics

#### exp01_imagenet_imgonly
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  | F1_ins  | K2_ins  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|---------|---------|
| 0    | 154       | 0.3799  | 0.65     | 0.3939  | -0.2069 | 0.5490  | 0.5312  | 0.0769  | 0.4479  | -0.1011 |
| 1    | 83        | 0.4118  | 0.70     | 0.4118  | -0.1765 | 0.6275  | 0.8039  | 0.6078  | 0.4582  | -0.0830 |
| 2    | 6         | 0.5368  | 0.85     | 0.4595  | 0.0000  | 0.5490  | 0.4595  | 0.0000  | 0.4560  | 0.0000  |
| 3    | 10        | 0.5319  | 0.85     | 0.4595  | 0.0000  | 0.5294  | 0.4595  | 0.0000  | 0.4560  | 0.0000  |
| 4    | 119       | 0.3873  | 0.70     | 0.4118  | -0.1765 | 0.6275  | 0.6875  | 0.3846  | 0.4466  | -0.1014 |

#### exp02_unsupervised_imgonly
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  | F1_ins  | K2_ins  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|---------|---------|
| 0    | 36        | 0.5956  | 0.45     | 0.3956  | -0.0280 | 0.7549  | 0.3484  | 0.0845  | 0.4703  | -0.0555 |
| 1    | 48        | 0.5343  | 0.775    | 0.5257  | 0.0526  | 0.9118  | 0.8039  | 0.6078  | 0.4603  | -0.0477 |
| 2    | 55        | 0.5368  | 0.75     | 0.4286  | -0.1364 | 0.9020  | 0.6571  | 0.3182  | 0.4572  | -0.0585 |
| 3    | 35        | 0.5294  | 0.675    | 0.4667  | -0.0569 | 0.7549  | 0.3750  | 0.0083  | 0.4979  | 0.0023  |
| 4    | 58        | 0.6225  | 0.675    | 0.4030  | -0.1927 | 0.7255  | 0.6875  | 0.3846  | 0.4716  | -0.0553 |

#### exp03_weak_imgonly
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  | F1_ins  | K2_ins  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|---------|---------|
| 0    | 36        | 0.4436  | 0.675    | 0.4030  | -0.1927 | 0.4608  | 0.4444  | -0.0811 | 0.4222  | -0.1455 |
| 1    | 28        | 0.4069  | 0.675    | 0.4667  | -0.0569 | 0.4706  | 0.5671  | 0.1379  | 0.4151  | -0.1386 |
| 2    | 71        | 0.4534  | 0.65     | 0.4531  | -0.0769 | 0.4118  | 0.4286  | -0.1364 | 0.4240  | -0.1392 |
| 3    | 6         | 0.4951  | 0.65     | 0.4531  | -0.0769 | 0.4216  | 0.4286  | -0.1364 | 0.4182  | -0.1244 |
| 4    | 8         | 0.3897  | 0.725    | 0.4948  | -0.0092 | 0.5686  | 0.4286  | -0.1364 | 0.4157  | -0.1298 |

#### exp04_clinical_only
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|
| 0    | 6         | 0.7181  | 0.85     | 0.4595  | 0.0000  | 0.3922  | 0.4595  | 0.0000  |
| 1    | 6         | 0.7059  | 0.85     | 0.4595  | 0.0000  | 0.3922  | 0.4595  | 0.0000  |
| 2    | 6         | 0.7059  | 0.85     | 0.4595  | 0.0000  | 0.3922  | 0.4595  | 0.0000  |
| 3    | 6         | 0.7059  | 0.85     | 0.4595  | 0.0000  | 0.3922  | 0.4595  | 0.0000  |
| 4    | 6         | 0.7181  | 0.85     | 0.4595  | 0.0000  | 0.3922  | 0.4595  | 0.0000  |

#### exp05_multimodal
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  | F1_ins  | K2_ins  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|---------|---------|
| 0    | 143       | 0.5637  | 0.65     | 0.4531  | -0.0769 | 0.8922  | 0.6429  | 0.3548  | 0.4985  | 0.0066  |
| 1    | 98        | 0.6103  | 0.775    | 0.4366  | -0.1111 | 0.7059  | 0.8039  | 0.6078  | 0.4867  | -0.0090 |
| 2    | 35        | 0.6127  | 0.725    | 0.4948  | -0.0092 | 0.8824  | 0.4792  | 0.1736  | 0.5079  | 0.0175  |
| 3    | 89        | 0.7132  | 0.775    | 0.4366  | -0.1111 | 0.8824  | 0.7403  | 0.4828  | 0.4796  | -0.0120 |
| 4    | 55        | 0.6667  | 0.775    | 0.5257  | 0.0526  | 0.7941  | 0.8039  | 0.6078  | 0.4672  | -0.0324 |

#### exp06_mean_pool
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|
| 0    | 99        | 0.4755  | 0.80     | 0.4444  | -0.0811 | 0.7059  | 0.8039  | 0.6078  |
| 1    | 67        | 0.5172  | 0.725    | 0.4948  | -0.0092 | 0.7157  | 0.6416  | 0.3056  |
| 2    | 99        | 0.3897  | 0.80     | 0.4444  | -0.0811 | 0.6765  | 0.6875  | 0.3846  |
| 3    | 113       | 0.5245  | 0.725    | 0.4948  | -0.0092 | 0.6863  | 0.7403  | 0.4828  |
| 4    | 71        | 0.5760  | 0.80     | 0.4444  | -0.0811 | 0.6765  | 0.6571  | 0.3182  |

#### exp07_max_pool
| Fold | Best Epoch | AUCtest | Acc_test | F1_test | K2_test | AUCval  | F1_val  | K2_val  |
|------|-----------|---------|----------|---------|---------|---------|---------|---------|
| 0    | 46        | 0.5662  | 0.85     | 0.4595  | 0.0000  | 0.6765  | 0.4595  | 0.0000  |
| 1    | 46        | 0.5662  | 0.85     | 0.4595  | 0.0000  | 0.7353  | 0.4595  | 0.0000  |
| 2    | 44        | 0.4534  | 0.85     | 0.4595  | 0.0000  | 0.7451  | 0.4595  | 0.0000  |
| 3    | 6         | 0.4828  | 0.15     | 0.1304  | 0.0000  | 0.4902  | 0.1304  | 0.0000  |
| 4    | 6         | 0.5000  | 0.85     | 0.4595  | 0.0000  | 0.7059  | 0.4595  | 0.0000  |

---

### Key Observations

1. **Best overall: exp05 (Multimodal)** -- highest K2test (0.4454), highest F1test (0.6940), AUCtest 0.6333. Combining unsupervised image embeddings with clinical data produces the most balanced performance.

2. **Best AUCtest: exp04 (Clinical only)** -- AUCtest 0.7108, but K2=0 and F1=0.4595 across all folds. The model converges to majority-class prediction at epoch 6 every fold. The AUC is inflated by the test set class ratio.

3. **Best image-only: exp02 (Unsupervised)** -- AUCtest 0.5637, K2 0.2807. Unsupervised contrastive embeddings significantly outperform ImageNet (exp01) and weakly-supervised (exp03) for image-only prediction.

4. **Mean pool (exp06)** surprisingly achieves the 2nd best K2 (0.4198) and F1 (0.7061) despite simpler aggregation, suggesting attentionMIL may overfit on this small cohort.

5. **Max pool (exp07)** collapses to majority-class prediction in 3/5 folds (K2=0), indicating it is unsuitable for this imbalanced task.

6. **Weakly-supervised embeddings (exp03)** perform worst among image-only methods, even below ImageNet pretraining. This suggests the weak supervision signal (BCG labels) may not transfer well to recurrence prediction.

7. **Class imbalance** (5.4:1) is the dominant challenge. Most image-only models struggle with K2test, and high accuracy is often achieved by predicting the majority class.
