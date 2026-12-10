"""Robust extraction launcher - imports functions directly instead of exec."""
import os, sys, time, traceback, json, glob, logging

# Set env BEFORE any imports
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
os.environ['HIP_VISIBLE_DEVICES'] = '0'

# Setup logging
log_dir = r'E:\work\HistoPrognostics-main\contrastive'
log_file = os.path.join(log_dir, 'extraction.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='w', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)
sys.stdout.reconfigure(line_buffering=True)

# Add script directory to path
sys.path.insert(0, r'E:\work\HistoPrognostics-main\contrastive')

# Import the extraction functions
from extract_foundation_embeddings import load_model, extract_embeddings, TileDataset, MODEL_CONFIGS

import numpy as np
import torch
from torchvision import transforms

def run_extraction(model_name, dir_tiles, output_dir, local_weights=None, batch_size=None):
    """Run embedding extraction for all patients."""
    config = MODEL_CONFIGS[model_name]
    batch_size = batch_size or config['batch_size']
    
    logger.info(f"Model: {model_name} ({config['embed_dim']}-dim)")
    logger.info(f"Tiles: {dir_tiles}")
    logger.info(f"Output: {output_dir}")
    logger.info(f"Batch size: {batch_size}")
    
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    logger.info(f"Device: {device}")
    
    # Load model
    logger.info("Loading model...")
    model, embed_dim = load_model(model_name, local_weights=local_weights)
    model = model.to(device)
    model.eval()
    logger.info(f"Model loaded (embed_dim={embed_dim})")
    
    # Setup transforms
    transform = transforms.Compose([
        transforms.Resize(config['img_size']),
        transforms.CenterCrop(config['img_size']),
        transforms.ToTensor(),
        transforms.Normalize(mean=config['mean'], std=config['std']),
    ])
    
    # Get patient directories
    patient_dirs = sorted([
        d for d in os.listdir(dir_tiles)
        if os.path.isdir(os.path.join(dir_tiles, d))
    ])
    logger.info(f"Found {len(patient_dirs)} patient directories")
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Resume support
    existing = set(f.replace('.npy', '') for f in os.listdir(output_dir) if f.endswith('.npy'))
    todo = [d for d in patient_dirs if d not in existing]
    logger.info(f"To process: {len(todo)} patients ({len(existing)} already done)")
    
    if len(todo) == 0:
        logger.info("Nothing to do!")
        return
    
    # Extract
    t_start = time.time()
    n_processed = 0
    n_failed = 0
    
    for i, sid in enumerate(todo):
        tile_path = os.path.join(dir_tiles, sid)
        out_path = os.path.join(output_dir, sid + '.npy')
        
        try:
            embeddings = extract_embeddings(
                model, model_name, tile_path, transform, batch_size, device
            )
            if embeddings is not None and embeddings.shape[0] > 0:
                np.save(out_path, embeddings)
                n_processed += 1
                elapsed = time.time() - t_start
                eta = elapsed / max(n_processed, 1) * (len(todo) - n_processed)
                logger.info(f"[{i+1}/{len(todo)}] {sid}: {embeddings.shape[0]} tiles, "
                          f"shape={embeddings.shape}, "
                          f"elapsed={elapsed/60:.1f}m, ETA={eta/60:.1f}m")
            else:
                n_failed += 1
                logger.info(f"[{i+1}/{len(todo)}] {sid}: SKIPPED (no tiles)")
        except Exception as e:
            n_failed += 1
            logger.error(f"[{i+1}/{len(todo)}] {sid}: FAILED - {e}")
            logger.error(traceback.format_exc())
    
    total_time = time.time() - t_start
    logger.info(f"\nDone! {n_processed} patients in {total_time/60:.1f} minutes")
    if n_failed:
        logger.info(f"Failed/Skipped: {n_failed}")
    
    # Write metadata
    meta = {
        'model': model_name, 'embed_dim': int(embed_dim),
        'n_patients': n_processed, 'n_failed': n_failed,
        'batch_size': batch_size,
    }
    with open(os.path.join(output_dir, 'metadata.json'), 'w') as f:
        json.dump(meta, f, indent=2)


if __name__ == '__main__':
    dir_tiles = 'G:/TCGA-BRCA/data/extracted_tiles_front_20x'
    base_out = r'E:\work\HistoPrognostics-main\contrastive\data'
    
    try:
        # Phase 1: Phikon (1 patient remaining)
        logger.info("=" * 60)
        logger.info("PHASE 1: Phikon (768-dim)")
        logger.info("=" * 60)
        run_extraction('phikon', dir_tiles,
                       os.path.join(base_out, 'embeddings_front_20x_phikon'),
                       batch_size=64)
    except Exception as e:
        logger.error(f"Phikon FAILED: {e}")
        logger.error(traceback.format_exc())
    
    try:
        # Phase 2: Phikon-v2 (127 patients remaining)
        logger.info("=" * 60)
        logger.info("PHASE 2: Phikon-v2 (1024-dim)")
        logger.info("=" * 60)
        run_extraction('phikon-v2', dir_tiles,
                       os.path.join(base_out, 'embeddings_front_20x_phikon-v2'),
                       local_weights=r'E:\work\HistoPrognostics-main\contrastive\models\phikon-v2_model.safetensors',
                       batch_size=32)
    except Exception as e:
        logger.error(f"Phikon-v2 FAILED: {e}")
        logger.error(traceback.format_exc())
    
    logger.info("\n=== ALL DONE ===")
    
    # Final status
    d1 = os.path.join(base_out, 'embeddings_front_20x_phikon')
    d2 = os.path.join(base_out, 'embeddings_front_20x_phikon-v2')
    n1 = len(glob.glob(os.path.join(d1, '*.npy')))
    n2 = len(glob.glob(os.path.join(d2, '*.npy')))
    
    status = f"Completed: {time.strftime('%Y-%m-%d %H:%M:%S')}\nPhikon: {n1}/200\nPhikon-v2: {n2}/200\n"
    with open(os.path.join(log_dir, 'extraction_status.txt'), 'w') as f:
        f.write(status)
    logger.info(status)
