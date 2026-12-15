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


def _norm_key(k):
    return str(k).strip().lower()


def _lookup(parameter, value):
    """Exact match first (the frozen training-time mapping), then a case-insensitive
    and whitespace-stripped match. Returns None when the value is not a known category."""
    d = CLINICOPATH_DICT.get(parameter)
    if d is None:
        return None
    if value in d:
        return float(d[value])
    key = _norm_key(value)
    for k, v in d.items():
        if _norm_key(k) == key:
            return float(v)
    return None


def encode_value(parameter, value):
    """Encode one clinical variable.

    Behaviour for values that appeared in the development cohort is unchanged (exact
    dictionary lookup first, so the frozen encoding is reproduced bit-for-bit).
    Two cases that previously mapped silently to class 0 now raise, because class 0 is
    itself a meaningful category (for example, an unrecognised stage would become stage I
    and lowercase "her2 positive" became negative):
      * an unrecognised category (e.g. "Stage IIA" when the dictionary has only I/II/III/IV);
      * an out-of-range age.
    Missing values (None/NaN) still receive the explicit `missing` code, as in training.
    """
    if value is None or _is_nan(value):
        if parameter in ('Yrs_age', 'Age'):
            return 0.0
        return float(len(CLINICOPATH_DICT.get(parameter, {'missing': 0})) - 1)

    if parameter in ('Yrs_age', 'Age'):
        try:
            age = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{parameter}: non-numeric age {value!r}")
        if not (0.0 <= age <= 120.0):
            raise ValueError(f"{parameter}: age {age} outside 0-120")
        return age / 100.0

    code = _lookup(parameter, value)
    if code is None:
        allowed = list(CLINICOPATH_DICT.get(parameter, {}).keys())
        raise ValueError(
            f"{parameter}: unrecognised value {value!r}; allowed categories are {allowed}")
    return code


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
