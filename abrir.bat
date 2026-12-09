@echo off
REM Facilite Contábil — atalho principal
REM Este .bat inicia a GUI. O ícone do app é definido via o atalho .lnk
REM criado em scripts/criar_atalho.bat (ícone verde-escuro com "C").
cd /d "%~dp0"
".venv\Scripts\pythonw.exe" app.py