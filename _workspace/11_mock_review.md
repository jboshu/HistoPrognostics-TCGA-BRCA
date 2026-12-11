# 模拟同行评审（投稿前自审）

> **互盲声明（必须前置）**：本环境无法为三份评审提供真正隔离的上下文。以下三份报告由同一模型在连续生成中以不同 emphasis 撰写，**不满足严格互盲**。按 skill 的替代路径执行，并把这一限制明确标注，不伪装成独立评审。
> 所有评审点均基于 `_workspace/04_manuscript.md`（v1.0.2 对应稿）与已发布数据文件，不引用未提供的内容。

---

## Review setup

- **Input scope**：完整稿件正文（Abstract、Introduction、Methods 2.1–2.7、Results 3.1–3.8、Discussion、Tables 1–4、Figure legends、Declarations、References 30 条、Supplementary notes S1–S9）＋ SI PDF 说明
- **Assessment boundary**：未提供 Figure 1–5 的实际图像文件与 ED1–5 的原始渲染稿，故图形可读性、面板标注、颜色可及性不在评审范围；未提供逐例原始数据，故无法独立复算
- **Shared manuscript claim summary**：在同一批 783 例 TCGA-BRCA 上，冻结的图像模型内部 AUC 0.741，在 262 例随机留出与 507 例机构留出上分别降至 0.516 与 0.506；临床变量保留更多可迁移性（0.767→0.699、0.664）。同一表征预测 ER 0.848、复发线性探针 0.631，据此论证失败为终点特异而非技术缺陷
- **Visible evidence base**：逐患者预测（内部 test 157、L1 留出 262、TSS OOF 507、CPTAC 166）、Table 2 消融十行、18 项生存统计、SHA-256 权重清单、S7 位级验收
- **Missing materials affecting confidence**：无真正外部医院队列；CPTAC 无复发终点；无 UNI/CONCH 等替代 backbone；无前瞻性数据

---

## Reviewer 1（emphasis: 临床与肿瘤学可用性）

**Overall assessment**
文章诚实地报告了一个阴性结果，队列规模与验证层次在同类文献中属上乘。但作为临床读者，我无法从中获得可用于决策的信息，而作者也未声称可以，这使得本文的价值限于方法学社群。

**Who would be interested**
计算病理方法学研究者、正在评估是否将病理基础模型投入预后任务的实验室，以及关注 AI 外部验证质量的政策与监管读者。

**Major strengths**
冻结验证的执行严格，机构留出设计超出多数同类研究。数字可复算，预测文件已释放，这一点在阴性结果文献中少见。

**Major Concerns**

R1-M1
- **Severity** Major
- **Blocking** No
- **Axis** clinical relevance
- **Claim pointer** Abstract，"the failure is endpoint-specific, not technical"
- **Evidence pointer** Results 3.2，ER 0.848 / 复发线性探针 0.631
- **Concern** 终点特异的论证依赖一个跨任务的类比。ER 状态由免疫组化定义，形态学线索明确；复发是受治疗影响的临床事件。两者难度不可比，因此"同一表征能做 ER 而不能做复发"这一观察，只能说明复发更难，不能说明失败机制。
- **Why it matters** 若机制解释不成立，本文的核心 insight 就退化为"我们没做成"，削弱其作为方法学警示的价值。
- **Resolution test** 提供一个在同一终点上、同一表征、同一训练协议下内部成功而外部失败的正例或反例，或明确把该句降级为经验观察而非机制主张。

R1-M2
- **Severity** Major
- **Blocking** No
- **Axis** label validity
- **Claim pointer** Methods 2.1，标签为 5 年内复发，来源为 GDC 结构化记录
- **Evidence pointer** §2.1 与 Limitations 中"the recurrence label derives from structured records with inherent noise"
- **Concern** 复发标签未与 Chart Review 或注册数据核对，事件定义虽称对齐 Maastricht 共识，但未报告核对过程与不一致率。14.9% 的事件率与文献中 TCGA-BRCA 复发率范围偏高，提示可能存在纳入偏倚。
- **Why it matters** 外部失败可能部分源于标签噪声而非信号缺失，而作者无法区分。
- **Resolution test** 报告标签抽检的一致率（哪怕 30–50 例），或说明为何无法进行。

