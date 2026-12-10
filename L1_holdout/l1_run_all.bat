@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 external validation - full pipeline
cd /d E:\work\HistoPrognostics-main\L1_holdout
echo ================================================================
echo  L1 computational external validation - FULL PIPELINE (262 holdout)
echo  Stage1 tiling -> Stage2 Phikon-v2 embedding -> Stage3 evaluate
echo  Every step is resumable (skips finished patients).
echo  NOTE: do NOT run this while a Stage is already running in background.
echo ================================================================
echo.

echo ============ [Stage1] tile extraction ============
call l1_stage1.bat < nul
if %errorlevel% neq 0 ( echo [ABORT] Stage1 failed & pause & exit /b 1 )

echo.
echo ============ [Stage2] Phikon-v2 embedding ============
call l1_stage2.bat < nul
if %errorlevel% neq 0 ( echo [ABORT] Stage2 failed & pause & exit /b 1 )

echo.
echo ============ [Stage3] inference + evaluation ============
call l1_stage3.bat < nul
if %errorlevel% neq 0 ( echo [ABORT] Stage3 failed & pause & exit /b 1 )

echo.
echo ================================================================
echo  L1 pipeline complete. Results: l1_eval_results.json
echo ================================================================
pause
