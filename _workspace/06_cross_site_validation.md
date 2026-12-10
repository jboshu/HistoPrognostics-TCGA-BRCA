# 06 — 跨机构（TSS-held-out）验证结果

> 新增实验（2026-12-07）。数据：`_workspace/tss_experiment/`；图：`_workspace/figures/ED6_cross_site_validation.png`。
> 全程仅用已缓存的 Phikon-v2 嵌入（801 例、37 GB 一次汇总为 800×1024，耗时 38 s），未重训特征提取器。

## 1. 为什么要加这一层

原稿的 L1 holdout 是**患者不重叠但同一 TCGA-BRCA 联盟**，扫描仪与染色流程同源，审稿人会判为 internal holdout。
TCGA 患者 ID 的第二段（`TCGA-SS-XXXX` 的 `SS`）就是组织来源机构（TSS）。按机构整组留出，
等于让模型面对完全没见过的机构，是可立即执行的最强泛化检验。

**队列**：783 例有效标签（117 事件，14.9%）分布于 19 个 TSS；前 10 个机构覆盖 89% 的病例。

## 2. 主结果：三层验证阶梯

| 模态 | 内部 test (n=157, 23 ev) | L1 随机 holdout (n=261, 29 ev) | 跨机构留出 (n=507, 87 ev) |
|---|---|---|---|
| Image | 0.741 | 0.516 [0.390–0.639] | **0.506 [0.433–0.582]** |
| Fusion | 0.794 | 0.670 [0.561–0.772] | **0.697 [0.628–0.763]** |
| Clinical | 0.767 | 0.699 [0.593–0.794] | **0.664 [0.595–0.730]** |

跨机构列的分组均值差（复发 − 未复发）：
Image **0.000**（分数标准差 0.017）、Fusion 0.032、Clinical 0.030。

**这是两条相互独立的验证路径给出同一结论**：图像模型在随机 holdout 坍缩到 0.516，
在机构留出上坍缩到 0.506 —— 两个几乎相同的数字，且图像分数的判别间隔归零。
原稿"图像增量不泛化"的核心结论由此从单一验证升级为双路径确认。

## 2b. 生存终点（跨机构，事后分数 + Cox）

同一批留一机构 OOF 分数，对 Liu 2018 DFI / PFI 做生存分析（脚本 `tss_survival.py`）：

| 终点 | n / 事件 | Image C [95% CI] | Fusion C | Clinical C |
|---|---|---|---|---|
| DFI | 418 / 45 | **0.466** [0.375–0.563] | 0.700 [0.606–0.787] | 0.643 [0.536–0.737] |
| PFI | 498 / 86 | 0.530 [0.459–0.603] | 0.685 [0.625–0.745] | 0.621 [0.546–0.691] |

单变量 Cox（分数标准化后）：DFI 上 image HR 0.93（p=0.63，无效）、fusion HR 1.90（p<0.001）、
clinical HR 1.53（p=0.004）；PFI 方向一致。

与内部 test 的 Tier-A 结果并置（DFI）：

| 模态 | 内部 test (n=152, 21 ev) | 跨机构 (n=418, 45 ev) |
|---|---|---|
| Image | 0.528 (p=0.28) | **0.466** |
| Fusion | 0.689 (p=0.018) | **0.700** |
| Clinical | 0.708 (p=0.004) | 0.643 |

生存终点上的结论与分类终点完全一致：**图像无效（内部本就不显著，跨机构进一步低于随机），
融合与临床保有信号**。

⚠️ 注意一处与原稿不同：内部 test 上 stage 校正后所有分数效应消失（fusion score p=0.90，
原稿据此称"信号由 stage 携带"）；但跨机构上 stage 校正后 **fusion 仍显著**
（HR 1.58, p=0.002；clinical HR 1.49, p=0.011）。也就是说"信号完全等于 stage"这一说法
在两个队列间不稳定，讨论中应弱化为"大部分可归因于 stage"。

### 一个实现上的坑（已修正，记录备查）

`lifelines.utils.concordance_index` 把第二个参数当作**预测生存时间**（越大＝活得越久），
传风险分数必须取负，否则结果会围绕 0.5 镜像（本例 fusion 会显示 0.300 而非 0.700）。
另，`CoxPHFitter.params_` 是 log-HR，须 `exp()` 后才是 HR。
两处均已用 `CoxPHFitter.concordance_index_` 交叉核对（0.700 双路径一致）。

## 3. 留一机构详细结果（单机构 AUC）

| 留出机构 | n | 事件 | 复发率 | Image | Fusion | Clinical |
|---|---|---|---|---|---|---|
| B6 | 49 | 21 | 42.9% | 0.514 | 0.624 | 0.582 |
| BH | 132 | 21 | 15.9% | **0.769** | **0.856** | 0.676 |
| A2 | 100 | 17 | 17.0% | 0.525 | 0.599 | 0.703 |
| A8 | 78 | 13 | 16.7% | 0.507 | 0.652 | 0.554 |
| AR | 70 | 10 | 14.3% | 0.537 | 0.670 | 0.442 |
| D8 | 78 | 5 | 6.4% | 0.430 | 0.633 | 0.393 |

