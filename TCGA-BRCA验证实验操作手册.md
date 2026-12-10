## TCGA-BRCA 验证性实验完整操作手册

---

### 总览

本手册基于 HistoPrognostics 框架（原论文三阶段架构），为 TCGA-BRCA 小批量验证实验提供逐步骤操作指南。实验目标是：使用少量已下载的 TCGA-BRCA WSI 数据（10 例患者），端到端跑通完整三阶段流水线，验证流程可行性后再扩展至全量数据。

**当前数据状态：**
- `gdc_manifest_min.txt`：10 例患者（含 SVS + 临床 XML），用于本次验证
- `gdc_manifest_essential.txt`：~100+ 例患者，验证通过后使用
- `gdc-client.exe`：已就绪

**三阶段流水线：**
```
阶段一：WSI → ROI 分割 → 瓦片提取 → region_info.csv
阶段二：瓦片 → DenseNet121 对比学习 → 特征嵌入 .npy
阶段三：嵌入 → 嵌套 MIL 分类 → AUC/F1/Kappa 指标
```

---

### Step 0：环境准备

**目标：** 创建可运行的 Python 环境

```powershell
# 0.1 创建 conda 环境
conda create -n histoprogn python=3.8 -y
conda activate histoprogn

# 0.2 安装 PyTorch（根据你的 CUDA 版本选择，以下为 CUDA 11.8 示例）
# 访问 https://pytorch.org/get-started/previous-versions/ 查看最新安装命令
pip install torch==1.12.1+cu116 torchvision==0.13.1+cu116 --extra-index-url https://download.pytorch.org/whl/cu116

# 0.3 安装核心依赖
pip install kornia==0.6.7 pandas==1.4.3 openpyxl==3.0.9 xlrd==2.0.1
pip install scikit-learn==1.0.2 scikit-image==0.18.3 scipy==1.7.3
pip install matplotlib==3.5.1 seaborn==0.11.2 tqdm==4.63.0
pip install opencv-python==4.5.3.56 Pillow==9.0.1 numpy==1.21.2
pip install imbalanced-learn==0.10.1

# 0.4 安装 WSI 读取库（二选一，推荐 openslide）
# 方式 A：openslide（推荐，Windows 需要先安装 openslide 二进制）
#   1. 从 https://openslide.org/download/ 下载 Windows 版本
#   2. 解压后将 bin 目录添加到 PATH 环境变量
pip install openslide-python

# 方式 B：pyvips（备选）
#   1. 从 https://github.com/libvips/libvips/releases 下载 Windows 版本
#   2. 解压后将 bin 目录添加到 PATH
pip install pyvips

# 0.5 安装 TCGA 临床数据解析库
pip install xmltodict

# 0.6 验证环境
python -c "import torch; print(f'PyTorch: {torch.__version__}, CUDA: {torch.cuda.is_available()}')"
python -c "import openslide; print('openslide OK')"
python -c "import kornia; print('kornia OK')"
```

---

### Step 1：下载小批量 WSI 数据

**目标：** 使用 gdc-client 下载 10 例患者的 SVS 和临床 XML 文件

```powershell
# 1.1 创建数据目录
cd D:\work\HistoPrognostics-main
mkdir data\raw_slides
mkdir data\clinical_xml

# 1.2 下载 WSI 和临床数据（使用最小 manifest，10 例患者）
.\gdc-client.exe download -m gdc_manifest_min.txt -d data\raw_slides

# 注意：每个 SVS 文件约 150MB–2.3GB，10 个文件总计约 10–15GB
# 下载时间取决于网络速度，预计 30–60 分钟
# 如果下载失败可重试，gdc-client 会自动跳过已完成的文件
```

