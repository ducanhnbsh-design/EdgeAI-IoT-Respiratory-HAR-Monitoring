@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Chay setup_windows.bat truoc.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" train_model.py %*
if errorlevel 1 goto fail
".venv\Scripts\python.exe" train_har4.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" export_rx_ml501.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" verify_report.py
if errorlevel 1 goto fail
echo HOAN TAT.
pause
exit /b 0
:fail
echo CHUA HOAN TAT. Xem loi phia tren.
pause
exit /b 1
