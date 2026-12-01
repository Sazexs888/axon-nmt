@echo off
chcp 65001 >NUL
cd /d "%~dp0"
echo AXON: http://localhost:8080/app/   (close this window to stop)
start "" cmd /c "timeout /t 2 >NUL & start http://localhost:8080/app/"
where py >NUL 2>NUL && (py scripts\serve.py 8080) || (python scripts\serve.py 8080)
pause
