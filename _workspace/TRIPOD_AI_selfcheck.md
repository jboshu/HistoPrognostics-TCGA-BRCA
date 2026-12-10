# TRIPOD+AI 报告规范自查表

> 依据 Collins GS, Moons KGM, Dhiman P, et al. **TRIPOD+AI statement**. BMJ. 2024;385:e078378.
> 27 个主条目（52 个条目）。D = development，E = evaluation；本研究属 **D + E**，两条均需满足。
> 自查日期 2026-12-07，对照 `04_manuscript.md`（276 → 现 282 行）。

## 状态图例

- ✅ 已报告（稿件内有对应内容，位置已标）
- ⚠️ 部分报告（有内容但需补充/明确）
- ❌ 缺失（投稿前必须补）
- N/A 不适用（需在稿件中给出理由）

## 汇总

| 状态 | 条目数 |
|---|---|
| ✅ 已报告 | 27 |
| ⚠️ 部分报告 | 6（需成稿前润色，不阻塞） |
| ❌ 缺失 | 1（仅 18f 的 URL/DOI 待填） |

**2026-12-07 更新**：首轮自查发现的 7 项缺失已全部补入稿件（新增 `## Declarations` 段，
Methods 补样本量/公平性声明，Limitations 补公平性与治疗信息，Discussion 补模型更新与部署可用性）。
当前仅剩 **18f 代码仓库 URL 与 Zenodo DOI 需实际发布后回填**，见 `code_repo_setup.md`。

| 条目 | 首轮 | 现状 | 处理 |
|---|---|---|---|
| 10 Sample size | ❌ | ✅ | Methods 2.1 声明无先验计算 + 事件数约束 |
| 14 Fairness | ❌ | ✅ | Methods 2.1 声明未评估及原因；Limitations 承认 |
| 18a Funding | ❌ | ✅ | Declarations（占位，需填具体资助或"无资助"） |
| 18b COI | ⚠️ | ✅ | Declarations |
| 18c Protocol | ❌ | ✅ | Declarations（声明未制定） |
| 18d Registration | ❌ | ✅ | Declarations（声明未注册） |
| 18e Data sharing | ⚠️ | ✅ | Declarations（GDC + 释放的预测表） |
| 18f Code sharing | ❌ | ⚠️ | 段落已写，**URL 与 DOI 待发布后回填** |
| 19 PPI | ❌ | ✅ | Declarations |
| 24 Model updating | 未声明 | ✅ | Discussion 明示 N/A 及理由 |
| 27a/27b 可用性 | ⚠️ | ✅ | Discussion：QC 标记 + 无需编程 |
| 6c 治疗信息 | ⚠️ | ✅ | Limitations 明示未纳入模型 |

### 剩余 ⚠️ —— 已于 2026-12-10 全部补入稿件

| 条目 | 处理方式 | 位置 |
|---|---|---|
| **2** 摘要 13 项清单 | 补研究设计标签、缺失值编码方式、独立 Limitations 段 | Abstract |
| **3c** 目标人群/预期用途/预期使用者 | 明确「方法学与基准测试用途，非临床决策支持」，并写明模型不得用于个体诊疗 | Methods 2.1 首段 |
| **6b** 纳排标准 | 补三条纳入标准（诊断切片 DX1、可用复发终点、可提取组织）与 17 例排除原因（缺标签而非图像质量）；声明未设肿瘤含量阈值 | Methods 2.1 |
| **8c** 盲法 | 补「冻结后全自动评分、评分中未见结局标签、唯一人工介入为 A1NF 完整性检查」 | Methods 2.1 |
| **9b** 变量采集时点 | 补「均为诊断与治疗计划时记录」 | Methods 2.1 |
| **11** 缺失量 | 补 783 例各变量缺失数与百分比（Age/Sex 0%，ER 1.7%，PR 1.9%，Stage 1.1%，Grade 0.1%，HER2 9.2% + 25 equivocal + 5 indeterminate），并说明用 missing 层编码而非插补 | Methods 2.1 |
| **20b** 诊断年份 | 源注释无诊断日期，已声明「无法报告或作为协变量」 | Methods 2.1 |

