# 投稿前核对清单 — npj Breast Cancer

> 本清单已按 npj Breast Cancer 的实际要求与 2025 JCR 数据重写。
> 上一版为 npj Digital Medicine 版，其中几条论证已被核实为错误（见文末"已修正的历史错误"），勿沿用。

---

## 一、期刊参数（2025 JCR 实测）

| 项 | 值 |
|---|---|
| 影响因子 | **8.4**（JCR 2025，Q1） |
| 中科院分区 | 医学 **2 区 Top**（2025 升级版） |
| APC | **US$3,890** |
| 投稿到接收（中位） | **167 天** |
| 首次编辑决定（官方口径，中位） | **10 天** |
| 年发文 | 167 篇 |
| 内容类型 | Article（本文适用） |
| 格式要求 | 与 npj DM 完全相同（标题 ≤15 词、摘要 ≤150 词、Discussion 无小标题、SI 单一 PDF、文献 ≤60） |

---

## 二、已经完成的事项（不用再做）

| 项 | 状态 | 位置 |
|---|---|---|
| 标题 ≤15 词 | ✅ 10 词 | `HistoPrognostics_npjBC_manuscript.docx` |
| 摘要 ≤150 词、无小标题 | ✅ 150 词 | 同上 |
| Discussion 无小标题、无独立 Limitations/Conclusions | ✅ | 同上 |
| 独立 Funding 声明已删、并入 Acknowledgements | ✅ | 同上 |
| Extended Data 已合并为单一 SI PDF | ✅ 9 页 | `Supplementary_Information.pdf` |
| 参考文献 | ✅ **30 条**，1–30 无缺号 | 稿件 References |
| 通讯作者 ORCID | ✅ 0009-0002-1796-1978 | 标题页 + CITATION.cff |
| 作者共同一作星号 | ✅ 已修（转换器转义问题） | 标题页 |
| LLM 使用声明 | ✅ | Declarations |
| 预印本声明 | ✅ 未上传，已在 cover letter 声明 | `02_cover_letter.md` |
| Zenodo DOI | ✅ v1.0.2 = 10.5281/zenodo.**25081991** | cover letter + 稿件 |
| 代码仓库 | ✅ `d77e078`，与 GitHub 同步 | — |
| TRIPOD+AI 自查 | ✅ | `_workspace/TRIPOD_AI_selfcheck.md` |
| Editorial Policy Checklist 预填 | ✅ | `_workspace/13_editorial_policy_checklist.md` |
| 图件（11 图 × PDF+PNG） | ✅ 22 文件，≤183 mm，300 dpi | `figures/` |

---

## 三、投稿系统里要填的字段

| 字段 | 填法 |
|---|---|
| Article type | **Article** |
| Title | Endpoint-specific transport failure of histology-based recurrence prediction in breast cancer |
| Abstract | 粘贴稿件 Abstract（150 词，单段无小标题） |
| Subject terms | computational pathology；breast cancer；recurrence；external validation；pathology foundation model |
| **Suggested reviewers** | **① Kaczmarzyk JR**（npj Digit Med 2026;9，DOI 10.1038/s41746-025-02334-2）：乳腺复发 + 病理基础模型，与本稿同题<br>**② Lei T**（npj Digit Med 2026，DOI 10.1038/s41746-026-03122-2）：泛癌基础模型系统性评估，结论同为消解性<br>**③ 徐玲**（北京大学第一医院乳腺疾病中心，主任医师/副教授，CSCO 乳腺癌专家委员会委员）：独立机构临床乳腺专家，复发风险分层与辅助治疗决策 |
| Reason（每位） | Kaczmarzyk / Lei：`works on external validation of pathology foundation models`；徐玲：`independent clinical breast oncologist at a separate institution; expertise in recurrence risk stratification` |
| Opposed reviewers | 留空（无确证利益冲突） |
| Data availability | 粘贴稿件 Data availability 段 |
| Code availability | GitHub + Zenodo 25081991 |
| Funding | 无专项资助（已在 Acknowledgements 声明） |
| Competing interests | 无 |
| 预印本 | **No** |
| 是否愿意审稿人公开 | 可选"愿意" |

> **徐玲这一位请你在提交前自行确认：近 3 年与本文作者无共同发表、无共同项目。** 有则换王殊（北大人民乳腺中心主任）或赵红梅（北医三院乳腺组组长）。

---

## 四、需要上传的文件

