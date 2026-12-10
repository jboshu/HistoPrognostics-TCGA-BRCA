"""切片读取与组织切块 — 逐参数移植自 preprocess_wsi.py (front/20x/512)。

与内部管线一致的关键点:
  * get_best_level_for_magnification: 用 objective power 选最接近 20x 的 level
  * get_thumbnail: level = min(len(level_dimensions)-1, 4)
  * tissue_segmentation: 灰度 -> Otsu(THRESH_BINARY_INV) -> 25x25 闭运算 -> 开运算
                         -> remove_small_objects(min_size=5000)
  * is_tissue_tile: 组织占比 >= 0.5
  * 网格: for x in range(0, W - tile_size, tile_size), 同 y
  * 保存: {x}_{y}.jpeg, quality=95
  * tile_info.csv: X_coor, Y_coor

注意: 本包打分使用 mean 聚合（region_info 不影响结果），故不再做 KMeans 区域划分。
"""
import os
import numpy as np
from PIL import Image

try:
    import openslide
    USE_OPENSLIDE = True
except ImportError:
    openslide = None
    USE_OPENSLIDE = False
    try:
        import pyvips
        USE_PYVIPS = True
    except ImportError:
        pyvips = None
        USE_PYVIPS = False

from .config import TILE


def validate_wsi_file(wsi_path, min_size=1 * 1024 * 1024):
    """读取前验证文件完整性（大小 + TIFF magic bytes）。"""
    try:
        size = os.path.getsize(wsi_path)
    except OSError as e:
        return False, f"无法读取文件大小: {e}"
    if size < min_size:
        return False, f"文件过小 ({size/1024:.0f} KB < {min_size/1024/1024:.0f} MB)"
    try:
        with open(wsi_path, 'rb') as f:
            header = f.read(4)
        if len(header) < 4 or header[:2] not in (b'II', b'MM'):
            return False, f"非 TIFF 文件头 ({header[:2]!r})"
    except OSError as e:
        return False, f"无法读取文件头: {e}"
    return True, "OK"


class TileExtractor:
    def __init__(self, magnification=None, tile_size=None, tissue_threshold=None):
        self.magnification = magnification or TILE['magnification']
        self.tile_size = tile_size or TILE['tile_size']
        self.tissue_threshold = tissue_threshold or TILE['tissue_threshold']

    def open_wsi(self, wsi_path):
        if USE_OPENSLIDE:
            return openslide.OpenSlide(wsi_path)
        return pyvips.Image.new_from_file(wsi_path, access='sequential')

    def get_thumbnail(self, wsi):
        if USE_OPENSLIDE:
            level = min(len(wsi.level_dimensions) - 1, TILE['thumbnail_level_cap'])
            dims = wsi.level_dimensions[level]
            thumb = wsi.get_thumbnail(dims)
            return np.array(thumb.convert('RGB'))
        thumb = wsi.resize(1.0 / 32)
        return np.ndarray(buffer=thumb.write_to_memory(), dtype=np.uint8,
                          shape=[thumb.height, thumb.width, thumb.bands])

    def tissue_segmentation(self, thumbnail):
        import cv2
        from skimage.morphology import remove_small_objects
        gray = cv2.cvtColor(thumbnail, cv2.COLOR_RGB2GRAY)
        _, binary = cv2.threshold(gray, 0, 255,
                                  cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        kernel = np.ones((TILE['morph_kernel'], TILE['morph_kernel']), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        binary_bool = binary.astype(bool)
        binary_bool = remove_small_objects(binary_bool, min_size=TILE['min_object'])
        return binary_bool.astype(np.uint8)

    def is_tissue_tile(self, thumbnail, mask, x_thumb, y_thumb,
                       tile_w_thumb, tile_h_thumb):
        x1 = max(0, int(x_thumb))
        y1 = max(0, int(y_thumb))
        x2 = min(mask.shape[1], int(x_thumb + tile_w_thumb))
        y2 = min(mask.shape[0], int(y_thumb + tile_h_thumb))
        if x2 <= x1 or y2 <= y1:
            return False
        tile_mask = mask[y1:y2, x1:x2]
        tissue_ratio = tile_mask.sum() / (tile_mask.size + 1e-6)
        return tissue_ratio >= self.tissue_threshold

    def read_region(self, wsi, x, y, level, size):
        if USE_OPENSLIDE:
            region = wsi.read_region((x, y), level, (size, size))
            return np.array(region.convert('RGB'))
        region = wsi.crop(x, y, size, size)
        return np.ndarray(buffer=region.write_to_memory(), dtype=np.uint8,
                          shape=[size, size, region.bands])[:, :, :3]

    def get_best_level_for_magnification(self, wsi):
        if USE_OPENSLIDE:
            try:
                base_mag = float(wsi.properties.get(
                    openslide.PROPERTY_NAME_OBJECTIVE_POWER, '20'))
            except Exception:
                base_mag = 20.0
            target_ds = base_mag / float(self.magnification.replace('x', ''))
            best_level, best_diff = 0, float('inf')
            for i, ds in enumerate(wsi.level_downsamples):
                diff = abs(ds - target_ds)
                if diff < best_diff:
                    best_diff, best_level = diff, i
            return best_level, wsi.level_downsamples[best_level]
        return 0, 1.0

    def extract(self, wsi_path, out_dir, skip_existing=False):
        """从单张 WSI 提取瓦片到 out_dir，返回 (tile_count, tile_coords)。"""
        import pandas as pd
        os.makedirs(out_dir, exist_ok=True)

        if skip_existing:
            existing = [f for f in os.listdir(out_dir)
                        if f.lower().endswith(('.jpeg', '.jpg', '.png'))]
            if len(existing) > 50:
                coords = []
                info = os.path.join(out_dir, 'tile_info.csv')
                if os.path.exists(info):
                    df = pd.read_csv(info)
                    coords = df.to_dict('records')
                return len(existing), coords, None

        wsi = self.open_wsi(wsi_path)
        level, downsample = self.get_best_level_for_magnification(wsi)
        thumbnail = self.get_thumbnail(wsi)
        tissue_mask = self.tissue_segmentation(thumbnail)
        tissue_ratio = float(tissue_mask.sum() / max(tissue_mask.size, 1))

        if USE_OPENSLIDE:
            level_dims = wsi.level_dimensions[level]
        else:
            level_dims = (wsi.width, wsi.height)

        scale_x = thumbnail.shape[1] / level_dims[0]
        scale_y = thumbnail.shape[0] / level_dims[1]
        tile_w_thumb = self.tile_size * scale_x
        tile_h_thumb = self.tile_size * scale_y

        ts = self.tile_size
        tile_coords, count = [], 0
        for x in range(0, level_dims[0] - ts, ts):
            for y in range(0, level_dims[1] - ts, ts):
                x_thumb = x * scale_x
                y_thumb = y * scale_y
                if not self.is_tissue_tile(thumbnail, tissue_mask, x_thumb,
                                           y_thumb, tile_w_thumb, tile_h_thumb):
                    continue
                try:
                    tile = self.read_region(wsi, int(x * downsample),
                                            int(y * downsample), level, ts)
                except Exception:
                    continue
                Image.fromarray(tile).save(os.path.join(out_dir, f"{x}_{y}.jpeg"),
                                           'JPEG', quality=95)
                tile_coords.append({'X_coor': x, 'Y_coor': y})
                count += 1

        if tile_coords:
            pd.DataFrame(tile_coords).to_csv(
                os.path.join(out_dir, 'tile_info.csv'), index=False)
        if USE_OPENSLIDE:
            wsi.close()
        return count, tile_coords, tissue_ratio
