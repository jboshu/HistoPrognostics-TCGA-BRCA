# CPTAC-BRCA 经 IDC 下载（S3 直连）— 方式、清单与实测速率

> 2026-12-07 实测。此路径技术上可行，瓶颈在带宽，不在权限。

## 1. 为什么走 IDC 而不是 TCIA

| 通道 | 状态 |
|---|---|
| TCIA NBIA API | **不含** CPTAC-BRCA（157 个 collection 里只有 CMB-BRCA、TCGA-BRCA） |
| TCIA 页面 Aspera / `ascp.exe` | `faspex.cancerimagingarchive.net` 直连超时、代理 SSL 中断，无可用端点 |
| **IDC（v3 API + S3 公开桶）** | **可行**：可匿名列举与下载，DICM 魔数正确 |

IDC 里 CPTAC-BRCA 的规模比 TCIA 页面标的更大：**653 个 WSI series / 198 例 / 120.2 GB**
（TCIA 页面写 134 例 113 GB，IDC 是最新镜像）。

## 2. 清单已经生成

`_workspace/cptac_idc_manifest.csv`，653 行，字段：

| 字段 | 说明 |
|---|---|
| `PatientID` | 198 例，形如 `01BR001` |
| `SeriesDescription` | 只有两种：`HE`(377) 与 `HE tumor_tissue`(276) |
| `crdc_series_uuid` | **S3 路径就靠它** |
| `instanceCount` | 每个 series 6–7 个 DICOM 实例 |
| `size_MB` | 中位 148.6 MB，最大 1048.9 MB |
| `transfer_syntax_name` | JPEG Baseline(385) / JPEG 2000(268) |
| `PhotometricInterpretation` | RGB(385) / **RGB,YBR_FULL_422**(268) |

`HE tumor_tissue` 覆盖 **111 例**，合计 49.9 GB —— 若只要诊断切片，用这个子集。

## 3. S3 地址格式

```
s3://idc-open-data/<crdc_series_uuid>/<instance_uuid>.dcm
https://idc-open-data.s3.amazonaws.com/<crdc_series_uuid>/<instance_uuid>.dcm
```

匿名可读，**不需要任何凭证**；region `us-east-1`。

列对象（拿 instance_uuid）：
```bash
curl --noproxy '*' "https://idc-open-data.s3.amazonaws.com/?list-type=2&prefix=<uuid>/&max-keys=50"
```

## 4. 实测速率（关键）

| 方式 | 吞吐 | 120 GB 预计 | 49.9 GB 预计 | 4 GB 预计 |
|---|---|---|---|---|
| 单连接 HTTPS（curl） | **16 KB/s** | ~98 天 | — | — |
| 7 并发 · 代理开启 | 55 KB/s | 26 天 | — | — |
| 7 并发 · 代理关闭 | 90 KB/s | 16 天 | 6.6 天 | 12 小时 |
| **32 并发 · 跨 series** | **250 KB/s** | **5.7 天** | 2.4 天 | 4.5 小时 |
| **64 并发 · 跨 series** | **410 KB/s** | **3.5 天** | **1.4 天** | **2.7 小时** |

### 一个容易踩的坑

单个 series 只有 **6–7 个 DICOM 对象**，所以只对 1–2 个 series 开 32/64 线程时，
实际并发数被对象数卡死在 6–7，测出来的就是 90 KB/s，会让人误判"并发无效"。
必须**跨多个 series** 才能吃满并发：`--limit-series 12` 打满 32 路（250 KB/s），
`--limit-series 20` 打满 64 路（410 KB/s）。

从 16 → 90 → 250 → 410 KB/s 的曲线看，**到 64 路仍是近似线性**，说明瓶颈是
并发流数而非总带宽。继续加到 128 路大概率还能涨（估计 600–700 KB/s，全量约 2 天）。

**修正后的结论：全量 120 GB 约 3.5 天，只取诊断切片（111 例 / 49.9 GB）约 1.4 天，
抽 30 例仅 2.7 小时 —— 已经进入可接受范围。**

## 5. 可用的加速手段（按收益排序）

