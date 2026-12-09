@echo off
rem Windows : double-cliquer pour demarrer l'application (Python 3.10+ requis).
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
set PY=
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python 3.10 ou plus recent est introuvable.
  echo Installez-le depuis https://www.python.org/downloads/windows/
  echo en cochant la case "Add python.exe to PATH", puis relancez Lancer.bat.
  start "" https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
%PY% lancer.py %*
if errorlevel 1 pause
