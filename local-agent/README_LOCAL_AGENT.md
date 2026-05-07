# Local Feishu-to-REAPER Agent Core

This demo now packages the real local agent project here:

`local-agent/Feishu-to-REAPER-Agent-main`

The browser UI does not run a fake chat brain. When `bridge/start_live_bridge.bat` is running, the bridge calls:

```powershell
python local-agent/Feishu-to-REAPER-Agent-main/code/main.py -p "<your prompt>" --no-stream
```

Then it returns that answer to the Live Agent panel and writes the REAPER command queue for the Lua companion.

Private `.env` files are intentionally not packaged. To enable model-backed answers, copy `Feishu-to-REAPER-Agent-main/.env.example` to `.env` and add your API key/config. Without a working `.env` or dependencies, the bridge will report the exact local Agent startup error instead of pretending.
