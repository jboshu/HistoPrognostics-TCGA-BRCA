# 00_input — 论文写作输入汇总（2026-08-18）

## 用户指令

> "走'严格验证/阴性结果'路线，完成论文图表与写作（参考顶刊主流文章构图方式），启动 L2 医院多中心验证与 L3 QuPath 阅片研究。"

## 定位决策（已由用户确认）

论文定位从"多模态互补阳性叙事"**修订为"严格验证 + 阴性结果"**：
在 TCGA-BRCA 术后复发预测中，可泛化的预测信号几乎完全由临床病理变量（Stage 主导）携带；
Phikon-v2 冻结特征 + NMIL 组织学模型在独立外部保留集上不泛化（内部 AUC 0.741 → 外部 0.516，DeLong p=0.011）。
该阴性结果与内部"四象限"闭环（分类/生存 × 事后/端到端）共同构成可行性研究的严谨性贡献。

## 证据链（写作的数字基础，全部来自实验 JSON，禁止凭记忆改数）

### 内部队列（783 例：Train 547 / Val 79 / Test 157；5 种子同划分 CV）
- 消融链（5 折 CV test AUC mean±std）：
  - exp800_baseline（deep+FocalTversky+SGD）0.5352±0.0112
  - exp800_linear 0.5455±0.0332
  - exp800_linear_balance 0.5620±0.0353
  - exp800_linear_bce 0.7042±0.0208
  - exp800_linear_adam（最终 image 模型）0.7324±0.0051
- 负面对照：exp800_att_adam 0.6976±0.0143；exp800_shallow_adam 0.7090±0.0054；exp800_linear_vbs 0.6420±0.0363
- 模态：exp800_clinical_only_auc 0.7448±0.0443；exp800_clinical_adam（fusion）0.7856±0.0141
- Test 集 15 检查点集成 AUC：image 0.7411 / fusion 0.7943 / clinical 0.7670（n=157，23 事件）
- 跨模态：image 分数 vs 临床分数 Spearman r=0.127（内部近正交）；置换检验临床 p=0.002、图像 p=0.008

### 生存（内部，Liu 2018 校正终点，Test n=152 / 21 事件）
- 事后分数（Tier-A）：image C=0.528（ns）；clinical C=0.708（p<0.01）；fusion C=0.689（p=0.018）
- 多变量校正 Stage 后：所有分数消失（fusion score p=0.90；Stage HR 3.18，p=0.002）
- 端到端 Cox（Tier-B）：image C=0.563±0.017；clinical 0.679±0.013；fusion ≈0.677；Phase-0 ridge-Cox image Test C=0.497

### L1 外部验证（262 例独立保留集，261 有效标签 / 29 事件；冻结管线不重训）
- 外部 AUC：image 0.5161 [0.390–0.639]；fusion 0.6700 [0.561–0.772]；clinical 0.6989 [0.593–0.794]
- 内外 DeLong：image z=2.544 **p=0.011**；fusion z=1.59 p=0.112；clinical z=0.869 p=0.385
- 分数坍缩诊断：image 外部 std 0.025（内部 0.058），复发/未复发组均值差 0.001（内部 0.053）；
  image 分数与 Stage ρ=0.010（p=0.87）
- 外部配对 bootstrap（n=4000）：clinical−image ΔAUC=+0.183 [0.007–0.356] p=0.041；
  fusion−image +0.154 p=0.053；clinical−fusion +0.029 p=0.181
- 外部 C-index：DFI 0.544/0.668/0.698；PFI 0.481/0.679/0.712（image/fusion/clinical）
- 外部 KM（DFI 中位分组）：p=0.079/0.024/0.0075；image KM 显著性在补齐 A1NF 事件后消失（0.042→0.079）

### 关键数据文件（图/表数据源）
- 内部 test 预测：workspace\test_predictions_157.csv
- 外部预测：E:\work\HistoPrognostics-main\L1_holdout\holdout_predictions.csv
- 外部主结果：L1_holdout\l1_eval_results.json；补充分析：workspace\l1_supplementary_analysis.json
- 内部 CV 汇总：workspace\internal_cv_summary.csv（本轮新导出）
- 生存：workspace\surv_tierA_results_v2.json、phase0_results.json、phase1_summary.json
- 临床表：L1_holdout\clinical_data_holdout.xlsx；内部划分 patient_set_split_800.xlsx（K:\TCGA-BRCA\mil\）

## 交付物计划
1. `_workspace/01_research_design.md` — 修订版研究设计（阴性结果定位）
2. `_workspace/figures/` — Fig 1–4 + Extended Data（PNG 300dpi + PDF 矢量）
3. `_workspace/04_manuscript.md` — 英文稿件全文（IMRaD + 表格）
4. `_workspace/05_submission_package.md` — 期刊选择 + cover letter
5. L2/L3 启动包（邀请函、清单、模板、脚本）
6. 双份同步：outputs + K:\TCGA-BRCA\mil\paper\

## 写作纪律
1. 每个数字必须可溯源到上述 JSON/CSV；不确定时重新读文件。
2. 阴性结果表述克制：image 外部失败用"failed to generalize"，不作机制过度推断。
3. 内部融合增益 +0.029 一律降级为"suggestive, non-generalizing"。
4. TRIPOD-AI / CLAIM 报告规范自查。