下载完成后，`data\raw_slides\` 下会有多个子目录（每个对应一个 UUID），每个目录内包含一个 `.svs` 文件和一个或多个 `.xml` 文件。

```powershell
# 1.3 整理文件并创建患者划分（使用 organize_and_split.py）
python organize_and_split.py --raw_dir data\raw_slides --slide_dir data\slides --split_output patient_set_split.xlsx --clinical_data clinical_data.xlsx --label_col recurrence
# 此脚本会将 SVS 文件整理到统一目录，并生成 patient_set_split.xlsx
```

---

### Step 2：解析临床数据

**目标：** 从 TCGA 临床 XML 中提取预后相关信息，生成 `clinical_data.xlsx`

运行 `parse_tcga_clinical.py`（本手册配套脚本，见下文创建步骤）。该脚本会从下载的 XML 文件中提取以下字段：

| 字段 | 含义 | 用于框架的位置 |
|------|------|--------------|
| `patient_id` | 患者条形码（如 TCGA-A8-A07G） | WSI 文件名映射 |
| `SID` | 整数编号 | `datasets_nmil.py` 中的查找键 |
| `Age` | 诊断年龄 | NMIL 临床参数（连续变量） |
| `Gender` | 性别 | NMIL 临床参数 |
| `ER_status` | 雌激素受体状态 | NMIL 临床参数 |
| `PR_status` | 孕激素受体状态 | NMIL 临床参数 |
| `HER2_status` | HER2 状态 | NMIL 临床参数 |
| `Stage` | AJCC 分期 | NMIL 临床参数 |
| `Grade` | 组织学分级 | Tile 级标签（config 1/2/3） |
| `recurrence` | 是否复发（new_tumor_event） | WSI 级弱标签（替代 BCG_failure） |
| `vital_status` | 生存状态 | 可选终点 |
| `days_to_last_followup` | 随访天数 | 生存分析 |

```powershell
# 2.1 运行临床数据解析
python parse_tcga_clinical.py --input_dir data\raw_slides --output clinical_data.xlsx

# 2.2 检查结果
python -c "import pandas as pd; df=pd.read_excel('clinical_data.xlsx'); print(f'患者数: {len(df)}'); print(df.columns.tolist()); print(df[['patient_id','Age','recurrence','Grade']].to_string())"
```

---

### Step 3：整理下载文件 + 生成患者划分

**目标：** 将 SVS 文件统一到一个目录、创建 Train/Val/Test 划分文件

```powershell
# 3.1 整理 SVS 文件到统一目录
python organize_and_split.py --raw_dir data\raw_slides --slide_dir data\slides --split_output patient_set_split.xlsx --clinical_data clinical_data.xlsx --label_col recurrence
```

此脚本会：
1. 将所有 `.svs` 文件从 UUID 子目录中复制出来，重命名为 `{patient_id}.svs`
2. 按复发标签分层划分患者为 Train(70%)/Val(10%)/Test(20%)
3. 输出 `patient_set_split.xlsx`

```powershell
# 3.2 验证
python -c "import pandas as pd; df=pd.read_excel('patient_set_split.xlsx'); print(df.groupby('Set')['WSI_OLD'].count())"
# 预期输出: Train: 7, Val: 1, Test: 2（10 例患者的近似划分）
```

---

### Step 4：阶段一 — ROI 分割与瓦片提取

**目标：** 从每张 WSI 中提取组织区域的 512×512 瓦片

**重要决策：单尺度 vs 多尺度**
- 验证阶段推荐使用**单尺度 20x**，速度快，便于调试
- 但需注意：原代码 `main_monoscale.py` 的投影头维度为 3072（应为 1024），需要修复后才能使用
- 替代方案：使用多尺度（三尺度）方案，投影头 3072 维度是正确的

**方案 A：单尺度 20x（推荐用于验证，需修复代码）**

```powershell
# 4A.1 运行瓦片提取
python preprocess_wsi.py --wsi_dir data\slides --output_dir data\extracted_tiles_front_20x --roi_strategy front --magnification 20x --tile_size 512 --file_format svs --n_regions 4

# 4A.2 检查结果
python -c "import os; dirs=[d for d in os.listdir('data/extracted_tiles_front_20x') if os.path.isdir(os.path.join('data/extracted_tiles_front_20x',d))]; print(f'成功提取: {len(dirs)} 例患者'); [print(f'  {d}: {len(os.listdir(os.path.join(\"data/extracted_tiles_front_20x\",d)))} tiles') for d in dirs[:5]]"

