@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title L3 missing slide download (44 test cases, ~40-90 GB)
echo ============================================================
echo  L3 reader study: download 44 missing diagnostic SVS from GDC
echo  Destination: F:\data\raw_slides_200test
echo  Keep this console open; do NOT let the PC sleep.
echo ============================================================
"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe" -u "E:\work\HistoPrognostics-main\L3_reader_study\l3_download_missing_slides.py"
echo.
echo Done. Re-run l3_prepare_reader_study.py to rebuild the case list.
pause
