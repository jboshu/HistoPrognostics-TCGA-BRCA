@echo off
echo ================================================================
echo TCGA-BRCA 600-patient download (resume partial files)
echo ================================================================

set GDC=E:\work\HistoPrognostics-main\gdc-client.exe
set MANIFEST_SVS=K:\TCGA-BRCA\gdc_manifest_600more.txt
set MANIFEST_XML=K:\TCGA-BRCA\gdc_manifest_600more_xml.txt
set DOWNLOAD_DIR=F:\data\raw_slides

if not exist "%DOWNLOAD_DIR%" mkdir "%DOWNLOAD_DIR%"
if not exist F:\data\temp mkdir F:\data\temp
set TEMP=F:\data\temp
set TMP=F:\data\temp

if not exist "%GDC%" (
    echo [ERROR] gdc-client.exe not found
    pause
    exit /b 1
)
if not exist "%MANIFEST_SVS%" (
    echo [ERROR] Manifest not found. Is G: drive connected?
    pause
    exit /b 1
)

REM ============================================================
REM Step 0: Clear stale download logs so gdc-client re-checks
REM every file. Complete .svs will pass MD5 check and be skipped.
REM .partial files will be properly resumed.
REM ============================================================
echo.
echo [0/2] Clearing stale download state (logs dirs)...
for /d %%D in ("%DOWNLOAD_DIR%\*") do (
    if exist "%%D\logs" (
        rmdir /s /q "%%D\logs"
    )
)
echo     Done.

:DOWNLOAD_SVS
echo.
echo [1/2] Downloading SVS slides (6 parallel, auto-resume)...
echo.
"%GDC%" download -n 6 --no-annotations --no-related-files --retry-amount 10 --wait-time 30 -m "%MANIFEST_SVS%" -d "%DOWNLOAD_DIR%"

if %errorlevel% neq 0 (
    echo.
    echo [WARN] Download interrupted (code %errorlevel%).
    echo Clearing logs and retrying in 30s... (Ctrl+C to cancel)
    timeout /t 30
    for /d %%D in ("%DOWNLOAD_DIR%\*") do (
        if exist "%%D\logs" rmdir /s /q "%%D\logs"
    )
    goto :DOWNLOAD_SVS
)

echo.
echo [2/2] Downloading clinical XML (4 parallel)...
"%GDC%" download -n 4 --no-annotations --no-related-files --retry-amount 10 --wait-time 30 -m "%MANIFEST_XML%" -d "%DOWNLOAD_DIR%"

echo.
echo ================================================================
echo All downloads complete!
echo Verify: dir /s /b "%DOWNLOAD_DIR%\*.partial" should return nothing
echo ================================================================
pause