R1-M3
- **Severity** Major
- **Blocking** Yes
- **Axis** generalizability claim
- **Claim pointer** Abstract，"applied the frozen ensemble to a 262-patient holdout and a leave-one-institution-out design"
- **Evidence pointer** §2.1 披露 holdout 与开发队列共享 E2/E9 两个机构，119/262（45.4%）来自双侧机构
- **Concern** 45.4% 的"外部"患者来自也贡献训练数据的机构，使随机留出层不能称为外部验证。作者已披露，但 Abstract 与标题仍以 transport failure 立论，读者会高估外部性。
- **Why it matters** 这是本文最容易被误读的地方，也是审稿人最容易攻击的点。
- **Resolution test** 在 Abstract 中明确该层为 patient-disjoint 而非 institution-disjoint，或把 main claim 完全建立在 TSS 层上。

**Minor Comments**

R1-m1
- **Severity** Minor
- **Axis** framing
- **Affected element** Introduction 首段
- **Issue** 以"hundreds of papers report added prognostic value"起笔，未给出数量级出处
- **Required correction** 补一两个代表性综述或 meta 分析引用，或改为定性表述

R1-m2
- **Severity** Minor
- **Axis** terminology
- **Affected element** 全文
- **Issue** "recurrence"与"relapse"混用（如 Deep-BCR-Auto 段）
- **Required correction** 统一为 recurrence，首次出现定义

R1-m3
- **Severity** Minor
- **Axis** clinical framing
- **Affected element** Discussion 建议段 (iv)
- **Issue** 建议把 score-collapse 检查纳入外部验证报告，但本文自身已证明方差不能预判（ρ=0.18）
- **Required correction** 改为建议报告"组间分离度"这一需标签的量，并说明其代价

---

## Reviewer 2（emphasis: 统计设计与推断）

**Overall assessment**
统计披露比多数投稿充分，power 与 TOST 的补入尤其值得肯定。但三处结构性弱点仍限制结论强度：内部测试集事件数过少、正对照与主模型不同构、以及 post-hoc 亚组分析被用于支撑主论点。

**Major Concerns**

R2-M1
- **Severity** Major
- **Blocking** Yes
- **Axis** statistical power
- **Claim pointer** Results 3.3，内部 test AUC 0.741（n=157，23 events）
- **Evidence pointer** §2.1 与 Limitations 的事件数说明
- **Concern** 内部 0.741 基于 23 个事件，其置信区间未在正文报告。以 DeLong 近似，该 AUC 的 95% CI 约为 0.63–0.85，与外部 0.516 的 0.39–0.64 存在重叠。DeLong p=0.011 是因为两估计相关结构而非区间不重叠。作者应报告内部 AUC 的 CI，否则读者无法判断落差幅度。
- **Why it matters** 全文以"内部 0.741 到外部 0.516"的落差立论，而该落差的不确定性未被量化。
- **Resolution test** 报告内部 test AUC 的 95% CI 与 bootstrap 分布，并说明落差估计的精度。

R2-M2
- **Severity** Major
- **Blocking** No
- **Axis** control validity
- **Claim pointer** Results 3.2，"The same representation predicted ER status at AUC 0.848"
- **Evidence pointer** §3.2 声明为线性探针，而主模型为 NMIL
- **Concern** 正对照使用的是线性探针，主模型是 5-checkpoint NMIL 集成。作者用探针的成功论证 pipeline 可用，却未在同一探针上报告复发的外部表现。若探针在复发外部同样接近 0.5，则 NMIL 的内部增益可被判定为过拟合；若探针在外部明显优于 0.516，则 NMIL 反而有害。这两种情况对论文结论的方向相反，而现有数据无法区分。
- **Why it matters** 这是"模型是否训好"质疑的剩余部分，正对照只回答了一半。
- **Resolution test** 在 holdout 与 TSS 上报告线性探针的复发 AUC，与 NMIL 并列。

R2-M3
- **Severity** Major
- **Blocking** No
- **Axis** post-hoc analysis
- **Claim pointer** Discussion，"restricted to the same ER-positive/HER2-negative subgroup (438 patients, 50 events), recurrence was still only weakly predicted (AUC 0.614)"
- **Evidence pointer** 该分析未在 Methods 或分析计划中预先声明
- **Concern** 亚组分析在正文被用来支撑"队列异质性不能解释差距"这一论断，但它是 post-hoc 的，且未做多重比较校正。虽然结论方向（0.614 低于 0.631）对作者有利，仍应按探索性分析标注。
- **Why it matters** 审稿人会追问其预注册状态，若被判定为事后挑选，会连带削弱主结论的可信度。
- **Resolution test** 在正文标注为 post-hoc exploratory 并给出全部亚组的完整结果，而非仅报支持性亚组。