**① s5cmd（最推荐，Go 写的 S3 客户端，高并发 + 重试）**
```bash
s5cmd --no-sign-request --concurrency 32 cp "s3://idc-open-data/<uuid>/*" F:/cptac_brca/dcm/
```
批量：把清单里的 uuid 逐行生成命令，或写成文件后
```bash
while read u; do s5cmd --no-sign-request --concurrency 32 cp "s3://idc-open-data/$u/*" F:/cptac_brca/dcm/; done < uuids.txt
```

**② AWS CLI（无需装 s5cmd）**
```bash
aws s3 cp --no-sign-request --region us-east-1 --recursive \
  s3://idc-open-data/<uuid>/ F:/cptac_brca/dcm/<uuid>/
```
并发由 `~/.aws/config` 的 `max_concurrent_requests` 控制（可设 32）。

**③ aria2c 多连接分段（单文件提速）**
```bash
# 先生成 URL 列表
aria2c -x16 -s16 -j8 --file-allocation=none -i urls.txt -d F:/cptac_brca/dcm/
```
`-x16` 是每服务器连接数、`-j8` 是并发任务数；若确实被整形，这套参数最能体现上限。

**④ 本仓库脚本（可调并发，已验证可用）**
```bash
.venv_rocm\Scripts\python.exe _workspace\cptac_idc_download.py \
  --manifest _workspace\cptac_idc_manifest.csv \
  --desc "HE tumor_tissue" --one-slide-per-patient --workers 16 --out F:\cptac_brca\dcm
```
支持断点续传（`.part` 后原子改名）、失败重试、实时速率打印。

**⑤ 换网络**：如果能把机器挂到国际带宽更好的线路上，这是唯一可能产生量级变化的手段。

## 6. 实际做法的改变：不转码，直接读 DICOM

原计划是把 DICOM 转成 SVS。**实测后放弃了这条路**，改用适配层，理由如下。

实测 DICOM 结构：4 层金字塔、240×240 瓦片、level 0 为 75695×33184、
**mpp = 0.4942 µm/px**，与 TCGA 20x 的 0.50 几乎一致 → **不需要重采样**。

`_workspace/dicom_adapter.py` 用 wsidicom 实现了 openslide 的 6 个接口
（`level_dimensions`、`level_downsamples`、`properties`、`read_region`、
`get_thumbnail`、`close`），再由 `run_dicom_pipeline.py` 用 monkey-patch 注入冻结推理包
（只替换 `validate_wsi_file` 与 `open_wsi`），**推理包本体零改动，S7 验收依然有效**。

这样做的收益：

1. 绕开转码风险。268 个 series 的 `PhotometricInterpretation` 是 `RGB,YBR_FULL_422`，
   转 RGB 时若 YBR→RGB 做错，染色外观偏移会让 Phikon-v2 的 embedding 漂移，
   直接毁掉"冻结管线"的前提。直读 DICOM 没有这个风险。
2. 两种传输语法都是有损压缩（JPEG Baseline / JPEG 2000）。IDC-DICOM 与 TCIA-SVS
   两条解码路径的像素不可能完全一致，所以 CPTAC 上的分数只能写成
   "另一解码路径下的复现"，不能宣称与 TCGA 像素级同源。

## 6b. 选片：一定要先看 ImageType（这是最容易踩的坑）

每个 series 含 7 个 DICOM 对象，**最小的那个不是组织层**：

```
LABEL      (449×376,   1 帧)   ← 黑底标注图，nonwhite≈100% 但 sat≈0.1%
THUMBNAIL  (534×1024,  1 帧)
OVERVIEW   (431×1280,  1 帧)
VOLUME     (256×256, 120 帧)    ← 真正的最低分辨率组织层
VOLUME     (256×256, 109462 帧) ← level 0
```

- 判据：`ImageType` 含 `VOLUME` 且帧数最少的那个
- `ImageType` 可用 **HTTP Range 读 256 KB 文件头**拿到（8 KB 不够），无需下全文件
- 早期按"文件最大"选 series 会系统性选到大片空白的扫描（空白区域大 → 文件反而大）
- 选片排序：**先用 nonwhite ≥10% 过滤组织量，再按 sat 降序取最佳**；
  只按 nonwhite 排会选中"面积大但颜色浅"的片（sat 中位数 12.6% vs 24.2%）

