@echo off
set HF_ENDPOINT=https://hf-mirror.com
set HIP_VISIBLE_DEVICES=0

cd /d E:\work\HistoPrognostics-main\contrastive

echo === Starting Phikon extraction (1 patient remaining) ===
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u extract_foundation_embeddings.py --model phikon --dir_tiles G:/TCGA-BRCA/data/extracted_tiles_front_20x --batch_size 64 2>&1 | tee phikon_extract.log

echo.
echo === Phikon extraction complete ===
echo === Starting Phikon-v2 extraction (127 patients remaining) ===
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u extract_foundation_embeddings.py --model phikon-v2 --local_weights E:/work/HistoPrognostics-main/contrastive/models/phikon-v2_model.safetensors --dir_tiles G:/TCGA-BRCA/data/extracted_tiles_front_20x --batch_size 32 2>&1 | tee phikonv2_extract.log

echo.
echo === All extractions complete ===
pause