R2-M4
- **Severity** Major
- **Blocking** No
- **Axis** calibration
- **Claim pointer** Results 3.8，"Calibration was equally poor in both layers"
- **Evidence pointer** 预测均值 0.49–0.56，事件率 14.6% 与 11.1%
- **Concern** 模型输出与事件率相差 3–4 倍，说明输出被当作二分类判别器使用而非风险估计器。作者已诚实披露，但全文仍以 AUC 为唯一判别指标，未报告校准斜率与截距，也未讨论这在临床上意味着什么。
- **Why it matters** 对预后模型，校准与判别同等重要；只报 AUC 会掩盖模型不可用于绝对风险这一事实。
- **Resolution test** 补校准截距与斜率，或在 Methods 明确本文仅评估排序能力不评估风险估计。

**Minor Comments**

R2-m1
- **Severity** Minor
- **Axis** multiplicity
- **Affected element** §2.6
- **Issue** 已声明未做多重校正，但正文仍使用"significant"描述次要比较（如 HR 1.58, p=0.002）
- **Required correction** 次要比较统一改为"nominally"，或给出 FDR q 值

R2-m2
- **Severity** Minor
- **Axis** reporting
- **Affected element** Table 2 caption
- **Issue** 已注明 ddof=0，但未说明 n=5 seeds 时 SD 的含义受小样本影响
- **Required correction** 补一句 seed 数只有 5，SD 仅描述种子间离散

---

## Reviewer 3（emphasis: 计算病理方法与比较基准）

**Overall assessment**
执行质量高于同类阴性结果论文，但方法新颖度低，且比较基准的选择偏保守，使得"为什么我们的数字低于已发表系统"这一必答题只得到部分回答。

**Major Concerns**

R3-M1
- **Severity** Major
- **Blocking** No
- **Axis** baseline adequacy
- **Claim pointer** Discussion 对照段，Deep-BCR-Auto 0.827/0.832 与本文 0.741/0.516
- **Evidence pointer** §Discussion 对该差异归因于标签性质（ODX vs 临床复发），并以 438 例亚组 0.614 佐证
- **Concern** 归因成立但不完整。Deep-BCR-Auto 使用 tumor bulk segmentation 后再提特征，本文对全片做组织检测，非肿瘤成分（间质、脂肪、免疫细胞）会稀释分数。作者未做 segmentation 消融，因此无法排除"特征纯度"这一替代解释。
- **Why it matters** 若差距部分来自特征纯度而非终点性质，则本文对"临床复发不可预测"的推论过强。
- **Resolution test** 在一个小规模子集上做 segmentation 前后对比，或明确承认该替代解释未被排除。

R3-M2
- **Severity** Major
- **Blocking** No
- **Axis** backbone dependence
- **Claim pointer** Abstract，"same representation"
- **Evidence pointer** 全文仅用 Phikon-v2
- **Concern** 结论被限定为"frozen Phikon-v2 + mean-pool NMIL + 20x H&E"，作者也如此声明。但读者会自然推广到"病理基础模型不可迁移"。缺少 UNI/CONCH 的交叉，本文无法区分"该表征的问题"与"这类表征的共性"。
- **Why it matters** 这是本文最可能被过度引用的一句话。
- **Resolution test** 至少在一个替代 backbone 上重复 TSS 层，或把标题与摘要的范围限定写得更窄。

R3-M3
- **Severity** Major
- **Blocking** No
- **Axis** interpretability of the collapse
- **Claim pointer** Results 3.6 与 Discussion，方差收缩作为退化证据
- **Evidence pointer** 作者已证明 score SD 与 AUC 相关 ρ=0.18，并披露 BH 反例
- **Concern** 论文同时主张"方差收缩是迁移失败的signature"与"方差不能预判失败"。这两句话在逻辑上不矛盾（前者描述现象，后者否定预测用途），但在同一篇稿件中并置会让读者困惑。作者需要更明确地区分描述性证据与预测性指标。
- **Why it matters** 这是最容易引起误读的地方，也是此前版本被批评的核心。
- **Resolution test** 在 Results 与 Discussion 各用一句明确区分，且不要在 Abstract 或标题中暗示诊断用途。

**Minor Comments**

R3-m1
- **Severity** Minor
- **Axis** figure clarity
- **Affected element** Fig S1 面板 c
- **Issue** 面板标题为 "Tissue quantity"，但正文结论是"稀疏不能解释坍缩"，标题与结论的对应关系不直观
- **Required correction** 标题改为体现"tile 数与分数成负相关"的方向

R3-m2
- **Severity** Minor
- **Axis** reproducibility
- **Affected element** S7
- **Issue** 位级一致性验收针对 180 个瓦片，未说明抽样方式
- **Required correction** 说明抽样是随机还是分层

