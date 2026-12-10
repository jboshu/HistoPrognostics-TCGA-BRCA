@echo off
REM ================================================================
REM Step 2: Parse clinical data + Extract tiles (direct from raw_slides)
REM No organize step needed - preprocess_wsi.py reads UUID dirs directly
REM ================================================================
echo ================================================================
echo TCGA-BRCA 200-patient preprocessing
echo ================================================================
cd /d D:\work\HistoPrognostics-main
call conda activate histoprogn

echo.
echo [1/3] Parsing clinical XML data...
python parse_tcga_clinical.py --input_dir E:\TCGA-BRCA\data\raw_slides --output E:\TCGA-BRCA\clinical_data.xlsx
if %errorlevel% neq 0 (echo [ERROR] Clinical parsing failed && pause && exit /b 1)

echo.
echo [2/3] Creating patient split...
python organize_and_split.py --raw_dir E:\TCGA-BRCA\data\raw_slides --slide_dir E:\TCGA-BRCA\data\slides --split_output E:\TCGA-BRCA\patient_set_split.xlsx --clinical_data E:\TCGA-BRCA\clinical_data.xlsx --label_col recurrence
if %errorlevel% neq 0 (echo [ERROR] Split failed && pause && exit /b 1)

REM Note: slides/ can be deleted after tile extraction to free ~177 GB

echo.
echo [3/3] Extracting tiles directly from raw_slides (UUID dirs)...
echo This reads raw_slides directly - no separate organize step needed.
echo Tiles saved incrementally - safe to Ctrl+C and resume later.
echo.
python preprocess_wsi.py --wsi_dir E:\TCGA-BRCA\data\raw_slides --output_dir E:\TCGA-BRCA\data\extracted_tiles_front_20x --roi_strategy front --magnification 20x --tile_size 512 --file_format svs --n_regions 4
if %errorlevel% neq 0 (echo [ERROR] Tile extraction failed && pause && exit /b 1)

echo.
echo [CLEANUP] Deleting redundant slides/ directory to free ~177 GB...
rmdir /S /Q E:\TCGA-BRCA\data\slides

echo.
echo [EXTRA] Propagating tile-level labels...
python propagate_labels.py --tiles_dir E:\TCGA-BRCA\data\extracted_tiles_front_20x --clinical_data E:\TCGA-BRCA\clinical_data.xlsx --label_col Grade

echo.
echo ================================================================
echo Preprocessing complete!
echo Next: Run scripts\step3_contrastive.bat
echo ================================================================
pause
