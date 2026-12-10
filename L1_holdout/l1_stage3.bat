@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 Stage3 - inference and external validation
cd /d E:\work\HistoPrognostics-main\L1_holdout
echo ================================================================
echo  L1 Stage3: load 15 internal checkpoints, score holdout, evaluate
echo  AUC / C-index(DFI,PFI) / KM / unpaired DeLong vs internal Test
echo  Needs Stage2 done.
echo ================================================================
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u l1_stage3_evaluate.py
set RC=%errorlevel%
echo.
echo ================================================================
echo  Stage3 finished (returncode=%RC%)
echo  Results: l1_eval_results.json + holdout_predictions.csv + km png
echo ================================================================
pause
exit /b %RC%
