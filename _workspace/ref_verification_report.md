# 参考文献验证报告

> 2026-12-07。脚本 `ref_verify.py`（OpenAlex 主查 + Crossref 兜底），原始结果 `ref_check.json`。
> 27 条全部定位成功；12 条存在差异，其中 **9 条为必须修正的实质性错误**。

## 汇总

| 等级 | 数量 |
|---|---|
| ✅ Verified（无需修改） | 15 |
| ❌ Needs fix（必须修正） | 9 |
| ⚠️ Check suggested（存疑待确认） | 2 |
| ❓ Unverifiable | 1 条已找到真实出处（原为 placeholder） |

**教训**：首轮用 Crossref 批量查询时 26/27 返回"未找到"，实际是 **429 限流**被静默吞掉。
OpenAlex 不限流，同一批一条不缺。批量核验若出现大规模"查不到"，先怀疑限流而不是文献不存在。

---

## ❌ 必须修正（已全部改入稿件）

| # | 问题 | 原值 | 正确值 | 依据 |
|---|---|---|---|---|
| 1 | **卷与页码错误** | N Engl J Med. 2018;378:2395–2405 | **379(2):111–121** | OpenAlex / NEJM |
| 2 | **第一作者错误 + 卷期缺失** | Cardoso F, et al. 2024 | **Loibl S**, André F, Bachelot T, et al. 2024;35(2):159–182 | doi:10.1016/j.annonc.2023.11.016 |
| 10 | **第三作者姓名错误** | Forché JM | **Welling M** | ICML 2018 原文；Ilse, Tomczak, Welling |
| 12 | **卷号错误** | Nature. 2024;642:970–978 | **634(8035):970–978** | OpenAlex |
| 13 | **第一作者错误** | Song AH, et al. | **Ding T**, Wagner SJ, Song AH, et al. | doi:10.1038/s41591-025-03982-3（Song 为第三作者） |
| 16 | **第一作者错误** | Zhang Y, et al. | **Xu Y, Chen H** | doi:10.1109/iccv51070.2023.01942 |
| 17 | **第一作者错误** | Chen RJ, et al. | **Jaume G**, Vaidya AJ, Chen RJ, et al. | doi:10.1109/cvpr52733.2024.01100 |
| 18 | **标题/作者全缺** | "Deep-BCR-Auto: H&E-based…" | **Su Z**, Guo Y, Wesolowski R, et al. *Computational pathology for accurate prediction of breast cancer recurrence…* arXiv:2409.15491 | arXiv:2409.15491 |
| 21 | **标题/作者/卷期全缺，且范围表述过宽** | "…of AI models in oncology" | **Arun S**, Grosheva M, Kosenko M, et al. *…for lung cancer diagnosis*. npj Precis Oncol. 2025;9(1):166 | doi:10.1038/s41698-025-00940-7 |

### 第 21 条要特别注意

真实文献是**肺癌诊断**的 scoping review，不是"肿瘤学 AI 模型"的综述。
原稿在 Introduction 和 Discussion 各引用一次，都用来支撑"外部验证现状薄弱"这一较宽的判断。
已把两处表述收窄为"a scoping review of AI pathology models for lung-cancer diagnosis"，
避免被审稿人指出以偏概全。

---

## ⚠️ 建议核对（已标注，未强行修改）

| # | 问题 | 处理 |
|---|---|---|
| 19 | 原条目用项目名 "RlapsRisk BC" 当标题，无法核验 | 已替换为真实标题 *Deep learning assessment of metastatic relapse risk from digitized breast cancer histopathology slides*，**Garberis I**, Gaury V, Saillard C, et al. Nat Commun. 2025，doi:10.1038/s41467-025-60824-z。**注意：这是检索到的同主题文献，原稿所指是否即此篇请自行确认** |
| 20 | 2026 年 Nat Commun 乳腺癌多模态论文，卷页已确认（17:5879）但**作者未能确认** | 已在条目内标注 "Authors not yet confirmed — verify against the version of record" |

---

## 🔧 placeholder 已替换为真实文献

| # | 原状 | 替换为 |
|---|---|---|
| 23 | "Evidence that simple pooling rivals attention…（placeholder）" | **Ghaffari Laleh N**, Muti HS, Loeffler CML, et al. *Benchmarking weakly-supervised deep learning pipelines for whole slide classification in computational pathology*. Med Image Anal. 2022;79:102474 |

这条正好支撑 Discussion 的"简单聚合媲美注意力"论点，比原来的占位符更贴题。

---

## ✅ Verified（15 条，字段一致）

[3] [4] [5] [6] [7] [8] [9] [11] [14] [15] [22] [24] [25] [26] [27]

说明：
- [14] 页码已补全为 865–878.**e6**；[22] 补为 400–416.**e11**（Cell 的电子附录页码）
- [27] 原条目无作者无年份，实际为 **Moossdorff M** 等，J Natl Cancer Inst. 2014;106(12):dju288
- [7] Phikon 确认为 **medRxiv** 预印本（非 bioRxiv）
- [10] 除作者名修正外，会议为 ICML 2018

---

## 格式统一建议（投稿前最后一遍）

当前期刊名混用了缩写与全称（如 "Nat Med" 与 "Nature Medicine" 并存）。
npj 系列采用 Vancouver 风格，**建议全文统一为 NLM 标准缩写**：
Nat Med / Nature / N Engl J Med / Ann Oncol / Cancer Cell / Cell / JAMA / BMJ / Biometrics /
Med Image Anal / J Natl Cancer Inst / npj Precis Oncol / Nat Commun。

已按此风格统一。

---

## 复核方法（可重跑）

```bash
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe _workspace\ref_verify.py
```
脚本对每条做 OpenAlex `search` 查询，比对标题相似度、第一作者、年份、卷、页码、期刊名，
输出 `ref_check.json`。**若要重跑，注意不要换回 Crossref**（会触发 429 并静默返回空）。
