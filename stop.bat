@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -Command "$root=(Get-Location).Path; $listener=Get-NetTCPConnection -LocalPort 8360 -State Listen -ErrorAction SilentlyContinue; foreach($item in $listener){$proc=Get-CimInstance Win32_Process -Filter ('ProcessId='+$item.OwningProcess); if($proc.CommandLine -like '*uvicorn*main:app*8360*' -and ($proc.CommandLine.Contains($root) -or (Get-CimInstance Win32_Process -Filter ('ProcessId='+$proc.ParentProcessId)).ExecutablePath -eq ($root+'\env\Scripts\python.exe'))){Stop-Process -Id $proc.ProcessId}else{exit 2}}"
if errorlevel 1 exit /b 1
env\Scripts\python local.py stop
