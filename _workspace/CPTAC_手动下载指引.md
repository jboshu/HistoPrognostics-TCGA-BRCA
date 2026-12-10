# CPTAC-BRCA 手动下载指引

> 用途：在能访问 TCIA 的机器上取得 CPTAC-BRCA 的 134 例 H&E WSI（113.29 GB），
> 用于本研究的跨联盟外部验证。截至 2026-12-07，本机经代理可访问 TCIA 主站与
> NBIA API，但 **CPTAC-BRCA 不在 NBIA 的 per-series API 索引内**（`getSeries?Collection=CPTAC-BRCA`
> 返回空，157 个 collection 里也没有它），页面唯一的数据出口是 Aspera 打包下载。

## 一、主路径：Aspera 打包下载（推荐）

**体积 113.29 GB，先确认磁盘余量 ≥ 130 GB。**

1. 打开集合页
   https://www.cancerimagingarchive.net/collection/cptac-brca/

2. 页面中部 Data Access 表内有一个蓝色按钮 **Download (113.29gb)**。
   它指向 IBM Aspera Faspex 的公共包（package id 583）：
   `https://faspex.cancerimagingarchive.net/aspera/faspex/public/package?context=…`
   该域名在本机会 TLS 握手失败 / HTTP 502，需要换网络环境。

3. 安装 IBM Aspera Connect（免费）
   https://www.ibm.com/products/aspera/downloads
   Windows 版装好后会在浏览器里注册协议处理器；回到第 2 步点击按钮，
   Faspex 页面会调起 Connect 并开始传输。支持断点续传。

4. 传输完成后得到一个打包目录，其中每个病例为 `<PatientID>/<SeriesInstanceUID>/*.svs`
   （或等价的分层结构）。把它整理成**每例一个 .svs**，放到同一个扁平目录，例如
   `F:\cptac_brca\svs\CPTAC-XX-XXXX.svs`。
   若某例有多张切片，只保留一张诊断切片（SeriesDescription 含 `DX`，或染色为 H&E 的 primary tumor）。

5. 校验：应得到 **134 例**（TCIA 页面标注 134 subjects / 642 series）。

## 二、备选路径

- **NBIA Data Retriever**：先在 TCIA 检索页搜 `CPTAC-BRCA`
  （https://www.cancerimagingarchive.net/collection/cptac-brca/ 的 Search 按钮进入 PathDB），
  看是否提供 `.tcia` manifest。若有，安装 Data Retriever 后直接按 manifest 下载。
  实测 CPTAC-BRCA 当前未在 NBIA 索引中，此路可能不可用，作备选。
- **IDC（Imaging Data Commons）** 完整镜像了 CPTAC-BRCA，但为 DICOM 格式，
  需 `dicom2svs` / highdicom 转换，且本机对 IDC 的 API 与 GCS 桶均返回 404/410，暂不可用。

## 三、临床数据（与 WSI 分开取，本机可直接下）

WSI 和临床来自不同库。临床走 GDC 的 **CPTAC-2**（乳腺 + 妇科），本机 GDC 连通性正常：

```bash
# 列出 CPTAC-2 的临床字段文件
curl -s -X POST https://api.gdc.cancer.gov/files \
  -H "Content-Type: application/json" \
  -d '{"filters":{"op":"and","content":[
        {"op":"in","content":{"field":"cases.project.project_id","value":["CPTAC-2"]}},
        {"op":"in","content":{"field":"data_category","value":["Clinical"]}}]},
      "fields":"file_id,file_name,data_format","size":"200","format":"JSON"}'
```

再用 `https://api.gdc.cancer.gov/data/<file_id>` 逐个下载（XML 或 BCR XML）。
也可以用 PDC 的 clinical 表（含 ER/PR/HER2、stage、年龄）。

## 四、接入冻结推理管线

下载整理好后，回到本项目执行：

```bash
cd E:\work\HistoPrognostics-main
.venv_rocm\Scripts\python.exe _workspace\cptac_prepare.py clinical --out F:\cptac_brca
# 按打印出的模板填好 F:\cptac_brca\clinical_cptac.csv（7 列 + 结局列）
.venv_rocm\Scripts\python.exe _workspace\cptac_prepare.py score --out F:\cptac_brca
```

`clinical` 阶段会把冻结模型要求的 7 个变量与编码规范打印出来：
`Age`（除以 100）、`Gender`（Male=0/Female=1）、`ER_status`、`PR_status`、`HER2_status`
（Positive=0/Negative=1/Equivocal 与 Indeterminate=2/missing=3）、
`Stage`（I=0…IV=3, X=4, missing=5）、`Grade`（此列实际存**组织学类型**，
Infiltrating Ductal Carcinoma=0 等，与 TCGA 训练时一致）。
编码必须严格按此映射，否则冻结的线性头输入分布会漂移。

## 五、预期规模与现实约束

- 134 例，按 TCGA-BRCA 约 11–15% 复发率推算，**复发事件约 15–20 个**。
  这不足以支撑一个独立的主检验（L1 holdout 有 29 个事件），
  只能作为**方向一致性的支持性证据**：若 CPTAC 上图像 AUC 仍接近 0.5、
  临床模型仍显著优于图像，则"图像增量不泛化"的结论获得跨联盟支撑。
- 因此论文中应把它写成 secondary/supportive external validation，
  主检验仍是 L1；不要声称两队列合并后的事件数。
- 若时间紧张，优先级建议：TSS 机构留出（数据已在本地，51 事件）> CPTAC（需外部下载，约 18 事件）> L2 医院（周期最长）。
