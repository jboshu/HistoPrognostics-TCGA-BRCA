# -*- coding: utf-8 -*-
"""openslide-compatible adapter for DICOM whole-slide images.

Why not convert to SVS: the frozen pipeline's validity rests on feeding Phikon-v2 the same pixels
it saw during development. A DICOM->TIFF conversion has to decode JPEG/JPEG-2000 tiles and,
for the 268 series stored as RGB,YBR_FULL_422, apply a YBR->RGB transform; any mistake there shifts
stain appearance and silently moves every embedding. Reading the DICOM directly removes that risk
entirely.

Measured on CPTAC-BRCA via IDC: level 0 is 0.4942 um/px, which is ~20x and matches the TCGA
development data (0.50 um/px), so no resampling is needed either.

Provides the subset of the openslide.OpenSlide API that preprocess_wsi.py and the L2 inference
package actually consume:
    level_dimensions, level_count, level_downsamples, dimensions, width, height, properties,
    read_region(location, level, size), get_thumbnail(size), close(), detect() classmethod
"""
import os
import glob

import numpy as np
from PIL import Image

try:
    from wsidicom import WsiDicom
except ImportError as e:  # pragma: no cover
    raise ImportError('wsidicom is required: pip install wsidicom') from e

MPP_FALLBACK = 0.4942   # CPTAC-BRCA via IDC, measured from DICOM PixelSpacing


def is_dicom_wsi(path):
    """True if `path` is a directory of DICOM instances (or a single .dcm)."""
    if os.path.isdir(path):
        return any(f.lower().endswith('.dcm') for _, _, fs in os.walk(path) for f in fs)
    return path.lower().endswith('.dcm')


class DicomSlide:
    """Drop-in replacement for openslide.OpenSlide over a DICOM WSI series."""

    def __init__(self, path):
        # WsiDicom.open accepts either a directory or an explicit file list
        self._wsi = WsiDicom.open(path)
        if os.path.isdir(path):
            self._files = sorted(glob.glob(os.path.join(path, '*.dcm')))
        else:
            self._files = [path]
        levels = self._wsi.levels
        self.level_dimensions = [(lv.size.width, lv.size.height) for lv in levels]
        self.dimensions = self.level_dimensions[0]
        self.width, self.height = self.dimensions
        self.level_count = len(self.level_dimensions)

        base_mpp = MPP_FALLBACK
        try:
            ps = self._wsi.pixel_spacing          # SizeMm in mm
            base_mpp = float(str(ps.width).lstrip('.').rjust(len(str(ps.width)), '0')) \
                if not str(ps.width).startswith('.') else float('0' + str(ps.width))
            base_mpp = base_mpp * 1000.0          # mm -> um
        except Exception:
            pass
        self.mpp = base_mpp

        # openslide semantics: downsample = level-0 width / level width
        self.level_downsamples = [self.width / max(1, w) for (w, _) in self.level_dimensions]

        self.properties = {
            'openslide.vendor': 'dicom-idc',
            # derived from mpp, not assumed: CPTAC-BRCA contains both 20x (0.494 um/px) and
            # 40x (0.250 um/px) scans, and a hard-coded 20 would make
            # get_best_level_for_magnification pick the wrong level on the 40x slides.
            'openslide.objective-power': str(int(round(10.0 / base_mpp))) if base_mpp > 0 else '20',
            'openslide.mpp-x': f'{base_mpp:.6f}',
            'openslide.mpp-y': f'{base_mpp:.6f}',
        }

    @classmethod
    def detect(cls, path):
        return 'dicom-idc' if is_dicom_wsi(path) else None

    def read_region(self, location, level, size):
        """location is in level-0 pixel coordinates (openslide convention)."""
        region = self._wsi.read_region(location=location, level=level, size=size)
        if region.mode != 'RGB':
            region = region.convert('RGB')
        return region

    def _rebuild_lowest_from_pydicom(self):
        """Rebuild the lowest pyramid level straight from its DICOM frames.

        Why this is needed: wsidicom returns an all-white image for a level whose total pixel
        matrix is not an exact multiple of the tile size (e.g. 3960x3012 with 256 tiles ->
        15.5 x 11.8 tiles). The frames themselves are fine - decoding them with pydicom gives
        real tissue - so the pipeline's Otsu tissue mask was seeing a blank thumbnail and
        declaring zero tissue tiles. That silently dropped 54 of 190 CPTAC cases.
        """
        import pydicom

        tw, th = self.level_dimensions[-1]
        for f in self._files:
            try:
                ds = pydicom.dcmread(f, stop_before_pixels=True)
            except Exception:
                continue
            if int(ds.get('TotalPixelMatrixColumns', 0)) != tw:
                continue
            if int(ds.get('TotalPixelMatrixRows', 0)) != th:
                continue
            if int(ds.get('NumberOfFrames', 1)) <= 1:
                continue
            full = pydicom.dcmread(f)
            a = full.pixel_array
            T = int(full.Rows)
            ncols = (tw + T - 1) // T
            nrows = (th + T - 1) // T
            grid = np.zeros((nrows * T, ncols * T, 3), np.uint8)
            for i in range(len(a)):
                r, c = divmod(i, ncols)
                fr = a[i]
                if fr.ndim == 2:
                    fr = np.stack([fr] * 3, axis=-1)
                if fr.shape[-1] == 4:
                    fr = fr[..., :3]
                grid[r * T:(r + 1) * T, c * T:(c + 1) * T] = fr
            return Image.fromarray(grid[:th, :tw])
        return None

    def get_thumbnail(self, size):
        """Cheapest available level, resized to `size` — mirrors openslide.get_thumbnail()."""
        lv = self.level_count - 1
        dims = self.level_dimensions[lv]
        img = self.read_region((0, 0), lv, dims)
        # guard against the wsidicom blank-level failure described above
        arr = np.asarray(img.convert('RGB'))
        if (arr.mean(axis=2) < 235).mean() < 0.01:
            fixed = self._rebuild_lowest_from_pydicom()
            if fixed is not None:
                img = fixed
        return img.resize(size, Image.BILINEAR)

    def close(self):
        try:
            self._wsi.close()
        except Exception:
            pass


def open_slide(path):
    """Open SVS/TIFF via openslide, or a DICOM directory via DicomSlide."""
    if is_dicom_wsi(path):
        return DicomSlide(path)
    import openslide
    return openslide.OpenSlide(path)


if __name__ == '__main__':
    import sys
    d = sys.argv[1] if len(sys.argv) > 1 else r'K:\TCGA-BRCA\cptac_brca\dcm'
    target = d if os.path.isdir(d) and is_dicom_wsi(d) and not os.path.basename(d).endswith('.dcm') else d
    if os.path.isdir(target) and any(os.path.isdir(os.path.join(target, x)) for x in os.listdir(target)[:5]):
        # passed the parent of patient dirs: take the first patient
        sub = sorted(x for x in os.listdir(target) if os.path.isdir(os.path.join(target, x)))[0]
        target = os.path.join(target, sub)
    s = DicomSlide(target)
    print('path      :', target)
    print('levels    :', s.level_count, s.level_dimensions)
    print('downsample:', [round(x, 2) for x in s.level_downsamples])
    print('mpp (um)  :', round(s.mpp, 4))
    print('power     :', s.properties['openslide.objective-power'])
    img = s.read_region((0, 0), 0, (512, 512))
    a = np.asarray(img)
    print('region    :', a.shape, a.dtype, 'mean RGB', a.reshape(-1, 3).mean(axis=0).round(1))
    s.close()
