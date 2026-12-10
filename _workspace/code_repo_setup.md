# 代码仓库与 DOI 操作步骤

> 目标：为稿件 "Code availability" 拿到一个可引用、可归档的软件 DOI。
> 当前状态：项目**还不是 git 仓库**，配置文件已就位（`.gitignore` / `CITATION.cff` / `.zenodo.json` / `README.md`）。

## 已准备好的文件

| 文件 | 作用 | 需要你填的 |
|---|---|---|
| `.gitignore` | 排除切片、37 GB 嵌入、训练中间产物、1.2 GB 第三方权重 | — |
| `CITATION.cff` | GitHub 自动显示 "Cite this repository" | 作者、单位、仓库 URL、Zenodo DOI |
| `.zenodo.json` | Zenodo 建档时自动读取（比 GitHub 界面手填可靠） | creators、license 确认 |
| `README.md` | 复现指南（含两个实现陷阱与数据出处） | 仓库 URL |
| `README_original_framework.md` | 保留上游框架原作者说明 | 无需改 |

**注意**：Phikon-v2 权重（1.2 GB）**不进仓库**，README 已写明从 `owkin/phikon-v2` 重新下载。
自有的 3 组线性头权重（15.9 MB）会进仓库，`WEIGHTS_MANIFEST.json` 一并保留用于校验。

## 操作步骤

### 第 1 步：填占位符

```bash
cd E:\work\HistoPrognostics-main
# 把所有 TODO 找出来，逐个替换
grep -rn "TODO" CITATION.cff .zenodo.json
```

`CITATION.cff` 与 `.zenodo.json` 里的 `creators` 必须与稿件作者顺序一致。
`.zenodo.json` 里的 `orcid` 若无则删掉该字段（不要留空字符串）。

### 第 2 步：初始化并检查将要提交的内容

```bash
git init
git add -A
git status --short
```

**提交前务必确认这几类文件没有被 add 进来**：

```bash
git status --short | grep -iE "\.svs|\.dcm|\.npy|embeddings|results_|safetensors"
```

应该**为空**。若不为空，检查 `.gitignore` 是否生效（可能是路径大小写或已存在索引）：

```bash
git rm -r --cached . ; git add -A      # 重建索引后再检查一次
```

确认后估算仓库体积，正常应在 30–60 MB（代码 + 线性头权重 + 预测表）：

```bash
git count-objects -vH
```

### 第 3 步：首次提交

```bash
git commit -m "Code and frozen weights for frozen external and cross-site validation study"
git branch -M main
```

### 第 4 步：建 GitHub 仓库并推送

在 GitHub 新建**空**仓库（不要勾 README / .gitignore / licence，避免冲突），然后：

```bash
git remote add origin https://github.com/<你的账号>/histoprognostics.git
git push -u origin main
```

推完到仓库页面确认：`CITATION.cff` 被识别（右侧出现 "Cite this repository"），且没有大文件。

### 第 5 步：发 Release 触发 Zenodo 存档

1. 用 GitHub 账号登录 https://zenodo.org ，进入 **Settings → GitHub**，找到该仓库并打开开关。
2. 回 GitHub 仓库 → **Releases → Draft a new release**：
   - Tag：`v1.0.0`
   - Title：`v1.0.0 — manuscript submission`
   - 描述可留空（Zenodo 会读 `.zenodo.json`）
3. 发布 Release。Zenodo 几分钟内自动建档，并**立即生成一个 DOI**。

### 第 6 步：把 DOI 写回三处

Zenodo 给的是 **concept DOI**（永远指向最新版）和 **version DOI**（指向 v1.0.0）。
论文里引用**version DOI**。

```bash
# 1) CITATION.cff
#    identifiers.value: "10.5281/zenodo.XXXXXXX"
# 2) 稿件 04_manuscript.md 的 Declarations → Code availability
#    [repository URL] -> https://github.com/<账号>/histoprognostics
#    [Zenodo DOI]     -> 10.5281/zenodo.XXXXXXX
#    [licence]        -> GPL-3.0
# 3) README.md 顶部可加徽章（可选）
```

### 第 7 步：校验

```bash
grep -n "TODO" CITATION.cff .zenodo.json README.md    # 应为空
grep -n "zenodo" _workspace/04_manuscript.md           # 应出现真实 DOI
```

## 若不想走 GitHub + Zenodo

替代方案（都需要一个 DOI 注册机构，不能自造）：

| 方案 | 说明 | 代价 |
|---|---|---|
| **Zenodo 直传** | 不用 GitHub，直接上传 zip 到 zenodo.org | 失去自动版本化；每次更新需手动传新版 |
| **OSF** | osf.io 支持项目 + DOI，可挂 GitHub | 生态偏社科，引用率低 |
| **figshare** | 支持软件 DOI | 免费额度较小 |
| **Software Heritage** | 从 GitHub 自动抓取并给 SWHID | 给的是 SWHID 不是 DOI，部分期刊不认 |

**建议仍走 GitHub → Zenodo**：期刊认、自动版本化、`.zenodo.json` 可预填元数据。

## 一个合规提醒

稿件 `Code availability` 里写的是"所有代码与权重已释放，可 bit 级复现"。
若最终没有发布仓库，这句话就是**虚假声明**，属于学术不端，比缺一个 DOI 严重得多。
两条路选一条：**要么真发布，要么把该段改成"available from the corresponding author on
reasonable request"**——但后者会显著削弱这篇以"完全可复现"为卖点的论文。
