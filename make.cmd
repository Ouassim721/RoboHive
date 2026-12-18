@echo off
rem Equivalent de "make" pour Windows : .\make.cmd <cible>
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv
".venv\Scripts\python.exe" tools\tasks.py %*
exit /b %ERRORLEVEL%