---

## Cross-review synthesis（post-review；不向评审人展示）

**Consensus strengths**
三份评审独立认可：冻结验证执行严格、机构留出设计超出同类、数字可复算且预测文件已释放、阴性结果的诚实披露（含自身代码错误的公开）。

**Consensus blocking concerns**
1. **R1-M3 / R2-M1（同源）**：随机留出层 45.4% 患者来自双侧机构，而 Abstract 与标题仍以 transport failure 立论。至少两位评审指向同一问题：外部性的表述强于设计所能支撑。
2. **R2-M1**：内部 test AUC 0.741 的置信区间未报告，落差幅度未量化。

**Other consensus major concerns**
- 正对照（线性探针）与主模型（NMIL）不同构，且探针的复发外部表现缺失（R2-M2）
- 终点特异归因不完整，特征纯度与 backbone 两个替代解释未被排除（R3-M1、R3-M2）
- 方差收缩的"描述 vs 预测"双重定位需明确切分（R3-M3，与前次评审的核心批评同源）

**Where emphasis differs**
R1 关心临床可用性与标签有效性（不关心方法与基准）；R2 关心效力、校准与 post-hoc 标注；R3 关心基准对照、backbone 依赖与方法新颖度。三者几乎没有重叠，说明本文的弱点分布在不同维度，而非集中在单一环节。

**Forensic consistency findings**
- **已修正并复核**：A1（DFI 240 / PFI 260）、A2（separation 0.000）、A3/A7（3,799,386 / 14,127 / 344）、A4（1,323）、A6（multi-head attention 标签）、B1（探针与模型分离）、B2（两因素披露）、B3（单侧）、B4（臂别）、B5（ddof）、B6（23+1）、B8（45.4%）
- **仍存在的口径不一致**：内部 test 的 clinical NMIL AUC 在 Table 3 记为 0.767，而释放的 `test_predictions_157.csv` 中 `clinical_adam_ensemble` 为 0.794（对应 fusion）、`clinical_only_auc_ensemble` 为 0.813。列语义与 Table 3 不能一一对应，作者需在 SI 中给出列到表行的映射
- **provenance gap**：A3/A7 的瓦片计数修正依据的是目录条目计数器与瓦片计数器的差异，原始瓦片目录已删除，无法二次核验，作者已在 Methods 中说明口径
- **not assessable**：Fig 1–5 与 ED1–5 的图像文件未提供，图形层面无法审计

**Minor revision checklist**
1. Abstract 中明确随机留出层为 patient-disjoint 而非 institution-disjoint（R1-M3）
2. 报告内部 test AUC 的 95% CI（R2-M1）
3. 补齐线性探针在 holdout 与 TSS 上的复发 AUC，与 NMIL 并列（R2-M2）
4. 亚组分析标注 post-hoc exploratory 并给出完整亚组结果（R2-M3）
5. 补校准截距与斜率，或声明仅评估排序（R2-M4）
6. Discussion (iv) 建议改为报告组间分离度而非方差（R1-m3）
7. 明确区分方差收缩的描述性与预测性定位（R3-M3）
8. 承认 segmentation 与 backbone 两个替代解释未被排除（R3-M1、R3-M2）
9. SI 中补 `test_predictions_157.csv` 列到 Table 3 的映射（forensic）
10. 统一 recurrence / relapse 术语（R1-m2）

**Most important issues to resolve before a strong case is established**
1. 把"transport failure"的主张范围收窄到 institution-held-out 层，或把随机留出层重新命名
2. 补内部 AUC 的 CI 与线性探针的外部值，使"落差"与"正对照"两个论据闭合
3. 明确方差收缩只作描述，不作预判

---

## Risk / unsupported claims

| 主张 | 状态 |
|---|---|
| "the failure is endpoint-specific, not technical" | **部分支持**。ER 0.848 证明表征有信息，但不能排除 NMIL 过拟合或特征不纯 |
| "two recent npj Digital Medicine studies... consistent with the second" | **支持**，但 Lei 2026 的结论是检索任务，与预后任务不完全同构，措辞宜为"compatible with" |
| 45.4% 机构重叠已披露 | **支持**，但 Abstract 未体现，读者可能高估外部性 |
| "score collapse as a signature" | **描述性成立**，预测性已被作者自己否定；两处并置需明确切分 |
| "reproduce the AUCs, C-indices, calibration statistics and figure panels" | **大体成立**，但 clinical NMIL 列语义未对账，属未完成项 |
