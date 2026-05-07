---
name: feishu-reaper-agent
description: "Use this skill when the user wants to work with the local Feishu-to-REAPER Agent at D:\\7_DesignerSoftware\\Feishu-to-REAPER-Agent-main: natural game-audio conversation, REAPER control, RAG-backed audio knowledge, Feishu webhook behavior, CLI testing, prompt/persona tuning, or troubleshooting the upgraded agent interface."
---

# Feishu REAPER Agent

Use this skill as the entry point for the user's upgraded local agent, not as a generic web copy description. The project lives at:

`D:\7_DesignerSoftware\Feishu-to-REAPER-Agent-main`

The intended experience is a fluent, humane game-audio collaborator that can talk naturally, remember context, reason about sound design, and control REAPER when the request is clear.

## Core Posture

- Treat the local project as the source of truth. Inspect code, `custom_rules.md`, data files, REAPER bridge files, and logs before claiming behavior.
- Preserve the user's upgraded implementation. Avoid replacing modules wholesale unless a file is clearly broken or the user asks for a rewrite.
- Favor natural conversation over brochure language. The agent should sound like a calm technical-audio partner, not a mechanical feature list.
- Be explicit when action has been taken in REAPER, when only advice was given, and when REAPER/listen.lua is not reachable.
- Do not invent REAPER APIs, Action IDs, plugin availability, bank paths, Feishu settings, model names, or RAG contents.

## Local Architecture

Read `references/project-map.md` when you need a quick map.

- CLI entry: `code/main.py`, routed through `code/cli/main.py`.
- Conversation engine: `code/engine/query_engine.py`.
- Main query loop: `code/core/query_loop.py`.
- Runtime persona/system prompt: `custom_rules.md`.
- LLM wrapper: `code/services/llm_service.py`.
- Conversation memory: `code/services/conversation_service.py`.
- RAG: `code/services/rag_service.py`, `code/services/rag_engine.py`, `data/`, `vector_db/`.
- REAPER tools: `code/tools/reaper/` and `code/integrations/reaper_controller/`.
- REAPER listener: `code/scripts/listen.lua`.
- Project-local Trae skill entry: `.trae/skills/audio-workstation-control/SKILL.md`.

## Workflow

1. Clarify the user's intent from context:
   - Conversation/persona problem: inspect `custom_rules.md` and `context_manager.py`.
   - UI/skill visibility problem: inspect `.codex/skills/.../agents/openai.yaml` and `.trae/skills/.../SKILL.md`.
   - REAPER control problem: inspect tool matching, bridge, listener path, and `listen.lua`.
   - RAG/audio answer quality problem: inspect data files and RAG service behavior.
2. Make the smallest effective change. Keep upgraded logic intact and adjust routing, prompts, metadata, or guardrails before touching core flow.
3. Validate with a local command when possible:
   - `python C:\Users\14370\.codex\skills\.system\skill-creator\scripts\quick_validate.py C:\Users\14370\.codex\skills\feishu-reaper-agent`
   - `python -m compileall code`
   - `python code/main.py -p "short test question" --no-stream`
4. If LLM/API keys, REAPER, or listen.lua are unavailable, say exactly which validation could not run.

## Dialogue Standard

When improving prompts or UI copy, aim for:

- First sentence catches the real intent, not a generic greeting.
- Replies stay specific to game audio, REAPER, or the user's current creative problem.
- Give numbers when they are useful starting points, but do not fabricate precision.
- Use REAPER-native terms and plugins when relevant: ReaEQ, ReaComp, ReaXcomp, ReaVerb, track, item, FX chain, automation, render.
- Ask one concise question only when action would otherwise be risky or ambiguous.
- Refuse destructive REAPER or filesystem operations unless the user explicitly confirms.

## Interface Copy Rules

The interface should describe this as a living creative assistant:

- Good: "A conversational game-audio partner that can work with REAPER."
- Avoid: "enterprise intelligent agent system", "multi-module solution", "AI service platform", or long mechanical capability lists.
- Mention REAPER control, audio diagnosis, RAG knowledge, and Feishu/CLI entry points only where they help the user choose the agent.
