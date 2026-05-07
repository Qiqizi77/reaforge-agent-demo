#!/usr/bin/env python3
"""Local HTTP bridge for the ReaForge live-agent demo.

Browser -> http://127.0.0.1:8765/command -> runtime/command.txt
REAPER Lua companion polls command.txt, executes ReaScript, then writes
runtime/result.txt and runtime/heartbeat.txt.

The server intentionally uses only Python standard-library modules so the
demo can run on a fresh Windows machine.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
RUNTIME = ROOT / "runtime"
COMMAND_JSON = RUNTIME / "command.json"
COMMAND_TXT = RUNTIME / "command.txt"
HEARTBEAT_TXT = RUNTIME / "heartbeat.txt"
RESULT_TXT = RUNTIME / "result.txt"
PACKAGED_FEISHU_AGENT_DIR = PROJECT_ROOT / "local-agent" / "Feishu-to-REAPER-Agent-main"
EXTERNAL_FEISHU_AGENT_DIR = Path(
    os.environ.get("REAFORGE_AGENT_ROOT", r"D:\7_DesignerSoftware\Feishu-to-REAPER-Agent-main")
)
KNOWLEDGE_CRAWLER_DIR = PROJECT_ROOT / "knowledge-crawler" / "reaper-community-crawler"


def now_ms() -> int:
    return int(time.time() * 1000)


def ensure_runtime() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)


def read_kv(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    data: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line or "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip()
    except OSError:
        return {}
    return data


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def agent_main_path(agent_dir: Path) -> Path:
    return agent_dir / "code" / "main.py"


def candidate_agent_dirs() -> list[Path]:
    candidates: list[Path] = []
    for path in (EXTERNAL_FEISHU_AGENT_DIR, PACKAGED_FEISHU_AGENT_DIR):
        if not any(str(path).lower() == str(existing).lower() for existing in candidates):
            candidates.append(path)
    return candidates


def resolve_feishu_agent_dir() -> Path:
    for agent_dir in candidate_agent_dirs():
        if agent_main_path(agent_dir).exists():
            return agent_dir
    return candidate_agent_dirs()[0]


def feishu_agent_status() -> dict[str, Any]:
    agent_dir = resolve_feishu_agent_dir()
    entry = agent_main_path(agent_dir)
    candidates = [
        {
            "projectDir": str(candidate),
            "entry": str(agent_main_path(candidate)),
            "available": agent_main_path(candidate).exists(),
            "hasEnv": (candidate / ".env").exists(),
        }
        for candidate in candidate_agent_dirs()
    ]
    return {
        "available": entry.exists(),
        "projectDir": str(agent_dir),
        "entry": str(entry),
        "hasEnv": (agent_dir / ".env").exists(),
        "mode": "cli",
        "source": "external" if str(agent_dir).lower() == str(EXTERNAL_FEISHU_AGENT_DIR).lower() else "packaged",
        "candidates": candidates,
    }


def knowledge_crawler_status() -> dict[str, Any]:
    crawler = KNOWLEDGE_CRAWLER_DIR / "crawler.py"
    database = KNOWLEDGE_CRAWLER_DIR / "database.py"
    review = KNOWLEDGE_CRAWLER_DIR / "app_review.py"
    return {
        "available": crawler.exists() and database.exists() and review.exists(),
        "projectDir": str(KNOWLEDGE_CRAWLER_DIR),
        "crawler": str(crawler),
        "database": str(database),
        "reviewApp": str(review),
        "mode": "playwright-sqlite-streamlit",
    }


def clean_agent_output(stdout: str, stderr: str) -> str:
    text = (stdout or "").strip()
    if not text:
        text = (stderr or "").strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text[-6000:] if len(text) > 6000 else text


def run_feishu_agent(prompt: str) -> dict[str, Any]:
    status = feishu_agent_status()
    if not prompt:
        return {"ok": False, "available": status["available"], "answer": "", "message": "No prompt was provided."}
    if not status["available"]:
        return {
            "ok": False,
            "available": False,
            "answer": "",
            "message": "Feishu-to-REAPER Agent was not found. Set REAFORGE_AGENT_ROOT or keep it under local-agent/Feishu-to-REAPER-Agent-main.",
        }

    agent_dir = Path(status["projectDir"])
    code_dir = agent_dir / "code"
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("ENABLE_REAPER_CONTROLLER", "true")
    env.setdefault("USE_WEBHOOK", "false")
    env["PYTHONPATH"] = str(code_dir) + os.pathsep + env.get("PYTHONPATH", "")

    timeout = int(os.environ.get("REAFORGE_AGENT_TIMEOUT", "120"))
    try:
        completed = subprocess.run(
            [sys.executable, "main.py", "-p", prompt, "--no-stream"],
            cwd=str(code_dir),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "available": True,
            "answer": "",
            "message": f"Feishu-to-REAPER Agent timed out after {timeout}s. Check API key, dependencies, or RAG startup.",
        }
    except Exception as exc:  # noqa: BLE001 - surface local agent startup issues to the UI.
        return {"ok": False, "available": True, "answer": "", "message": f"Feishu-to-REAPER Agent failed to start: {exc}"}

    answer = clean_agent_output(completed.stdout, completed.stderr)
    return {
        "ok": completed.returncode == 0,
        "available": True,
        "projectDir": str(agent_dir),
        "exitCode": completed.returncode,
        "answer": answer,
        "message": answer
        if answer
        else ("Feishu-to-REAPER Agent returned no text." if completed.returncode == 0 else "Feishu-to-REAPER Agent failed."),
    }


def clean_value(value: Any) -> str:
    text = str(value if value is not None else "")
    text = text.replace("\r", " ").replace("\n", " ")
    return text[:1200]


def classify_prompt(prompt: str) -> str:
    lower = prompt.lower()
    if re.search(r"wwise|soundbank|rtpc|switch|state|waapi|event|bank|事件|声音银行|切换|开关", lower):
        return "wwise_handoff"
    if re.search(r"unity|addressable|addressables|导出|交付|handoff|csv", lower):
        return "unity_handoff"
    if re.search(r"qa|peak|clip|clipping|峰值|削波|检查|扫描|过载", lower):
        return "qa_markers"
    if re.search(r"变体|variation|random|随机|复制|duplicate|多版本", lower):
        return "create_variations"
    if re.search(r"整理|organize|命名|rename|轨道|track|分类|归类", lower):
        return "organize_project"
    if re.search(r"生成|合成|sfx|音效|声音|占位|placeholder|wav|ui|脚步|武器|爆炸|环境", lower):
        return "create_sfx_placeholder"
    return "agent_note"


def category_from_prompt(prompt: str) -> str:
    lower = prompt.lower()
    if re.search(r"footstep|脚步|走路|跑步|stone|grass|snow|gravel|地面|材质", lower):
        return "footstep"
    if re.search(r"weapon|sword|blade|slash|hit|impact|刀|剑|武器|挥砍|受击", lower):
        return "weapon"
    if re.search(r"explosion|boom|爆炸|冲击|炸裂", lower):
        return "explosion"
    if re.search(r"ambience|ambient|wind|rain|forest|cricket|环境|氛围|风|雨|森林", lower):
        return "ambience"
    if re.search(r"ui|click|button|confirm|select|菜单|按钮|点击|确认|选择", lower):
        return "ui"
    return "sfx"


def count_from_prompt(prompt: str, fallback: int) -> int:
    match = re.search(r"(\d+)\s*(个|条|种|variants?|items?)?", prompt, re.I)
    if not match:
        return fallback
    return max(1, min(12, int(match.group(1))))


def name_base(category: str) -> str:
    return {
        "footstep": "FS_Footstep_Stone_Play",
        "weapon": "WP_Sword_Slash_Agent",
        "explosion": "EXP_Impact_Agent",
        "ambience": "AMB_Loop_Agent",
        "ui": "UI_Click_Agent",
        "sfx": "SFX_Agent_Generated",
    }.get(category, "SFX_Agent_Generated")


def media_path_for_category(category: str) -> str:
    files = {
        "footstep": PROJECT_ROOT / "assets" / "audio" / "footstep_ejimas1.ogg",
        "weapon": PROJECT_ROOT / "assets" / "audio" / "weapon_swish.wav",
        "explosion": PROJECT_ROOT / "assets" / "audio" / "explosion_chunky.mp3",
        "ambience": PROJECT_ROOT / "assets" / "audio" / "ambience_crickets_cc0.mp3",
        "ui": PROJECT_ROOT / "assets" / "audio" / "ui_click.wav",
        "sfx": PROJECT_ROOT / "assets" / "audio" / "ui_click.wav",
    }
    path = files.get(category, files["sfx"])
    return str(path) if path.exists() else ""


def normalize_command(raw: dict[str, Any]) -> dict[str, Any]:
    prompt = clean_value(raw.get("prompt", ""))
    action = clean_value(raw.get("action") or classify_prompt(prompt))
    params = raw.get("params") if isinstance(raw.get("params"), dict) else {}
    category = clean_value(params.get("category") or category_from_prompt(prompt))
    fallback_count = 5 if action == "create_variations" else 3
    count = params.get("count")
    try:
        count_int = max(1, min(12, int(count)))
    except (TypeError, ValueError):
        count_int = count_from_prompt(prompt, fallback_count)
    command = {
        "id": clean_value(raw.get("id") or f"cmd-{now_ms()}"),
        "prompt": prompt,
        "action": action,
        "params": {
            "category": category,
            "count": count_int,
            "nameBase": clean_value(params.get("nameBase") or name_base(category)),
            "source": clean_value(params.get("source") or "ReaForge Live Agent"),
            "marker": clean_value(params.get("marker") or "agent_generated"),
            "mediaPath": clean_value(params.get("mediaPath") or media_path_for_category(category)),
        },
        "createdAt": clean_value(raw.get("createdAt") or time.strftime("%Y-%m-%dT%H:%M:%S")),
    }
    return command


def command_to_kv(command: dict[str, Any]) -> str:
    params = command["params"]
    lines = {
        "id": command["id"],
        "createdAt": command["createdAt"],
        "action": command["action"],
        "prompt": command["prompt"],
        "category": params["category"],
        "count": params["count"],
        "nameBase": params["nameBase"],
        "source": params["source"],
        "marker": params["marker"],
        "mediaPath": params.get("mediaPath", ""),
    }
    return "\n".join(f"{key}={clean_value(value)}" for key, value in lines.items()) + "\n"


def health_payload() -> dict[str, Any]:
    ensure_runtime()
    heartbeat = read_kv(HEARTBEAT_TXT)
    result = read_kv(RESULT_TXT)
    heartbeat_ms = int(heartbeat.get("timestampMs") or "0") if heartbeat.get("timestampMs", "0").isdigit() else 0
    age_ms = now_ms() - heartbeat_ms if heartbeat_ms else None
    if HEARTBEAT_TXT.exists() and (not heartbeat_ms or heartbeat_ms < 1_000_000_000_000 or age_ms is None or age_ms < 0 or age_ms > 60_000):
        # Older companion builds wrote reaper.time_precise() instead of epoch ms.
        # Use the heartbeat file's mtime as a compatibility fallback.
        try:
            heartbeat_ms = int(HEARTBEAT_TXT.stat().st_mtime * 1000)
            age_ms = now_ms() - heartbeat_ms
        except OSError:
            pass
    connected = bool(heartbeat_ms and age_ms is not None and age_ms < 8000)
    payload: dict[str, Any] = {
        "bridge": True,
        "runtimeDir": str(RUNTIME),
        "reaperConnected": connected,
        "heartbeatAgeMs": age_ms,
        "reaperVersion": heartbeat.get("version", ""),
        "project": heartbeat.get("project", ""),
        "feishuAgent": feishu_agent_status(),
        "knowledgeCrawler": knowledge_crawler_status(),
    }
    if result:
        payload["lastResult"] = {
            "id": result.get("id", ""),
            "ok": result.get("ok", "") == "1",
            "action": result.get("action", ""),
            "message": result.get("message", ""),
            "timestampMs": result.get("timestampMs", ""),
        }
    return payload


class BridgeHandler(BaseHTTPRequestHandler):
    server_version = "ReaForgeBridge/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stdout.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, status: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] in ("/", "/health", "/status"):
            self.send_json(200, health_payload())
            return
        if self.path.split("?", 1)[0] == "/agent-status":
            self.send_json(200, feishu_agent_status())
            return
        self.send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        route = self.path.split("?", 1)[0]
        if route not in ("/agent-chat", "/command"):
            self.send_json(404, {"error": "not_found"})
            return
        try:
            length = min(int(self.headers.get("Content-Length", "0")), 128 * 1024)
            raw = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw or "{}")
            if route == "/agent-chat":
                prompt = clean_value(payload.get("prompt", ""))
                agent_result = run_feishu_agent(prompt)
                self.send_json(
                    200 if agent_result.get("ok") else 503,
                    {
                        "ok": bool(agent_result.get("ok")),
                        "answer": agent_result.get("answer") or agent_result.get("message") or "",
                        "message": agent_result.get("message") or "",
                        "agent": agent_result,
                        "health": health_payload(),
                    },
                )
                return

            command = normalize_command(payload)
            if payload.get("skipAgent"):
                agent_result = {
                    "ok": True,
                    "available": feishu_agent_status().get("available", False),
                    "skipped": True,
                    "answer": "",
                    "message": "Command accepted by local bridge. Agent chat was already handled by /agent-chat.",
                }
            else:
                agent_result = run_feishu_agent(command["prompt"])
            ensure_runtime()
            write_atomic(COMMAND_JSON, json.dumps(command, ensure_ascii=False, indent=2))
            write_atomic(COMMAND_TXT, command_to_kv(command))
            self.send_json(
                200,
                {
                    "accepted": True,
                    "id": command["id"],
                    "message": agent_result.get("message")
                    or "Command accepted by local bridge. Waiting for REAPER companion to poll and execute.",
                    "command": command,
                    "agent": agent_result,
                    "health": health_payload(),
                },
            )
        except Exception as exc:  # noqa: BLE001 - bridge should report failures to UI.
            self.send_json(400, {"accepted": False, "message": str(exc)})


def main() -> int:
    ensure_runtime()
    port = int(os.environ.get("REAFORGE_BRIDGE_PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8765))
    server = ThreadingHTTPServer(("127.0.0.1", port), BridgeHandler)
    print(f"ReaForge local bridge listening on http://127.0.0.1:{port}")
    print(f"Runtime directory: {RUNTIME}")
    print("Open the demo page, then run bridge/reaforge_reaper_companion.lua inside REAPER.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBridge stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
