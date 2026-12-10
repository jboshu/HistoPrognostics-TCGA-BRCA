@echo off
REM ================================================================
REM Step 4: NMIL Classification (200 patients)
REM ================================================================
echo ================================================================
echo TCGA-BRCA NMIL Classification (200 patients)
echo ================================================================
cd /d D:\work\HistoPrognostics-main\mil
call conda activate histoprogn

REM Copy required files to mil directory
copy /Y E:\TCGA-BRCA\clinical_data.xlsx mil\clinical_data.xlsx
copy /Y E:\TCGA-BRCA\patient_set_split.xlsx mil\patient_set_split.xlsx
if not exist mil\results mkdir mil\results

set TILES=E:\TCGA-BRCA\data\extracted_tiles_front_20x\
set EMB_BASE=E:\TCGA-BRCA\contrastive\data\
set RES=E:\TCGA-BRCA\mil\results\
set ARGS=--patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results %RES% --classes "['No_Recurrence','Recurrence']" --clinical_data "['Age','Gender','ER_status']" --aggregation attentionMIL --iterations 5 --epochs 200 --max_instances 128 --neurons_1 1024 --neurons_att_1 1024

echo.
echo [1/6] Exp 1: ImageNet embeddings + image only (baseline)...
python main_nmil.py --dir_images %TILES% --dir_embeddings %EMB_BASE%embeddings_front_20x_imagenet\ --experiment_name exp01_imagenet_imgonly --only_images True --only_clinical False %ARGS%

echo.
echo [2/6] Exp 2: Unsupervised contrastive + image only...
python main_nmil.py --dir_images %TILES% --dir_embeddings %EMB_BASE%embeddings_front_20x_unsupervised\ --experiment_name exp02_unsupervised_imgonly --only_images True --only_clinical False %ARGS%

echo.
echo [3/6] Exp 3: Weak-supervised contrastive + image only...
python main_nmil.py --dir_images %TILES% --dir_embeddings %EMB_BASE%embeddings_front_20x_bcgweak\ --experiment_name exp03_weak_imgonly --only_images True --only_clinical False %ARGS%

echo.
echo [4/6] Exp 4: Clinical only (baseline)...
python main_nmil.py --dir_images %TILES% --dir_embeddings %EMB_BASE%embeddings_front_20x_imagenet\ --experiment_name exp04_clinical_only --only_images False --only_clinical True %ARGS%

echo.
echo [5/6] Exp 5: Multimodal fusion (image + clinical)...
python main_nmil.py --dir_images %TILES% --dir_embeddings %EMB_BASE%embeddings_front_20x_unsupervised\ --experiment_name exp05_multimodal --only_images False --only_clinical False %ARGS%

echo.
echo [6/6] Exp 6: Mean pooling ablation...
python main_nmil.py --dir_images %TILES% --dir_embeddings %EMB_BASE%embeddings_front_20x_unsupervised\ --experiment_name exp06_mean_pool --only_images True --only_clinical False %ARGS% --aggregation mean

echo.
echo ================================================================
echo All NMIL experiments complete!
echo Results in: E:\TCGA-BRCA\mil\results\
echo ================================================================
pause
