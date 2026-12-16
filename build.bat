@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Checking build dependencies...
python -m pip install -r requirements-build.txt >nul 2>&1

echo [2/3] Building WordTranslator.exe with PyInstaller...
rem 把当前 Python 环境（含 Anaconda Library\bin 下的 Qt*_conda.dll 等）加入 PATH，便于 PyInstaller 解析依赖
for /f "delims=" %%i in ('python -c "import sys; print(sys.prefix)"') do set "PY_PREFIX=%%i"
set "PATH=%PY_PREFIX%\Library\bin;%PY_PREFIX%\Library\usr\bin;%PY_PREFIX%\Scripts;%PY_PREFIX%;%PATH%"
python -m PyInstaller --noconfirm --clean --windowed --name WordTranslator ^
  --icon "assets\app.ico" ^
  --add-data "app\web;app\web" ^
  --add-data "%PY_PREFIX%\Library\ssl\cacert.pem;Library\ssl" ^
  --collect-submodules pynput ^
  --hidden-import pynput.keyboard._win32 ^
  --hidden-import pynput.mouse._win32 ^
  --exclude-module matplotlib ^
  --exclude-module numpy ^
  --exclude-module pandas ^
  --exclude-module scipy ^
  --exclude-module PIL ^
  --exclude-module jinja2 ^
  --exclude-module tkinter ^
  --exclude-module IPython ^
  --exclude-module jupyter ^
  --exclude-module notebook ^
  --exclude-module sklearn ^
  --exclude-module sympy ^
  --exclude-module torch ^
  --exclude-module tensorflow ^
  --exclude-module cv2 ^
  --exclude-module numba ^
  --exclude-module plotly ^
  --exclude-module seaborn ^
  --exclude-module wx ^
  --exclude-module PySide6 ^
  --exclude-module PyQt6 ^
  --exclude-module qiskit ^
  --exclude-module sqlalchemy ^
  --exclude-module sounddevice ^
  --exclude-module pyaudio ^
  main.py

if errorlevel 1 (
  echo Build failed.
  exit /b 1
)

echo [3/3] Patching missing runtime DLLs...
python scripts\patch_build_dlls.py
if errorlevel 1 (
  echo DLL patch step failed.
  exit /b 1
)

echo.
echo Build finished: dist\WordTranslator\WordTranslator.exe
echo Distribute the whole dist\WordTranslator folder.
endlocal
