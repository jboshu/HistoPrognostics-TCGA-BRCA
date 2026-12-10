@echo off
REM ================================================================
REM Step 1: Download 200-patient SVS + clinical XML from GDC
REM IMPORTANT: TEMP must be on same drive as download dir (WinError 17 fix)
REM ================================================================
echo ================================================================
echo TCGA-BRCA 200-patient data download
echo ================================================================
cd /d D:\work\HistoPrognostics-main

REM Fix: gdc-client fails with WinError 17 when TEMP is on different drive
if not exist E:\TCGA-BRCA\temp mkdir E:\TCGA-BRCA\temp
set TEMP=E:\TCGA-BRCA\temp
set TMP=E:\TCGA-BRCA\temp

echo.
echo [1/2] Downloading SVS slides (~181 GB)...
echo This will take several hours depending on network speed.
echo gdc-client will skip already-completed files.
echo.
.\gdc-client.exe download -m E:\TCGA-BRCA\gdc_manifest_200patients.txt -d E:\TCGA-BRCA\data\raw_slides

if %errorlevel% neq 0 (
    echo [ERROR] SVS download failed. You can retry - gdc-client skips completed files.
    pause
    exit /b 1
)

echo.
echo [2/2] Downloading clinical XML (~35 MB)...
.\gdc-client.exe download -m E:\TCGA-BRCA\gdc_manifest_clinical_xml.txt -d E:\TCGA-BRCA\data\raw_slides

if %errorlevel% neq 0 (
    echo [WARN] Some clinical XML downloads may have failed.
    echo This is not critical - pipeline can proceed with available data.
)

echo.
echo ================================================================
echo Download complete!
echo Next: Run scripts\step2_preprocess.bat
echo ================================================================
pause
