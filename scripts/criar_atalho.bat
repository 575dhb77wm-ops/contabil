@echo off
REM Cria/Atualiza o atalho "Facilite Contábil" na área de trabalho do usuário atual
REM com o ícone verde-escuro do app.

setlocal

set "PROJETO=%~dp0"
set "BAT=%PROJETO%abrir.bat"
set "ICO=%PROJETO%assets\logo.ico"
set "DESKTOP=%USERPROFILE%\Desktop"
set "LNK=%DESKTOP%\Facilite Contábil.lnk"

REM Cria o atalho via PowerShell (mais confiável que mklink / shortcut)
powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$s = $ws.CreateShortcut('%LNK%');" ^
  "$s.TargetPath = '%BAT%';" ^
  "$s.WorkingDirectory = '%PROJETO%';" ^
  "$s.IconLocation = '%ICO%,0';" ^
  "$s.Description = 'Facilite Contábil - Distribuição de documentos fiscais';" ^
  "$s.WindowStyle = 7;" ^
  "$s.Save();" ^
  "Write-Host 'Atalho criado: %LNK%'"

endlocal