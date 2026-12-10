"""L2 推理包 — 冻结配置 (frozen config)。

本文件中的每一个参数都与内部 800 例训练管线 / L1 外部验证管线逐一对齐，
部署后不得修改，以保证内外部可比（"冻结外部验证"原则）。

对齐来源:
  * 切块:      E:\\work\\HistoPrognostics-main\\preprocess_wsi.py (front/20x/512)
  * 嵌入:      E:\\work\\HistoPrognostics-main\\contrastive\\extract_foundation_embeddings.py (phikon-v2)
  * 打分:      E:\\work\\HistoPrognostics-main\\mil\\datasets_nmil.py + l1_stage3_evaluate.py
"""
import os

# ---------------------------------------------------------------- paths (包内相对定位)
PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../inference_package
WEIGHTS_DIR = os.path.join(PKG_ROOT, 'weights')
PHIKON_DIR = os.path.join(WEIGHTS_DIR, 'phikon-v2')
PHIKON_WEIGHTS = os.path.join(PHIKON_DIR, 'model.safetensors')
PHIKON_CONFIG = os.path.join(PHIKON_DIR, 'config.json')
CKPT_DIR = os.path.join(WEIGHTS_DIR, 'mil_checkpoints')
MANIFEST = os.path.join(WEIGHTS_DIR, 'WEIGHTS_MANIFEST.json')

# 模块目录加入 sys.path（torch.load 反序列化 NMILArchitecture 需要顶层可导入 model_nmil）
MODULE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- 切块 (tile extraction)
TILE = dict(
    magnification='20x',          # 目标放大倍率
    tile_size=512,                # 瓦片边长 (px)
    tissue_threshold=0.5,         # 组织占比阈值
    morph_kernel=25,              # 形态学核大小
    min_object=5000,              # remove_small_objects min_size
    thumbnail_level_cap=4,        # get_thumbnail: level=min(len(levels)-1, 4)
    file_format='svs',
    roi_strategy='front',
)

# ---------------------------------------------------------------- 嵌入 (Phikon-v2)
EMBED = dict(
    model='phikon-v2',
    img_size=224,
    mean=(0.485, 0.456, 0.406),   # ImageNet
    std=(0.229, 0.224, 0.225),
    embed_dim=1024,
    batch_size=8,                 # L1 stage2 使用 8
)

# ---------------------------------------------------------------- 打分 (MIL scoring)
CLASSES = ['No_Recurrence', 'Recurrence']
CLIN7 = ['Age', 'Gender', 'ER_status', 'PR_status', 'HER2_status', 'Stage', 'Grade']
N_FOLDS = 5
L2_NORMALIZE = True               # datasets_nmil l2_normalize=True
MAX_INSTANCES = 1000000           # l1_stage3 max_instances

# 与 l1_stage3_evaluate.EXPERIMENTS 完全一致
EXPERIMENTS = {
    'exp800_linear_adam':       dict(only_images=True,  only_clinical=False,
                                      clinical=['Age', 'Gender', 'ER_status'],
                                      tag='image'),
    'exp800_clinical_adam':     dict(only_images=False, only_clinical=False,
                                      clinical=CLIN7, tag='fusion'),
    'exp800_clinical_only_auc': dict(only_images=False, only_clinical=True,
                                      clinical=CLIN7, tag='clinical'),
}

# ---------------------------------------------------------------- QC 阈值
QC = dict(
    min_tiles_warn=100,           # 瓦片数低于此值给出警告
    min_tissue_ratio=0.05,        # 组织占比过低警告
    score_tolerance=1e-4,         # 一致性验收容差
)

# ---------------------------------------------------------------- 临床变量编码字典
# 必须与 mil/datasets_nmil.py 中的 clinicopatholigcal_dict 逐字一致（冻结）
CLINICOPATH_DICT = {
    'Gender': {
        'Male': 0, 'Female': 1, 'MALE': 0, 'FEMALE': 1, 'missing': 2},
    'Smoking': {
        'No': 0, 'Yes': 1, 'stopped': 2, 'missing': 3},
    'ER_status': {
        'Positive': 0, 'Negative': 1, 'Equivocal': 2, 'Indeterminate': 2, 'missing': 3},
    'PR_status': {
        'Positive': 0, 'Negative': 1, 'Equivocal': 2, 'Indeterminate': 2, 'missing': 3},
    'HER2_status': {
        'Negative': 0, 'Positive': 1, 'Equivocal': 2, 'Indeterminate': 2, 'missing': 3},
    'Stage': {
        'Stage I': 0, 'Stage II': 1, 'Stage III': 2, 'Stage IV': 3, 'Stage X': 4, 'missing': 5},
    'Grade': {
        'Infiltrating Ductal Carcinoma': 0,
        'Infiltrating Lobular Carcinoma': 1,
        'Mixed Histology (please specify)': 2,
        'Mucinous Carcinoma': 3,
        'Metaplastic Carcinoma': 4,
        'Medullary Carcinoma': 5,
        'Infiltrating Carcinoma NOS': 6,
        'Other, specify': 7,
        'missing': 8},
}

VERSION = '1.0.0'
PACKAGE_NAME = 'HistoPrognostics L2 Offline Inference Package'