**补充的新增条目**（CPTAC 分析引入）：
| 条目 | 内容 |
|---|---|
| 数据来源与纳排 | CPTAC 198 series 预览 → 190 入选 → 166 可评分（24 空片 + 1 损坏 DICOM） |
| 为何无判别指标 | 明确 PDC/GDC 随访字段为 null，无事件 → 不计算也不声称 AUC/C-index |
| 分层报告 | 20x（n=46）与 40x（n=120）分开报告的理由与做法写进 Methods 2.7 与 S9 |

---

## 一、标题与摘要

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **1** Title | 明确标识为预测模型开发/评估研究，含目标人群与结局 | ✅ | 标题含 "Systematic Model Development and Frozen External Validation"、"Breast Cancer Recurrence Prediction" |
| **2** Abstract | 遵循 TRIPOD+AI 摘要清单（13 项） | ⚠️ | 现有 Abstract 含 Background/Methods/Results/Conclusions 四段，已有样本量、事件数、性能与 CI、结论。**缺**：明确的研究设计类型标签、模型最终形式（已隐含）、局限性一句话。建议按 13 项清单改写成结构化摘要 |

## 二、前言

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **3a** | 医疗背景与原理 | ✅ | §1 第 1 段（风险分层与辅助治疗决策） |
| **3b** | 现有模型及其局限 | ✅ | §1 第 1–2 段（Oncotype DX 成本、内部交叉验证为主的证据基础） |
| **3c** | 目标人群、预期用途、预期使用者、健康不平等 | ⚠️ | 目标人群与用途明确；**健康不平等（sociodemographic equity）未讨论**——见条目 14 |
| **4** Objectives | 说明是建立、验证还是两者兼有 | ✅ | §1 末段明确三个问题；§2.1 声明 "model-development and external-validation study" |

