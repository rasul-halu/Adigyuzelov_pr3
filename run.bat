@echo off
rem Запуск в Windows: run.bat asm|vm <аргументы>
chcp 65001 > nul
set PYTHONPATH=%~dp0src
if "%1"=="asm" goto asm
if "%1"=="vm" goto vm
echo Использование: run.bat asm^|vm ^<аргументы^>
exit /b 2
:asm
shift
python -m uvm.assembler %1 %2 %3 %4
exit /b %errorlevel%
:vm
shift
python -m uvm.interpreter %1 %2 %3 %4
exit /b %errorlevel%
