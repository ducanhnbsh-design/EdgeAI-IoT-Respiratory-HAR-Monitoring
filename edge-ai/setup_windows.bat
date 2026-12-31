@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 windows_setup.py install
goto finish
:python
python windows_setup.py install
:finish
set "edgeai_exit=%ERRORLEVEL%"
if not "%edgeai_exit%"=="0" echo Xem loi phia tren. Khong sao chep .venv tu may khac.
pause
exit /b %edgeai_exit%
