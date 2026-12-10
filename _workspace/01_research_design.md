# 01_research_design — 修订版研究设计（严格验证 / 阴性结果定位）

> 版本 v2.0（2026-08-18）；取代论文规划报告.md v1.0 的阳性叙事框架。

## 1. 标题方向（修订）

主推：
**"Histological Deep Learning Features Do Not Generalize Beyond Clinical Variables for Breast Cancer Recurrence Prediction: A Rigorous Internal–External Validation Study on TCGA-BRCA"**

备选：
- "Where Does the Generalizable Prognostic Signal Reside? A Four-Quadrant Validation of Histology, Clinical Variables, and Their Fusion in TCGA-BRCA Recurrence Prediction"
- "Simple Models, Honest Benchmarks: Systematic Ablation and External Validation Reveal Stage-Carried Prognostic Signal in Breast Cancer Histopathology"

## 2. 研究问题与假设（修订）

- RQ1（方法学）：在弱信号、小样本的 WSI 预后任务中，训练配方与聚合复杂度的系统性影响是什么？
  → H1：简单配方（mean-pool + 线性头 + BCE + 平衡采样 + Adam）系统性优于复杂注意力/深度模型。（内部证据充分，支持）
- RQ2（验证学，核心）：内部观察到的"图像信号与融合增益"是否泛化到从未参与训练/调参的独立患者队列？
  → H2：图像与融合增益可泛化。（**被拒绝**：image 外部 AUC 0.516，p=0.011；融合增益方向反转）
- RQ3（信号归因）：可泛化的预后信号由什么携带？
  → H3：由临床病理变量（Stage 主导）携带。（支持：clinical 内外稳定 0.767→0.699 ns；四象限一致）
- RQ4（终点一致性）：分类终点（复发二分类）与时间-事件终点（DFI/PFI）的结论是否闭环？
  → 支持：图像在两个终点、两种训练范式（事后/端到端）下均无稳健信号。

## 3. 设计类型

回顾性诊断/预后模型开发与验证研究（model development + L1 computational external validation），
报告遵循 TRIPOD-AI；阴性结果报告遵循负面结果报告最佳实践（完整报告所有预设终点，不挑选）。

## 4. 队列

| 队列 | n | 事件 | 用途 |
|---|---|---|---|
| 内部 Train | 547 | ~82 | 训练（5 种子同划分 CV） |
| 内部 Val | 79 | 12 | 早停/阈值（仅） |
| 内部 Test | 157 | 23 | 内部评估（患者级） |
| 生存子集（Test，Liu 终点可用） | 152 | 21 | C-index/KM |
| **外部保留集（L1）** | 262（261 有效） | 29 | **冻结管线外部验证，零重叠** |

标签：5 年内复发（new_tumor_event 口径）；生存终点：Liu 2018 PanCanAtlas DFI/PFI（内部经本地 XML 交叉校正，外部直接取 Liu）。

## 5. 干预/模型

- 图像管线（冻结）：preprocess_wsi（20x/512px/n_regions=4/roi=front）→ Phikon-v2（ViT-L/16，1024d）→ mean-pool → 线性头（~2K 参数）；15 检查点（5 折 × 3 模型）softmax 均值集成。
- 融合：1024d 图像 + 7 临床变量（Age/100、Gender、ER、PR、HER2、Stage、组织学类型）拼接 → 线性头。
- 临床基线：同 7 变量 logistic 回归。
- 生存头：事后分数 + Cox 分析；端到端 epoch 级 Efron 偏似然 Cox（train_cox.py）。

## 6. 统计分析计划（已执行完毕）

1. 内部：5 种子 CV mean±std；Test 患者级 AUC；置换检验（N=1000）；Spearman 正交性。
2. 内外比较：非配对 DeLong（Mann-Whitney 式，已修复并逐位校验）；AUC 95% CI。
3. 外部集内比较：配对 bootstrap（n=4000）ΔAUC + CI。
4. 坍缩诊断：分数分布统计（std/组间差）、分数 vs Stage Spearman、QC（tile 数/范数）。
5. 生存：Harrell C-index + 95% CI；单/多变量 Cox（Stage 校正）；KM 中位分组 log-rank。
6. 敏感性分析：补齐损坏切片 A1NF（复发事件）前后对比。

## 7. 声称矩阵（Claims Matrix）

| 可声称 | 不可声称 |
|---|---|
| 简单配方在弱信号预后任务系统性占优（内部，消融链证据） | 图像模型"接近"临床模型（外部证伪） |
| 图像信号在内部真实存在（置换 p=0.008）但不可泛化 | 融合模型优于临床（外部方向反转） |
| 临床（Stage 主导）信号跨队列稳定 | 任何临床部署就绪性（需 L2/L3） |
| 四象限闭环：图像在分类/生存、事后/端到端均无稳健信号 | 图像永远无用（仅本设定：冻结 Phikon-v2、mean-pool、TCGA 域） |
| 验证方法学本身（严格 L1 + 坍缩诊断 + 敏感性分析）是贡献 | — |

## 8. 贡献陈述（投稿叙事）

1. 首次在 TCGA-BRCA 复发任务给出"冻结基础模型 + 简单 MIL"的单变量归因完整基准（可复现配方）。
2. 严格 L1 外部验证揭示图像增量不泛化，并给出机制诊断（分数坍缩，非管线伪迹）。
3. 四象限（终点 × 训练范式）闭环证明结论不依赖分析口径。
4. 对领域的警示性信息：内部 CV 增益（+0.03–0.05）在事件数有限、分布偏移下不可外推；报告外部验证前的融合增益应视为假设生成。
5. 开放全部代码/权重/预测表，支持复现。

## 9. 图表规划（顶刊构图，详见出图脚本）

- **Fig 1** 研究设计总览（队列流 + 管线 + 验证层级示意）。
- **Fig 2** 内部模型开发：a 消融链瀑布图；b 架构/容量对比；c 内部 Test ROC（3 模态 + CI）。
- **Fig 3** 外部验证核心结果：a 内外 AUC 对比（点+CI+DeLong p）；b 分数分布坍缩（内/外 × 结局密度图）；c 外部 ROC；d 分数-Stage 关联散点。
- **Fig 4** 信号归因与闭环：a 四象限 C-index/AUC 汇总热图式面板；b 生存森林图（内/外，DFI/PFI）；c Stage 校正多变量 HR 图。
- **Table 1** 内外队列基线特征；**Table 2** 内部消融与模型对比；**Table 3** 内外性能与检验；**Table 4** 生存结果。
- Extended Data：队列流/事件累积、折级 CV 细节、外部 KM、QC 诊断、A1NF 敏感性分析。

## 10. 局限（预先声明）

外部集仍属 TCGA 联盟（扫描仪/制片非完全独立）；29 事件效力有限；Val 仅 79 人（12 事件）选模噪声；
单模态临床基线未与基因组检测（Oncotype DX）对比；真正独立验证依赖 L2 医院队列与 L3 阅片研究（已启动）。
