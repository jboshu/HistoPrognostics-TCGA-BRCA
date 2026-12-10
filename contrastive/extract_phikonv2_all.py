"""Run multiple Phikon-v2 extraction batches in one script invocation.
Model loads once, then processes patients one by one.
Each patient saves immediately, so progress is preserved on crash.
"""
import os, sys, time, glob
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
os.environ['HIP_VISIBLE_DEVICES'] = '0'

import numpy as np
sys.path.insert(0, r'E:\work\HistoPrognostics-main\contrastive')
from extract_foundation_embeddings import load_model, extract_embeddings, MODEL_CONFIGS
from torchvision import transforms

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

print(f'Remaining: {len(todo)} patients. Processing all...', flush=True)

t_total = time.time()
n_done = 0
n_fail = 0

for i, sid in enumerate(todo):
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
            rate = n_done / total_elapsed
            remaining = len(todo) - n_done
            eta = remaining / rate / 60 if rate > 0 else 0
            print(f'[{i+1}/{len(todo)}] {sid}: {emb.shape[0]} tiles, {elapsed:.0f}s, '
                  f'progress={n_done+len(existing)}/200, ETA={eta:.0f}m', flush=True)
        else:
            n_fail += 1
            print(f'[{i+1}/{len(todo)}] {sid}: SKIP (no tiles)', flush=True)
    except Exception as e:
        n_fail += 1
        print(f'[{i+1}/{len(todo)}] {sid}: ERROR - {e}', flush=True)

total = time.time() - t_total
done_total = len(glob.glob(os.path.join(output_dir, '*.npy')))
print(f'\nAll done! {n_done} patients in {total/60:.1f}m, {n_fail} failed', flush=True)
print(f'Total progress: {done_total}/200', flush=True)
