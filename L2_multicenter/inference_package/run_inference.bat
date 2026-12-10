@echo off
REM ================================================================
REM L2 离线推理包 — 一键批量推理入口
REM 用法: 先修改下方三个路径, 再双击运行。
REM ================================================================
cd /d "%~dp0"

REM ---- 需按医院实际修改的三项 ----
set SLIDES_DIR=D:\hospital\slides          REM 切片目录 (每例一个 .svs, 可含 UUID 子目录)
set CLINICAL_CSV=D:\hospital\clinical.csv  REM 临床表 (模板见 templates\clinical_template.csv)
set WORK_DIR=D:\hospital\l2_output         REM 输出目录 (results.csv + 报告 + 缓存)

REM ---- 可选: models=all 或 image,fusion,clinical; device=auto/cpu/cuda ----
set MODELS=all
set DEVICE=auto

REM ---- Python 解释器 (默认用 PATH 中的 python; 如用 conda 请先 activate) ----
set PYTHON_EXE=python

echo ================================================================
echo  HistoPrognostics L2 Offline Inference
echo  slides   : %SLIDES_DIR%
echo  clinical : %CLINICAL_CSV%
echo  output   : %WORK_DIR%
echo ================================================================

%PYTHON_EXE% l2_run.py --slides_dir "%SLIDES_DIR%" --clinical_csv "%CLINICAL_CSV%" --work_dir "%WORK_DIR%" --models %MODELS% --device %DEVICE%

echo.
echo 完成。结果: %WORK_DIR%\results.csv
pause
