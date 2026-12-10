@echo off
title FULL PIPELINE: Phase A + Phase B (all remaining training)
set HF_ENDPOINT=https://hf-mirror.com
set HIP_VISIBLE_DEVICES=0

echo ============================================
echo  Full Training Pipeline (epoch=60)
echo  Step 1: Phase A (7 exp x 5 folds, ~4-5h)
echo  Step 2: Phase B Phikon-v2 (4 exp x 5 folds, ~3h)
echo  Step 3: Phase B Phikon (4 exp x 5 folds, ~3h)
echo  Total estimated: ~10-11 hours
echo ============================================
echo.

:: Step 1: Phase A (with auto-restart on crash)
echo [%date% %time%] === STEP 1: Phase A Training ===
cd /d G:\TCGA-BRCA\mil
:PHASE_A
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u run_phaseA_experiments.py
if %ERRORLEVEL% NEQ 0 (
    echo [%date% %time%] Phase A crashed (code %ERRORLEVEL%), restarting in 10s...
    timeout /t 10 /nobreak >nul
    goto PHASE_A
)
echo [%date% %time%] Phase A complete!
echo.

:: Step 2: Phase B - Phikon-v2 (with auto-restart)
echo [%date% %time%] === STEP 2: Phase B Phikon-v2 (1024-dim) ===
:PHASE_B_V2
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u run_phaseB_experiments.py ^
    --model phikon-v2 --phaseA_optim
if %ERRORLEVEL% NEQ 0 (
    echo [%date% %time%] Phase B v2 crashed (code %ERRORLEVEL%), restarting in 10s...
    timeout /t 10 /nobreak >nul
    goto PHASE_B_V2
)
echo [%date% %time%] Phase B Phikon-v2 complete!
echo.

:: Step 3: Phase B - Phikon (with auto-restart)
echo [%date% %time%] === STEP 3: Phase B Phikon (768-dim) ===
:PHASE_B_P
E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe -u run_phaseB_experiments.py ^
    --model phikon --phaseA_optim
if %ERRORLEVEL% NEQ 0 (
    echo [%date% %time%] Phase B Phikon crashed (code %ERRORLEVEL%), restarting in 10s...
    timeout /t 10 /nobreak >nul
    goto PHASE_B_P
)
echo [%date% %time%] Phase B Phikon complete!

echo.
echo ============================================
echo  ALL TRAINING COMPLETE!
echo ============================================
echo  Results in:
echo    Phase A:  G:\TCGA-BRCA\mil\results_phaseA\
echo    Phase B:  G:\TCGA-BRCA\mil\results_phaseB\
echo ============================================
pause
