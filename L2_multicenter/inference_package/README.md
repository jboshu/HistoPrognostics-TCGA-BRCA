# L2 离线推理包（inference_package）

Windows 离线一键式乳腺癌复发预后评分工具。**数据不出院**，输入 WSI + 7 临床变量，
输出三个复发风险分数 + QC + PDF 报告。与内部训练管线**逐参数冻结对齐**。

## 目录结构

```
inference_package\
├─ run_inference.bat          # 一键批量推理入口（编辑 3 个路径后双击）
├─ run_acceptance.bat         # 一致性验收（部署前自检）
├─ l2_run.py                  # 推理主程序 (CLI)
├─ l2_acceptance.py           # Stage A 验收: 既有嵌入复跑打分 vs 已知分数
├─ l2_stageb_smoke.py         # Stage B 冒烟: 单例 SVS 全流程
├─ requirements.txt           # 依赖（torch 后端三选一说明在文件内）
├─ README_manual.md           # 使用手册（操作员阅读）
├─ l2_inference\              # 核心模块
│  ├─ config.py               # 冻结参数（勿改）
│  ├─ model_nmil.py           # MIL 架构（与 mil/ 逐字节一致, checkpoint 反序列化依赖）
│  ├─ tile_extract.py         # 组织检测+切块 (front/20x/512, 逐参数复制 preprocess_wsi)
│  ├─ embed_extract.py        # Phikon-v2 CLS 嵌入 (1024d, 离线加载)
│  ├─ scoring.py              # L2归一化→mean-pool→线性头, 15 checkpoint 集成
│  ├─ clinical_coding.py      # 7 临床变量编码 (与 datasets_nmil 逐行等价)
│  ├─ qc.py                   # QC 指标与警告
│  ├─ report.py               # results.csv + 每例 PDF
│  └─ pipeline.py             # 编排 (断点续跑)
├─ weights\                   # 随包权重 (勿改)
│  ├─ phikon-v2\config.json + model.safetensors (~1.2 GB)
│  ├─ mil_checkpoints\{3 实验}\{0-4}_network_weights_best.pth (15 个)
│  └─ WEIGHTS_MANIFEST.json   # sha256 清单 (启动自动校验)
├─ templates\                 # 临床表模板与填写说明
└─ acceptance\                # 验收: 内部参考范围 + Stage A 结果 + Stage B 冒烟/10例正式
```

## 里程碑状态

| 里程碑 | 内容 | 状态 |
|---|---|---|
| W1 | CPU/GPU 推理通路 | ✓ 完成（Stage A 于 GPU 通过；代码设备无关） |
| W2 | 一致性验证（10 例, 容差 <1e-4） | ✓ 全部通过。Stage A 180/180（最大误差 1.1e-16）；Stage B 正式 10/10（121,409 瓦片从 SVS 重跑，30 项分数最大误差 1.19e-08），见 acceptance\stageb_full_results.csv |
| W3 | QC + 报告 + 绿色打包 | ✓ 模块完成；权重哈希校验已内置 |
| W4 | 手册 + 试运行演练 | 手册已完成（README_manual.md），待真实病例演练 |

## 冻结对齐证据

- `model_nmil.py` 与 `mil\model_nmil.py` sha256 一致（checkpoint pickle 引用该模块名）。
- 切块参数（20x/512/Otsu/25×25 形态学/min_size=5000/组织阈值 0.5）逐项复制 `preprocess_wsi.py`。
- 嵌入（Resize224→CenterCrop224→ImageNet 归一化→CLS）逐项复制 `extract_foundation_embeddings.py`。
- 打分（L2norm→mean-pool→线性头→softmax→5 折均值）与 `l1_stage3_evaluate.py` 同源。
- mean 聚合下 KMeans 区域划分不影响结果，故包内省略（已在验收中覆盖）。

## 快速开始（开发机自检）

```bat
run_acceptance.bat        :: Stage A, 期望 180/180 PASS
```
