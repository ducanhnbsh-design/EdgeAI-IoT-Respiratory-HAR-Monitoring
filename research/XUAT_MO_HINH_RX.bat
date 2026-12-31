@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Chay setup_windows.bat truoc.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" export_rx_ml501.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" tests\verify_rx_ml501.py
if errorlevel 1 goto fail
echo DA XUAT. Doc reports\verification_rx_ml501.json. Verify va Upload bang Arduino IDE.
pause
exit /b 0
:fail
echo CHUA HOAN TAT. Xem loi phia tren.
pause
exit /b 1
