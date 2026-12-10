"""Phikon-v2 嵌入提取 — 逐参数移植自 contrastive/extract_foundation_embeddings.py。

冻结要点:
  * Dinov2Model + 本地 config.json + model.safetensors (strict=True 加载)
  * transform: Resize(224) -> CenterCrop(224) -> ToTensor -> ImageNet Normalize
  * CLS token = outputs.last_hidden_state[:, 0, :]   (1024-dim)
  * tile 文件按文件名排序; 损坏图像以 zeros(3,224,224) 占位 (与源脚本一致)
  * 完全离线: 不访问 HuggingFace
"""
import os
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image

from .config import EMBED, PHIKON_WEIGHTS, PHIKON_CONFIG


class TileDataset(Dataset):
    """与 extract_foundation_embeddings.TileDataset 完全一致。"""

    def __init__(self, tile_dir, transform,
                 extensions=('.jpeg', '.jpg', '.png', '.tif', '.tiff')):
        self.transform = transform
        self.tile_paths = sorted([
            os.path.join(tile_dir, f) for f in os.listdir(tile_dir)
            if f.lower().endswith(extensions)
        ])
        self.n_skipped = 0

    def __len__(self):
        return len(self.tile_paths)

    def __getitem__(self, idx):
        try:
            img = Image.open(self.tile_paths[idx]).convert('RGB')
            return self.transform(img)
        except Exception:
            self.n_skipped += 1
            return torch.zeros(3, 224, 224)


def build_transform():
    return transforms.Compose([
        transforms.Resize(EMBED['img_size']),
        transforms.CenterCrop(EMBED['img_size']),
        transforms.ToTensor(),
        transforms.Normalize(mean=EMBED['mean'], std=EMBED['std']),
    ])


def load_phikon_v2(device, weights_path=None, config_path=None):
    """离线加载 Phikon-v2 (Dinov2Model)。返回 (model, embed_dim)。"""
    from transformers import Dinov2Model, Dinov2Config
    from safetensors.torch import load_file

    weights_path = weights_path or PHIKON_WEIGHTS
    config_path = config_path or PHIKON_CONFIG
    if not os.path.isfile(weights_path):
        raise FileNotFoundError(f'Phikon-v2 权重缺失: {weights_path}')
    if not os.path.isfile(config_path):
        raise FileNotFoundError(f'Phikon-v2 config 缺失: {config_path}')

    model_config = Dinov2Config.from_pretrained(os.path.dirname(config_path))
    model = Dinov2Model(model_config)
    state_dict = load_file(weights_path)
    msg = model.load_state_dict(state_dict, strict=True)
    if msg.missing_keys or msg.unexpected_keys:
        raise RuntimeError(f'Phikon-v2 权重加载异常: missing={msg.missing_keys[:3]} '
                           f'unexpected={msg.unexpected_keys[:3]}')
    model = model.to(device)
    model.eval()
    print(f'[L2] Phikon-v2 加载完成 (offline, strict=True) -> {device}')
    return model, EMBED['embed_dim']


@torch.no_grad()
def extract_patient_embeddings(model, tile_dir, device, batch_size=None,
                               transform=None):
    """提取单个病例全部瓦片的 CLS 嵌入，返回 (np.float32 [N,1024], n_skipped)。"""
    batch_size = batch_size or EMBED['batch_size']
    transform = transform or build_transform()

    dataset = TileDataset(tile_dir, transform)
    if len(dataset) == 0:
        return None, 0

    pin = (device.type == 'cuda')
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False,
                        num_workers=0, pin_memory=pin)

    all_emb = []
    for batch in loader:
        batch = batch.to(device, non_blocking=True)
        outputs = model(pixel_values=batch)
        features = outputs.last_hidden_state[:, 0, :]   # CLS token
        all_emb.append(features.cpu().numpy())

    return np.concatenate(all_emb, axis=0).astype(np.float32), dataset.n_skipped
