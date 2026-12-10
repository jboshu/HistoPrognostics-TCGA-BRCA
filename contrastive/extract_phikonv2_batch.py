"""Process N patients at a time to avoid timeout kills."""
import os, sys, time, glob
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
os.environ['HIP_VISIBLE_DEVICES'] = '0'

import numpy as np
sys.path.insert(0, r'E:\work\HistoPrognostics-main\contrastive')
from extract_foundation_embeddings import load_model, extract_embeddings, TileDataset, MODEL_CONFIGS
from torchvision import transforms

N_PATIENTS = 1  # Process 1 per run to avoid timeout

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

# Find remaining patients
all_patients = sorted([d for d in os.listdir(dir_tiles) if os.path.isdir(os.path.join(dir_tiles, d))])
existing = set(f.replace('.npy', '') for f in os.listdir(output_dir) if f.endswith('.npy'))
todo = [d for d in all_patients if d not in existing]

print(f'Remaining: {len(todo)} patients, processing {min(N_PATIENTS, len(todo))} this run', flush=True)

batch_todo = todo[:N_PATIENTS]
t_start = time.time()

for i, sid in enumerate(batch_todo):
    tile_path = os.path.join(dir_tiles, sid)
    out_path = os.path.join(output_dir, sid + '.npy')
    
    t0 = time.time()
    try:
        emb = extract_embeddings(model, 'phikon-v2', tile_path, transform, 32, model.device)
        if emb is not None:
            np.save(out_path, emb)
            elapsed = time.time() - t0
            total_elapsed = time.time() - t_start
            print(f'[{i+1}/{len(batch_todo)}] {sid}: {emb.shape}, {elapsed:.1f}s, total={total_elapsed/60:.1f}m', flush=True)
    except Exception as e:
        print(f'[{i+1}/{len(batch_todo)}] {sid}: ERROR - {e}', flush=True)

total = time.time() - t_start
done = len(glob.glob(os.path.join(output_dir, '*.npy')))
print(f'\nBatch done in {total/60:.1f}m. Progress: {done}/200', flush=True)
print(f'Remaining: {200 - done} patients', flush=True)
