@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title L1 monitor dashboard
cd /d E:\work\HistoPrognostics-main\L1_holdout
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u l1_status.py
echo.
pause
