@echo off
rem abre la version local del arcade. cerrar esta ventana la apaga.
cd /d "%~dp0"
set PY=py -3
where py >nul 2>nul || set PY=python
start "" http://localhost:8940/
%PY% tools\servir.py 8940
pause
