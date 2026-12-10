"""
Extract pathology foundation model embeddings for TCGA-BRCA tiles.
Supports: UNI (ViT-L/16, 1024-dim), Phikon (ViT-B/16, 768-dim), Phikon-v2 (ViT-L/16, 1024-dim).

Usage:
  # Download from HuggingFace automatically:
  python extract_foundation_embeddings.py --model phikon --dir_tiles G:/TCGA-BRCA/data/extracted_tiles_front_20x

  # Load from local weights file (manual download):
  python extract_foundation_embeddings.py --model phikon-v2 --local_weights E:/models/phikon-v2_model.safetensors
  python extract_foundation_embeddings.py --model uni --local_weights E:/models/UNI_pytorch_model.bin --hf_token YOUR_TOKEN

Output: {output_dir}/{SID}.npy, shape=(N_tiles, embed_dim)
"""

import os
# Use HuggingFace mirror (required for China where huggingface.co is blocked)
if 'HF_ENDPOINT' not in os.environ:
    os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

import sys
import argparse
import time
import numpy as np
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image

# Model configurations
MODEL_CONFIGS = {
    'uni': {
        'hf_repo': 'MahmoodLab/UNI',
        'timm_model': None,  # Not in timm registry, load from HF
        'embed_dim': 1024,
        'img_size': 224,
        'mean': (0.485, 0.456, 0.406),  # ImageNet
        'std': (0.229, 0.224, 0.225),
        'batch_size': 64,
        'description': 'UNI: ViT-L/16, 1024-dim (gated access, needs HF token)',
    },
    'phikon': {
        'hf_repo': 'owkin/phikon',
        'timm_model': None,  # Load from HF
        'embed_dim': 768,
        'img_size': 224,
        'mean': (0.485, 0.456, 0.406),  # ImageNet
        'std': (0.229, 0.224, 0.225),
        'batch_size': 128,
        'description': 'Phikon: ViT-B/16, 768-dim (open source, no token needed)',
    },
    'phikon-v2': {
        'hf_repo': 'owkin/phikon-v2',
        'timm_model': 'vit_large_patch16_224',  # ViT-L/16 base arch
        'embed_dim': 1024,
        'img_size': 224,
        'mean': (0.485, 0.456, 0.406),
        'std': (0.229, 0.224, 0.225),
        'batch_size': 64,
        'description': 'Phikon-v2: ViT-L/16, 1024-dim (open source)',
    },
}


def _load_state_dict(local_weights, hf_repo, hf_filename, hf_token=None):
    """Load state dict from local file or download from HuggingFace."""
    if local_weights and os.path.isfile(local_weights):
        print(f'[INFO] Loading weights from local file: {local_weights}')
        ckpt_path = local_weights
    else:
        from huggingface_hub import hf_hub_download
        ckpt_path = hf_hub_download(repo_id=hf_repo, filename=hf_filename, token=hf_token)

    if ckpt_path.endswith('.safetensors'):
        from safetensors.torch import load_file
        return load_file(ckpt_path)
    else:
        return torch.load(ckpt_path, map_location='cpu', weights_only=True)


class TileDataset(Dataset):
    """Dataset for loading tile images from a single patient directory."""

    def __init__(self, tile_dir, transform, extensions=('.jpeg', '.jpg', '.png', '.tif', '.tiff')):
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
            # Corrupt/broken image — return zero tensor as placeholder
            self.n_skipped += 1
            return torch.zeros(3, 224, 224)


