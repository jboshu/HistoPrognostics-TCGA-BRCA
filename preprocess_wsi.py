"""
WSI 预处理脚本：从原始全切片图像到瓦片提取的完整流水线
适配 TCGA / CAMELYON 等公开数据集，输出格式兼容 HistoPrognostics 框架

使用方法:
    python preprocess_wsi.py \
        --wsi_dir /path/to/slides/ \
        --output_dir extracted_tiles_of_front_20x/ \
        --roi_strategy front \
        --magnification 20x \
        --tile_size 512 \
        --file_format svs \
        --clinical_data clinical_data.xlsx \
        --n_regions 8
"""

import os
import re
import argparse
import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm
from scipy import ndimage
from skimage.morphology import remove_small_objects
from sklearn.cluster import KMeans
from sklearn.model_selection import StratifiedKFold, train_test_split

# 尝试导入 openslide 或 pyvips
try:
    import openslide
    USE_OPENSLIDE = True
except ImportError:
    USE_OPENSLIDE = False
    try:
        import pyvips
        USE_PYVIPS = True
    except ImportError:
        raise ImportError("请安装 openslide-python 或 pyvips 以读取 WSI 文件")


class WSIProcessor:
    """全切片图像处理器"""

    def __init__(self, wsi_dir, output_dir, roi_strategy='front',
                 magnification='20x', tile_size=512, file_format='svs',
                 multiscale=False, n_regions=8, skip_existing=False):
        self.wsi_dir = wsi_dir
        self.output_dir = output_dir
        self.roi_strategy = roi_strategy
        self.magnification = magnification
        self.tile_size = tile_size
        self.file_format = file_format
        self.multiscale = multiscale
        self.n_regions = n_regions
        self.skip_existing = skip_existing

        # 放大倍率对应的降采样因子
        self.mag_downsample = {
            '400x': 1,    # 假设基础倍率为 40x 时 400x 对应 level 0
            '100x': 4,
            '25x': 16,
            '40x': 1,
            '20x': 1,
            '10x': 2,
            '5x': 4,
        }

        os.makedirs(output_dir, exist_ok=True)

    def get_wsi_files(self):
        """获取所有 WSI 文件路径（支持递归搜索 UUID 子目录结构）"""
        import re as _re
        extensions = {
            'svs': '.svs',
            'tif': '.tif',
            'tiff': '.tiff',
            'mrxs': '.mrxs',
            'ndpi': '.ndpi',
        }
        ext = extensions.get(self.file_format, f'.{self.file_format}')
        files = []
        for root, dirs, filenames in os.walk(self.wsi_dir):
            for f in filenames:
                fname_lower = f.lower()
                # 跳过未完成的下载临时文件 (.partial, .tmp)
                if fname_lower.endswith('.partial') or fname_lower.endswith('.tmp'):
                    continue
                if fname_lower.endswith(ext):
                    files.append(os.path.join(root, f))
        return sorted(files)

    def validate_wsi_file(self, wsi_path):
        """
        在打开 WSI 前验证文件完整性，防止损坏文件导致 OpenSlide C 层面崩溃。
        返回 (is_valid: bool, reason: str)
        """
        # 1. 检查文件大小（WSI 文件通常远大于 1 MB）
        MIN_SIZE = 1 * 1024 * 1024  # 1 MB
        try:
            file_size = os.path.getsize(wsi_path)
        except OSError as e:
            return False, f"无法读取文件大小: {e}"
        if file_size < MIN_SIZE:
            return False, f"文件过小 ({file_size/1024:.0f} KB < {MIN_SIZE/1024/1024:.0f} MB)，可能未下载完整"

        # 2. 检查 TIFF 文件头 magic bytes（SVS 本质上是 TIFF）
        #    Little-endian: 49 49 2A 00 (II*\0)
        #    Big-endian:    4D 4D 00 2A (MM\0*)
        try:
            with open(wsi_path, 'rb') as f:
                header = f.read(4)
            if len(header) < 4:
                return False, "文件头不足 4 字节"
            if header[:2] not in (b'II', b'MM'):
                return False, f"非 TIFF 文件头 ({header[:2]!r})，文件可能损坏"
        except OSError as e:
            return False, f"无法读取文件头: {e}"

        return True, "OK"

    def open_wsi(self, wsi_path):
        """打开 WSI 文件"""
        if USE_OPENSLIDE:
            return openslide.OpenSlide(wsi_path)
        else:
            return pyvips.Image.new_from_file(wsi_path, access='sequential')

    def get_thumbnail(self, wsi, target_size=None, downsample=32):
        """获取 WSI 缩略图"""
        if USE_OPENSLIDE:
            if target_size:
                thumb = wsi.get_thumbnail(target_size)
            else:
                level = min(len(wsi.level_dimensions) - 1, 4)
                dims = wsi.level_dimensions[level]
                thumb = wsi.get_thumbnail(dims)
            return np.array(thumb.convert('RGB'))
        else:
            thumb = wsi.resize(1.0 / downsample)
            return np.ndarray(
                buffer=thumb.write_to_memory(),
                dtype=np.uint8,
                shape=[thumb.height, thumb.width, thumb.bands]
            )

    def tissue_segmentation(self, thumbnail):
        """
        自适应组织分割 - 适用于不同 H&E 染色方案
        返回二值掩膜（1=组织, 0=背景）
        """
        import cv2

        # 转换为灰度
        gray = cv2.cvtColor(thumbnail, cv2.COLOR_RGB2GRAY)

        # Otsu 自适应阈值
        _, binary = cv2.threshold(gray, 0, 255,
                                  cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # 形态学操作：闭运算填充空洞
        kernel = np.ones((25, 25), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

        # 开运算去除噪点
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)

        # 去除小面积区域
        binary_bool = binary.astype(bool)
        binary_bool = remove_small_objects(binary_bool, min_size=5000)

        return binary_bool.astype(np.uint8)

    def is_tissue_tile(self, thumbnail, mask, x_thumb, y_thumb,
                       tile_w_thumb, tile_h_thumb, tissue_threshold=0.5):
        """判断某个瓦片位置是否包含足够的组织区域"""
        x1 = max(0, int(x_thumb))
        y1 = max(0, int(y_thumb))
        x2 = min(mask.shape[1], int(x_thumb + tile_w_thumb))
        y2 = min(mask.shape[0], int(y_thumb + tile_h_thumb))

        if x2 <= x1 or y2 <= y1:
            return False

        tile_mask = mask[y1:y2, x1:x2]
        tissue_ratio = tile_mask.sum() / (tile_mask.size + 1e-6)

        return tissue_ratio >= tissue_threshold

    def read_region(self, wsi, x, y, level, size):
        """读取 WSI 指定区域的图像"""
        if USE_OPENSLIDE:
            region = wsi.read_region((x, y), level, (size, size))
            return np.array(region.convert('RGB'))
        else:
            # pyvips
            region = wsi.crop(x, y, size, size)
            return np.ndarray(
                buffer=region.write_to_memory(),
                dtype=np.uint8,
                shape=[size, size, region.bands]
            )[:, :, :3]

    def get_best_level_for_magnification(self, wsi, target_magnification):
        """获取最接近目标放大倍率的 level"""
        if USE_OPENSLIDE:
            # 从 WSI 属性中获取基础放大倍率
            try:
                base_mag = float(wsi.properties.get(
                    openslide.PROPERTY_NAME_OBJECTIVE_POWER, '20'))
            except:
                base_mag = 20.0

            target_downsample = base_mag / float(target_magnification.replace('x', ''))

            # 找到最接近的 level
            best_level = 0
            best_diff = float('inf')
            for i, ds in enumerate(wsi.level_downsamples):
                diff = abs(ds - target_downsample)
                if diff < best_diff:
                    best_diff = diff
                    best_level = i

            return best_level, wsi.level_downsamples[best_level]
        else:
            return 0, 1.0

    def extract_tiles_single_scale(self, wsi_path, patient_id):
        """单尺度瓦片提取"""
        wsi = self.open_wsi(wsi_path)

        # 获取目标放大倍率对应的 level
        level, downsample = self.get_best_level_for_magnification(
            wsi, self.magnification)

        # 获取缩略图用于组织分割
        thumbnail = self.get_thumbnail(wsi)
        tissue_mask = self.tissue_segmentation(thumbnail)

        # 计算缩略图与 level 之间的缩放比例
        if USE_OPENSLIDE:
            level_dims = wsi.level_dimensions[level]
        else:
            level_dims = (wsi.width, wsi.height)

        scale_x = thumbnail.shape[1] / level_dims[0]
        scale_y = thumbnail.shape[0] / level_dims[1]

        # 组织区域在缩略图上的瓦片尺寸
        tile_w_thumb = self.tile_size * scale_x
        tile_h_thumb = self.tile_size * scale_y

        # 创建输出目录
        wsi_output_dir = os.path.join(self.output_dir, patient_id)
        os.makedirs(wsi_output_dir, exist_ok=True)

        # 提取瓦片
        tile_coords = []
        tile_count = 0

        # 在 level 上以 tile_size 为步长遍历
        for x in range(0, level_dims[0] - self.tile_size, self.tile_size):
            for y in range(0, level_dims[1] - self.tile_size, self.tile_size):
                # 映射到缩略图坐标
                x_thumb = x * scale_x
                y_thumb = y * scale_y

                # 检查组织区域
                if not self.is_tissue_tile(thumbnail, tissue_mask,
                                           x_thumb, y_thumb,
                                           tile_w_thumb, tile_h_thumb):
                    continue

                # 读取瓦片
                try:
                    tile = self.read_region(wsi, int(x * downsample),
                                            int(y * downsample),
                                            level, self.tile_size)
                except:
                    continue

                # 保存瓦片
                tile_filename = f"{x}_{y}.jpeg"
                tile_path = os.path.join(wsi_output_dir, tile_filename)
                Image.fromarray(tile).save(tile_path, 'JPEG', quality=95)

                tile_coords.append({'X_coor': x, 'Y_coor': y})
                tile_count += 1

        # 保存坐标信息 CSV
        if tile_coords:
            coord_df = pd.DataFrame(tile_coords)
            coord_df.to_csv(os.path.join(wsi_output_dir, 'tile_info.csv'),
                            index=False)

        if USE_OPENSLIDE:
            wsi.close()

        return tile_count

    def extract_tiles_multiscale(self, wsi_path, patient_id):
        """多尺度瓦片提取（400x/100x/25x 或等价的三尺度方案）"""
        wsi = self.open_wsi(wsi_path)

        # 定义三个尺度（目录名必须与 dataset_multiscale.py 中的 '400x'/'100x'/'25x' 一致）
        scales = [
            ('400x', 1),     # 最高倍率
            ('100x', 4),     # 中间倍率
            ('25x', 16),     # 最低倍率
        ]

        # 创建输出目录
        wsi_output_dir = os.path.join(self.output_dir, patient_id)
        for scale_name, _ in scales:
            os.makedirs(os.path.join(wsi_output_dir, scale_name),
                        exist_ok=True)

        # 获取缩略图用于组织分割
        thumbnail = self.get_thumbnail(wsi)
        tissue_mask = self.tissue_segmentation(thumbnail)

        # 获取最高倍率的 level
        if USE_OPENSLIDE:
            level0_dims = wsi.level_dimensions[0]
        else:
            level0_dims = (wsi.width, wsi.height)

        scale_x = thumbnail.shape[1] / level0_dims[0]
        scale_y = thumbnail.shape[0] / level0_dims[1]

        tile_w_thumb = self.tile_size * scale_x
        tile_h_thumb = self.tile_size * scale_y

        # 提取多尺度瓦片
        coord_records = []
        tile_count = 0

        for x_high in range(0, level0_dims[0] - self.tile_size, self.tile_size):
            for y_high in range(0, level0_dims[1] - self.tile_size, self.tile_size):
                # 检查组织区域
                x_thumb = x_high * scale_x
                y_thumb = y_high * scale_y

                if not self.is_tissue_tile(thumbnail, tissue_mask,
                                           x_thumb, y_thumb,
                                           tile_w_thumb, tile_h_thumb):
                    continue

                record = {}

                for scale_name, downsample_factor in scales:
                    # 计算该尺度下的坐标
                    x_scale = x_high // downsample_factor
                    y_scale = y_high // downsample_factor

                    # 确保坐标在有效范围内
                    if USE_OPENSLIDE:
                        try:
                            tile = self.read_region(
                                wsi,
                                int(x_high * 1),  # level 0 坐标
                                int(y_high * 1),
                                0,
                                self.tile_size
                            )
                            # 如果是低倍率，通过 resize 获取
                            if downsample_factor > 1:
                                tile_img = Image.fromarray(tile)
                                tile_img = tile_img.resize(
                                    (self.tile_size, self.tile_size),
                                    Image.BILINEAR
                                )
                                tile = np.array(tile_img)
                        except:
                            continue
                    else:
                        try:
                            tile = self.read_region(
                                wsi, x_high, y_high, 0, self.tile_size)
                        except:
                            continue

                    # 保存瓦片
                    tile_filename = f"{x_scale}_{y_scale}.jpeg"
                    tile_path = os.path.join(wsi_output_dir, scale_name,
                                             tile_filename)
                    Image.fromarray(tile).save(tile_path, 'JPEG', quality=95)

                    # 记录坐标映射（列名必须与 dataset_multiscale.py 一致: '400X_coor', '400Y_coor' 等）
                    mag_num = scale_name.replace('x', '')  # '400x' -> '400'
                    record[f'{mag_num}X_coor'] = x_scale
                    record[f'{mag_num}Y_coor'] = y_scale

                if len(record) == len(scales) * 2:
                    coord_records.append(record)
                    tile_count += 1

        # 保存坐标映射 CSV
        if coord_records:
            coord_df = pd.DataFrame(coord_records)
            coord_df.to_csv(os.path.join(wsi_output_dir, 'tile_info.csv'),
                            index=False)

        if USE_OPENSLIDE:
            wsi.close()

        return tile_count

    def assign_regions(self, patient_id):
        """
        为瓦片分配区域归属（用于 NMIL 的嵌套聚合）
        基于空间聚类自动划分区域
        """
        wsi_dir = os.path.join(self.output_dir, patient_id)
        coord_csv = os.path.join(wsi_dir, 'tile_info.csv')

        if not os.path.exists(coord_csv):
            return

        coord_df = pd.read_csv(coord_csv)

        # 获取瓦片坐标
        if 'X_coor' in coord_df.columns:
            # 单尺度模式
            xy = coord_df[['X_coor', 'Y_coor']].values
        elif '400X_coor' in coord_df.columns:
            # 多尺度模式（使用最高倍率坐标进行空间聚类）
            xy = coord_df[['400X_coor', '400Y_coor']].values
        else:
            return

        # 空间聚类确定区域
        n_clusters = min(self.n_regions, max(2, len(xy) // 8))
        if len(xy) < 4:
            region_labels = np.zeros(len(xy), dtype=int)
        else:
            kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            region_labels = kmeans.fit_predict(xy)

        # 保存区域信息
        # 注意: datasets_nmil.py 从 dir_embeddings[:-1] + '_regions/{SID}/region_info.csv' 读取区域文件
        # 因此 region_info.csv 必须与嵌入目录保持同名兄弟关系
        # 这里先保存到瓦片目录下的 _regions 子目录，运行 NMIL 前需要复制或软链接到嵌入目录旁
        region_base = self.output_dir.rstrip('/').rstrip('\\') + '_regions'
        region_dir = os.path.join(region_base, patient_id)
        os.makedirs(region_dir, exist_ok=True)

        region_df = coord_df.copy()
        if 'X_coor' in region_df.columns:
            # 单尺度: 直接使用已有坐标列
            region_df['Region'] = region_labels
        elif '400X_coor' in region_df.columns:
            # 多尺度: 使用最高倍率坐标作为 X_coor/Y_coor（NMIL 按此列名查找）
            region_df['X_coor'] = region_df['400X_coor']
            region_df['Y_coor'] = region_df['400Y_coor']
            region_df['Region'] = region_labels
        else:
            region_df = pd.DataFrame({
                'X_coor': xy[:, 0],
                'Y_coor': xy[:, 1],
                'Region': region_labels
            })
        region_df.to_csv(os.path.join(region_dir, 'region_info.csv'),
                         index=False)

    def process_all(self):
        """处理所有 WSI"""
        wsi_files = self.get_wsi_files()
        print(f"[INFO] 找到 {len(wsi_files)} 个 WSI 文件")

        results = []

        for wsi_path in tqdm(wsi_files, desc="处理 WSI"):
            # 从文件名提取患者 ID
            basename = os.path.basename(wsi_path)

            # 尝试提取 TCGA 患者条形码 (e.g. TCGA-A8-A07G)
            tcga_match = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', basename)
            if tcga_match:
                patient_id_clean = tcga_match.group(1)
            else:
                patient_id_clean = os.path.splitext(basename)[0].replace('.', '-')

            # 跳过已完成的患者 (需同时满足: 瓦片>50 且 region_info.csv 已生成,
            # 否则视为中断的半成品, 重新提取以保证完整)
            if self.skip_existing:
                patient_output_dir = os.path.join(self.output_dir, patient_id_clean)
                region_csv = os.path.join(
                    self.output_dir.rstrip('/').rstrip('\\') + '_regions',
                    patient_id_clean, 'region_info.csv')
                if os.path.isdir(patient_output_dir):
                    existing_tiles = [f for f in os.listdir(patient_output_dir)
                                      if f.lower().endswith(('.jpeg', '.jpg', '.png', '.tif'))]
                    if len(existing_tiles) > 50 and os.path.exists(region_csv):
                        print(f"\n[SKIP] {patient_id_clean}: 已有 {len(existing_tiles)} 个瓦片，跳过")
                        results.append({
                            'patient_id': patient_id_clean,
                            'tile_count': len(existing_tiles),
                            'status': 'skipped'
                        })
                        continue
                    elif len(existing_tiles) > 50:
                        print(f"\n[REDO] {patient_id_clean}: 有 {len(existing_tiles)} 瓦片但缺 region_info，重新提取")

            print(f"\n[INFO] 处理: {patient_id_clean}")

            # 验证文件完整性（防止损坏/未完成的 .svs 导致 OpenSlide 崩溃）
            is_valid, reason = self.validate_wsi_file(wsi_path)
            if not is_valid:
                print(f"  [SKIP] 文件验证失败: {reason}")
                results.append({
                    'patient_id': patient_id_clean,
                    'tile_count': 0,
                    'error': f'文件验证失败: {reason}'
                })
                continue

            try:
                if self.multiscale:
                    tile_count = self.extract_tiles_multiscale(
                        wsi_path, patient_id_clean)
                else:
                    tile_count = self.extract_tiles_single_scale(
                        wsi_path, patient_id_clean)

                # 分配区域
                if tile_count > 0:
                    self.assign_regions(patient_id_clean)

                results.append({
                    'patient_id': patient_id_clean,
                    'tile_count': tile_count
                })
                print(f"  -> 提取了 {tile_count} 个瓦片")

            except Exception as e:
                print(f"  [ERROR] 处理失败: {e}")
                results.append({
                    'patient_id': patient_id_clean,
                    'tile_count': 0,
                    'error': str(e)
                })

        # 保存处理结果摘要
        summary_df = pd.DataFrame(results)
        summary_df.to_csv(
            os.path.join(self.output_dir, 'extraction_summary.csv'),
            index=False)

        n_success = sum(r['tile_count'] > 0 for r in results)
        n_skipped = sum(r.get('status') == 'skipped' for r in results)
        n_invalid = sum('文件验证失败' in str(r.get('error', '')) for r in results)
        n_error = sum(r['tile_count'] == 0 and r.get('status') != 'skipped'
                      and '文件验证失败' not in str(r.get('error', ''))
                      for r in results)

        print(f"\n[INFO] 处理完成: "
              f"{n_success}/{len(results)} 个 WSI 成功提取瓦片")
        if n_skipped > 0:
            print(f"[INFO] 跳过已有结果: {n_skipped} 例")
        if n_invalid > 0:
            print(f"[WARN] 文件验证失败(未下载完整): {n_invalid} 例，需重新下载后再次运行")
        if n_error > 0:
            print(f"[WARN] 处理出错: {n_error} 例")
        print(f"[INFO] 总计提取 {sum(r['tile_count'] for r in results)} 个瓦片")

        return results


def create_patient_split(clinical_df, label_col, output_path,
                         test_ratio=0.2, n_folds=5):
    """
    创建患者数据集划分文件 (patient_set_split.xlsx)
    
    使用分层抽样确保训练/验证/测试集中的标签分布一致
    """
    patient_ids = clinical_df['patient_id'].unique()

    # 获取每个患者的标签
    patient_labels = {}
    for pid in patient_ids:
        row = clinical_df[clinical_df['patient_id'] == pid]
        if len(row) > 0:
            patient_labels[pid] = row[label_col].iloc[0]
        else:
            patient_labels[pid] = 0

    # 过滤有有效标签的患者
    valid_pids = [p for p in patient_ids if p in patient_labels]
    labels = np.array([patient_labels[p] for p in valid_pids])

    # 先划出测试集 (20%)
    train_val_pids, test_pids, train_val_labels, test_labels = \
        train_test_split(valid_pids, labels, test_size=test_ratio,
                         stratify=labels, random_state=42)

    # 从训练集中再划出验证集 (约 12.5%，即总体的 10%)
    train_pids, val_pids = train_test_split(
        train_val_pids, test_size=0.125,
        stratify=train_val_labels, random_state=42)

    # 创建划分 DataFrame
    split_records = []
    for pid in train_pids:
        split_records.append({'WSI_OLD': pid, 'Set': 'Train'})
    for pid in val_pids:
        split_records.append({'WSI_OLD': pid, 'Set': 'Val'})
    for pid in test_pids:
        split_records.append({'WSI_OLD': pid, 'Set': 'Test'})

    split_df = pd.DataFrame(split_records)
    split_df.to_excel(output_path, index=False)

    print(f"\n[INFO] 患者划分完成:")
    print(f"  训练集: {len(train_pids)} 例")
    print(f"  验证集: {len(val_pids)} 例")
    print(f"  测试集: {len(test_pids)} 例")
    print(f"  保存至: {output_path}")

    return split_df


def format_clinical_data_tcga(raw_clinical_path, output_path,
                               cancer_type='brca'):
    """
    将 TCGA 原始临床数据格式化为框架所需的 clinical_data.xlsx
    
    TCGA 临床数据通常从 GDC 下载后为 TSV 格式
    """
    # 读取 TCGA 临床数据
    if raw_clinical_path.endswith('.tsv'):
        df = pd.read_csv(raw_clinical_path, sep='\t')
    else:
        df = pd.read_excel(raw_clinical_path)

    # 统一的列名映射（根据 TCGA 不同癌种的临床数据格式调整）
    # 以下以 TCGA-BRCA 为例
    column_mapping = {
        'bcr_patient_barcode': 'patient_id',
        'age_at_initial_pathologic_diagnosis': 'Age',
        'gender': 'Gender',
        'er_status': 'ER_status',
        'pr_status': 'PR_status',
        'her2_status': 'HER2_status',
        'ajcc_pathologic_tumor_stage': 'Stage',
        'histological_grade': 'Grade',
    }

    # 重命名列
    for old_col, new_col in column_mapping.items():
        if old_col in df.columns:
            df = df.rename(columns={old_col: new_col})

    # 添加整数 SID
    df['SID'] = range(1001, 1001 + len(df))

    # 处理缺失值
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].fillna('missing')
        else:
            df[col] = df[col].fillna(-1)

    # 保存
    df.to_excel(output_path, index=False)
    print(f"[INFO] 临床数据格式化完成: {output_path}")
    print(f"  患者数: {len(df)}")
    print(f"  列: {list(df.columns)}")

    return df


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='WSI 预处理：瓦片提取与数据准备')

    # WSI 参数
    parser.add_argument("--wsi_dir", type=str, required=True,
                        help="WSI 文件所在目录")
    parser.add_argument("--output_dir", type=str, required=True,
                        help="瓦片输出目录")
    parser.add_argument("--roi_strategy", type=str, default='front',
                        choices=['front', 'anno'],
                        help="ROI 检测策略")
    parser.add_argument("--magnification", type=str, default='20x',
                        help="目标放大倍率")
    parser.add_argument("--tile_size", type=int, default=512,
                        help="瓦片尺寸 (像素)")
    parser.add_argument("--file_format", type=str, default='svs',
                        choices=['svs', 'tif', 'tiff', 'mrxs', 'ndpi'],
                        help="WSI 文件格式")
    parser.add_argument("--multiscale", action='store_true',
                        help="是否使用多尺度提取")
    parser.add_argument("--n_regions", type=int, default=8,
                        help="空间聚类的区域数量")
    parser.add_argument("--skip_existing", action='store_true',
                        help="跳过已有 >50 个瓦片的患者（增量提取）")

    # 临床数据参数
    parser.add_argument("--clinical_data", type=str, default=None,
                        help="原始临床数据文件路径")
    parser.add_argument("--clinical_output", type=str,
                        default='clinical_data.xlsx',
                        help="格式化后的临床数据输出路径")
    parser.add_argument("--label_col", type=str, default=None,
                        help="用于患者划分的标签列名")
    parser.add_argument("--split_output", type=str,
                        default='patient_set_split.xlsx',
                        help="患者划分文件输出路径")
    parser.add_argument("--cancer_type", type=str, default='brca',
                        help="癌种类型（用于列名映射）")

    args = parser.parse_args()

    # 1. WSI 瓦片提取
    processor = WSIProcessor(
        wsi_dir=args.wsi_dir,
        output_dir=args.output_dir,
        roi_strategy=args.roi_strategy,
        magnification=args.magnification,
        tile_size=args.tile_size,
        file_format=args.file_format,
        multiscale=args.multiscale,
        n_regions=args.n_regions,
        skip_existing=args.skip_existing
    )
    processor.process_all()

    # 2. 临床数据格式化（如果提供了原始临床数据）
    if args.clinical_data:
        clinical_df = format_clinical_data_tcga(
            args.clinical_data, args.clinical_output, args.cancer_type)

        # 3. 患者划分（如果提供了标签列）
        if args.label_col:
            create_patient_split(
                clinical_df, args.label_col, args.split_output)