# 4A.3 修复 monoscale 代码中的投影头维度 Bug
# 在 contrastive/main_monoscale.py 中，将第 120 行和第 125 行的 3072 改为 1024
# 在 contrastive/dataset_monoscale.py 中，修复第 58 行 self.tile_info_dataframe → current_tile_info_dataframe
```

**方案 B：多尺度（无需修复，但提取更慢）**

```powershell
# 4B.1 运行多尺度瓦片提取
python preprocess_wsi.py --wsi_dir data\slides --output_dir data\extracted_tiles_front_multiscale --roi_strategy front --magnification 20x --tile_size 512 --file_format svs --multiscale --n_regions 4
```

---

### Step 5：准备 Tile 级标签（Config 1/2/3 需要）

**目标：** 为每个患者的 tile_info.csv 添加 Grade 列

原论文的 config 1（多任务学习）、config 2（有监督分类）、config 3（有监督对比）需要 tile 级别的标签。验证阶段使用 WSI 级分级标签传播到所有 tile：

```powershell
# 运行标签传播脚本
python propagate_labels.py --tiles_dir data\extracted_tiles_front_20x --clinical_data clinical_data.xlsx --label_col Grade
```

如果你的验证阶段只想运行 config 0（ImageNet 基线）、config 4（无监督对比）和 config 5（弱监督对比），可以跳过此步骤。

---

### Step 6：阶段二 — 对比学习特征提取

**目标：** 使用 DenseNet121 + 对比学习训练特征提取器，并为所有瓦片生成嵌入向量

**6.1 准备 contrastive 模块的输入目录**

`main_monoscale.py` 期望瓦片目录在 `contrastive/` 工作目录下。创建软链接或复制：

```powershell
# 方式一：软链接（推荐，节省空间）
# Windows 需要管理员权限或开发者模式
cd D:\work\HistoPrognostics-main\contrastive
mklink /D extracted_tiles_front_20x ..\data\extracted_tiles_front_20x

# 方式二：直接复制
cd D:\work\HistoPrognostics-main\contrastive
xcopy /E /I ..\data\extracted_tiles_front_20x extracted_tiles_front_20x

# 同样链接/复制临床数据和划分文件
copy ..\clinical_data.xlsx .
copy ..\patient_set_split.xlsx .
```

**6.2 修改 main_monoscale.py 的关键参数**

在运行之前，需要修改以下参数（以适配 TCGA-BRCA）：

```python
# contrastive/main_monoscale.py 顶部修改区域

roi_choice = 'front'          # 保持不变
mag_choice = '20x'            # 改为你使用的放大倍率
config_run_list = [0, 4, 5]   # 验证阶段先跑这 3 个 config（不需要 tile 级标签）
# 如果已准备 tile 标签，可以运行全部: config_run_list = [0, 1, 2, 3, 4, 5]

generate_embedding = True      # 保持不变
retrain_backbone = True        # 保持不变

# 超参数
input_shape = (3, 512, 512)    # 保持不变
bs = 16                        # 根据 GPU 显存调整（8GB 显存建议 bs=8）
lr = 0.0001                    # 保持不变
epochs = 10                    # 验证阶段 10 足够

# 路径
dir_images = 'extracted_tiles_front_20x/'  # 瓦片目录
clinical_dataframe = pd.read_excel('clinical_data.xlsx')

# === 关键修复：投影头维度 ===
# 第 120 行：Linear(3072, 128) → Linear(1024, 128)
# 第 125 行：Linear(3072, 128) → Linear(1024, 128)
# === 关键修复结束 ===
```

**6.3 运行对比学习**

```powershell
cd D:\work\HistoPrognostics-main\contrastive

# 创建必要的输出目录
mkdir models
mkdir data

# 运行（会依次执行 config_run_list 中的每个 config）
python main_monoscale.py

# 每个 config 完成后会在 data/ 下生成嵌入目录：
# config 0 → data/embeddings_front_20x_imagenet/
# config 4 → data/embeddings_front_20x_unsupervised/
# config 5 → data/embeddings_front_20x_bcgweak/

# 预计时间：每个 config 约 10–30 分钟（取决于 GPU 和瓦片数量）
```

**6.4 验证嵌入质量**

```powershell
# 检查嵌入文件是否正确生成
python -c "
import os, numpy as np
for d in ['data/embeddings_front_20x_imagenet', 'data/embeddings_front_20x_unsupervised']:
    if os.path.exists(d):
        files = [f for f in os.listdir(d) if f.endswith('.npy')]
        print(f'{d}: {len(files)} 个嵌入文件')
        if files:
            emb = np.load(os.path.join(d, files[0]))
            print(f'  嵌入维度: {emb.shape}')
    else:
        print(f'{d}: 目录不存在')
