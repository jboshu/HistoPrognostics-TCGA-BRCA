@echo off
title Phikon-v2 Extraction (80/200, resuming...)
set HF_ENDPOINT=https://hf-mirror.com
set HIP_VISIBLE_DEVICES=0

echo ============================================
echo  Phikon-v2 Embedding Extraction (Resume)
echo  Current: 80/200, 120 patients remaining
echo ============================================
echo.

cd /d E:\work\HistoPrognostics-main\contrastive

:LOOP
echo [%date% %time%] Starting extraction batch...
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u extract_foundation_embeddings.py ^
    --model phikon-v2 ^
    --local_weights E:\work\HistoPrognostics-main\contrastive\models\phikon-v2_model.safetensors ^
    --dir_tiles G:\TCGA-BRCA\data\extracted_tiles_front_20x ^
    --batch_size 8

if %ERRORLEVEL% EQU 0 (
    echo.
    echo [%date% %time%] Extraction completed successfully!
    goto DONE
) else (
    echo.
    echo [%date% %time%] Process exited with code %ERRORLEVEL%, restarting in 5 seconds...
    echo Check if a patient has corrupt tiles causing the crash.
    timeout /t 5 /nobreak >nul
    goto LOOP
)

:DONE
echo.
echo ============================================
echo  Extraction Complete! Starting Phase A Training...
echo ============================================
echo.

cd /d G:\TCGA-BRCA\mil
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u run_phaseA_experiments.py

echo.
echo ============================================
echo  All Done!
echo ============================================
pause
