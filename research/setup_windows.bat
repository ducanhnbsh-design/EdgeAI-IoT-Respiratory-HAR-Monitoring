@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
set "RR_PY_CMD="
where py >nul 2>nul
if errorlevel 1 goto fallback
for %%V in (3.12 3.13 3.11) do (
  if not defined RR_PY_CMD (
    py -%%V -c "import sys" >nul 2>nul
    if not errorlevel 1 set "RR_PY_CMD=py -%%V"
  )
)
:fallback
if defined RR_PY_CMD goto create
python -c "import sys;sys.exit(0 if sys.maxsize>2**32 and (3,11)<=sys.version_info[:2]<=(3,13) else 1)" >nul 2>nul
if errorlevel 1 goto fail
set "RR_PY_CMD=python"
:create
%RR_PY_CMD% -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -c "import sys;sys.exit(0 if sys.maxsize>2**32 and (3,11)<=sys.version_info[:2]<=(3,13) else 1)"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo DA CAI XONG. Mo Phan_Tich_Nhip_Tho_Tai_Bien.ipynb trong VS Code.
echo Select Kernel: chon Python trong .venv, sau do Run All.
pause
exit /b 0
:fail
echo CAI DAT CHUA HOAN TAT. Can Python 64-bit 3.11, 3.12 hoac 3.13.
echo Neu .venv cu dung Python khac, doi ten thu muc .venv roi chay lai setup.
echo Xem thong bao loi phia tren.
pause
exit /b 1
