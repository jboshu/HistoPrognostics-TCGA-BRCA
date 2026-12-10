@echo off
REM Retry clinical XML download (if it failed due to SSL/network issues)
cd /d D:\work\HistoPrognostics-main
echo Retrying clinical XML download (~35 MB)...
.\gdc-client.exe download -m E:\TCGA-BRCA\gdc_manifest_clinical_xml.txt -d E:\TCGA-BRCA\data\raw_slides
echo Done.
pause