## 三、方法

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **5a** | 开发数据来源、选择理由、代表性 | ✅ | §2.1 Internal cohort（GDC/TCGA-BRCA），§2.1 末段说明病例构成差异 |
| **5b** | 评估数据来源、选择理由、代表性 | ✅ | §2.1 External holdout + Cross-site validation 两段 |
| **6a** | 研究中心设置、数量、位置 | ✅ | 跨机构段：19 个 TSS，留出 6 个（BH/A2/A8/D8/AR/B6），逐一给出例数 |
| **6b** | 资格标准 | ⚠️ | 有 "800 selected → 783 with usable label"，但**未列出明确的纳入/排除标准**（如切片类型、肿瘤含量阈值、随访要求）。建议补一段 |
| **6c** | 治疗方案及其处理 | ⚠️ | TCGA-BRCA 接受的治疗未在稿件中描述，也未作为协变量处理。**需明确声明"治疗信息未纳入模型"** |
| **7** Data preparation | 预处理与质量控制，是否在不同人群中一致 | ✅ | §2.2 完整（Otsu 前景分割、20x/512px、4 区域、tissue-fraction 过滤）；QC 见 §3.6 与 Supplementary S5 |
| **8a** | 结局的精确定义与时间窗 | ✅ | §2.1 "recurrence within 5 years (derived from new-tumor-event records, event definitions aligned with Maastricht Delphi [27])" |
| **8b** | 结局的评估方式与时间 | ✅ | §2.1 + §2.5（Liu 2018 DFI/PFI，本地 XML 交叉校正） |
| **8c** | 结局判定者与盲法 | ⚠️ | 结局来自结构化登记记录，非人工判定，故盲法不适用；**但稿件未明说"无需盲法"**，建议加一句 |
| **9a** | 预测指标的初始选择依据 | ✅ | §2.3（7 个临床变量、Phikon-v2 特征） |
| **9b** | 每个预测指标的精确度量与采集时点 | ⚠️ | 7 个变量已列出；**采集时点（术前/术后）未明确**。建议补 "baseline clinicopathological variables recorded at diagnosis" |
| **9c** | 测量者与是否需要判断 | ✅ | 均为常规病理/临床记录，§2.3 隐含；建议明示 |
| **10** Sample size | 研究规模如何确定，开发与评估分别计算 | ❌ | **无先验样本量计算**。本研究使用既有公共队列，属事后可得样本。**必须在 Methods 声明**："no a priori sample-size calculation; the cohort size was determined by data availability"，并说明事件数（117 / 29 / 87）对效力的限制（已在 Limitations 部分提及） |
| **11** Missing data | 缺失数据的处理方式与原因 | ⚠️ | 有 "17 excluded for missing labels"、临床变量编码含 missing 类别。**未系统报告各变量缺失比例**。建议在 Table 1 增加缺失数据列，或补一句说明 |
| **12a** | 模型类型与建模方法 | ✅ | §2.3（NMIL、mean-pool、linear head、logistic 回归、Cox） |
| **12b** | 模型设定细节（超参数、正则化） | ✅ | §2.3 末段完整（lr、wd、dropout、clipping、cosine warm restart、early stopping 规则、64 instances） |
| **12c** | 内部验证方法 | ✅ | §2.1 "5 seeds on the same fixed split"，并明确声明折间不独立 |
| **12d** | 预测指标的处理（变换、标准化） | ✅ | §2.3（L2 归一化、age/100、临床变量编码规则见 S8） |
| **12e** | 模型复杂度的处理（防过拟合） | ✅ | §2.4 消融链 + §3.1（简单模型占优）；weight decay 0.01、dropout 0.1 |
| **12f** | 与既有模型的比较 | ✅ | §3.1–3.2（attention/shallow/deep 负面对照、临床基线、logistic 回归） |
| **13** Class imbalance | 若使用不平衡处理方法，说明原因与做法 | ✅ | §2.3 "balanced sampling (50/50 per epoch)"；事件率 14.9% 已在 §2.1 给出 |
| **14** Fairness | 是否处理模型公平性 | ❌ | **完全未涉及**。建议在 Methods 明确声明："we did not evaluate fairness across sociodemographic groups because these attributes were not available/analysed in the source data"，并在 Discussion/Limitations 承认这是局限 |
| **15** Model output | 输出形式（概率/分类）与阈值确定方式 | ✅ | 输出为 P(recurrence) 概率；阈值用于 balanced accuracy 早停，§2.3 有说明 |
| **16** Training vs evaluation | 开发与评估数据在设置、纳排、结局、预测指标上的差异 | ✅ | §2.1 末段（Stage I 19.5% vs 15.8% 等）+ Table 1；跨机构段给出各站点规模 |
| **17** Ethical approval | 伦理委员会名称、知情同意或豁免 | ✅ | §2.1 "publicly available, de-identified TCGA-BRCA data; no additional ethical approval was required" |

## 四、开放科学

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **18a** Funding | 资金来源与资助者角色 | ❌ | **稿件无 Funding 段**。需补（若无资助，写 "This research received no specific grant"） |
| **18b** Conflicts of interest | 利益冲突声明 | ⚠️ | Cover letter 有 "no conflicts of interest"，但**正文无独立声明段**。需补 |
| **18c** Protocol | 方案可获取性，或声明未制定 | ❌ | **未声明**。建议写 "No study protocol was prepared for this secondary analysis of public data." |
| **18d** Registration | 注册信息，或声明未注册 | ❌ | **未声明**。建议写 "The study was not prospectively registered." |
| **18e** Data sharing | 研究数据可获取性 | ⚠️ | 需明确写：TCGA-BRCA 来自 GDC（公开可获取），以及本项目释放的预测表（`holdout_predictions.csv`、`tss_oof_predictions.csv`）。**目前正文无 Data availability 段** |
| **18f** Code sharing | 分析代码可获取性 | ❌ | **稿件承诺 "all code released" 但尚无仓库与 DOI**。见 `code_repo_setup.md`。必须补：仓库 URL + Zenodo DOI |

## 五、患者与公众参与

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **19** Patient & public involvement | 说明设计、实施、报告等环节是否有患者参与 | ❌ | **完全未提及**。必须补一句声明："No patient or public involvement was undertaken, as this is a retrospective secondary analysis of de-identified public data." |

