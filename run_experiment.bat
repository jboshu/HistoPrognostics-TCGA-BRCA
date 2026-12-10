@echo off
REM ================================================================
REM TCGA-BRCA 验证实验一键运行脚本（Windows）
REM 请在 histoprogn conda 环境中运行
REM ================================================================

echo ================================================================
echo TCGA-BRCA HistoPrognostics 验证实验
echo ================================================================
cd /d D:\work\HistoPrognostics-main

echo.
echo [Step 1/7] 整理 SVS 文件 + 创建患者划分...
python organize_and_split.py --raw_dir data\raw_slides --slide_dir data\slides --split_output patient_set_split.xlsx --clinical_data clinical_data.xlsx --label_col recurrence
if %errorlevel% neq 0 (echo [ERROR] Step 1 失败 && pause && exit /b 1)

echo.
echo [Step 2/7] 解析临床数据...
python parse_tcga_clinical.py --input_dir data\raw_slides --output clinical_data.xlsx
if %errorlevel% neq 0 (echo [ERROR] Step 2 失败 && pause && exit /b 1)

echo.
echo [Step 3/7] ROI 分割与瓦片提取（单尺度 20x）...
python preprocess_wsi.py --wsi_dir data\slides --output_dir data\extracted_tiles_front_20x --roi_strategy front --magnification 20x --tile_size 512 --file_format svs --n_regions 4
if %errorlevel% neq 0 (echo [ERROR] Step 3 失败 && pause && exit /b 1)

echo.
echo [Step 4/7] 传播 tile 级标签...
python propagate_labels.py --tiles_dir data\extracted_tiles_front_20x --clinical_data clinical_data.xlsx --label_col Grade

echo.
echo [Step 5/7] 准备对比学习输入目录...
if not exist contrastive\extracted_tiles_front_20x (
    xcopy /E /I /Y data\extracted_tiles_front_20x contrastive\extracted_tiles_front_20x
)
copy /Y clinical_data.xlsx contrastive\clinical_data.xlsx
copy /Y patient_set_split.xlsx contrastive\patient_set_split.xlsx
if not exist contrastive\models mkdir contrastive\models
if not exist contrastive\data mkdir contrastive\data

echo.
echo [Step 6/7] 对比学习特征提取...
echo [注意] 运行前请确保已修复 main_monoscale.py 中的投影头维度（3072→1024）
cd contrastive
python main_monoscale.py
if %errorlevel% neq 0 (echo [ERROR] Step 6 失败 && pause && exit /b 1)

echo.
echo [Step 7/7] 准备区域文件并运行 NMIL...
cd ..
python prepare_region_files.py --tiles_dir data\extracted_tiles_front_20x --embedding_base_dir contrastive\data

copy /Y clinical_data.xlsx mil\clinical_data.xlsx
copy /Y patient_set_split.xlsx mil\patient_set_split.xlsx
if not exist mil\results mkdir mil\results

cd mil
python main_nmil.py --dir_images ..\data\extracted_tiles_front_20x\ --dir_embeddings ..\contrastive\data\embeddings_front_20x_imagenet\ --patient_set_split patient_set_split.xlsx --clinical_dataframe clinical_data.xlsx --dir_results results\ --experiment_name exp01_imagenet --classes "['No_Recurrence','Recurrence']" --clinical_data "['Age','Gender','ER_status']" --only_images True --aggregation attentionMIL --iterations 3 --epochs 200 --max_instances 64 --neurons_1 1024 --neurons_att_1 1024

echo.
echo ================================================================
echo 实验完成！请查看 mil\results\ 目录获取结果
echo ================================================================
pause