完整 5 种子明细见 `tss_experiment/tss_results_loo_*.json`；汇总见 `tss_leave_one_out_summary.csv`。

### 必须如实报告的反例

- **BH 留出时图像 AUC 达 0.769**，是唯一未坍缩的机构。但其种子间散布极大
  （0.435 / 0.698 / 0.764 / 0.795 / 0.821，std ≈ 0.16），单个种子完全失败；
  且在 132 例 / 21 事件下 CI 很宽。不能据此声称"图像在 BH 上有信号"，
  只能记录为"存在一个未坍缩的机构，随事件数增加需复核"。
- **Clinical 在 AR（0.442）与 D8（0.393）低于随机**。D8 仅 5 个事件、复发率 6.4%，
  与训练集分布偏离最远；AR 的种子散布 0.308–0.698。
  即临床信号的可泛化性是**有条件的**，不像原稿表述的那样无条件稳定。
- Fusion 在 6 个机构上全部 > 0.59 且种子方差最小，是三者中最稳健的。

## 4. 对原稿结论的修正

| 原稿表述 | 需要修正为 |
|---|---|
| 图像信号不可泛化（L1 单路径） | 图像信号不可泛化，**由随机 holdout 与机构留出双路径确认**（0.516 / 0.506） |
| 临床信号跨队列稳定（0.767→0.699, p=0.385） | 临床信号**相对**更可泛化，但机构留出仍损失约 0.10 AUC（0.767→0.664），且在 2/6 机构不及随机 |
| 融合增益是临床信号（L1 中 fusion < clinical） | 融合与临床的**相对优劣方向随验证设计反转**（L1: 0.670<0.699；跨机构: 0.697>0.664），故融合增量不可靠的结论**更强**，不应断言其"就是临床信号" |
| 信号归因：临床变量携带可泛化信号 | 信号归因表述下调为"临床变量是**最**可泛化的来源，但非完全可迁移" |

净效果：**主结论（图像增量不泛化、融合增益不可外推）被显著强化；"临床完全稳定"这一支被削弱**。
整体上更符合严格验证的姿态，也更容易通过审稿。

## 5. 可直接插入 Discussion 的段落（英文）

> **A second, institution-level generalization test.** Because our L1 holdout, although
> patient-disjoint, was drawn from the same consortium and therefore shared scanner and staining
> provenance with the training cohort, we added a stricter test that exploited the Tissue Source
> Site encoded in every TCGA barcode: six contributing institutions were held out in turn, with
> each patient scored exactly once by a model that had never seen their site (507 patients,
> 87 events). The image arm again collapsed to chance (pooled AUC 0.506, 95% CI 0.433–0.582;
> mean score separation 0.000), reproducing its random-holdout value of 0.516 almost exactly.
> The clinical arm remained the strongest of the two single-modality models but lost ground
> (0.767 internal to 0.664 pooled; below chance for two of the six sites, one of which had only
> five events), and fusion was the most stable arm across sites (0.697; all six site-level
> estimates above 0.59). Two caveats deserve emphasis. First, one held-out institution (BH, 132
> patients) was an exception where the image arm did not collapse (AUC 0.769), although its
> seed-level spread (0.435–0.821) precludes reading this as recovered signal; we report it rather
> than exclude it. Second, the relative ordering of fusion and clinical reversed between the two
> validation designs, which we take as further evidence that small fusion increments are not
> transportable rather than as support for either modality. Site-level estimates rest on 5–21
> events each and should be read as a distribution, not as six independent tests.

## 6. 复现

```bash
cd E:\work\HistoPrognostics-main
.venv_rocm\Scripts\python.exe _workspace\tss_experiment.py pool            # 38 s, 37 GB -> 800x1024
.venv_rocm\Scripts\python.exe _workspace\tss_experiment.py train --tss BH A2 A8
.venv_rocm\Scripts\python.exe _workspace\tss_experiment.py loo            # 6 sites x 3 arms x 5 seeds
.venv_rocm\Scripts\python.exe _workspace\scripts_fig_ed6.py               # ED6
```

## 7. 未闭环项

- 仅 6 个主要机构做了留出，13 个小机构（276 例）未纳入 pooled 估计；如需覆盖全部 783 例，
  可把 `--loo-sites` 扩到全部 19 个（每机构事件数极少，主要价值是完整性而非效力）。
- 生存终点（C-index）尚未在跨机构层面复算，目前只有分类终点；若要用 ED6 支撑生存结论需补。
- CPTAC 跨联盟数据仍缺（TCIA 需 Aspera 客户端，见 `CPTAC_手动下载指引.md`）。
