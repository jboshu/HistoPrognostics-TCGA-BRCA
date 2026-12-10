@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 Stage1 - tile extraction
cd /d E:\work\HistoPrognostics-main\L1_holdout
echo ================================================================
echo  L1 Stage1: preprocess_wsi.py tile extraction (262 holdout WSI)
echo  Output : K:\data\extracted_tiles_holdout_20x
echo  Params : 20x / 512px / n_regions=4 / roi=front (same as internal)
echo  Resumable (--skip_existing). Live progress here + l1_status.bat
echo ================================================================
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u l1_stage1_tiles.py
set RC=%errorlevel%
echo.
echo ================================================================
echo  Stage1 finished (returncode=%RC%)
echo ================================================================
pause
exit /b %RC%
