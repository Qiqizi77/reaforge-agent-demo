# ReaForge Live Agent Bridge

## Companion shows Offline but `/health` has REAPER version

If `http://127.0.0.1:8765/health` already shows `reaperVersion` and `project`, the Lua companion is writing heartbeat data. If the page still says `REAPER Companion Offline`, use the fixed scripts in this build:

1. Close the current `start_live_bridge.bat` / PowerShell bridge window.
2. Run `bridge/start_live_bridge.bat` again.
3. In REAPER, load and run `bridge/reaforge_reaper_companion.lua` from the same extracted demo folder.
4. Refresh `/health`. `heartbeatAgeMs` should stay below `8000`, and `reaperConnected` should become `true`.

This build also keeps a compatibility fallback in the Python bridge: if an older Lua script writes REAPER's local timer instead of epoch time, the bridge uses `heartbeat.txt` file modification time to avoid a false Offline state.

这个目录包含“真实 Agent 非模拟模式”的本地桥接组件。

## 组件

- `reaforge_http_bridge.py`：零依赖 Python HTTP bridge，监听 `http://127.0.0.1:8765`。
- `reaforge_reaper_companion.lua`：在 REAPER 内运行的 companion ReaScript，轮询命令并修改 REAPER 项目。
- `start_live_bridge.ps1` / `start_live_bridge.bat`：Windows 启动脚本。
- `runtime/`：运行时自动生成，存放命令、心跳和执行结果。

## 运行步骤

1. 双击 `bridge/start_live_bridge.bat`。
2. 打开 REAPER。
3. 在 REAPER 中选择 `Actions > Show action list... > ReaScript > Load`，加载 `bridge/reaforge_reaper_companion.lua`。
4. 运行这个 ReaScript。REAPER 控制台会输出 `ReaForge Live Agent companion running`。
5. 回到 demo 页面，打开“真实 Agent”区块，点击“检测 Bridge”。
6. 输入自然语言，例如：

```text
给当前脚步素材做 5 个变体，按 FS_Footstep_Stone_Play_## 命名，并在 REAPER 里加 ready region
```

## 支持的自然语言意图

- 脚步/武器/UI/爆炸/环境音效占位素材
- 批量变体生成
- QA marker
- Unity Addressables 交付 region
- Wwise Event / SoundBank / RTPC / Switch 标记
- 轨道整理和分类命名
- 未识别需求会写入 REAPER marker，作为 Agent note

## 注意

这是本地 demo bridge，不上传工程文件。浏览器只访问 `127.0.0.1`，Python bridge 与 REAPER Lua 通过本目录下的 `runtime` 文件交换命令和心跳。
