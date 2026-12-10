@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 - Redownload corrupted slide TCGA-E9-A1NF
cd /d E:\work\HistoPrognostics-main\L1_holdout
echo ================================================================
echo  Re-download corrupted slide TCGA-E9-A1NF (778 MB)
echo  md5-verified, atomic replace, then openslide check.
echo  After success: double-click l1_run_all.bat to finish this case
echo  (all stages auto-skip already-done patients).
echo ================================================================
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u l1_redownload_a1nf.py
set RC=%errorlevel%
echo.
echo ================================================================
echo  Done (returncode=%RC%)
echo ================================================================
pause
exit /b %RC%