脚本：`_workspace/cptac_preview_select.py`（preview → select → fetch 三阶段，
每个 series 只下最小 VOLUME 层约 0.9 MB 做组织评分，653 series 合计约 1 GB）。

## 6c. **决定性限制：CPTAC-BRCA 没有公开复发标签**

原始计划假设能做 AUC。实际取数后确认不能：

- PDC 的 `FollowUp` 类型确实有 `progression_or_recurrence`、`days_to_progression`、
  `days_to_recurrence` 字段，但 CPTAC-BRCA 的 54 例乳腺癌记录中**三者全为 null**，
  只有 `days_to_follow_up`（例如 1189 天）
- GDC 的 `days_to_last_follow_up` 与 `vital_status` 同样全 null
- 只有随访时长、无事件状态 = 全删失、零事件 → C-index 无法估计

**结论：CPTAC 臂不能用于判别性能验证（AUC / C-index），只能做不需要标签的机制诊断。**

（PDC GraphQL 的正确用法记录在此，以免重复踩坑：**必须 GET + query 参数**
`https://pdc.cancer.gov/graphql?query=<urlencoded>`，POST 一律 400；
introspection 被禁但普通查询可用，错误消息会提示 "Did you mean ..."；
`clinicalPerStudy` 忽略 `pdc_study_id` 且强制返回 1000 行，无 offset/limit 参数。）

## 6d. 临床协变量：两源互补，已建成 CLIN7

| 来源 | 内容 | 覆盖 |
|---|---|---|
| GDC CPTAC-2 cases | `age_at_diagnosis`(天)、`ajcc_pathologic_stage`、`primary_diagnosis`(组织学类型) | 134 例乳腺 |
| LinkedOmics `HS_CPTAC_BRCA_2018_CLI.tsi` | ER / PR / HER2、PAM50 | 122 例（120 可与 IDC 映射） |

- ID 映射：LinkedOmics 的 `X01BR001` **去掉前缀 X** 即 IDC 的 `01BR001`
- **ER/PR/HER2 方向经交叉验证**：`ER=0 & PR=0 & HER2=0` 的 26 例中 25 例 `TNBC=1`
  → **0=Negative，1=Positive**（不是猜的）
- `Gender`：GDC 全 null；CPTAC-BRCA 为纯女性队列 → 常量 `Female`
- TCGA 的 `Grade` 列存的是**组织学类型**而非分化级别，故用 `primary_diagnosis` 映射
- 产出：`_workspace/cptac_clinical_clin7.csv` — 134 例，**123 例有切片，103 例完整 CLIN7**

关键做法：**不改 `clinical_coding.py`**。该模块对未识别字符串静默返回 0，
直接喂 CPTAC 原始文本会悄悄错编码；应先把 CPTAC 字段翻译成 TCGA 词汇表，再交给冻结编码器。

## 7. 建议（已按实际执行结果修订）

已完成：**190 例 / 37.6 GB 下载 + DICOM 直读管线 + 临床表 + 分数批处理**。

CPTAC 在这篇论文里的正确用法（无复发标签这一条不可绕过）：

| 能做 | 不能做 |
|---|---|
| 分数分布是否坍缩（SD / IQR / range） | AUC、ROC、判别性能 |
| 分数与 stage 的相关性（stage 可得） | C-index、生存分析 |
| 分数与 ER/PR/HER2 的关联 | 任何依赖事件标签的检验 |
| 与 TCGA 三层的分布比较（KS 检验） | 称为"external validation" |

**建议措辞**：`cross-consortium mechanistic replication (label-free)`。
必须明写"该队列无公开复发终点，故不构成判别性能的外部验证"，
否则会被审稿人判为拿无标签队列冒充外部验证。

TCGA 侧的对照基线（`_workspace/tcga_score_baselines.csv`）：

| 层级 | n | score SD | IQR |
|---|---|---|---|
| 内部 test | 157 | 0.0584 | 0.0633 |
| L1 随机 holdout | 262 | 0.0251 | 0.0387 |
| TSS 跨机构 pooled | 507 | 0.0172 | 0.0175 |

SD 单调收缩（−57% → −31%）而均值不变，是"输出退化为近常数"的定量表达；
CPTAC 的 SD 若落在同一区间，即构成第四个联盟的机制复现。
