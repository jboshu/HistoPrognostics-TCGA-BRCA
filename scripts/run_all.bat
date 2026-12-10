@echo off
REM ================================================================
REM Master pipeline: Run ALL steps sequentially
REM TCGA-BRCA 200-patient end-to-end experiment
REM ================================================================
echo ================================================================
echo TCGA-BRCA 200-patient FULL PIPELINE
echo This will take several days. Safe to run overnight.
echo ================================================================
cd /d D:\work\HistoPrognostics-main
call conda activate histoprogn

echo.
echo ============ STEP 1: Download data ============
call scripts\step1_download.bat
if %errorlevel% neq 0 (echo [ABORT] Download failed && exit /b 1)

echo.
echo ============ STEP 2: Preprocessing ============
call scripts\step2_preprocess.bat
if %errorlevel% neq 0 (echo [ABORT] Preprocessing failed && exit /b 1)

echo.
echo ============ STEP 3: Contrastive learning ============
call scripts\step3_contrastive.bat
if %errorlevel% neq 0 (echo [ABORT] Contrastive learning failed && exit /b 1)

echo.
echo ============ STEP 4: NMIL classification ============
call scripts\step4_nmil.bat
if %errorlevel% neq 0 (echo [ABORT] NMIL failed && exit /b 1)

echo.
echo ================================================================
echo ALL STEPS COMPLETE!
echo Results: E:\TCGA-BRCA\mil\results\
echo ================================================================
pause
