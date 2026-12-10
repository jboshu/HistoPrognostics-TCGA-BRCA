# HistoPrognostics L2 离线推理包 · 使用手册

> 版本 1.0.0 · 面向医院端操作员（零算法门槛）
> 输入：乳腺 H&E 全切片 (WSI) + 7 项临床变量 → 输出：复发风险分数 + QC + PDF 报告

---

## 1. 这是什么

本工具对乳腺癌 H&E 全切片图像给出三个复发风险概率（0–1）：

| 分数 | 含义 |
|---|---|
| `image_score` | 仅用组织学图像（Phikon-v2 特征 + 线性 MIL 头） |
| `fusion_score` | 图像 + 7 项临床变量融合 |
| `clinical_score` | 仅用 7 项临床变量 |

模型在 783 例 TCGA-BRCA 内部队列上训练，采用 5 折交叉验证集成；权重与全部超参数**冻结**，部署后不再训练或调参。

**重要（来自独立外部验证的科学结论）**：在 262 例完全独立的外部验证中，
`clinical_score` 携带的信号可泛化；而 `image_score` 未能泛化到临床变量之外。
因此本工具三个分数仅供研究参考，**不构成诊断器械，不用于临床决策**。

---

## 2. 电脑与环境要求

| 项目 | 最低 | 推荐 |
|---|---|---|
| 系统 | Windows 10/11 x64 | 同左 |
| Python | 3.10–3.12 (64-bit) | 3.12 |
| 内存 | 16 GB | 32 GB |
| 显卡 | 无（CPU 可跑） | NVIDIA ≥8 GB 或 AMD ROCm |
| 磁盘 | 每例预留 ~1 GB（瓦片缓存） | SSD |

CPU 推理约 15–40 分/例；GPU 约 2–5 分/例。

### 一次性安装
```bat
cd inference_package
pip install -r requirements.txt
```
**注意 torch 后端**按显卡三选一（见 `requirements.txt` 顶部注释）。
另需安装系统级 **OpenSlide 二进制**（读取 .svs）：下载 OpenSlide for Windows，
把 `bin` 目录加入 PATH，或将其 DLL 放到 Python 可找到的位置。

### 完全离线部署（无外网医院）
1. 在联网机用 `pip download -r requirements.txt -d wheels\` 收集全部 wheel；
2. 将本包（含 `weights\`）+ `wheels\` 一起拷贝到医院电脑；
3. 医院电脑执行 `pip install --no-index --find-links wheels -r requirements.txt`。
权重已随包（`weights\phikon-v2` ~1.2 GB + 15 个 MIL checkpoint ~16 MB），启动时自动校验 sha256。

---

## 3. 准备输入

### 3.1 切片
把每例的 `.svs`（也支持 ndpi/mrxs/tif）放进一个目录，可含 UUID 子目录，工具会递归查找。
TCGA 命名会自动取病人条码；同一病例多张切片时优先选 `01Z-…DX1`。

### 3.2 临床表
复制 `templates\clinical_template.csv`，按 `templates\README_clinical.md` 填写。
必须含列：`patient_id, Age, Gender, ER_status, PR_status, HER2_status, Stage, Grade`。
`patient_id` 需与切片病例标识一致。

> 若只跑图像模型（`--models image`），可不提供临床表。

---

## 4. 运行

编辑 `run_inference.bat` 顶部三个路径，然后双击：
```bat
set SLIDES_DIR=...      REM 切片目录
set CLINICAL_CSV=...    REM 临床表
set WORK_DIR=...        REM 输出目录
```
或命令行：
```bat
python l2_run.py --slides_dir D:\slides --clinical_csv D:\clinical.csv --work_dir D:\out
```
支持**断点续跑**：中断后重跑会跳过已完成的病例（`--no_resume` 可强制重跑）。

### 输出（在 WORK_DIR 下）
```
results.csv                 每例一行：三个分数 + QC + 状态
embeddings\{SID}.npy        Phikon-v2 嵌入（缓存，勿删可加速重跑）
tiles\{SID}\*.jpeg          瓦片（缓存，可删）
reports\{SID}.pdf           每例报告
```

---

## 5. QC 与结果解读

`results.csv` 中 `qc_flags` 可能出现：

| 标记 | 含义 | 建议 |
|---|---|---|
| `TILES_LOW` | 瓦片 <100 | 切片组织太少，结果不可靠 |
| `TISSUE_LOW` | 缩略图组织占比过低 | 检查切片质量 |
| `SCORE_OUT_OF_INTERNAL_RANGE` | 分数超出内部测试集范围 | 可能为分布漂移，需人工复核 |
| `CLINICAL_ROW_MISSING` | 临床表缺该病例 | 补全临床表后重跑 |

`status` 列：`ok` / `no_tiles` / `file_invalid` / `clinical_missing` / `error`。
失败病例不会中断整批，单独列出便于重试。

---

## 6. 合规与安全

- **数据不出院**：本包在医院电脑本地运行，不上传任何数据。
- **只输出分数与 QC 摘要**，不导出图像内容。
- 权重随包分发，启动时校验 sha256（与 `weights\WEIGHTS_MANIFEST.json` 比对），防止篡改。
- **仅限研究用途**，非诊断器械，不用于临床决策。

---

## 7. 常见问题

**Q: 提示“权重校验失败”？** 权重文件未拷贝完整或被改动，请重新部署 `weights\`。
**Q: 读取 .svs 报错？** 确认已安装 OpenSlide 二进制且 DLL 可被找到；确认文件下载完整。
**Q: CPU 太慢？** 建议配 GPU；或用 `--models clinical` 先只跑临床分数（秒级）。
**Q: 某例失败？** 看 `results.csv` 该行 `status`/`qc_flags`，修复后重跑即可（断点续跑会跳过已成功病例）。

---

## 8. 交付物与论文衔接

本推理包即论文 Methods/补充材料中"冻结外部验证"的工程实现。
一致性验收结果（Stage A：180/180，最大误差 ~1e-16；容差 1e-4）进 Supplementary，
作为外部验证可信度的工程证据。
