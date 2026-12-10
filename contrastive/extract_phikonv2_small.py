"""Process Phikon-v2 patients, sorted by tile count (small first).
Skips patients with >10K tiles for now to avoid potential OOM.
"""
import os, sys, time, glob
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
os.environ['HIP_VISIBLE_DEVICES'] = '0'

import numpy as np
sys.path.insert(0, r'E:\work\HistoPrognostics-main\contrastive')
from extract_foundation_embeddings import load_model, extract_embeddings, MODEL_CONFIGS
from torchvision import transforms

MAX_TILES = 10000  # Skip patients with more tiles for now

print('Loading Phikon-v2...', flush=True)
model, dim = load_model('phikon-v2', local_weights=r'E:\work\HistoPrognostics-main\contrastive\models\phikon-v2_model.safetensors')
model = model.to('cuda')
model.eval()

config = MODEL_CONFIGS['phikon-v2']
transform = transforms.Compose([
    transforms.Resize(224), transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean=config['mean'], std=config['std']),
])

dir_tiles = r'G:\TCGA-BRCA\data\extracted_tiles_front_20x'
output_dir = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2'
os.makedirs(output_dir, exist_ok=True)

all_patients = sorted([d for d in os.listdir(dir_tiles) if os.path.isdir(os.path.join(dir_tiles, d))])
existing = set(f.replace('.npy', '') for f in os.listdir(output_dir) if f.endswith('.npy'))
todo = [d for d in all_patients if d not in existing]

# Count tiles per patient and sort by size
patient_sizes = []
for sid in todo:
    tile_path = os.path.join(dir_tiles, sid)
    n = len([f for f in os.listdir(tile_path) if f.lower().endswith(('.jpeg','.jpg','.png','.tif'))])
    patient_sizes.append((sid, n))

# Sort by tile count (smallest first)
patient_sizes.sort(key=lambda x: x[1])

small = [(s,n) for s,n in patient_sizes if n <= MAX_TILES]
large = [(s,n) for s,n in patient_sizes if n > MAX_TILES]

print(f'Remaining: {len(todo)} patients', flush=True)
print(f'Small (≤{MAX_TILES} tiles): {len(small)} patients', flush=True)
print(f'Large (>{MAX_TILES} tiles): {len(large)} patients — {", ".join(s for s,n in large[:5])}...', flush=True)
if large:
    print(f'  Largest: {large[-1][0]} ({large[-1][1]} tiles)', flush=True)

t_total = time.time()
n_done = 0

for i, (sid, n_tiles) in enumerate(small):
    tile_path = os.path.join(dir_tiles, sid)
    out_path = os.path.join(output_dir, sid + '.npy')
    
    t0 = time.time()
    try:
        emb = extract_embeddings(model, 'phikon-v2', tile_path, transform, 32, model.device)
        if emb is not None:
            np.save(out_path, emb)
            n_done += 1
            elapsed = time.time() - t0
            total_elapsed = time.time() - t_total
            rate = n_done / total_elapsed if total_elapsed > 0 else 0
            remaining = len(small) - n_done
            eta = remaining / rate / 60 if rate > 0 else 0
            print(f'[{i+1}/{len(small)}] {sid} ({n_tiles} tiles): {emb.shape}, '
                  f'{elapsed:.0f}s, done={n_done+len(existing)}/200, ETA={eta:.0f}m', flush=True)
    except Exception as e:
        print(f'[{i+1}/{len(small)}] {sid}: ERROR - {e}', flush=True)

total = time.time() - t_total
done_total = len(glob.glob(os.path.join(output_dir, '*.npy')))
print(f'\nSmall batch: {n_done} patients in {total/60:.1f}m', flush=True)
print(f'Total progress: {done_total}/200', flush=True)
print(f'Still remaining (large): {len(large)} patients', flush=True)
