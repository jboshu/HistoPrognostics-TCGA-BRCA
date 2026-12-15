# Cover letter — npj Breast Cancer

> 定制要点（npj Breast Cancer 版）：
> ① 开头落在**乳腺癌临床决策**（Oncotype DX 昂贵/组织消耗/可及性 → 病理 AI 被宣传为廉价替代），不再引用数字精神病学先例；
> ② 核心卖点从"score collapse 可作诊断工具"改为**终点特异 + 排序损失 + 内部估计本身不精确**三点，
>    并主动披露"方差不能预判（ρ=0.18，BH 反例）"——这条曾是可被自家数据证伪的攻击点；
> ③ 主动挑明验证边界（两层外部均在 TCGA 内），不等审稿人问；
> ④ 声明非临床决策工具，与 npj BC 的读者预期一致。
> 长度约 900 词。

---

Dear Editors,

We are submitting an original research Article for consideration at *npj Breast Cancer*.

**Why this matters to your readership.** Decisions about adjuvant therapy in breast cancer rest on recurrence risk, and the instruments used for that judgement, Oncotype DX and the other expression-based assays, are costly, consume tissue and are unavailable in many of the settings where most breast cancers occur. Pathological artificial intelligence has been promoted as the low-cost substitute: a model that reads the H&E slide a hospital has already produced, requiring no additional assay and no additional tissue. Whether such a model, developed in one cohort, can be used at another institution is the question this manuscript addresses, and it is the question your readers are best placed to judge.

**The problem.** In this literature performance is almost always reported from internal cross-validation on a single cohort. For recurrence that is the regime in which such estimates are least trustworthy: labels are one per slide, the morphological signal is diffuse, event counts are small, and model selection is applied to validation sets containing a dozen events. Whether the reported increments survive transport is largely untested, and breast oncology still lacks the frozen external validation that is routine in other areas of prognostic modelling.

**What we did.** We developed a fully ablated, reproducible pipeline (frozen Phikon-v2 features, nested multiple-instance learning, mean-pooling, linear head) on 783 TCGA-BRCA patients with 117 recurrences, then froze all 15 checkpoints and scored two independent cohorts without any re-tuning: a random holdout of 262 patients (29 recurrences), and — stricter — a leave-one-institution-out design in which six contributing institutions (BH, A2, A8, D8, AR, B6) were held out in turn, so that all 507 patients with 87 events were scored exactly once by a model blind to their institution.

**What we found.** The image arm reached an internal test AUC of 0.741 and collapsed to 0.516 on the random holdout (DeLong p = 0.011) and 0.506 under institution-level splitting. The collapse was not a threshold or calibration problem: the score distribution itself degenerated, with group separation falling from 0.053 to 0.000 and Spearman correlation with stage dropping to 0.01. A seven-variable clinical model, by contrast, retained most of its performance (0.767 → 0.699) and remained the stronger single modality (0.664 pooled cross-site), though it too lost ground across institutions.

**What can be taken away.** We think the useful part of this paper is not the negative result itself but the precision of the diagnosis, and three things can be taken away. First, the failure is endpoint-specific rather than technical: the same frozen representation predicts ER status at AUC 0.848, so the pipeline extracts real histology and the recurrence result is not a defect of its construction. Second, what was lost is ranking rather than calibration: the image arm's calibration slope on the holdout was 0.10, and calibration was equally poor internally, so this model never produced usable absolute risk in either cohort. Third, the internal estimate itself is imprecise, with a 95% confidence interval of 0.611 to 0.853 around the internal AUC of 0.741, so the fall to 0.516 is a drop from a poorly estimated high point rather than from a solid one.

We also report something that runs against the tidier story. Score variance contracted at every rung, but at institution level variance did not predict which models would fail (Spearman rho = 0.18, the BH institution being a counterexample with the narrowest variance and the highest AUC). What did track performance was recurrence-group separation (rho = 0.88), which requires labels and therefore cannot serve as a pre-deployment check. A variance-based rule, in other words, would have been reassuring and wrong.

**A third consortium, without labels.** To test whether the collapse is a property of one dataset, we extended the analysis to CPTAC-BRCA: 166 scoreable slides from the NCI Imaging Data Commons, a different consortium with different scanners, a different DICOM decoding path and two magnifications. **That cohort has no public recurrence endpoint** — PDC and GDC follow-up fields for these cases are null, so censoring times exist without events — and we therefore compute no AUC or C-index for it and claim none. What it does support is mechanistic: score SD was 0.0165 overall and 0.0072 within the 46 slides matched to the training magnification (all scores within 0.480–0.511), with no association to stage (ρ = −0.10, p = 0.34) or receptor status (all p > 0.42), and with tile count negatively correlated with score (pooled rho = -0.43) rather than positively, which argues against sparse tissue as the explanation while remaining an unmodelled dependency that we report rather than dismiss.

**Where our evidence stops.** We state this plainly: both label-bearing external layers remain within the TCGA consortium. Other fields have been able to validate across independent health systems; for breast cancer recurrence we could not obtain a labelled external hospital cohort, and the cross-consortium data we did obtain are label-free. Our institution-level design is stricter than a random patient split but is not a substitute for a genuinely external cohort, and we report it as such in the Limitations rather than implying otherwise. We believe this boundary is itself informative for your readership: it marks how far public data can currently take a transportability claim in digital pathology.

**Reporting and reproducibility.** The study follows TRIPOD+AI throughout, including the abstract checklist, eligibility criteria, blinding, variable timing and per-variable missingness. The complete pipeline, frozen weights and per-patient predictions for every validation layer are released at https://github.com/jboshu/HistoPrognostics-TCGA-BRCA and archived at https://doi.org/10.5281/zenodo.25081991 (GPL-3.0 licence). We also disclose three errors we found and corrected in our own analysis code during the study, since their discovery is part of the record.

**Declarations.** The manuscript is original, is not under consideration elsewhere, has not been posted as a preprint, and all authors have approved the submission. We declare no competing interests. The models released here are not validated for clinical use and must not be used for individual patient care; the intended contribution is methodological and benchmarking.

We would be glad to suggest reviewers with expertise in computational pathology validation, digital pathology deployment, or clinical prediction-model transportability, and we welcome the editors' guidance on whether the manuscript is better considered as an Article or a Brief Communication.

Thank you for your consideration.

Yours sincerely,

**Fanxiu Heng** (corresponding author)
Beijing Cancer Hospital & Beijing Institute for Cancer Research, Key Laboratory of Carcinogenesis and Translational Research (Ministry of Education), Beijing 100142, China
Email: 18909024022@163.com

On behalf of all authors: Jianbo Shu, Yi Lu, Limin Liu, Lei Wang, Fanxiu Heng

---

## 使用说明

1. **替换日期与稿件编号**（若为改投，需写明前次投稿的期刊与稿号）
2. **如系统要求填写"为什么适合本刊"的单独字段**，直接复制"**Why this journal**"那一段
3. **若被 npj DM 拒稿后转投 npj BC**，把第二段替换为 npj BC 的专属理由，并**必须**说明前次审稿意见（Nature Portfolio 同系列要求）
4. **不要删掉"Where our evidence stops"这一段**。它是这份 cover letter 最关键的防守，删了反而更容易在外审阶段被攻击
