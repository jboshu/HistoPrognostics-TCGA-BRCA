@echo off
echo ================================================================
echo TCGA-BRCA 600-patient tile extraction
echo Output: G:\TCGA-BRCA\data\extracted_tiles_front_20x\
echo ================================================================

set PYTHON=C:\Python313\python.exe
set SCRIPT=E:\work\HistoPrognostics-main\preprocess_wsi.py
set LABEL_SCRIPT=E:\work\HistoPrognostics-main\propagate_labels.py
set WSI_DIR=F:\data\raw_slides
set OUTPUT_DIR=K:\data\extracted_tiles_front_20x
set CLINICAL_DATA=K:\TCGA-BRCA\clinical_data_800.xlsx

echo.
echo Source: %WSI_DIR%
echo Output: %OUTPUT_DIR%
echo Parameters: front face, 20x, 512px, 4 regions
echo.

echo [1/2] Extracting tiles from 600 patients...
"%PYTHON%" "%SCRIPT%" --wsi_dir "%WSI_DIR%" --output_dir "%OUTPUT_DIR%" --roi_strategy front --magnification 20x --tile_size 512 --file_format svs --n_regions 4 --skip_existing

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Tile extraction failed with code %errorlevel%
    pause
    exit /b 1
)

echo.
echo [2/2] Propagating tile-level labels (Grade)...
"%PYTHON%" "%LABEL_SCRIPT%" --tiles_dir "%OUTPUT_DIR%" --clinical_data "%CLINICAL_DATA%" --label_col Grade

echo.
echo ================================================================
echo Tile extraction complete!
echo Total patients in output dir:
dir /b /ad "%OUTPUT_DIR%\TCGA-*" 2>nul | find /c /v ""
echo ================================================================
pause