def load_model(model_name, hf_token=None, local_weights=None):
    """Load foundation model and return (model, embed_dim).
    If local_weights is provided, loads from local file instead of downloading.
    """
    config = MODEL_CONFIGS[model_name]

    if model_name == 'uni':
        try:
            import timm
            model = timm.create_model(
                "vit_large_patch16_224",
                img_size=224,
                patch_size=16,
                init_values=1e-5,
                num_classes=0,
                dynamic_img_size=True,
            )
            state_dict = _load_state_dict(local_weights, config['hf_repo'],
                                          'pytorch_model.bin', hf_token)
            if 'model' in state_dict:
                state_dict = state_dict['model']
            msg = model.load_state_dict(state_dict, strict=True)
            print(f'[INFO] UNI loaded. Missing: {msg.missing_keys[:5]}, Unexpected: {msg.unexpected_keys[:5]}')
        except Exception as e:
            print(f'[ERROR] Failed to load UNI: {e}')
            print('[INFO] UNI requires gated access. Register at https://huggingface.co/MahmoodLab/UNI')
            print('[INFO] Trying Phikon-v2 as fallback (1024-dim, no registration)...')
            return load_model('phikon-v2', hf_token=None, local_weights=local_weights)

    elif model_name == 'phikon':
        from transformers import ViTModel
        if local_weights and os.path.isdir(local_weights):
            model = ViTModel.from_pretrained(local_weights)
        elif local_weights and os.path.isfile(local_weights):
            config_path = os.path.dirname(local_weights)
            if os.path.exists(os.path.join(config_path, 'config.json')):
                model = ViTModel.from_pretrained(config_path,
                    state_dict=torch.load(local_weights, map_location='cpu', weights_only=True)
                    if local_weights.endswith('.bin') else None)
                # For safetensors, load manually
                if local_weights.endswith('.safetensors'):
                    from safetensors.torch import load_file
                    state_dict = load_file(local_weights)
                    model.load_state_dict(state_dict, strict=False)
            else:
                # Download config from HF, load weights from local file
                model = ViTModel.from_pretrained(config['hf_repo'], token=hf_token)
                from safetensors.torch import load_file
                state_dict = load_file(local_weights) if local_weights.endswith('.safetensors') \
                    else torch.load(local_weights, map_location='cpu', weights_only=True)
                model.load_state_dict(state_dict, strict=False)
        else:
            model = ViTModel.from_pretrained(config['hf_repo'], token=hf_token)
        print(f'[INFO] Phikon loaded via transformers ViTModel (768-dim)')

    elif model_name == 'phikon-v2':
        from transformers import Dinov2Model, Dinov2Config
        if local_weights and os.path.isfile(local_weights):
            # Load config from HF (tiny file) or local cache, then load weights from local file
            hf_repo = config['hf_repo']
            try:
                model_config = Dinov2Config.from_pretrained(hf_repo, token=hf_token)
            except Exception:
                # Try to find config in HF cache
                cache_dir = os.path.join(os.path.expanduser('~'), '.cache', 'huggingface', 'hub',
                                         'models--owkin--phikon-v2', 'snapshots')
                if os.path.isdir(cache_dir):
                    snapshot = os.listdir(cache_dir)[0]
                    model_config = Dinov2Config.from_pretrained(os.path.join(cache_dir, snapshot))
                else:
                    raise RuntimeError('Cannot load Phikon-v2 config. Set HF_ENDPOINT or download config.json.')
            model = Dinov2Model(model_config)
            from safetensors.torch import load_file
            state_dict = load_file(local_weights) if local_weights.endswith('.safetensors') \
                else torch.load(local_weights, map_location='cpu', weights_only=True)
            msg = model.load_state_dict(state_dict, strict=True)
            print(f'[INFO] Phikon-v2 loaded from local weights. Missing: {len(msg.missing_keys)}, Unexpected: {len(msg.unexpected_keys)}')
        else:
            model = Dinov2Model.from_pretrained(config['hf_repo'], token=hf_token)
        print(f'[INFO] Phikon-v2 loaded via Dinov2Model (1024-dim)')

    return model, config['embed_dim']


@torch.no_grad()
def extract_embeddings(model, model_name, tile_dir, transform, batch_size, device):
    """Extract embeddings for all tiles in a patient directory."""
    dataset = TileDataset(tile_dir, transform)
    if len(dataset) == 0:
        return None

    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0, pin_memory=True)

    all_embeddings = []
    model.eval()

    for batch in loader:
        batch = batch.to(device, non_blocking=True)

        if model_name == 'uni':
            # timm ViT with num_classes=0 returns pooled features directly
            features = model(batch)
        elif model_name in ('phikon', 'phikon-v2'):
            # transformers ViTModel: get CLS token from last_hidden_state
            outputs = model(pixel_values=batch)
            features = outputs.last_hidden_state[:, 0, :]  # CLS token

        all_embeddings.append(features.cpu().numpy())

    if dataset.n_skipped > 0:
        print(f'  [WARNING] {dataset.n_skipped} corrupt/broken images replaced with zeros')

    return np.concatenate(all_embeddings, axis=0)


