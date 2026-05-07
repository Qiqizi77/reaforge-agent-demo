# Feishu-to-REAPER Agent Project Map

Local project path:

`D:\7_DesignerSoftware\Feishu-to-REAPER-Agent-main`

## What This Agent Is

The project is a local game-audio assistant that combines:

- CLI conversation mode.
- Optional Feishu webhook mode.
- RAG knowledge from `data/` and `vector_db/`.
- DeepSeek-compatible chat completion via `code/services/llm_service.py`.
- Multi-turn conversation memory via `code/services/conversation_service.py`.
- REAPER control via natural-language tools, Lua bridge, and `listen.lua`.

## Important Files

- `code/main.py`: root runtime entry inside the code directory.
- `code/cli/main.py`: CLI argument parsing, REPL and single-query modes.
- `code/engine/query_engine.py`: service wiring and public `query(...)` API.
- `code/core/query_loop.py`: permission check, tool invocation, RAG, LLM response flow.
- `code/context/context_manager.py`: loads `custom_rules.md` as the system prompt.
- `custom_rules.md`: runtime personality and answer rules.
- `code/tools/reaper/control_reaper.py`: direct REAPER command tool.
- `code/tools/reaper/execute_reaper_lua.py`: safe Lua execution tool.
- `code/integrations/reaper_controller/reaper_bridge.py`: REAPER bridge behavior.
- `code/scripts/listen.lua`: REAPER-side listener script.
- `.trae/skills/audio-workstation-control/SKILL.md`: project-local skill metadata.

## Useful Checks

From `D:\7_DesignerSoftware\Feishu-to-REAPER-Agent-main`:

```powershell
python -m compileall code
python code/main.py --help
python code/main.py -p "帮我判断一段脚步声为什么没冲击力" --no-stream
```

The final command may require `DEEPSEEK_API_KEY` and installed dependencies.
