"""Extract TCGA-A2-A0ES in chunks to avoid timeout."""
import os
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
os.environ['HIP_VISIBLE_DEVICES'] = '0'

import numpy as np, time, sys
sys.path.insert(0, r'E:\work\HistoPrognostics-main\contrastive')
from extract_foundation_embeddings import load_model, TileDataset, MODEL_CONFIGS
from torchvision import transforms
import torch

print('Loading model...', flush=True)
model, dim = load_model('phikon')
model = model.to('cuda')
model.eval()

config = MODEL_CONFIGS['phikon']
transform = transforms.Compose([
    transforms.Resize(224), transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean=config['mean'], std=config['std']),
])

tile_dir = r'G:\TCGA-BRCA\data\extracted_tiles_front_20x\TCGA-A2-A0ES'
ds = TileDataset(tile_dir, transform)
total = len(ds)
print(f'Total tiles: {total}', flush=True)

# Process in chunks of 5000, saving intermediate results
CHUNK = 5000
all_emb = []
n_corrupt = 0

for start in range(0, total, CHUNK):
    end = min(start + CHUNK, total)
    print(f'Processing tiles {start}-{end}...', flush=True)
    t0 = time.time()
    
    # Use DataLoader for batched processing within chunk
    from torch.utils.data import DataLoader, Subset
    subset = Subset(ds, range(start, end))
    loader = DataLoader(subset, batch_size=32, shuffle=False, num_workers=0)
    
    chunk_embs = []
    for batch in loader:
        batch = batch.to('cuda', non_blocking=True)
        with torch.no_grad():
            out = model(pixel_values=batch)
            emb = out.last_hidden_state[:, 0, :]
        chunk_embs.append(emb.cpu().numpy())
    
    chunk_arr = np.concatenate(chunk_embs, axis=0)
    all_emb.append(chunk_arr)
    elapsed = time.time() - t0
    rate = (end - start) / elapsed if elapsed > 0 else 0
    print(f'  Done: {chunk_arr.shape}, {elapsed:.1f}s, {rate:.0f} tiles/s', flush=True)
    
    # Save intermediate result
    partial = np.concatenate(all_emb, axis=0)
    partial_path = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon\TCGA-A2-A0ES_partial.npy'
    np.save(partial_path, partial)
    print(f'  Saved partial: {partial.shape}', flush=True)

# Final save
result = np.concatenate(all_emb, axis=0)
out_path = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon\TCGA-A2-A0ES.npy'
np.save(out_path, result)
print(f'COMPLETE: shape={result.shape}', flush=True)

# Clean up partial
partial_path = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon\TCGA-A2-A0ES_partial.npy'
if os.path.exists(partial_path):
    os.remove(partial_path)
