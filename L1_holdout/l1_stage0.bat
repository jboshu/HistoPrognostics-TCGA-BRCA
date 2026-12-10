@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 Stage0 - prepare holdout clinical data
cd /d E:\work\HistoPrognostics-main\L1_holdout
echo ================================================================
echo  L1 Stage0: select slides + download/parse clinical XML
echo             + merge Liu DFI/PFI endpoints   (idempotent)
echo ================================================================
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u l1_stage0_prepare.py
set RC=%errorlevel%
echo.
echo ================================================================
echo  Stage0 finished (returncode=%RC%)
echo ================================================================
pause
exit /b %RC%