def main():
    parser = argparse.ArgumentParser(description='Extract foundation model embeddings for TCGA-BRCA tiles')
    parser.add_argument('--model', type=str, default='phikon',
                        choices=list(MODEL_CONFIGS.keys()),
                        help='Foundation model to use')
    parser.add_argument('--dir_tiles', type=str,
                        default=r'G:\TCGA-BRCA\data\extracted_tiles_front_20x',
                        help='Directory containing tile subdirectories (one per patient)')
    parser.add_argument('--output_dir', type=str, default=None,
                        help='Output directory for embeddings (default: auto-generated)')
    parser.add_argument('--hf_token', type=str, default=None,
                        help='HuggingFace token (required for gated models like UNI)')
    parser.add_argument('--local_weights', type=str, default=None,
                        help='Path to local model weights file (.safetensors or .bin). Skips HF download.')
    parser.add_argument('--batch_size', type=int, default=None,
                        help='Batch size (default: model-specific)')
    args = parser.parse_args()

    config = MODEL_CONFIGS[args.model]
    batch_size = args.batch_size or config['batch_size']

    # Auto-generate output directory
    if args.output_dir is None:
        output_dir = os.path.join(
            r'E:\work\HistoPrognostics-main\contrastive\data',
            f'embeddings_front_20x_{args.model}'
        )
    else:
        output_dir = args.output_dir

    print(f'Foundation Model Embedding Extraction')
    print(f'Model: {args.model} — {config["description"]}')
    print(f'Tiles: {args.dir_tiles}')
    print(f'Output: {output_dir}')
    print(f'Batch size: {batch_size}')
    print(f'Embedding dim: {config["embed_dim"]}')
    print()

    # Setup device
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'Device: {device}')
    if device.type == 'cuda':
        print(f'GPU: {torch.cuda.get_device_name(0)}')

    # Load model
    model, embed_dim = load_model(args.model, args.hf_token, args.local_weights)
    model = model.to(device)
    model.eval()
    print(f'Model loaded (embed_dim={embed_dim})')

    # Update config embed_dim in case fallback model was used
    if embed_dim != config['embed_dim']:
        print(f'[WARNING] Embedding dim changed to {embed_dim} (model fallback)')

    # Setup transforms
    transform = transforms.Compose([
        transforms.Resize(config['img_size']),
        transforms.CenterCrop(config['img_size']),
        transforms.ToTensor(),
        transforms.Normalize(mean=config['mean'], std=config['std']),
    ])

    # Get patient directories
    patient_dirs = sorted([
        d for d in os.listdir(args.dir_tiles)
        if os.path.isdir(os.path.join(args.dir_tiles, d))
    ])
    print(f'Found {len(patient_dirs)} patient directories')

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Check which patients already have embeddings (resume support)
    existing = set()
    for f in os.listdir(output_dir):
        if f.endswith('.npy'):
            existing.add(f.replace('.npy', ''))

    todo = [d for d in patient_dirs if d not in existing]
    print(f'To process: {len(todo)} patients ({len(existing)} already done)')
    print()

    # Extract embeddings
    t_start = time.time()
    n_processed = 0
    n_failed = 0

    for i, sid in enumerate(todo):
        tile_path = os.path.join(args.dir_tiles, sid)
        out_path = os.path.join(output_dir, sid + '.npy')

        try:
            embeddings = extract_embeddings(
                model, args.model, tile_path, transform, batch_size, device
            )
            if embeddings is not None and embeddings.shape[0] > 0:
                np.save(out_path, embeddings)
                n_processed += 1
                elapsed = time.time() - t_start
                eta = elapsed / max(n_processed, 1) * (len(todo) - n_processed)
                print(f'[{i+1}/{len(todo)}] {sid}: {embeddings.shape[0]} tiles, '
                      f'shape={embeddings.shape}, '
                      f'elapsed={elapsed/60:.1f}m, ETA={eta/60:.1f}m', end='\r')
            else:
                n_failed += 1
                print(f'[{i+1}/{len(todo)}] {sid}: SKIPPED (no tiles)')
        except Exception as e:
            n_failed += 1
            print(f'[{i+1}/{len(todo)}] {sid}: FAILED — {e}')

    total_time = time.time() - t_start
    print(f'\n\nDone! Processed {n_processed} patients in {total_time/60:.1f} minutes')
    if n_failed > 0:
        print(f'Failed/Skipped: {n_failed} patients')
    print(f'Embeddings saved to: {output_dir}')
    print(f'Embedding dim: {embed_dim}')
    print()

    # Write metadata
    meta = {
        'model': args.model,
        'embed_dim': int(embed_dim),
        'n_patients': n_processed,
        'n_failed': n_failed,
        'batch_size': batch_size,
        'img_size': config['img_size'],
    }
    import json
    with open(os.path.join(output_dir, 'metadata.json'), 'w') as f:
        json.dump(meta, f, indent=2)


if __name__ == '__main__':
    main()
