@echo off
setlocal
cd /d "%~dp0Feishu-to-REAPER-Agent-main\code"
echo Testing packaged Feishu-to-REAPER Agent core...
python main.py -p "请用一句话说明你是谁，以及如何协助游戏音频和 REAPER。" --no-stream
echo.
pause
