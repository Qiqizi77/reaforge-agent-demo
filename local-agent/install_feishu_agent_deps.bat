@echo off
setlocal
cd /d "%~dp0Feishu-to-REAPER-Agent-main"
echo Installing Feishu-to-REAPER Agent dependencies...
python -m pip install -r requirements.txt
echo.
echo Done. If you have not configured the model yet, copy .env.example to .env and fill DEEPSEEK_API_KEY.
pause
