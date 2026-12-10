# L3 阅片研究启动包 — 状态与执行清单（2026-08-18）

> 依据：《阅片研究执行方案_QuPath版.md》（v1.0）。本包 = 可立即执行的启动材料。

## 1. 已就绪（本启动包内）

| 文件 | 用途 |
|---|---|
| l3_case_list_KEY_internal.csv | R001–R157 ↔ TCGA pid ↔ SVS 路径对照（**内部保密件，绝不外发**） |
| l3_reading_order_phase1.csv | 交付医生的阅片顺序（仅 R 编号 + 文件大小） |
| l3_practice_cases_KEY.csv | 5 例训练集练习病例（内部件） |
| L3_answer_template_Phase1_M1_clinical_only.xlsx | M1 纯临床答案表（含填写说明页） |
| L3_answer_template_Phase1_M2_slide_clinical.xlsx | M2 阅片+临床答案表 |
| L3_answer_template_Phase2_M2AI.xlsx | Phase 2 AI 辅助答案表（含 ai_agree 列） |
| l3_download_missing_slides.py / .bat | 补齐 44 例缺失切片（见下） |
| 阅片研究协作邀请函.md | 给病理医生的邀请信（可直接转发） |

## 2. 当前状态与阻塞项

- 157 例 Test 病例中 **113 例切片已定位**（F:\data\raw_slides，共 115.3 GB）。
- **44 例缺失**：均属原 200 例队列，其原始 SVS 本地已不存在（G 盘不可访问），需从 GDC 重新下载（估算 40–90 GB，md5 校验，断点续传）。
  - **执行方式**：双击 `l3_download_missing.bat`（真实控制台运行；电脑设为"从不睡眠"；预计数小时挂机）。
  - 下载完成后重新运行 `l3_prepare_reader_study.py` 重建病例清单，预期 157/157。
- 注意：下载完成后 R 编号会重新随机化一次（研究未开始，无影响）；之后 **冻结清单**，不得再重跑。

## 3. 启动流程（按序）

1. [ ] 用户双击 bat 下载 44 例切片 → 核对 l3_missing_download_result.json（failed 应为空）
2. [ ] 重跑 l3_prepare_reader_study.py → 确认 n_resolved = 157
3. [ ] 确定医生人数（目标 3–5 名，混合年资）→ 发出邀请函
4. [ ] 准备交付硬盘：157 张切片重命名为 R001.svs…R157.svs（按 KEY 表复制改名脚本，另行生成）+ QuPath 项目文件 + 顺序清单 + 临床信息表 + 答案模板 + SOP
5. [ ] 30 分钟说明会 + 5 例练习 → 试阅 10 例回收问题
6. [ ] Phase 1（M1 约 1.5h + M2 约 11–13h/人）→ 洗脱 ≥3 周 → Phase 2（M2+AI）
7. [ ] 统计分析（方案 §6 已定：逐读者 AUC + pooled + 配对 DeLong + Fleiss κ/ICC）

## 4. 与论文的衔接

阅片研究回答"人类专家处于什么位置"，三种结局（医生 AUC 0.55–0.65 / ≥模型 / AI 无增量）全部可写，
与主稿"风险由临床变量携带"的结论相互印证。主稿 Discussion 已预留该方向表述（"已启动，结果另报"）。

## 5. 合规

TCGA 为去标识化公开数据，阅片研究无需额外伦理审批（论文中如实声明）；数据只进医生电脑、不外传第三方。
