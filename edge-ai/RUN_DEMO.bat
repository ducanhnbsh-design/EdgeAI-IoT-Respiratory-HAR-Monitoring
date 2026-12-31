@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Chay 0_CAI_DAT_WINDOWS.bat truoc.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" run_edgeai.py --mode demo --seconds 360 --fast
set "edgeai_exit=%ERRORLEVEL%"
pause
exit /b %edgeai_exit%