"
# 预期：嵌入维度应为 (N_tiles, 1024)
```

---

### Step 7：准备 NMIL 阶段所需的区域文件

**目标：** 将区域信息文件复制到嵌入目录旁的正确位置

`datasets_nmil.py` 从 `{dir_embeddings}_regions/{SID}/region_info.csv` 读取区域归属。必须确保区域文件与嵌入目录的命名对应：

```powershell
cd D:\work\HistoPrognostics-main

# 运行区域文件准备脚本
python prepare_region_files.py --tiles_dir data\extracted_tiles_front_20x --embedding_base_dir contrastive\data
```

此脚本会为每个嵌入目录创建对应的 `_regions` 目录并复制区域文件。

---

### Step 8：阶段三 — 嵌套多实例学习（NMIL）分类

**目标：** 使用对比学习嵌入训练 NMIL 分类器，评估预后预测性能

**8.1 修改 mil/datasets_nmil.py 的关键配置**

```python
# mil/datasets_nmil.py 顶部修改区域

# 替换临床变量字典（适配 TCGA-BRCA）
clinicopatholigcal_dict = {
    'Gender': {
        'Male': 0,
        'Female': 1,
        'missing': 2},
    'ER_status': {
        'Positive': 0,
        'Negative': 1,
        'Equivocal': 2,
        'missing': 3},
    'Stage': {
        'Stage I': 0,
        'Stage II': 1,
        'Stage III': 2,
        'Stage IV': 3,
        'missing': 4},
}

# 修复第 93 行：'Yrs_age' → 'Age'
# 修复第 114 行：1024 → 动态获取嵌入维度
# 修复第 120 行：self.images → self.embeddings
```

**8.2 运行 NMIL 训练**

```powershell
cd D:\work\HistoPrognostics-main\mil

# 复制必要的文件
copy ..\clinical_data.xlsx clinical_data.xlsx
copy ..\patient_set_split.xlsx patient_set_split.xlsx

# 创建结果目录
mkdir results

# === 实验 1：纯图像模式 + ImageNet 嵌入（基线） ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_imagenet/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp01_imagenet_imgonly --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images True --only_clinical False --aggregation attentionMIL --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024

# === 实验 2：纯图像模式 + 无监督对比嵌入 ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_unsupervised/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp02_unsupervised_imgonly --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images True --only_clinical False --aggregation attentionMIL --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024

# === 实验 3：纯图像模式 + 弱监督对比嵌入 ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_bcgweak/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp03_weak_imgonly --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images True --only_clinical False --aggregation attentionMIL --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024

# === 实验 4：纯临床数据模式 ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_imagenet/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp04_clinical_only --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images False --only_clinical True --aggregation attentionMIL --iterations 3 --epochs 200 --neurons_1 1024 --neurons_att_1 1024

# === 实验 5：多模态融合（图像 + 临床） ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_unsupervised/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp05_multimodal --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images False --only_clinical False --aggregation attentionMIL --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024

# === 实验 6：MIL 聚合方式消融 - Mean Pooling ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_unsupervised/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp06_mean_pool --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images True --only_clinical False --aggregation mean --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024

# === 实验 7：MIL 聚合方式消融 - Max Pooling ===
python main_nmil.py --dir_images ../data/extracted_tiles_front_20x/ --dir_embeddings ../contrastive/data/embeddings_front_20x_unsupervised/ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results/ --experiment_name exp07_max_pool --classes "['No_Recurrence', 'Recurrence']" --clinical_data "['Age', 'Gender', 'ER_status']" --only_images True --only_clinical False --aggregation max --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024
```

每个实验预计运行 10–30 分钟（验证阶段 3 次迭代 × 200 epochs，小数据集会更快）。

---

### Step 9：结果汇总与可视化

**目标：** 汇总所有实验结果，生成对比图表

```powershell
cd D:\work\HistoPrognostics-main\mil

# 汇总所有实验指标
python -c "
import os, json

