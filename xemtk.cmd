@echo off
if "%~1"=="1" goto show
if "%~1"=="2" goto show
if "%~1"=="3" goto show
echo Su dung: xemtk 1, xemtk 2 hoac xemtk 3
exit /b 1
:show
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0experiments\xem_thong_ke.ps1" -Dataset dataset_0%~1
