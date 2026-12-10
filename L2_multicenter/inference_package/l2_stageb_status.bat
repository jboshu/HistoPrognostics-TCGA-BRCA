@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHON_EXE="E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe"
%PYTHON_EXE% -c "import json,os;p='acceptance/stageb_full_progress.json';d=json.load(open(p,encoding='utf-8')) if os.path.exists(p) else {};print(json.dumps(d,ensure_ascii=False,indent=1)) if d else print('progress file not found yet')"
pause