| 系统槽位 | 文件 |
|---|---|
| Manuscript | `HistoPrognostics_npjBC_manuscript.docx` |
| Figure 1–5 | `figures/Figure_1` … `Figure_5`（PDF 优先，或 PNG） |
| Supplementary Information | `Supplementary_Information.pdf`（含 S1–S9 + Fig S1 + ED1–5） |
| Cover letter | `02_cover_letter.md`（粘贴文本或上传 PDF） |
| Reporting Summary | 由 `13_editorial_policy_checklist.md` 的 A–G 表内容在线填写 |
| Editorial Policy Checklist | 同上 |
| TRIPOD+AI 自查表 | 作为 SI 或单独附件 |

**不要**再单独上传 Extended Data Fig 1–5：npj 系列没有这个槽位，它们已并入 Supplementary PDF。

---

## 五、提交前十分钟自检

- [ ] 占位符清零：`grep -n "TODO\|XXXX\|to be completed" _workspace/04_manuscript.md` 为空
- [ ] 数字跨稿一致：Abstract / Results / Table 3 / 图注的 0.741、0.516、0.506、0.699、0.664 全部吻合
- [ ] 图引用闭环：正文提到的 5 个主图 + Fig S1 + ED1–5 都有对应文件
- [ ] 参考文献 **30** 条，正文末条为编号 30
- [ ] 通讯作者邮箱 18909024022@163.com、ORCID 0009-0002-1796-1978
- [ ] Zenodo version DOI 写 **25081991**（不是 25028706，后者是含已删文件的旧版）
- [ ] CPTAC 未被称为"外部验证"（只能写 label-free mechanistic replication）
- [ ] 稿件未同时投往他刊
- [ ] cover letter 中 npj BC 的开头段已确认（不应残留 npj DM 的 Walsh 段）

---

## 六、时间线与决策点（已修正）

| 节点 | 时间 | 说明 |
|---|---|---|
| D0 | 投稿 | — |
| D+10 | 首次编辑决定（中位） | **官方指标包含"被送外审"这一结果**，所以 D+10 没消息是常态，不是拒稿信号 |
| D+18~21 | 可发一次状态询问 | 礼貌询问，不宜更早 |
| D+25 | 现实的桌拒地平线 | 官方中位 = 10 天意味着约一半稿件在 D+10 之后才有决定 |
| D+30~60 | 首次外审意见（若送审） | — |
| D+167 | 投稿到接收（中位） | — |

**不要按"D+10 无消息即转投"操作**：决定信未到之前转投他刊，会违反投稿时勾选的"未同时投往他刊"声明。

---

## 七、若被拒的下一步

```
npj Breast Cancer（拒）
   ↓
npj Digital Medicine（1区 Top, IF 17.86）
   ← 但需重写 cover letter：定位从"乳腺癌临床问题"改回"数字病理的验证方法学"
   ← 且需注意 npj DM 的 scope 明文排除 off-the-shelf AI + 纯观察性研究
   ↓
PLOS Digital Health → Modern Pathology / BMJ Health & Care Informatics → Scientific Reports
```

Springer Nature 有 **Transfer Desk** 机制：因 scope 桌拒时系统通常主动提供转投通道，严格优于冷投。若收到该选项，优先使用。

**若先投 npj DM 被拒再转 npj BC**：必须披露前次审稿意见并逐条回应（同系列要求）。这也是本版把 npj BC 放第一位的原因之一：顺序反过来时，失败成本不对称。

---

## 八、本版修正的历史错误（勿沿用旧清单）

| 旧清单写法 | 实际情况 |
|---|---|
| "npj BC 首审中位 91 天" | 91 天是第三方平台上作者自述的**首轮外审**时长；官方"首次编辑决定"中位是 **10 天**，与 npj DM 相同 |
| "D+10 无消息即按拒稿处理，立即转投" | 官方该指标**包含"被送外审"**，D+10 无消息是中性的；且提前转投违反不重复投稿声明 |
| "必修第 4 项：Graphical abstract" | npj 系列 content-types 中**无 graphical abstract 槽位**，不必准备 |
| "Extended Data Fig 1–5 独立上传" | npj 系列**无 Extended Data 分类**，须并入单一 Supplementary PDF |
| "参考文献 27/27 闭环" | 现为 **30 条**（新增 Kaczmarzyk、Lei、Walsh） |
| "APC US$4,090" | npj DM 官方为 **4,290**；npj BC 为 **3,890** |
| "标题待改、摘要待改" | 均已改完（10 词 / 150 词 / 无小标题） |
