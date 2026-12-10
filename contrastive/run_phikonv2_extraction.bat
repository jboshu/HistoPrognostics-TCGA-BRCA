@echo off
title Phikon-v2 Embedding Extraction
set HF_ENDPOINT=https://hf-mirror.com
set HIP_VISIBLE_DEVICES=0

echo ============================================
echo  Phikon-v2 Embedding Extraction
echo  126 patients remaining (74/200 done)
echo  Estimated: ~8 hours total
echo ============================================
echo.

cd /d E:\work\HistoPrognostics-main\contrastive

E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u extract_foundation_embeddings.py ^
    --model phikon-v2 ^
    --local_weights E:\work\HistoPrognostics-main\contrastive\models\phikon-v2_model.safetensors ^
    --dir_tiles G:\TCGA-BRCA\data\extracted_tiles_front_20x ^
    --batch_size 8

echo.
echo ============================================
echo  Extraction complete!
echo ============================================
pause
