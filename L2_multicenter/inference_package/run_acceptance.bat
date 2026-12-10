@echo off
REM ================================================================
REM L2 一致性验收 (W2 里程碑) — 开发/部署前自检, 非医院端使用
REM 用内部 800 例已提取嵌入复跑打分, 与已知分数逐折比对 (容差 1e-4)。
REM 依赖本开发机上的参考文件路径 (见 l2_acceptance.py 顶部)。
REM ================================================================
cd /d "%~dp0"

set PYTHON_EXE=python
set DEVICE=auto

echo ================================================================
echo  L2 Consistency Acceptance (Stage A)
echo ================================================================
%PYTHON_EXE% l2_acceptance.py --device %DEVICE%
set RC=%errorlevel%

if %RC%==0 (
  echo.
  echo [PASS] 一致性验收通过。
) else (
  echo.
  echo [FAIL] 一致性验收未通过, 请检查 acceptance\stage_a_results.csv
)
pause
exit /b %RC%
