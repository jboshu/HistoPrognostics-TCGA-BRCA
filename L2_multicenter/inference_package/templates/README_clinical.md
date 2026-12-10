# 临床输入表填写说明（冻结编码，勿改取值）

`clinical.csv` 必须为 UTF-8 编码的逗号分隔文件，包含以下 8 列。
`patient_id` 必须与切片文件名中的病例标识一致（TCGA 病例用 12 位条码，如 `TCGA-A8-A07G`）。

| 列名 | 类型 | 允许的取值（必须逐字一致） |
|---|---|---|
| patient_id | 文本 | 与切片对应的病例 ID |
| Age | 数字 | 整数年龄（如 62）。内部按 `Age/100` 缩放 |
| Gender | 文本 | `MALE`, `FEMALE`（缺失填 `missing`） |
| ER_status | 文本 | `Positive`, `Negative`, `Equivocal`, `Indeterminate`, `missing` |
| PR_status | 文本 | `Positive`, `Negative`, `Equivocal`, `Indeterminate`, `missing` |
| HER2_status | 文本 | `Negative`, `Positive`, `Equivocal`, `Indeterminate`, `missing` |
| Stage | 文本 | `Stage I`, `Stage II`, `Stage III`, `Stage IV`, `Stage X`, `missing` |
| Grade | 文本 | 见下方组织学类型列表，或 `missing` |

Grade（组织学类型）允许值：
`Infiltrating Ductal Carcinoma`, `Infiltrating Lobular Carcinoma`,
`Mixed Histology (please specify)`, `Mucinous Carcinoma`,
`Metaplastic Carcinoma`, `Medullary Carcinoma`,
`Infiltrating Carcinoma NOS`, `Other, specify`, `missing`

## 编码规则（与训练管线一致）

- 上表命中的取值 → 对应整数编码；
- 数值缺失（NaN）→ 该变量的"missing"码；
- 未在上表的取值 → 编码为 0（不推荐，请尽量使用标准取值）。

## 只跑图像模型时

若 `--models image`，可不提供 `--clinical_csv`（图像模型不使用临床变量）。
fusion 与 clinical 模型必须提供完整 7 个临床变量。
