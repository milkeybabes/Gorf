@echo off
setlocal
pushd "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -c "import pygame" >nul 2>nul
if errorlevel 1 %PY% -m pip install -r requirements.txt
%PY% run.py %*
if errorlevel 1 pause
popd
