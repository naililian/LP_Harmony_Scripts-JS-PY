@echo off
REM Customize Toolbars — launcher.
REM   Double-click to open the app. First run creates a local .venv and installs deps.
REM   run.bat build <project.lptb.json> --install "<folder>"   runs the CLI instead.

setlocal
set "HERE=%~dp0"
set "VENV=%HERE%.venv"
set "PY=%VENV%\Scripts\python.exe"
set "PYTHONPATH=%HERE%"

REM --- Find a usable Python 3.9 interpreter (Harmony ships 3.9; PySide6 pin requires it) ---
set "SYSPY="
where py >nul 2>&1 && (
  py -3.9 -c "print(1)" >nul 2>&1 && set "SYSPY=py -3.9"
)
if not defined SYSPY (
  where python >nul 2>&1 && (
    python -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,9) else 1)" >nul 2>&1 && set "SYSPY=python"
  )
)
if not defined SYSPY (
  echo No Python 3.9 installation was found on this PC.
  echo Please install Python 3.9 from https://www.python.org/downloads/release/python-3913/
  echo ^(any 3.9.x build works^) and run this launcher again.
  pause
  exit /b 1
)

REM --- Check the venv exists AND that PySide6 actually imports inside it ---
set "NEED_SETUP=0"
if not exist "%PY%" set "NEED_SETUP=1"
if "%NEED_SETUP%"=="0" (
  "%PY%" -c "import PySide6" >nul 2>&1
  if errorlevel 1 set "NEED_SETUP=1"
)

if "%NEED_SETUP%"=="1" (
  if exist "%VENV%" (
    echo Existing virtual environment looks broken or was built with the wrong Python version. Recreating...
    rmdir /s /q "%VENV%"
  )
  echo Creating a local Python environment ^(first run only^)...
  %SYSPY% -m venv "%VENV%"
  "%PY%" -m pip install --upgrade pip
  "%PY%" -m pip install -r "%HERE%requirements.txt"
)

"%PY%" -m customize_toolbars_builder %*
if errorlevel 1 (
  echo.
  echo Customize Toolbars exited with an error.
  pause
)
endlocal