results_dir = 'results'
print('=' * 80)
print('TCGA-BRCA 验证实验结果汇总')
print('=' * 80)
print(f'{\"实验名称\":<35} {\"AUC_test\":<10} {\"AUC_val\":<10} {\"F1_test\":<10} {\"K2_test\":<10}')
print('-' * 80)

for exp_dir in sorted(os.listdir(results_dir)):
    metrics_file = os.path.join(results_dir, exp_dir, 'method_metrics.txt')
    if os.path.exists(metrics_file):
        with open(metrics_file) as f:
            content = f.read()
        print(f'{exp_dir:<35} {content}')

    # 也检查各次迭代的 best_metrics
    for f_name in sorted(os.listdir(os.path.join(results_dir, exp_dir))):
        if 'best_metrics' in f_name:
            with open(os.path.join(results_dir, exp_dir, f_name)) as f:
                metrics = json.load(f)
            print(f'  {f_name}: AUCtest={metrics.get(\"AUCtest\", \"N/A\")}, F1test={metrics.get(\"f1_test\", \"N/A\")}')
"
```

---

### Step 10：验证检查清单

完成以上步骤后，逐项检查以下验证点：

| # | 检查项 | 通过标准 |
|---|--------|---------|
| 1 | SVS 文件正确下载 | `data\slides\` 下有 10 个 `.svs` 文件 |
| 2 | 临床数据完整 | `clinical_data.xlsx` 有 10 行，包含 Age/Gender/recurrence 等列 |
| 3 | 患者划分合理 | `patient_set_split.xlsx` 中 Train/Val/Test 分布合理 |
| 4 | 瓦片提取成功 | 每个患者目录有 >50 个 `.jpeg` 瓦片文件 |
| 5 | 组织分割正确 | 瓦片中组织区域占比 >50%（排除大量空白） |
| 6 | region_info.csv 存在 | 每个患者的区域文件已正确放置 |
| 7 | 嵌入维度正确 | `.npy` 文件 shape 为 `(N_tiles, 1024)` |
| 8 | NMIL 训练收敛 | 学习曲线显示 loss 下降、AUC 上升 |
| 9 | 结果可输出 | `method_metrics.txt` 中有合理的 AUC 值 |

---

### 验证通过后的扩展路线

当 10 例患者的验证实验成功跑通后，按以下路线扩展：

1. **扩展数据量：** 使用 `gdc_manifest_essential.txt`（~100+ 例）下载更多数据
2. **运行全部 config：** 补全 config 1/2/3（需要准备 tile 级标签）
3. **多尺度实验：** 使用 `main_multiscale.py` 运行三尺度对比学习
4. **增加迭代次数：** NMIL iterations 从 3 增加到 5
5. **统计检验：** 多次迭代结果计算均值、标准差、配对 t 检验
6. **可视化分析：** 生成注意力热图、ROC 曲线、t-SNE 特征分布图

---

### 常见错误排查

| 错误信息 | 原因 | 解决方案 |
|---------|------|---------|
| `RuntimeError: mat1 and mat2 shapes don't match` | 投影头维度不匹配（3072 vs 1024） | 修改 `main_monoscale.py` 第 120/125 行的 3072 → 1024 |
| `AttributeError: 'Dataset' object has no attribute 'tile_info_dataframe'` | 原代码 Bug | 修改 `dataset_monoscale.py` 第 58 行 → `current_tile_info_dataframe` |
| `KeyError: 'BCG_failure'` | 标签列名未替换 | 在 dataset 文件中替换为新的标签列名 |
| `FileNotFoundError: region_info.csv` | 区域文件路径不对 | 运行 `prepare_region_files.py` 确保区域文件在嵌入目录旁 |
| `KeyError: 'Yrs_age'` | 连续变量名硬编码 | 修改 `datasets_nmil.py` 第 93 行 → `'Age'` |
| `AttributeError: 'NMILDataset' has no attribute 'images'` | 原代码 Bug | 修改 `datasets_nmil.py` 第 120 行 → `self.embeddings` |
| openslide `OpenSlideError` | SVS 文件损坏或不完整 | 重新下载该文件 |
| `CUDA out of memory` | 显存不足 | 减小 batch_size (bs=8 或 bs=4) |
