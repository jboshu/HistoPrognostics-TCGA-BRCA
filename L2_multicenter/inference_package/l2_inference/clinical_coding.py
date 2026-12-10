"""临床变量编码 — 与 mil/datasets_nmil.py 中 NMILDataset 的临床编码逐行等价（冻结）。

原始逻辑（datasets_nmil.py）:
    if parameter in ('Yrs_age', 'Age'):
        code = value/100.0          (若为 float 且 NaN 则 0)
    else:
        NaN                          -> len(dict)-1   (即 'missing' 的码)
        value 在 dict 中             -> dict[value]
        其他                         -> 0

本模块把上述行为封装为纯函数，供离线推理调用。
"""
import math
import pandas as pd

from .config import CLINICOPATH_DICT


def _is_nan(x):
    return isinstance(x, float) and math.isnan(x)


def encode_value(parameter, value):
    """编码单个临床变量值，返回 float。严格复现 datasets_nmil 行为。"""
    # pandas 读入的 NaN / None
    if value is None or _is_nan(value):
        if parameter in ('Yrs_age', 'Age'):
            return 0.0
        return float(len(CLINICOPATH_DICT.get(parameter, {'missing': 0})) - 1)

    if parameter in ('Yrs_age', 'Age'):
        try:
            return float(value) / 100.0
        except (TypeError, ValueError):
            return 0.0

    d = CLINICOPATH_DICT.get(parameter)
    if d is not None and value in d:
        return float(d[value])
    return 0.0


def encode_row(row, clinical_parameters):
    """对一行临床数据按 clinical_parameters 顺序编码，返回 list[float]。"""
    out = []
    for p in clinical_parameters:
        v = row.get(p) if isinstance(row, dict) else None
        if v is None and hasattr(row, 'get'):
            v = row.get(p)
        out.append(encode_value(p, v))
    return out


def load_clinical_csv(path):
    """读取医院端临床 CSV，返回以 patient_id 为索引的 DataFrame。

    要求至少包含列: patient_id + 7 个临床变量。
    """
    df = pd.read_csv(path)
    if 'patient_id' not in df.columns:
        raise KeyError("临床 CSV 必须包含 'patient_id' 列")
    df['patient_id'] = df['patient_id'].astype(str)
    return df.set_index('patient_id', drop=False)


def get_clinical_row(clinical_df, sid):
    """按 patient_id 取一行，返回 dict；找不到返回 None。"""
    if clinical_df is None:
        return None
    sid = str(sid)
    if sid in clinical_df.index:
        return clinical_df.loc[sid].to_dict()
    return None
