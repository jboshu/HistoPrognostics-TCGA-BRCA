@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 Stage2 - Phikon-v2 embeddings (GPU)
cd /d E:\work\HistoPrognostics-main\L1_holdout
echo ================================================================
echo  L1 Stage2: Phikon-v2 embedding extraction (RX 7900 XTX / ROCm)
echo  Input  : K:\data\extracted_tiles_holdout_20x
echo  Output : contrastive\data\embeddings_holdout_20x_phikon-v2
echo  Needs Stage1 done. Resumable. Progress = .npy count
echo ================================================================
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u l1_stage2_embeddings.py
set RC=%errorlevel%
echo.
echo ================================================================
echo  Stage2 finished (returncode=%RC%)
echo ================================================================
pause
exit /b %RC%