## 六、结果

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **20a** Participant flow | 参与者流程，含有无结局的人数、随访时间 | ✅ | Table 1 + Extended Data Fig 1（队列流）；随访时间见 §2.5 与 Table 4 |
| **20b** Characteristics | 总体及各数据源特征、关键日期、事件数、缺失量 | ⚠️ | Table 1 覆盖 Stage 分布、事件数、切片数；**缺关键日期（诊断年份范围）与各变量缺失量**。建议补 |
| **20c** Distribution comparison | 评估集与开发集的重要预测指标分布比较 | ✅ | §2.1 末段 + Table 1 + Extended Data Fig 5（校准/基率） |
| **21** Numbers per analysis | 每个分析的参与者数与事件数 | ✅ | 全文各处均明确（547/79/157、261、507、418、498 等） |
| **22** Model specification | 完整模型细节（公式/代码/API）以支持第三方预测 | ✅ | 权重 + 推理包已冻结并验收（S7）；代码待发布（见 18f） |
| **23a** Performance with CI | 性能估计及置信区间，含关键亚组 | ✅ | Table 3、Table 4 全部带 95% CI；亚组见条目 14（未做） |
| **23b** Heterogeneity | 若检查，报告跨集群性能异质性 | ✅ | §3.5 与 Fig 5b：**逐机构 AUC 已报告**，并明确说明"应作为分布而非 6 次独立检验" |
| **24** Model updating | 任何模型更新的结果 | N/A | 未做模型更新（冻结验证）。**需在稿件明确声明**，否则按缺失处理 |

## 七、讨论

| 条目 | 要求 | 状态 | 稿件位置 / 说明 |
|---|---|---|---|
| **25** Interpretation | 总体解释，含公平性议题与既往研究背景 | ✅ | §4 前两段 + 与 [21][23] 的对照。**公平性（fairness）未纳入解释**，见条目 14 |
| **26** Limitations | 局限性及其对偏倚、不确定性、泛化性的影响 | ✅ | §4 Limitations 已重写（联盟内、13 小机构未纳入、事件数、标签噪声、缺基因组、范围限定） |
| **27a** Input data quality | 实施时如何处理质量差或缺失的输入 | ⚠️ | 有 QC 与 tile 数过滤；**未说明部署时遇到低质量切片怎么办**。建议补：推理包内已内置 QC 标记（`SCORE_OUT_OF_INTERNAL_RANGE` 等） |
| **27b** User interaction | 用户是否需要交互、需要何种专业水平 | ⚠️ | S7 提到离线推理包与 CPU/GPU 运行；**未说明使用者要求**。建议补一句（病理科技术人员可操作、无需编程） |
| **27c** Next steps | 未来研究方向，特别是适用性与泛化性 | ✅ | §4 末段 + L2/L3 计划 |

---

## 待补清单（按优先级）

### 必须补（否则无法投稿）

1. **18f Code sharing** → 见 `code_repo_setup.md`，需建仓库并获取 DOI
2. **19 PPI 声明** → 一句话
3. **18a Funding** → 一句话
4. **18c Protocol / 18d Registration** → 各一句话（声明未制定/未注册）
5. **18e Data sharing** → 一段，含 GDC accession 与本文释放的预测表
6. **14 Fairness** → Methods 声明 + Limitations 承认
7. **10 Sample size** → Methods 声明无先验计算 + 事件数限制

### 建议补（提升规范符合度）

8. **2 Abstract** → 按 TRIPOD+AI 13 项摘要清单改写
9. **6b 资格标准 / 6c 治疗处理 / 8c 盲法 / 9b 采集时点** → 各 1–2 句
10. **11 Missing data** → Table 1 加缺失列或补说明
11. **20b 关键日期与缺失量** → 补日期范围
12. **24 Model updating** → 明示 N/A 及理由
13. **27a/27b 可用性** → 各 1 句

---

## 使用方式

投稿时按目标期刊要求提交本表，并在稿件中以 "Reporting follows TRIPOD+AI [26]" 声明（已写入 §2.1）。
上表中 7 个"必须补"项补齐后，本表可直接作为 Supplementary 提交。
