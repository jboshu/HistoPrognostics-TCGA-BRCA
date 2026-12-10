@echo off
REM ================================================================
REM Step 3: Contrastive learning feature extraction (200 patients)
REM Uses absolute paths to E: drive - no tile copying needed
REM ================================================================
echo ================================================================
echo TCGA-BRCA Contrastive Learning (200 patients)
echo ================================================================
cd /d D:\work\HistoPrognostics-main\contrastive
call conda activate histoprogn

echo.
echo [INFO] Running contrastive learning with configs 0, 4, 5
echo [INFO] Tile directory: E:\TCGA-BRCA\data\extracted_tiles_front_20x\
echo [INFO] Output embeddings: E:\TCGA-BRCA\contrastive\data\
echo [INFO] Output models: E:\TCGA-BRCA\contrastive\models\
echo [INFO] Epochs: 15, Batch size: 8
echo.

python main_monoscale.py ^
    --dir_images E:\TCGA-BRCA\data\extracted_tiles_front_20x\ ^
    --clinical_data E:\TCGA-BRCA\clinical_data.xlsx ^
    --patient_split E:\TCGA-BRCA\patient_set_split.xlsx ^
    --models_dir E:\TCGA-BRCA\contrastive\models\ ^
    --data_dir E:\TCGA-BRCA\contrastive\data\ ^
    --configs 0,4,5 ^
    --epochs 15 ^
    --batch_size 8

if %errorlevel% neq 0 (
    echo [ERROR] Contrastive learning failed
    pause
    exit /b 1
)

echo.
echo [INFO] Preparing region files for NMIL...
cd /d D:\work\HistoPrognostics-main
python prepare_region_files.py --tiles_dir E:\TCGA-BRCA\data\extracted_tiles_front_20x --embedding_base_dir E:\TCGA-BRCA\contrastive\data

echo.
echo ================================================================
echo Contrastive learning complete!
echo Embeddings saved to: E:\TCGA-BRCA\contrastive\data\
echo Next: Run scripts\step4_nmil.bat
echo ================================================================
pause
