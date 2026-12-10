"""HistoPrognostics L2 离线推理包。

输入 WSI + 7 个临床变量 -> 输出复发风险分数 + QC + 报告。
与内部训练管线逐参数冻结对齐（不重训、不调参）。
"""
from .config import VERSION, PACKAGE_NAME

__version__ = VERSION
__all__ = ['config', 'tile_extract', 'embed_extract', 'scoring',
           'clinical_coding', 'qc', 'report', 'pipeline',
           'VERSION', 'PACKAGE_NAME']
