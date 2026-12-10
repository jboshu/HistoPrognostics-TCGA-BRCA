"""Quick progress check for the 200-patient experiment pipeline."""
import os
import glob
import re

E_BASE = r'E:\TCGA-BRCA'

def count_svs():
    """Count downloaded SVS files."""
    svs_files = []
    for root, dirs, files in os.walk(os.path.join(E_BASE, 'data', 'raw_slides')):
        for f in files:
            if f.endswith('.svs'):
                path = os.path.join(root, f)
                size_mb = os.path.getsize(path) / 1e6
                if size_mb > 100:  # >100MB means likely complete
                    svs_files.append((f, size_mb))
    return svs_files

def count_slides():
    """Count organized slides."""
    slides_dir = os.path.join(E_BASE, 'data', 'slides')
    if not os.path.exists(slides_dir):
        return []
    return [f for f in os.listdir(slides_dir) if f.endswith('.svs')]

def count_tiles():
    """Count extracted tiles per patient."""
    tiles_dir = os.path.join(E_BASE, 'data', 'extracted_tiles_front_20x')
    if not os.path.exists(tiles_dir):
        return {}
    result = {}
    for d in sorted(os.listdir(tiles_dir)):
        dp = os.path.join(tiles_dir, d)
        if os.path.isdir(dp):
            tiles = [f for f in os.listdir(dp) if f.endswith('.jpeg')]
            result[d] = len(tiles)
    return result

def count_embeddings():
    """Count generated embeddings."""
    data_dir = os.path.join(E_BASE, 'contrastive', 'data')
    result = {}
    if os.path.exists(data_dir):
        for d in os.listdir(data_dir):
            dp = os.path.join(data_dir, d)
            if os.path.isdir(dp) and d.startswith('embeddings_'):
                npys = [f for f in os.listdir(dp) if f.endswith('.npy')]
                result[d] = len(npys)
    return result

def dir_size_gb(path):
    """Calculate directory size in GB."""
    total = 0
    if os.path.exists(path):
        for root, dirs, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except (FileNotFoundError, OSError):
                    pass
    return total / 1e9

def main():
    print('=' * 65)
    print('TCGA-BRCA 200-patient Experiment Progress')
    print('=' * 65)

    # Step 1: Download
    svs = count_svs()
    total_mb = sum(s for _, s in svs)
    print(f'\n[Step 1] SVS Download:')
    print(f'  Complete SVS files (>100MB): {len(svs)}')
    print(f'  Total size: {total_mb/1000:.1f} GB / ~181 GB target')
    print(f'  Progress: {min(100, total_mb/181000*100):.1f}%')

    # Count unique patients from SVS filenames
    patients = set()
    for f, _ in svs:
        m = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', f)
        if m:
            patients.add(m.group(1))
    print(f'  Unique patients downloaded: {len(patients)} / 200')

    # Step 2: Organized slides
    slides = count_slides()
    print(f'\n[Step 2] Organized Slides:')
    print(f'  SVS files in slides/: {len(slides)}')

    # Step 2: Tiles
    tiles = count_tiles()
    total_tiles = sum(tiles.values())
    print(f'\n[Step 2] Extracted Tiles:')
    print(f'  Patients with tiles: {len(tiles)} / 200')
    print(f'  Total tiles: {total_tiles:,}')
    if tiles:
        avg = total_tiles / len(tiles)
        print(f'  Average tiles/patient: {avg:.0f}')

    # Step 3: Embeddings
    embeddings = count_embeddings()
    print(f'\n[Step 3] Embeddings:')
    if embeddings:
        for name, count in embeddings.items():
            print(f'  {name}: {count} embeddings')
    else:
        print(f'  Not started yet')

    # Step 4: NMIL results
    results_dir = os.path.join(E_BASE, 'mil', 'results')
    if os.path.exists(results_dir):
        exps = [d for d in os.listdir(results_dir) if os.path.isdir(os.path.join(results_dir, d))]
        print(f'\n[Step 4] NMIL Results:')
        print(f'  Completed experiments: {len(exps)}')
        for exp in sorted(exps):
            metrics_file = os.path.join(results_dir, exp, 'method_metrics.txt')
            if os.path.exists(metrics_file):
                with open(metrics_file) as f:
                    print(f'    {exp}: {f.read().strip()[:60]}')
    else:
        print(f'\n[Step 4] NMIL: Not started')

    # Storage
    print(f'\n[Storage]')
    raw_gb = dir_size_gb(os.path.join(E_BASE, 'data', 'raw_slides'))
    tiles_gb = dir_size_gb(os.path.join(E_BASE, 'data', 'extracted_tiles_front_20x'))
    print(f'  Raw slides:     {raw_gb:.1f} GB')
    print(f'  Extracted tiles: {tiles_gb:.1f} GB')
    print(f'  E: drive free:   ~{891 - raw_gb - tiles_gb:.0f} GB remaining')
    print()

if __name__ == '__main__':
    main()
