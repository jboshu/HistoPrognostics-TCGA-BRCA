@echo off
title L2 Stage B Full-10 Acceptance
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHON_EXE="E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe"

echo ================================================================
echo  L2 Stage B Full-10 Consistency Acceptance
echo  Long GPU job (~1h). DO NOT close this window.
echo  Monitor progress: double-click l2_stageb_status.bat
echo ================================================================

if not exist %PYTHON_EXE% (
  echo [ERROR] Python not found: %PYTHON_EXE%
  goto :end
)

%PYTHON_EXE% -u l2_stageb_full.py
set RC=%errorlevel%
echo.
if %RC%==0 (
  echo DONE. Results: acceptance\stageb_full_results.csv
) else (
  echo FAILED with exit code %RC%. See messages above.
)

:end
echo Press any key to close this window...
pause >nul
